"""Two targeted Teacher opportunities, then conditional four source episodes."""
from contextlib import contextmanager
import datetime as dt
import fcntl
import json
import time
from unittest.mock import patch

import prepare_second_error_step_acquisition as p
import run_error_step_acquisition as reused
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, HostValidationReviewRequired, validate_public_source
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import IsolatedCodeSandbox, PilotStop, write_json
from memory.primitive_store import PrimitiveStore

INPUT_CAP = reused.INPUT_CAP
OUTPUT_CAP = reused.OUTPUT_CAP
PREVIOUS_CAP = reused.PREVIOUS_CAP
FEEDBACK_CAP = 16384
SYSTEM = reused.SYSTEM
INSTRUCTIONS = reused.INSTRUCTIONS.replace(
    'Initial draft plus at most two real-feedback revisions;',
    'This is one targeted revision of the archived candidate plus at most one further actual-feedback revision;') + (
    ' For this1216 job, take raw problem conditions into one summary entry. Determine admissible classes, '
    'class-specific bounds, exclusions and aggregation INSIDE the module. Do not require callers to supply '
    'a solved admissible-exponent list or the already-computed limits. A small honest scope or direct '
    'bounded enumeration is allowed. Keep any repeated auxiliary calls internal. source_arguments must be '
    'a dictionary keyed by entry parameters, while the adapter makes exactly one positional learned_op call. '
    'The actual contract is operations[entry_point] itself, NOT operations[entry_point]["contract"]. '
    'No function-name or source-answer dispatch. The existing checker permits unambiguous flat operations '
    'wrapping without code edits, but does not repair an inner contract layer. Correct training references '
    'are supplied explicitly; this is not learning from a binary failure signal alone.')


def base_payload(job='lcm_1216'):
    if job != 'lcm_1216':raise ValueError('ONLY_FROZEN_1216_SOURCE')
    event=p.read(p.RUN/'sources/lcm_1216.json');validate_public_source(event['public_source'])
    archives=[];contents=[]
    for i in range(3):
        file=p.RUN/'archive'/f'attempt_{i}'/'Full_Provider_Response.json';raw=p.read(file)
        text=raw['choices'][0]['message']['content'];contents.append(text)
        archives.append(dict(attempt=i,provider_response_id=raw['id'],provider_sha256=fingerprint(raw),
            archive_sha256=p.sha(file),model=raw['model'],finish_reason=raw['choices'][0]['finish_reason'],
            shared_content_sha256=fingerprint(text)))
    assert len(set(contents))==1
    return dict(version='second-error-step-targeted-v1',instructions=INSTRUCTIONS,job_id=job,
        training_task_id='omni-row-1216',source=event['public_source'],
        actual_actor_record=p.read(p.RUN/'sources/lcm_1216_Full_Actor_Record.json'),
        source_setting='EARLIER_TWO_TOOL_B; NOT a newly observed current-five-tool failure',
        common_current_baseline_catalog=p.p.prior.catalog(p.base()),
        archived_deliveries=dict(identities=archives,identical_complete_original_content=contents[0],
            deduplication='All3 response contents are byte-identical; preserve3 identities and include complete content once.'),
        targeted_feedback=p.read(p.RUN/'1216_Targeted_Revision_Feedback.json'),
        allowed_training_reference=p.read(p.RUN/'Allowed_Training_References.json')['public_facts']['lcm_1216'],
        reference_disclosure=p.read(p.RUN/'Training_Reference_Disclosure.json')['actual_information_condition'])


def wire_for(messages):
    return reused.wire_for(messages)


def messages_for(job='lcm_1216',previous=None,feedback=None):
    body=base_payload(job)
    if previous is not None:
        if feedback is None:raise ValueError('REAL_FEEDBACK_REQUIRED_BEFORE_SECOND_REQUEST')
        if embedded_bytes(feedback)>FEEDBACK_CAP:raise ValueError('FEEDBACK_WIRE_CAP')
        body['revision']=dict(previous_delivery=reused.old.previous_projection(previous),actual_feedback=feedback)
    messages=[dict(role='system',content=SYSTEM),dict(role='user',content=canonical(body))]
    if len(canonical(wire_for(messages)).encode())+256>INPUT_CAP:raise ValueError('FINAL_TEACHER_WIRE_CAP')
    return messages


@contextmanager
def reuse_scope():
    with patch.object(reused,'p',p),patch.object(reused,'messages_for',messages_for),patch.object(reused,'base_payload',base_payload):
        yield


def teacher_config(plan):
    return dict(absolute_deadline_utc=p.DEADLINE,network=plan['network_policy'],
        teacher=dict(model='deepseek-v4-pro',input_token_upper=INPUT_CAP,output_tokens=OUTPUT_CAP,request_bytes=INPUT_CAP-256),
        budget=dict(actor_calls=0,teacher_calls=2,model_rates={'teacher':[1320000,3960000]}))


