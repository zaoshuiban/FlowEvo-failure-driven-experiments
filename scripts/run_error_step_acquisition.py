"""Run-local orchestration around existing acquisition, Worker and Actor paths."""
from contextlib import contextmanager
from dataclasses import asdict
import datetime as dt
import fcntl
import json
from pathlib import Path
import time
from types import SimpleNamespace
from unittest.mock import patch

import prepare_error_step_acquisition as p
import acquisition_loop_revision as old
import acquisition_feedback_checks as checks
from code_math.no_gold import PublicMathTask,NoGoldMathController
from failure_evo.contracts import canonical,fingerprint
from failure_evo.deadline_solver import DeadlineSolver
from failure_evo.deadline_transport import post_with_deadline,LIMITS
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable,HostValidationReviewRequired,validate_public_source,require_lock
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import embedded_bytes,capacity_check,bounded_value
from failure_evo.math_scalar_protocol import grade_locked,SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotTransport,PilotStop,IsolatedCodeSandbox,write_json
from memory.primitive_store import PrimitiveStore
from run_natural_failure_acquisition import copy_library

INPUT_CAP=131072;OUTPUT_CAP=12288
PREVIOUS_CAP=old.PREVIOUS_CAP;FEEDBACK_CAP=32768
SYSTEM='Return one complete strict JSON object. Propose and implement a bounded parameterized computation that takes over the observed erroneous step. Honest narrow scope or a reasoned decline is acceptable.'
INSTRUCTIONS=(
 'Learn from the complete exposed training problem and real failure/recovery record. '
 'You choose the computational responsibility, input representation, supported range and algorithm; '
 'the host does not supply an implementation. Do not merely reproduce a mathematically related helper '
 'whose inputs or outputs leave the same erroneous step outside the program. '
 'Return decision, reason, code, entry_point, operations={entry_point:contract}, source_arguments, '
 'source_adapter_code, usage_guide, validation_proposals, parent_operation_ids, and a short research_note. '
 'In research_note explain the actual erroneous step, the computation taken over, publicly available inputs, '
 'what the return resolves, what the Agent still must infer, and whether the original error can remain. '
 'This explanation is archived for research, not checked by wording equality or used as a vague execution gate. '
 'A complete safe candidate may execute even if the note is missing. You may return decision=decline and reason. '
 'The pure stdlib Python module is <=16000 UTF8 bytes with one explicit parameterized positional exported entry; '
 'internal helpers are allowed. No task-ID/source-answer lookup, file/network access, dynamic code, external packages '
 'or implicit external skill calls. You may reuse the supplied existing implementation/idea, but emit any needed '
 'inlined or combined code yourself as a complete module. The host never edits core code or source adapter. '
 'Contract fields: purpose, parameters(name->meaning), preconditions, output, side_effects, failure, input_schema '
 '(closed object with all parameters explicitly required). Supported schema types object/array/string/integer/number/boolean/null. '
 'Declare bounded sizes/ranges; new-job numeric magnitudes <=10^12, finite argument JSON <=32768 bytes. '
 'Every isolated execution has5 seconds and256MB. The full Actor catalog entry with ID/SHA metadata must fit2048 '
 'escaped wire bytes; concise true scope is sufficient. Unsupported structures may be explicitly rejected. '
 'usage_guide records applicability, parameter_meanings, training_example={problem_id,mapping,arguments}, '
 'postprocessing; no exact phrase repetition with contract is required. '
 'source_adapter_code <=6000 bytes imports learned_op from flowevo_skills, defines recover_source() with no args, '
 'calls learned_op exactly once with source_arguments as positional arguments, and returns a complete scalar-string answer '
 'depending on the returned value. The adapter must not secretly do the original difficult step or bypass the program '
 'with a fixed source answer. Inputs must not already encode the corrected counts, bounds, independence conclusion '
 'or completed solution the operation claims to compute. Public dimensions, allowed pieces, integer bounds and '
 'already-correct factor structure are allowed. Honest scope can itself restrict the supported structure. '
 'validation_proposals are suggestions only; the host uses independently audited references and structural cases. '
 'Correct TRAIN references/counterexamples/recovery steps are explicitly allowed and disclosed. No future questions '
 'or private scoring/reference code is provided. Preserve exact JSON; no Markdown fences. Truncated or invalid JSON '
 'is not reconstructed. Initial draft plus at most two real-feedback revisions; each delivery is actually validated '
 'before another request. A qualified draft ends the job. Deterministic compilation uses zero model requests.')
