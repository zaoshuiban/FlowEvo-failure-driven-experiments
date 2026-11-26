"""One authorized A -> B -> C -> frozen D execution; no automatic experiment expansion."""
import copy
import datetime as dt
import fcntl
import json
import time
from pathlib import Path
import prepare_natural_failure_acquisition as p
from code_math.no_gold import PublicMathTask,NoGoldMathController
from failure_evo.contracts import canonical,fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import embedded_bytes,capacity_check,public_record,validate_actor_messages
from failure_evo.math_scalar_protocol import grade_locked,SCORER_VERSION
from failure_evo.math_stream import DurableSolver
from failure_evo.math_acquisition import (require_lock,source_event,select_sources,MathSourceValidator,
    HostValidationReviewRequired,immutable)
from failure_evo.pilot_runtime import PilotTransport,PilotTeacher,IsolatedCodeSandbox,write_json,PilotStop
from failure_evo.teacher_acquisition import AcquisitionScheduler
from failure_evo.network_transport import DefinitelyNotSent
from failure_evo.workflow_protocol_v2 import PreflightRejected
from failure_evo.runtime import BudgetExhausted
from memory.primitive_store import PrimitiveStore

read=p.read
LIVE=p.RUN/'real_01'

def rows(path):return EvidenceStore(path).records() if Path(path).exists() else []

def copy_library(cards,folder):
    result=[]
    for original in cards:
        source=Path(original['code_path']);target=folder/'library'/(original['source_sha256']+'.py')
        if p.sha(source)!=original['source_sha256']:raise ValueError('FROZEN_LIBRARY_SOURCE_DRIFT')
        target.parent.mkdir(parents=True,exist_ok=True)
        if not target.exists():target.write_bytes(source.read_bytes())
        if p.sha(target)!=original['source_sha256']:raise ValueError('EPISODE_LIBRARY_COPY_DRIFT')
        card=copy.deepcopy(original);card['code_path']=str(target);result.append(card)
    immutable(folder/'Library_Identity.json',dict(catalog=p.catalog(result),independent_episode_copy=True))
    return result

def known_unsent_lock(controller,client,task,episode_id,sequence,error):
    responses=[r['payload']['response'] for r in client.cache.records() if r['payload']['request_id'].startswith(episode_id+'/s')]
    value=dict(episode_id=episode_id,task_id=task.task_id,sequence=sequence,final_output='',final_answer=None,
        draft_answer=None,draft_delivery_status='NO_VALID_DRAFT',delivery_status='NO_FINAL',execution_status='NOT_SENT',
        actor_status='LOCAL_KNOWN_UNSENT',selection='no_final',responses=responses,operator_events=[],
        public_transcript=[public_record(r['text'],dict(status='LOCAL_INTERRUPTION')) for r in responses],
        model_calls=len(responses),input_tokens=sum(r['usage']['prompt_tokens'] for r in responses),
        output_tokens=sum(r['usage']['completion_tokens'] for r in responses),reasoning_tokens=0,
        tool_seconds=0,seconds=0,fallback=False,gold_exposed=False,scheduled_requests=4,
        only_final_slot_locked=True,local_stop=str(error)[:1000],no_free_retry=True)
    value['locked_sha256']=fingerprint(value)
    controller.events.append('MATH_ANSWER_LOCKED',value,time.time());return value

def episode(task,phase,arm,sequence,cards,plan,budget,health):
    folder=LIVE/'episodes'/phase/task.task_id/arm
    local=copy_library(cards,folder);eid=f'{phase}/{task.task_id}/{arm}'
    scope='development_diagnostic' if phase=='A' else 'training_support' if phase=='B' else 'fixed_library_evaluation'
    runtime=FrozenOperationRuntime(local,permission=p.permission(local,[task.task_id],2,scope),
        run_id=p.RUN.name,task_id=task.task_id,backend=p.old.backend(),journal=folder/'tools.jsonl',budget=budget) if cards else None
    client=DurableSolver(folder,budget,health=health,network_policy=plan['network_policy'],mode=p.VERSION)
    controller=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
    try:lock=controller.solve(task,episode_id=eid,sequence=sequence,resume=True)
    except DefinitelyNotSent as exc:
        lock=known_unsent_lock(controller,client,task,eid,sequence,exc)
    # A preflight capacity failure is global here: every scheduled task and all
    # four possible extra catalog entries already have a frozen capacity proof.
    immutable(folder/'Locked.json',lock)
    return lock

