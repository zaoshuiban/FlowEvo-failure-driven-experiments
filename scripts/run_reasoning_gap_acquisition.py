"""Run-local reasoning request construction; existing transport/Worker/compiler."""
from contextlib import contextmanager
import datetime as dt
import fcntl
import json
import math
from pathlib import Path
import time
from unittest.mock import patch

import prepare_reasoning_gap_acquisition as p
import run_responsibility_diagnostic as prior
import run_error_step_acquisition as inherited
import acquisition_feedback_checks as checks
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, HostValidationReviewRequired, validate_public_source
from failure_evo.math_bounded_protocol import embedded_bytes, bounded_value, capacity_check
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop, IsolatedCodeSandbox, write_json
from failure_evo.run_health import trusted_usage
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.deadline_solver import DeadlineSolver
from memory.primitive_store import PrimitiveStore
from run_natural_failure_acquisition import copy_library

INPUT_CAP = 131072
OUTPUT_CAP = 32768
PREVIOUS_CAP = 49152
FEEDBACK_CAP = 16384
SYSTEM = prior.SYSTEM
INSTRUCTIONS = (
    prior.COMMON_INSTRUCTIONS
    .replace('equally to both conditions', 'under this disclosed training permission')
    + ' This run uses one acquisition condition for each of two different sources. '
    'You see only your own source and your own new delivery feedback, never the other new candidate. '
    'Take over the actual erroneous computation from raw public quantities. In a periodic-jump probability '
    'problem, constructing the event states and treating an empty initial position belong inside the learned '
    'module, not a pre-solved transition matrix prepared by the source adapter or host. A generic linear solver '
    'alone does not cover a state-modeling error. For digit-pair counting, positivity, unequal actual digit '
    'lengths and carries belong inside the module. Choose an honest bounded interface; no all-purpose solver '
    'or new algorithm is required. Use your reasoning budget to check your implementation and counterexamples, '
    'then provide one complete final JSON delivery. The32768 generated-token limit includes reasoning and '
    'final content; it does not guarantee32768 final-content tokens. Only final content will be parsed. '
    'If revising, locate the concrete implementation error exposed by actual feedback and submit a complete '
    'replacement; changing the entry, parameters, adapter and entire algorithm is allowed. The second delivery '
    'is final whether or not it succeeds.')


def base_payload(job):
    if job not in p.SOURCES: raise ValueError('UNFROZEN_SOURCE')
    event=p.read(p.RUN/'sources'/f'{job}.json')
    validate_public_source(event['public_source'])
    return dict(version='reasoning-two-gaps-v1', job_id=job, instructions=INSTRUCTIONS,
        delivery_schema=prior.DELIVERY_SCHEMA, training_task_id=p.SOURCES[job],
        source=event['public_source'],
        actual_actor_record=p.read(p.RUN/'sources'/f'{job}_Full_Actor_Record.json'),
        source_setting='ORIGINAL_TWO_TOOL_L0; currentC5 not retested before acquisition',
        current_five_tool_catalog=p.p.prior.catalog(p.base()),
        allowed_training_reference=p.read(p.RUN/'Allowed_Training_References.json')['public_facts'][job],
        binding_example=p.read(p.RUN/'Binding_Example.json'),
        information_condition=p.read(p.RUN/'Training_Reference_Disclosure.json')['actual_information_condition'])


def wire_for(messages):
    return dict(model='deepseek-v4-pro', messages=messages, max_tokens=OUTPUT_CAP,
        thinking={'type':'enabled'}, reasoning_effort='high', stream=False,
        response_format={'type':'json_object'})


def messages_for(job, previous=None, feedback=None):
    body=base_payload(job)
    if previous is not None:
        if feedback is None: raise ValueError('ACTUAL_CHECKS_REQUIRED_BEFORE_REVISION')
        if embedded_bytes(feedback)>FEEDBACK_CAP: raise ValueError('FEEDBACK_CAP_NO_SILENT_DROP')
        body['revision']=dict(previous_delivery=inherited.old.previous_projection(previous),
                              actual_feedback=feedback)
    messages=[dict(role='system',content=SYSTEM), dict(role='user',content=canonical(body))]
    if len(canonical(wire_for(messages)).encode())+256>INPUT_CAP: raise ValueError('TEACHER_WIRE_CAP')
    return messages