RESPONSIBILITY={
 'layout_754':('The source incorrectly treated all rows as if horizontal placements must align; the single-row '
   'count89 was not the whole layout count. Take responsibility for the relevant layout and combination calculation. '
   'Choose an interface that can represent the supported layout dimensions, tile shapes/orientations and limitations. '
   'Do not return only a one-direction89, or just multiply two already-computed inputs. Independent-row-only scope is '
   'allowed if honest; coupling outside that scope can be rejected. No requirement to solve all tilings.'),
 'lcm_1216':('The source already knew9=3^2 but reused a bound/count across different exponent cases, and also omitted '
   'a class in an earlier attempt. Take responsibility for condition-dependent legal ranges, inclusive boundaries, '
   'exclusions and nonduplicated aggregation. Do not merely factor9 or sum already-correct host/Actor class counts. '
   'Choose a clear bounded operation and scope; explain if this conceptual step cannot be reliably parameterized.')}


def wire_for(messages):
    return dict(model='deepseek-v4-pro',messages=messages,max_tokens=OUTPUT_CAP,
        thinking={'type':'disabled'},temperature=0,stream=False,response_format={'type':'json_object'})


def base_payload(job):
    event=p.read(p.RUN/'sources'/f'{job}.json');validate_public_source(event['public_source'])
    helper='count_perfect_matchings_2xn' if job=='layout_754' else 'factorize'
    card=next(c for c in p.base() if c['helper_name']==helper)
    return dict(version='error-step-acquisition-v1',instructions=INSTRUCTIONS,job_id=job,
        training_task_id=p.SOURCES[job],responsibility_goal=RESPONSIBILITY[job],
        source=event['public_source'],actual_actor_record=p.read(p.RUN/'sources'/f'{job}_Full_Actor_Record.json'),
        common_current_baseline_catalog=p.p.prior.catalog(p.base()),
        source_setting=p.read(p.RUN/'sources'/f'{job}_Origin.json')['source_setting'],
        existing_relevant_module=dict(helper_name=helper,source_sha256=card['source_sha256'],
            code=Path(card['code_path']).read_text(),not_a_solution_to_new_error_step=True),
        allowed_training_reference=p.read(p.RUN/'Allowed_Training_References.json')['public_facts'][job],
        reference_disclosure=p.read(p.RUN/'Training_Reference_Disclosure.json')['actual_information_condition'])


def messages_for(job,previous=None,feedback=None):
    body=base_payload(job)
    if previous is not None:
        if feedback is None:raise ValueError('ACTUAL_FEEDBACK_REQUIRED_BEFORE_REVISION')
        if embedded_bytes(feedback)>FEEDBACK_CAP:raise ValueError('PUBLIC_FEEDBACK_CAP')
        body['revision']=dict(previous_delivery=old.previous_projection(previous),actual_feedback=feedback)
    messages=[dict(role='system',content=SYSTEM),dict(role='user',content=canonical(body))]
    if len(canonical(wire_for(messages)).encode())+256>INPUT_CAP:raise ValueError('TEACHER_WIRE_CAP')
    return messages