def score_task(task,phase,locks,*,include_draft):
    expected={'B'} if phase=='B' else {'B','B+F'}
    if set(locks)!=expected:raise PermissionError('ALL_BRANCH_LOCKS_BEFORE_SCORE')
    for arm,lock in locks.items():require_lock(lock,LIVE/'episodes'/phase/task.task_id/arm/'controller.jsonl')
    refs=read(p.RUN/'private'/('Train_Scoring.json' if phase=='B' else 'FutureEval_Scoring.json'))
    ref=refs[task.task_id]
    if ref['problem_sha256']!=fingerprint(task.problem):raise ValueError('SCORER_SOURCE_IDENTITY')
    results={}
    for arm,lock in locks.items():
        path=LIVE/'episodes'/phase/task.task_id/arm/'score.json'
        identity=dict(task_id=task.task_id,locked_sha256=lock['locked_sha256'],
            all_final_locks={a:l['locked_sha256'] for a,l in locks.items()},scorer_version=SCORER_VERSION)
        if path.exists():
            results[arm]=read(path)
            if any(results[arm][k]!=v for k,v in identity.items()):raise ValueError('SCORING_REPLAY_DRIFT')
            continue
        start=time.monotonic();verdict=grade_locked(lock,ref['gold_answer'])
        draft=grade_locked(dict(delivery_status='VALID_FINAL' if lock.get('draft_delivery_status')=='VALID_DRAFT' else 'NO_FINAL',
            final_answer=lock.get('draft_answer')),ref['gold_answer']) if include_draft else None
        result=dict(identity,math_verdict=verdict,draft_math_verdict=draft,correct=True if verdict=='PASS' else False if verdict=='FAIL' else None,
            private_feedback_to_actor=False,host_seconds=time.monotonic()-start,host_scalar_checks=2 if include_draft else 1,
            reference_sha256=fingerprint(ref))
        immutable(path,result);results[arm]=result
    return results