class ReasoningTeacherTransport(inherited.TeacherTransport):
    """Same ledger/deadline sender, explicit pre-reservation reasoning wire.

    PilotTransport hardcodes disabled thinking. This local override changes
    only construction/metadata for this new run; no old shared code is edited.
    """
    def request(self, messages, *, json_output=False):
        if self.role!='teacher' or self.phase!='acquire' or self.job not in p.SOURCES:
            raise PilotStop('ONLY_FROZEN_TEACHER_ACQUISITION')
        if self.dry or not self.authorized: raise PilotStop('REAL_RUN_AUTHORIZATION_REQUIRED')
        if self.budget.blocking_requests(): raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
        if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(self.cfg['absolute_deadline_utc']):
            raise PilotStop('ABSOLUTE_DEADLINE')
        if not json_output: raise PilotStop('FROZEN_JSON_DELIVERY_REQUIRED')
        self.ordinal+=1
        if self.ordinal not in (1,2): raise PilotStop('PER_SOURCE_TWO_REQUEST_CAP')
        key=f'{self.phase}/{self.job}/teacher/{self.ordinal}'
        folder=self.root/'requests'/key
        wire=wire_for(messages)
        serialized=len(canonical(wire).encode());upper=serialized+256
        if upper>INPUT_CAP: raise PilotStop('INPUT_BOUND_NO_TRUNCATION')
        if (folder/'response.json').exists():
            if p.read(folder/'request.json')!=wire: raise PilotStop('REPLAY_REQUEST_DRIFT')
            state=self.budget.request_state(key)
            if state is None: raise PilotStop('RESPONSE_WITHOUT_LEDGER_IDENTITY')
            return p.read(folder/'response.json')
        if (folder/'request.json').exists() or self.budget.request_state(key):
            raise PilotStop('CONSUMED_OR_UNKNOWN_REQUEST_NO_REISSUE')
        if len(list((self.root/'requests').glob('*/*/teacher/*/request.json')))>=4:
            raise PilotStop('TEACHER_FOUR_REQUEST_CAP')
        self.budget.reserve_network(upper, OUTPUT_CAP, job_id='acquire/'+self.job,
            capability='teacher', request_id=key, request_hash=fingerprint(wire),
            wire_hash=fingerprint(wire), policy=self.cfg['network'])
        write_json(folder/'request.json', wire)
        from failure_evo.model_api import configured_api_key
        started=time.monotonic()
        try:
            raw=self.deadline_sender(wire, configured_api_key(), budget=self.budget,
                                     request_id=key, policy=self.cfg['network'])
        except BaseException as exc: raise PilotStop(type(exc).__name__) from exc
        write_json(folder/'response.json', raw)
        usage=trusted_usage(raw)
        if not usage:
            self.budget.settle(key)
            raise PilotStop('UNKNOWN_USAGE_STOP')
        upper_price=math.ceil((usage['input_tokens']*1320000+usage['output_tokens']*3960000)/1e6)
        self.budget.settle(key, tokens=usage['total_tokens'], cost_microusd=upper_price)
        details=raw.get('usage',{}).get('completion_tokens_details',{})
        reasoning_tokens=details.get('reasoning_tokens')
        write_json(folder/'receipt.json',dict(role='teacher',phase='acquire',job=self.job,
            request_id=key,wire_sha256=fingerprint(wire),serialized_bytes=serialized,
            input_token_upper=upper,output_token_upper=OUTPUT_CAP,usage=usage,
            provider_usage=raw.get('usage'),reasoning_tokens=reasoning_tokens,
            reasoning_token_status='PROVIDER_REPORTED' if type(reasoning_tokens) is int else 'NOT_REPORTED',
            output_includes_reasoning_no_double_count=True,price_bound_microusd=upper_price,
            price_kind='peak_uncached_bound_not_invoice',model_response=raw.get('model'),
            system_fingerprint=raw.get('system_fingerprint'),seconds=time.monotonic()-started,dry=False))
        return raw


@contextmanager
def reuse_scope():
    with patch.object(inherited,'p',p):
        yield