class TeacherTransport(PilotTransport):
    """Existing serialization/ledger with the already-tested total-deadline sender."""
    def deadline_sender(self,body,key,*,budget,request_id,policy):
        folder=self.root/'http'/fingerprint(request_id)
        events=EvidenceStore(self.root/'transport.jsonl')
        def emit(kind,payload):
            events.append(kind,payload,time.time())
            if kind in {'REQUEST_PROGRESS','SEND_UNKNOWN','EXECUTOR_CLEANED'}:
                print(canonical(dict(event=kind,**payload)),flush=True)
        receipt,raw=post_with_deadline(body,key,budget=budget,request_id=request_id,
            policy=policy,folder=folder,emit=emit)
        if receipt['http_status']!=200:raise PilotStop('TEACHER_HTTP_STATUS_'+str(receipt['http_status']))
        return json.loads(raw)

    def request(self,messages,*,json_output=False):
        with patch('failure_evo.pilot_runtime.post_deepseek',side_effect=self.deadline_sender):
            return super().request(messages,json_output=json_output)


def teacher_config(plan):
    return dict(absolute_deadline_utc=p.DEADLINE,network=plan['network_policy'],
        teacher=dict(model='deepseek-v4-pro',input_token_upper=INPUT_CAP,output_tokens=OUTPUT_CAP,request_bytes=INPUT_CAP-256),
        budget=dict(actor_calls=0,teacher_calls=6,model_rates={'teacher':[1320000,3960000]}))


def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=38,max_tokens=b['max_tokens'],max_tools=70,max_cost_microusd=5000000,
        token_rate_microusd_per_million=1200000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=70*15000,tool_milliseconds_upper=15000,wall_seconds=14400)


class LearningBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,k):return getattr(self.shared,k)
    def tool(self,**kwargs):
        job=next(j for j in p.SOURCES if '/'+j+'/' in kwargs['request_id'])
        rows=p.c.rows(self.shared.path)
        used=sum(r['kind']=='RESERVED' and r['payload']['kind']=='tool' and '/'+job+'/' in r['payload']['request_id'] for r in rows)
        if used>=27:raise PilotStop('PER_JOB_VALIDATION_WORKER_CAP_27')
        return self.shared.tool(**kwargs)


ORIGINAL_PROBE=old.parameter_probe
def parameter_probe(validator,candidate,identity,case,job,folder):
    if 'expected_guard_error' not in case:
        return ORIGINAL_PROBE(validator,candidate,identity,case,job,folder)
    path=folder/(case['label']+'.json')
    if path.exists():
        record=p.read(path)
        if record['case']!=case or record['candidate_identity']!=identity:raise ValueError('GUARD_CASE_REPLAY_DRIFT')
        return record
    try:checks.check_arguments(case['arguments'],candidate['operations'][identity['entry_point']],identity['parameter_names'])
    except (ValueError,TypeError,KeyError) as exc:
        ok=str(exc)==case['expected_guard_error']
        result=dict(case=case,candidate_identity=identity,status='EXPECTED_GUARD_REJECTION' if ok else 'UNEXPECTED_GUARD_REJECTION',
            executed=False,passed=ok,reason=str(exc),provenance='Actual contract guard result; no Worker, not an algorithm execution.')
    else:
        result=dict(case=case,candidate_identity=identity,status='EXPECTED_GUARD_DID_NOT_REJECT',executed=False,passed=False,
            reason='Declared unsupported argument was accepted by schema; no candidate correctness claim.',provenance='Static contract guard, not execution')
    immutable(path,result);return result


@contextmanager
def validation_context():
    # Reuse established validation/compile functions unchanged in an isolated
    # new Run namespace. No old file or shared-core implementation is patched.
    namespace=SimpleNamespace(RUN=p.RUN,LIVE=p.LIVE,SOURCES=p.SOURCES,read=p.read,sha=p.sha,
                              parent=SimpleNamespace(prior=p.p.prior))
    with patch.object(old,'p',namespace),patch.object(old,'parameter_probe',parameter_probe):
        yield