def connection_checks():
    failures=[];receipts=[]
    for t in read(p.RUN/'Connection_Public_Tasks.json'):
        for arm in ('D0','D1'):
            folder=LIVE/'episodes/A'/t['task_id']/arm;lock=read(folder/'Locked.json')
            require_lock(lock,folder/'controller.jsonl')
            if lock['model_calls']!=4 or not lock['only_final_slot_locked']:failures.append(t['task_id']+'/'+arm+':FOUR_SLOT_CONNECTION')
            wires=[r['payload'] for r in rows(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
            for request in wires:
                body=validate_actor_messages(request['wire']['messages'])
                if body['problem']!=t['problem']:raise ValueError('CONNECTION_PUBLIC_PROBLEM_DRIFT')
                if body['catalog']!=(p.catalog(p.l0()) if arm=='D1' else []):raise ValueError('CONNECTION_CATALOG_DRIFT')
            delivered=[]
            for r in rows(folder/'tools.jsonl'):
                if r['kind']!='FROZEN_CALL_FINISHED':continue
                public=r['payload']['public_result']
                follow=[q['request_id'] for q in wires if any(x['feedback']==public or x['feedback'].get('omitted') is True and x['feedback'].get('sha256')==fingerprint(public)
                    for x in json.loads(q['wire']['messages'][1]['content'])['transcript'])]
                if not follow:failures.append(r['payload']['call_id']+':RETURN_NOT_DELIVERED')
                delivered.append(dict(call_id=r['payload']['call_id'],followup_request_ids=follow))
            raw_count=sum(r['kind']=='RAW_RESPONSE' for r in rows(folder/'requests.jsonl'))
            if raw_count!=lock['model_calls']:failures.append(t['task_id']+'/'+arm+':RAW_ARCHIVE')
            receipts.append(dict(task_id=t['task_id'],directory=arm,model_calls=lock['model_calls'],
                delivery_status=lock['delivery_status'],raw_responses=raw_count,actual_calls=delivered,
                no_tool_selected=not delivered,mathematical_accuracy_not_gate=True))
    return dict(passed=not failures,failures=failures,episodes=receipts,
        math_scores_not_consulted=True,tool_selection_not_required=True,formal_sample=False)

def freeze_enhanced(results):
    base=p.l0()
    def signature(c):return (c['source_sha256'],c['helper_name'],fingerprint(c['operation_contracts'][c['helper_name']]),fingerprint(c['executable_dependencies']))
    seen={signature(c) for c in base};new=[];excluded=[]
    for result in results:
        if result['status']!='VALIDATED_RESTRICTED_DRAFT':continue
        for c in result['compiled_operations']:
            if signature(c) in seen:excluded.append(dict(operation_id=c['primitive_id'],reason='EXACT_BASELINE_OR_ALREADY_INCLUDED_OPERATION'));continue
            seen.add(signature(c));new.append(c)
    if len(new)>4:raise ValueError('EXCESS_TREATMENT')
    for c in new:
        if embedded_bytes(p.catalog([c])[0])>2048 or p.sha(c['code_path'])!=c['source_sha256']:raise ValueError('FROZEN_NEW_CATALOG_IDENTITY')
    identity=dict(L0_catalog_sha256=fingerprint(p.catalog(base)),new_catalog_sha256=fingerprint(p.catalog(new)),
        new_cards=new,excluded_duplicate_operations=excluded,combined_catalog=p.catalog(base+new),learning_results_sha256=fingerprint(results),
        validation_receipts=[dict(path=r['validation_receipt'],sha256=p.sha(r['validation_receipt'])) for r in results if r['status']=='VALIDATED_RESTRICTED_DRAFT'],
        selection='All and only first train-validated restricted drafts; no future outcomes used.',
        training_source_only=True,native_success_learning=False)
    immutable(LIVE/'Frozen_Enhanced_Library.json',identity)
    return new

def run(authorization):
    plan=p.verify();auth=read(authorization)
    if auth!=p.authorization_expected(plan) or Path(authorization).resolve()==(p.RUN/'Authorization_Template.json').resolve():raise PermissionError('EXACT_NEW_RUN_AUTHORIZATION_REQUIRED')
    grant=read(p.RUN/'Authorization_Record.json')
    if grant.get('user_authorized') is not True or grant.get('protocol_sha256')!=fingerprint(plan) or grant.get('authorization_sha256')!=p.sha(authorization):raise PermissionError('EXPLICIT_USER_GRANT_REQUIRED')
    LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        budget=p.account(LIVE/'budget.jsonl',plan)
        def health():
            if time.time()>=dt.datetime.fromisoformat(plan['budget']['absolute_deadline_utc']).timestamp() or budget.remaining_seconds<=0:raise BudgetExhausted('ABSOLUTE_OR_RUN_DEADLINE')
            if budget.blocking_requests():raise RuntimeError('UNKNOWN_OR_PENDING_REQUEST_GLOBAL_STOP')
        phase='A';current=None
        try:
            if not (LIVE/'Stage_A_Complete.json').exists():
                for index,row in enumerate(read(p.RUN/'Connection_Public_Tasks.json')):
                    task=PublicMathTask.parse(row)
                    for arm in (('D0','D1') if index%2==0 else ('D1','D0')):
                        current=dict(phase='A',task_id=task.task_id,group=arm);health()
                        episode(task,'A',arm,index,p.l0() if arm=='D1' else [],plan,budget,health)
                checks=connection_checks();immutable(LIVE/'Stage_A_Checks.json',checks)
                if not checks['passed']:raise RuntimeError('CONNECTION_WIRING_CHECK_FAILED')
                immutable(LIVE/'Stage_A_Complete.json',dict(episodes=16,checks_sha256=fingerprint(checks)))
            p.verify(history=False);phase='B'
            if not (LIVE/'Stage_B_Complete.json').exists():
                events=[];metadata={t['task_id']:t for t in read(p.RUN/'Train_Metadata.json')}
                for index,row in enumerate(read(p.RUN/'Train_Public_Tasks.json')):
                    task=PublicMathTask.parse(row);current=dict(phase='B',task_id=task.task_id,group='B');health()
                    lock=episode(task,'B','B',index,p.l0(),plan,budget,health)
                    score=score_task(task,'B',{'B':lock},include_draft=True)['B']
                    folder=LIVE/'episodes/B'/task.task_id/'B'
                    event=source_event(task,dict(metadata[task.task_id],sequence=index),lock,score,
                        controller_journal=folder/'controller.jsonl',score_path=folder/'score.json')
                    if lock['execution_status']=='NOT_SENT':event.update(source_kind='engineering_issue',failure_type='NOT_SENT')
                    immutable(folder/'Acquisition_Event.json',event);events.append(event)
                    if (index+1)%10==0:print(canonical(dict(phase='B',completed=index+1,budget=budget.snapshot())),flush=True)
                immutable(LIVE/'Training_Source_Events.json',events)
                selected=select_sources(events,4);immutable(LIVE/'Selected_Learning_Sources.json',selected)
                immutable(LIVE/'Stage_B_Complete.json',dict(tasks=200,selected_jobs=len(selected),events_sha256=fingerprint(events)))
            p.verify(history=False);phase='C';results=[]
            transport=PilotTransport(p.teacher_config(plan),LIVE/'learning_channel',budget,authorized=True)
            teacher=PilotTeacher(transport)
            sandbox=IsolatedCodeSandbox(image=plan['worker']['image'],budget=budget,root=LIVE/'learning_execution',
                timeout_seconds=5,absolute_deadline=plan['budget']['absolute_deadline_utc'])
            sandbox.root.mkdir(parents=True,exist_ok=True)
            selected=read(LIVE/'Selected_Learning_Sources.json')
            events=read(LIVE/'Training_Source_Events.json')
            if fingerprint(events)!=read(LIVE/'Stage_B_Complete.json')['events_sha256'] or selected!=select_sources(events,4):
                raise ValueError('TRAINING_SOURCE_SELECTION_DRIFT')
            train_ids={t['task_id'] for t in read(p.RUN/'Train_Metadata.json')}
            if any(e['problem_id'] not in train_ids or e['data_role']!='train' for e in selected):raise PermissionError('FUTURE_SOURCE_FORBIDDEN')
            scheduler=AcquisitionScheduler(root=LIVE/'learning_jobs',teacher=teacher,registry=None,
                primitive_store=PrimitiveStore(str(LIVE/'learned_library/primitives.json'),str(LIVE/'learned_library/primitives')),
                sandbox=sandbox,phase='train',max_items=4,max_attempts=2,max_operations=1,
                selected_problem_ids=[e['problem_id'] for e in selected])
            validator=MathSourceValidator(sandbox=sandbox,root=scheduler.root,
                private_reference=lambda tid:read(p.RUN/'private/Train_Scoring.json')[tid]['gold_answer'])
            for index,event in enumerate(selected):
                current=dict(phase='C',job_id=f'job_{index+1}',task_id=event['problem_id']);health()
                try:result=scheduler.on_math_task_end(event,validator=validator,baseline_catalog=p.catalog(p.l0()),job_id=current['job_id'])
                except PilotStop as exc:
                    if str(exc) not in {'DefinitelyNotSent','INPUT_BOUND_NO_TRUNCATION'} or budget.blocking_requests():raise
                    result=dict(status='LOCAL_LEARNING_REQUEST_NOT_SENT',source_kind=event['source_kind'],reason=str(exc),
                        teacher_attempts=0,compiled_operations=[],no_free_retry=True)
                    immutable(scheduler.root/current['job_id']/'result.json',result)
                results.append(result)
            immutable(LIVE/'Learning_Results.json',results)
            added=freeze_enhanced(results)
            immutable(LIVE/'Stage_C_Complete.json',dict(jobs=len(results),valid_new_drafts=len(added),results_sha256=fingerprint(results)))
            if not added:
                immutable(LIVE/'Completion.json',dict(status='NO_EVALUABLE_ACQUIRED_TREATMENT',training_tasks=200,
                    future_tasks_run=0,future_pool_kept_sealed=True,budget=budget.snapshot()))
            else:
                p.verify(history=False);phase='D'
                # First runtime access to future public tasks, after all learning and library freeze.
                future=read(p.RUN/'FutureEval_Public_Tasks.json')
                for index,row in enumerate(future):
                    task=PublicMathTask.parse(row);locks={}
                    for arm in (('B','B+F') if index%2==0 else ('B+F','B')):
                        current=dict(phase='D',task_id=task.task_id,group=arm);health()
                        cards=p.l0()+(added if arm=='B+F' else [])
                        capacity_check(task,p.catalog(cards))
                        locks[arm]=episode(task,'D',arm,index,cards,plan,budget,health)
                    score_task(task,'D',locks,include_draft=False)
                    if (index+1)%10==0:print(canonical(dict(phase='D',completed=index+1,budget=budget.snapshot())),flush=True)
                immutable(LIVE/'Completion.json',dict(status='MODEL_EXECUTION_COMPLETE',training_tasks=200,
                    future_tasks_run=200,future_episodes=400,acquired_drafts=len(added),budget=budget.snapshot()))
            p.verify()
        except HostValidationReviewRequired as exc:
            write_json(LIVE/'Host_Review_Pending.json',dict(status='TRAINING_REFERENCE_REVIEW_REQUIRED',
                item=current,plan_path=str(exc),authorization_still_same=True,no_model_request_for_review=True,
                no_future_material_opened=True,budget=budget.snapshot()))
            return dict(status='TRAINING_REFERENCE_REVIEW_REQUIRED',path=str(exc),message='Prepare the allowed independent training-domain reference plan; continue under the same authorization, with no request replay.')
        except BaseException as exc:
            write_json(LIVE/f'interruptions/{time.time_ns()}.json',dict(status='GLOBAL_STOP',phase=phase,item=current,
                exception=type(exc).__name__,reason=str(exc)[:1000],budget=budget.snapshot(),no_auto_resend=True))
            raise
    from report_natural_failure_acquisition import report
    return report()