def parse_delivery(raw):
    """A reasoning-only response may have null content; never recover from CoT."""
    choices=raw.get('choices',[])
    if len(choices)==1 and not isinstance(choices[0].get('message',{}).get('content'),str):
        return dict(version=checks.VERSION,provider_sha256=fingerprint(raw),
            parse=dict(status='REJECTED',error_type='ValueError',
                message='TEXT_CONTENT_REQUIRED',finish_reason=choices[0].get('finish_reason'),
                context='',context_start=0),
            checks={key:dict(status='NOT_EVALUATED',reason='DELIVERY_NOT_PARSED') for key in checks.CHECKS},
            diagnostic_execution_allowed=False,source_execution_allowed=False,
            admission_status='NOT_EVALUATED',candidate=None)
    return checks.parse_delivery(raw)


def request_delivery(transport,job,attempt,previous=None,feedback=None):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}'
    messages=messages_for(job,previous,feedback);wire=wire_for(messages)
    immutable(folder/'Teacher_Wire_Preview.json',wire)
    transport.context('acquire',job,'teacher');transport.ordinal=attempt
    raw=transport.request(messages,json_output=True)
    actual=p.read(transport.root/'requests/acquire'/job/'teacher'/str(attempt+1)/'request.json')
    if actual!=wire: raise ValueError('ACTUAL_REASONING_WIRE_DRIFT')
    immutable(folder/'Full_Provider_Response.json',raw)
    choices=raw.get('choices',[])
    choice=choices[0] if len(choices)==1 else {}
    message=choice.get('message',{})
    immutable(folder/'Provider_Delivery_Fields.json',dict(
        content=message.get('content'),reasoning_content=message.get('reasoning_content'),
        finish_reason=choice.get('finish_reason'),model=raw.get('model'),
        system_fingerprint=raw.get('system_fingerprint'),usage=raw.get('usage'),
        candidate_parse_source='choices[0].message.content ONLY',
        reasoning_field_used_as_candidate=False))
    checked=parse_delivery(raw);immutable(folder/'Checks.json',checked)
    immutable(folder/'Feedback_Delivery_Receipt.json',dict(
        wire_sha256=fingerprint(wire),actual_wire_ref=str(transport.root/'requests/acquire'/job/'teacher'/str(attempt+1)/'request.json'),
        response_sha256=fingerprint(raw),feedback_sha256=fingerprint(feedback) if feedback else None,
        supplied_feedback=feedback,reasoning_not_replayed=True))
    if previous is not None:
        old_content=previous['choices'][0]['message'].get('content')
        new_content=message.get('content')
        immutable(folder/'Revision_Identity.json',dict(
            final_content_unchanged=old_content==new_content,
            previous_provider_sha256=fingerprint(previous),new_provider_sha256=fingerprint(raw),
            code_change_is_not_correction_proof=True))
    return raw,checked


def teacher_config(plan):
    return dict(absolute_deadline_utc=p.DEADLINE,network=plan['network_policy'])


def account(plan):
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=36,max_tokens=plan['budget']['max_tokens'],max_tools=60,max_cost_microusd=5000000,
        token_rate_microusd_per_million=1200000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=60*15000,tool_milliseconds_upper=15000,wall_seconds=14400)


class LearningBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,key):return getattr(self.shared,key)
    def tool(self,**kwargs):
        rid=kwargs['request_id']
        job=next(x for x in p.SOURCES if '/'+x+'/' in rid)
        used=[x for x in p.c.rows(self.shared.path) if x['kind']=='RESERVED'
              and x['payload']['kind']=='tool' and '/'+job+'/' in x['payload']['request_id']]
        if len(used)>=22: raise PilotStop('PER_SOURCE_22_LEARNING_WORKER_CAP')
        return self.shared.tool(**kwargs)