def request_delivery(transport,job,attempt,previous=None,feedback=None):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}'
    messages=messages_for(job,previous,feedback);wire=wire_for(messages)
    immutable(folder/'Teacher_Wire_Preview.json',wire)
    transport.context('acquire',job,'teacher');transport.ordinal=attempt
    raw=transport.request(messages,json_output=True)
    actual=transport.root/'requests/acquire'/job/'teacher'/str(attempt+1)/'request.json'
    if p.read(actual)!=wire:raise ValueError('ACTUAL_TEACHER_WIRE_MISMATCH')
    if raw.get('model')!='deepseek-v4-pro':raise PilotStop('TEACHER_MODEL_IDENTITY_MISMATCH')
    immutable(folder/'Full_Provider_Response.json',raw)
    checked=checks.parse_delivery(raw);immutable(folder/'Checks.json',checked)
    immutable(folder/'Feedback_Delivery_Receipt.json',dict(actual_wire_ref=str(actual),wire_sha256=fingerprint(wire),
        response_sha256=fingerprint(raw),source_setting=base_payload(job)['source_setting'],
        actual_feedback_sha256=fingerprint(feedback) if feedback is not None else None,
        json_root_cause=feedback.get('checks',{}).get('parse') if feedback else None,
        training_correct_references_visible=True,private_scoring_code_visible=False))
    return raw,checked


def validate_delivery(job,attempt,checked,validator,store):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}';path=folder/'Error_Coverage_Validation.json'
    if path.exists():return p.read(path)
    with validation_context():
        validated=old.validate_new(job,attempt,checked,validator,store)
    hostpath=folder/'Host_Validation_Plan.json'
    coverage=p.read(hostpath).get('error_coverage') if hostpath.exists() else None
    if checked['diagnostic_execution_allowed'] and coverage is None:
        raise HostValidationReviewRequired(str(folder/'Error_Coverage_Review_REQUIRED.json'))
    if coverage is not None:
        required={'original_error_step','candidate_actual_computation','program_return','source_use',
            'source_input_provenance','remaining_agent_work','adapter_does_error_step','inputs_contain_solved_step',
            'coverage_verdict','structural_case_labels','issues','evidence'}
        if set(coverage)!=required:raise ValueError('CONCRETE_ERROR_COVERAGE_REVIEW_FIELDS')
        if not set(coverage['structural_case_labels'])<={r['case']['label'] for r in validated['parameter_checks']}:
            raise ValueError('COVERAGE_CASE_NOT_EXECUTED_OR_REVIEWED')
        if embedded_bytes(coverage)>8192:raise ValueError('HOST_COVERAGE_FEEDBACK_SIZE')
    covered=bool(coverage and coverage['coverage_verdict']=='ERROR_STEP_COVERED'
        and coverage['adapter_does_error_step'] is False and coverage['inputs_contain_solved_step'] is False
        and len(coverage['structural_case_labels'])>=2)
    qualified=validated['passed'] and covered
    feedback=dict(validated['public_feedback'],error_step_coverage=dict(
        provenance='Host review of actual code, model adapter, source call and independent structural checks after safe execution.',
        review=coverage,status='ERROR_STEP_COVERED' if covered else 'NOT_COVERED_OR_NOT_EVALUATED',
        research_note=bounded_value((checked.get('candidate') or {}).get('research_note'),1024),
        research_note_text_is_not_a_gate=True))
    # Preserve guard evidence as guard evidence in the actual revision wire.
    for case,row in zip(feedback.get('parameter_checks',[]),validated['parameter_checks']):
        if 'expected_guard_error' in row['case']:case['expected_guard_error']=row['case']['expected_guard_error']
    if embedded_bytes(feedback)>FEEDBACK_CAP:raise ValueError('ERROR_COVERAGE_FEEDBACK_CAP')
    result=dict(qualified=bool(qualified),source_and_parameters_passed=validated['passed'],
        error_step_covered=covered,status='QUALIFIED_ERROR_STEP_DRAFT' if qualified else 'NOT_QUALIFIED',
        legacy_validation_ref=str(folder/'Validation.json'),coverage=coverage,public_feedback=feedback,
        card=validated['compiled']['card'] if qualified else None,compiler_model_requests=0,
        reference_disclosure=str(p.RUN/'Training_Reference_Disclosure.json'))
    immutable(path,result);return result