def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=18,max_tokens=b['max_tokens'],max_tools=26,max_cost_microusd=2000000,
        token_rate_microusd_per_million=1200000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=26*15000,tool_milliseconds_upper=15000,wall_seconds=14400)


class LearningBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,name):return getattr(self.shared,name)
    def tool(self,**kwargs):
        used=sum(r['kind']=='RESERVED' and r['payload']['kind']=='tool' and
            r['payload']['request_id'].startswith('worker/') for r in p.c.rows(self.shared.path))
        if used>=18:raise PilotStop('LEARNING_18_WORKER_CAP')
        return self.shared.tool(**kwargs)


def repeated_without_new_evidence(raw,validation,attempt):
    if attempt != 0:return False
    previous=p.read(p.RUN/'archive/attempt_2/Full_Provider_Response.json')
    try:
        current=reused.checks.strict_parse(raw['choices'][0]['message']['content'])
        archived=reused.checks.strict_parse(previous['choices'][0]['message']['content'])
        fields=('code','entry_point','operations','source_arguments','source_adapter_code')
        same=all(current.get(k)==archived.get(k) for k in fields)
    except (ValueError,TypeError,AttributeError):
        same=False
    details=p.read(p.LIVE/'jobs/lcm_1216/attempt_0/Validation.json')
    executed=bool(details['source'].get('execution')) or any(x['executed'] for x in details['parameter_checks'])
    return same and not executed and not validation['qualified']


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization);p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock,reuse_scope():
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan)
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if budget.remaining_seconds<=0 or dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(p.DEADLINE):
                raise PilotStop('TIME_LIMIT')
        transport=reused.TeacherTransport(teacher_config(plan),p.LIVE/'channel',budget,authorized=True)
        box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=LearningBudget(budget),root=p.LIVE/'execution',
            timeout_seconds=5,absolute_deadline=p.DEADLINE)
        box.root.mkdir(parents=True,exist_ok=True)
        source_reference=p.read(p.RUN/'private/Independent_Reference_Facts.json')['lcm_1216']['source_answer']
        validator=reused.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:source_reference if tid=='omni-row-1216' else None,root=box.root)
        store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'))
        job='lcm_1216';dest=p.LIVE/'jobs'/job/'Result.json'
        try:
            if dest.exists():result=p.read(dest)
            else:
                previous=None;feedback=p.read(p.RUN/'1216_Targeted_Revision_Feedback.json')
                for attempt in range(2):
                    health();p.verify()
                    print(canonical(dict(event='TARGETED_REVISION',job_id=job,attempt=attempt)),flush=True)
                    raw,checked=reused.request_delivery(transport,job,attempt,previous,feedback)
                    if (checked.get('candidate') or {}).get('decision')=='decline':
                        result=dict(job_id=job,qualified=False,status='MODEL_DECLINED',attempts=attempt+1,reason=checked['candidate'].get('reason'));break
                    validation=reused.validate_delivery(job,attempt,checked,validator,store)
                    result=dict(job_id=job,qualified=validation['qualified'],status=validation['status'],attempts=attempt+1,
                        validation_ref=str(p.LIVE/'jobs'/job/f'attempt_{attempt}'/'Error_Coverage_Validation.json'))
                    if validation['qualified']:
                        result['card']=validation['card'];break
                    if repeated_without_new_evidence(raw,validation,attempt):
                        result['status']='REPEATED_COMPLETE_DELIVERY_NO_NEW_EXECUTION_EVIDENCE';break
                    previous,feedback=raw,validation['public_feedback']
                immutable(dest,result)
            immutable(p.LIVE/'Learning_Completion.json',dict(results=[result],teacher_phase_complete=True,budget=budget.snapshot()))
            with delivery_scope(p.example()):
                handoff=reused.prepare_actor_handoff([result])
                reused.run_actors(plan,budget,handoff,health)
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(path=str(exc),new_user_approval_needed=False,
                scope='Bind the frozen six-case policy to the model-declared interface; independent references and concrete error coverage only. Safe source already attempted.',
                further_teacher_before_feedback_forbidden=True,budget=budget.snapshot()))
            return dict(status='HOST_REFERENCE_AND_COVERAGE_REVIEW_PENDING',path=str(exc))
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(status='GLOBAL_STOP',error_type=type(exc).__name__,
                reason=str(exc),budget=budget.snapshot(),unknown_not_resent=True));raise
        final=dict(status='EXECUTION_COMPLETE_HOST_REVIEW_PENDING',results=[result],qualified_count=int(result['qualified']),
            actor_episodes=len(handoff['schedule']),budget=budget.snapshot(),shared_delivery_version='shared-delivery-refinement-v1',
            future_evaluation=0,skill754_requests=0,compiler_model_requests=0,preparation_workers=0)
        immutable(p.LIVE/'Completion.json',final);p.verify();return final