def validate_delivery(job,attempt,checked,validator,store):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}';path=folder/'Validation.json'
    if path.exists(): return p.read(path)
    source=dict(status='NOT_EXECUTED',reason='NO_SAFE_COMPLETE_ENTRY')
    rows=[];review={};coverage={};ablation=None;compiled=None;passed=False
    frozen_cases=p.read(p.RUN/'Validation_Policy.json')['cases'][job]
    dispositions=[dict(label=x['label'],status='NOT_EXECUTED') for x in frozen_cases]
    mode='NOT_EVALUATED'
    if checked['diagnostic_execution_allowed']:
        candidate=checked['candidate'];identity=checked['identity']
        if checked['source_execution_allowed']:
            try: inherited.old.job_argument_guard(job,candidate['source_arguments'])
            except (ValueError,TypeError) as exc: source=dict(status='GUARD_REJECTED',reason=str(exc))
            else: source=validator.source(p.read(p.RUN/'sources'/f'{job}.json'),candidate,identity,job,folder)
        else:
            source=dict(status='NOT_EXECUTED',reason=dict(
                source_arguments=checked['checks']['source_arguments'],
                source_adapter=checked['checks']['source_adapter']))
        hostpath=folder/'Host_Validation_Plan.json'
        if not hostpath.exists():
            immutable(folder/'Host_Review_Required.json',dict(candidate_identity=identity,
                source_executed=bool(source.get('execution')),
                required=['mode','checks','reference_provenance','semantic_review','error_coverage',
                          'frozen_case_disposition','raw_input_mapping_review'],
                policy_ref=str(p.RUN/'Validation_Policy.json'),
                scope='Bind only the8 fixed raw cases, or existing local helper diagnostics. Do not edit source/adapter or prebuild the erroneous mathematical step. Keep unsupported/NOT_MAPPED rows. Review is within authorized offline work.',
                user_approval_needed=False))
            raise HostValidationReviewRequired(str(hostpath))
        host=p.read(hostpath)
        if host['candidate_identity']!=identity: raise ValueError('HOST_PLAN_IDENTITY_DRIFT')
        mode=host['mode'];cases=host['checks'];dispositions=host['frozen_case_disposition']
        labels={x['label'] for x in frozen_cases}
        if len(dispositions)!=8 or {x['label'] for x in dispositions}!=labels:
            raise ValueError('ALL_EIGHT_FROZEN_CASES_MUST_REMAIN')
        if len(cases)>8 or len({x['label'] for x in cases})!=len(cases):
            raise ValueError('AT_MOST_EIGHT_DISTINCT_PARAMETER_CASES')
        if mode=='FULL_ERROR':
            if {x['label'] for x in cases}!=labels: raise ValueError('NO_FULL_CASE_REMOVAL')
        elif mode=='LOCAL_HELPER':
            old=p.read(p.RUN/'Historical_Gap_Evidence.json')
            allowed={row['label'] for v in old['absorption'] for row in v['parameter_checks']} if job=='absorption' else labels
            if not cases or not {x['label'] for x in cases}<=allowed: raise ValueError('ONLY_FROZEN_LOCAL_HELPER_CASES')
        elif mode=='UNAVAILABLE':
            if cases or not host.get('reason'): raise ValueError('REFERENCE_UNAVAILABLE_REASON')
        else: raise ValueError('UNKNOWN_PARAMETER_MODE')
        if cases and not host['reference_provenance']: raise ValueError('REFERENCE_REQUIRED')
        for ref in host['reference_provenance']:
            if ref['kind'] not in {'enumeration','exact_arithmetic','trusted_reference','verified_identity'}:
                raise ValueError('INDEPENDENT_REFERENCE_KIND')
            if p.sha(ref['path'])!=ref['sha256'] or ref['sha256'] in {identity['source_sha256'],identity['adapter_sha256']}:
                raise ValueError('REFERENCE_DRIFT_OR_CANDIDATE_REFERENCE')
        review=host['semantic_review'];coverage=host['error_coverage']
        for key in ('source_model_valid','guide_contract_accurate','no_source_answer_bypass','resource_limits_reviewed'):
            if type(review.get(key)) is not bool: raise ValueError('CONCRETE_SCOPE_REVIEW_REQUIRED')
        for case in cases:
            inherited.old.job_argument_guard(job,case['arguments'])
            rows.append(inherited.parameter_probe(validator,candidate,identity,case,
                        job+'/'+folder.name,folder/'parameters'))
        covered=(coverage.get('responsibility_inside_module') is True
                 and coverage.get('adapter_does_error_step') is False
                 and coverage.get('inputs_contain_solved_step') is False
                 and host['raw_input_mapping_review'].get('representation_only') is True)
        required={'total_2','total_3','total_10','total_11','total_100'} if job=='digits' else {'unbiased','reversed_bias','strong_bias'}
        required_executed=all(any(x['case']['label']==label and x['passed'] and x['executed']
            and 'expected' in x['case'] and not x['case'].get('unsupported') for x in rows) for label in required)
        passed=(bool(source.get('passed')) and mode=='FULL_ERROR' and covered
                and required_executed and all(x['passed'] for x in rows)
                and all(review[k] is True for k in ('source_model_valid','guide_contract_accurate','no_source_answer_bypass','resource_limits_reviewed'))
                and checked['checks']['actor_catalog']['status']=='PASS'
                and isinstance(candidate.get('usage_guide'),dict))
        if passed:
            ablation=validator.source(p.read(p.RUN/'sources'/f'{job}.json'),candidate,identity,job,folder,ablate=True)
            passed=ablation['math_verdict']!='PASS'
        if passed:
            with inherited.validation_context():
                compiled=inherited.old.compile_probe(job,attempt,candidate,identity,rows,validator,store)
            passed=compiled['passed']
    feedback=inherited.old.public_validation(checked,source,rows,review,ablation,compiled)
    feedback.update(
        source_reference=dict(expected=p.read(p.RUN/'private/Independent_Reference_Facts.json')[job]['source_answer'],
                              provenance='Explicitly allowed correct TRAIN answer, frozen independent reference.'),
        error_step_coverage=dict(review=coverage,provenance=dict(
            source_worker_executed=bool(source.get('execution')),
            parameter_workers=sum(x['executed'] for x in rows),
            static_review_not_numerical_execution=True)),
        parameter_mode=mode,frozen_case_disposition=dispositions,
        source_and_parameter_errors_eliminated=bool(passed),
        final_revision_instruction='Identify the implementation error exposed by these reproducible checks; submit a complete replacement. Do not merely edit the contract. Static/guard/NOT_EXECUTED facts are not numerical counterexamples.')
    if embedded_bytes(feedback)>FEEDBACK_CAP: raise ValueError('FINAL_FEEDBACK_CAP_NO_SILENT_DROP')
    result=dict(job_id=job,attempt=attempt,qualified=bool(passed),
        status='QUALIFIED_ERROR_STEP_DRAFT' if passed else 'NOT_QUALIFIED',
        parse=checked['parse'],checks=checked['checks'],source=source,parameter_mode=mode,
        parameter_checks=rows,frozen_case_disposition=dispositions,semantic_review=review,
        error_coverage=coverage,error_elimination_verified=bool(passed),
        return_ablation=ablation,compiled=compiled,card=compiled['card'] if passed else None,
        public_feedback=feedback,compiler_model_requests=0)
    immutable(path,result);return result