def prepare_actor_handoff(results):
    qualified=[r for r in results if r['qualified']]
    cards=p.base()+[r['card'] for r in qualified]
    jobs={r['job_id'] for r in qualified}
    schedule=[r for r in p.read(p.RUN/'Actor_Schedule_All.json') if r['job_id'] in jobs]
    ids=[p.SOURCES[j] for j in p.SOURCES if j in jobs]
    grants={g:p.p.prior.permission(cs,ids,2,'training_support',p.RUN.name)
            for g,cs in [('B',p.base()),('R',cards)]} if ids else {}
    tasks={r['task_id']:r for r in p.read(p.RUN/'Actor_Public_Tasks.json')}
    for tid in ids:
        for cs in (p.base(),cards):capacity_check(PublicMathTask.parse(tasks[tid]),p.p.prior.catalog(cs))
    handoff=dict(qualified_jobs=[r['job_id'] for r in qualified],qualified_cards=[r['card'] for r in qualified],
        baseline_cards=p.base(),enhanced_cards=cards,schedule=schedule,permissions=grants,
        max_actor_requests=4*len(schedule),max_actor_workers=2*len(schedule),
        role='SOURCE_TRAINING_DEVELOPMENT_NOT_INDEPENDENT_TRANSFER',
        skill_identity=[dict(operation_id=x['primitive_id'],source_sha256=x['source_sha256'],
            contract_sha256=fingerprint(x['operation_contracts'][x['helper_name']]),
            dependency_sha256=fingerprint(x.get('executable_dependencies',{}))) for x in cards])
    immutable(p.RUN/'Qualified_Draft_Manifest.json',dict(qualified_count=len(qualified),artifacts=qualified))
    immutable(p.RUN/'Actor_Handoff.json',handoff)
    immutable(p.RUN/'Actor_Handoff_Freeze.json',dict(sha256=fingerprint(handoff)))
    return handoff


def actor_folder(item):return p.LIVE/'actors'/item['task_id']/f'repeat_{item["repeat"]}'/item['group']


def score_actor_pair(item,handoff):
    pair=[r for r in handoff['schedule'] if r['task_id']==item['task_id'] and r['repeat']==item['repeat']]
    if not all((actor_folder(x)/'Locked.json').exists() for x in pair):return
    ref=p.read(p.RUN/'private/Independent_Reference_Facts.json')[item['job_id']]['source_answer']
    locks={x['group']:p.read(actor_folder(x)/'Locked.json') for x in pair}
    for x in pair:
        folder=actor_folder(x);lock=locks[x['group']]
        require_lock(lock,folder/'controller.jsonl')
        if (folder/'score.json').exists():continue
        start=time.monotonic();verdict=grade_locked(lock,ref)
        immutable(folder/'score.json',dict(task_id=x['task_id'],group=x['group'],repeat=x['repeat'],
            math_verdict=verdict,locked_sha256=lock['locked_sha256'],scorer_version=SCORER_VERSION,
            source_reference_sha256=fingerprint(ref),pair_locks={g:v['locked_sha256'] for g,v in locks.items()},
            host_scores=1,seconds=time.monotonic()-start,private_feedback_to_actor=False))