def prepare_actor_handoff(result):
    job=result['job_id'];tid=p.SOURCES[job]
    cards=p.base()+([result['card']] if result['qualified'] else [])
    schedule=[]
    if result['qualified']:
        for repeat in (0,1):
            for group in (('B','R') if repeat==0 else ('R','B')):
                schedule.append(dict(sequence=len(schedule),job_id=job,task_id=tid,
                    repeat=repeat,group=group,episode_id=f'{p.RUN.name}/{tid}/r{repeat}/{group}'))
        task=next(x for x in p.read(p.RUN/'Actor_Public_Tasks.json') if x['task_id']==tid)
        with delivery_scope(p.example()):
            for cs in (p.base(),cards):
                capacity_check(PublicMathTask.parse(task),p.p.prior.catalog(cs))
    grants={g:p.p.prior.permission(cs,[tid],2,'training_support',p.RUN.name)
            for g,cs in [('B',p.base()),('R',cards)]} if schedule else {}
    handoff=dict(job_id=job,task_id=tid,schedule=schedule,baseline_cards=p.base(),
        enhanced_cards=cards,permissions=grants,
        max_actor_requests=4*len(schedule),max_actor_workers=2*len(schedule),
        other_job_artifacts_excluded=True,role='SOURCE_DEVELOPMENT_NOT_INDEPENDENT_TRANSFER')
    immutable(p.RUN/'actor_handoffs'/f'{job}.json',handoff)
    immutable(p.RUN/'actor_handoffs'/f'{job}_Freeze.json',dict(sha256=fingerprint(handoff)))
    return handoff


def run_actors(plan,budget,handoff,health):
    assert fingerprint(handoff)==p.read(p.RUN/'actor_handoffs'/f'{handoff["job_id"]}_Freeze.json')['sha256']
    schedule=handoff['schedule']
    allowed={x['episode_id']+'/s'+str(slot) for x in schedule for slot in range(4)}
    tasks={x['task_id']:PublicMathTask.parse(x) for x in p.read(p.RUN/'Actor_Public_Tasks.json')}
    for item in schedule:
        p.verify();folder=inherited.actor_folder(item)
        if (folder/'Locked.json').exists():
            inherited.score_actor_pair(item,handoff);continue
        health()
        cards=handoff['baseline_cards'] if item['group']=='B' else handoff['enhanced_cards']
        local=copy_library(cards,folder)
        runtime=FrozenOperationRuntime(local,permission=handoff['permissions'][item['group']],
            run_id=p.RUN.name,task_id=item['task_id'],backend=p.p.prior.old.backend(),
            journal=folder/'tools.jsonl',budget=budget)
        client=DeadlineSolver(folder,budget,network_policy=plan['network_policy'],
                              health=health,allowed_request_ids=allowed)
        controller=NoGoldMathController(client,folder/'controller.jsonl',policy=p.p.POLICY,tools=runtime)
        print(canonical(dict(event='SOURCE_ACTOR_START',**item)),flush=True)
        lock=controller.solve(tasks[item['task_id']],episode_id=item['episode_id'],
                              sequence=item['sequence'],resume=True)
        immutable(folder/'Locked.json',lock);inherited.score_actor_pair(item,handoff)
        print(canonical(dict(event='SOURCE_ACTOR_COMPLETE',**item,budget=budget.snapshot())),flush=True)


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization)
    p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock,reuse_scope():
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan)
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if budget.remaining_seconds<=0 or dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(p.DEADLINE):
                raise PilotStop('TIME_LIMIT')
        transport=ReasoningTeacherTransport(teacher_config(plan),p.LIVE/'channel',budget,authorized=True)
        box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=LearningBudget(budget),
            root=p.LIVE/'execution',timeout_seconds=5,absolute_deadline=p.DEADLINE)
        box.root.mkdir(parents=True,exist_ok=True)
        refs=p.read(p.RUN/'private/Independent_Reference_Facts.json')
        answers={tid:refs[job]['source_answer'] for job,tid in p.SOURCES.items()}
        validator=inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:answers[tid],root=box.root)
        store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'))
        results=[];handoffs=[]
        try:
            for job in p.SOURCES:
                dest=p.LIVE/'jobs'/job/'Result.json'
                if dest.exists():result=p.read(dest)
                else:
                    previous=None;feedback=None
                    for attempt in range(2):
                        health();p.verify()
                        print(canonical(dict(event='REASONING_TEACHER_DELIVERY',job_id=job,attempt=attempt)),flush=True)
                        raw,checked=request_delivery(transport,job,attempt,previous,feedback)
                        if (checked.get('candidate') or {}).get('decision')=='decline':
                            result=dict(job_id=job,qualified=False,status='MODEL_DECLINED',
                                        attempts=attempt+1,reason=checked['candidate'].get('reason'));break
                        validation=validate_delivery(job,attempt,checked,validator,store)
                        result=dict(job_id=job,qualified=validation['qualified'],status=validation['status'],
                            attempts=attempt+1,validation_ref=str(p.LIVE/'jobs'/job/f'attempt_{attempt}'/'Validation.json'))
                        if validation['qualified']:
                            result['card']=validation['card'];break
                        previous,feedback=raw,validation['public_feedback']
                    immutable(dest,result)
                results.append(result)
                # Qualifying one source does not wait for the other acquisition.
                with delivery_scope(p.example()):
                    handoff=prepare_actor_handoff(result)
                    run_actors(plan,budget,handoff,health)
                handoffs.append(handoff)
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(path=str(exc),
                user_approval_needed=False,scope='Bind frozen cases and review actual declared responsibility; no program edits or new cases.',
                budget=budget.snapshot()))
            return dict(status='HOST_REFERENCE_REVIEW_PENDING',path=str(exc))
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(
                error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),unknown_not_resent=True))
            raise
        immutable(p.RUN/'Qualified_Draft_Manifest.json',dict(artifacts=[x for x in results if x['qualified']]))
        final=dict(status='EXECUTION_COMPLETE_HOST_REVIEW_PENDING',results=results,
            qualified_count=sum(x['qualified'] for x in results),
            actor_episodes=sum(len(x['schedule']) for x in handoffs),budget=budget.snapshot(),
            preparation_workers=0,total_workers=budget.snapshot()['tool_calls'],
            future_evaluation=0,rerun_1216_or_754=0,compiler_model_requests=0)
        immutable(p.LIVE/'Completion.json',final);p.verify();return final