def run_actors(plan,budget,handoff,health):
    if fingerprint(handoff)!=p.read(p.RUN/'Actor_Handoff_Freeze.json')['sha256']:raise ValueError('HANDOFF_DRIFT')
    schedule=handoff['schedule'];allowed={x['episode_id']+'/s'+str(s) for x in schedule for s in range(4)}
    tasks={r['task_id']:PublicMathTask.parse(r) for r in p.read(p.RUN/'Actor_Public_Tasks.json')}
    for item in schedule:
        p.verify();folder=actor_folder(item)
        if (folder/'Locked.json').exists():score_actor_pair(item,handoff);continue
        health();cs=handoff['baseline_cards'] if item['group']=='B' else handoff['enhanced_cards']
        local=copy_library(cs,folder)
        runtime=FrozenOperationRuntime(local,permission=handoff['permissions'][item['group']],run_id=p.RUN.name,
            task_id=item['task_id'],backend=p.p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
        client=DeadlineSolver(folder,budget,network_policy=plan['network_policy'],health=health,allowed_request_ids=allowed)
        ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.p.POLICY,tools=runtime)
        print(canonical(dict(event='SOURCE_ACTOR_START',**item)),flush=True)
        lock=ctl.solve(tasks[item['task_id']],episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
        immutable(folder/'Locked.json',lock);score_actor_pair(item,handoff)
        print(canonical(dict(event='SOURCE_ACTOR_COMPLETE',**item,budget=budget.snapshot())),flush=True)


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization)
    p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan)
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if budget.remaining_seconds<=0 or dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(p.DEADLINE):
                raise PilotStop('TIME_LIMIT')
        transport=TeacherTransport(teacher_config(plan),p.LIVE/'channel',budget,authorized=True)
        box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=LearningBudget(budget),root=p.LIVE/'execution',
            timeout_seconds=5,absolute_deadline=p.DEADLINE)
        box.root.mkdir(parents=True,exist_ok=True)
        answers={p.SOURCES[j]:v['source_answer'] for j,v in p.read(p.RUN/'private/Independent_Reference_Facts.json').items()}
        validator=old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:answers[tid],root=p.LIVE/'execution')
        store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'))
        results=[]
        try:
            for job in p.SOURCES:
                path=p.LIVE/'jobs'/job/'Result.json'
                if path.exists():results.append(p.read(path));continue
                previous=None;feedback=None
                for attempt in range(3):
                    health();p.verify()
                    print(canonical(dict(event='LEARNING_ATTEMPT',job_id=job,attempt=attempt)),flush=True)
                    raw,checked=request_delivery(transport,job,attempt,previous,feedback)
                    if (checked.get('candidate') or {}).get('decision')=='decline':
                        result=dict(job_id=job,qualified=False,status='MODEL_DECLINED',attempts=attempt+1,
                                    reason=checked['candidate'].get('reason'));break
                    validation=validate_delivery(job,attempt,checked,validator,store)
                    result=dict(job_id=job,qualified=validation['qualified'],status=validation['status'],attempts=attempt+1,
                        validation_ref=str(p.LIVE/'jobs'/job/f'attempt_{attempt}'/'Error_Coverage_Validation.json'))
                    if validation['qualified']:
                        result['card']=validation['card'];break
                    previous,feedback=raw,validation['public_feedback']
                immutable(path,result);results.append(result)
            immutable(p.LIVE/'Learning_Completion.json',dict(results=results,teacher_phase_complete=True,budget=budget.snapshot()))
            handoff=prepare_actor_handoff(results)
            run_actors(plan,budget,handoff,health)
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(path=str(exc),new_user_approval_needed=False,
                scope='4..6 independent structural checks plus concrete error-coverage review; safe source already attempted.',
                teacher_requests_before_new_feedback_forbidden=True,budget=budget.snapshot()))
            return dict(status='HOST_REFERENCE_AND_COVERAGE_REVIEW_PENDING',path=str(exc))
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(status='GLOBAL_STOP',error_type=type(exc).__name__,
                reason=str(exc),budget=budget.snapshot(),unknown_not_resent=True))
            raise
        final=dict(status='EXECUTION_COMPLETE_HOST_RESULT_REVIEW_PENDING',qualified_count=sum(x['qualified'] for x in results),
            results=results,actor_episodes=len(handoff['schedule']),budget=budget.snapshot(),
            future_evaluation=0,compiler_model_requests=0,no_extra_attempts=True)
        immutable(p.LIVE/'Completion.json',final);p.verify();return final
