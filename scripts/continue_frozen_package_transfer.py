"""Same frozen panel, additive continuation records and a shared parent budget."""
import argparse
from collections import Counter
import datetime as dt
import fcntl
import json
import math
import os
from pathlib import Path
import time

import prepare_frozen_package_transfer as p
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.deadline_transport import LIMITS, VERSION as TRANSPORT, durable_json
from failure_evo.deadline_solver import DeadlineSolver, ResponseUnusable
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import capacity_check
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.network_transport import SendUnknown, DefinitelyNotSent
from run_multimechanism_natural import episode_folder
from run_natural_failure_acquisition import copy_library

REPO=p.REPO
RUN=REPO/'runs/natural_frozen_package_continuation_20261124'
OUT=REPO/'reports'/RUN.name
LIVE=RUN/'real_01'
UNKNOWN=p.RUN.name+'/omni-row-2652/r0/R/s0'
ORIGINAL_PH='1fc735902f1eed37453c61447f51464e531864794ff5042535680ae26f8d7c6e'
FILES=['FlowEvo/src/failure_evo/deadline_transport.py','FlowEvo/src/failure_evo/deadline_solver.py',
       'scripts/continue_frozen_package_transfer.py','scripts/report_frozen_package_continuation.py',
       'tests/test_deadline_continuation.py']


def rows(path): return EvidenceStore(path).records() if Path(path).exists() else []
def eid(item): return f'{p.RUN.name}/{item["task_id"]}/r{item["repeat"]}/{item["group"]}'


def ordered_mapping(states, schedule):
    index={(x['task_id'],x['repeat'],x['group']):x for x in states}; result=[]
    for pair in schedule:
        for group in pair['groups']:
            r=index[(pair['task_id'],pair['repeat'],group)]
            status={'COMPLETED_SCORED':'REUSE_ORIGINAL_LOCK_AND_SCORE',
                    'INTERRUPTED_SEND_UNKNOWN':'SEAL_INFRASTRUCTURE_MISSING',
                    'NOT_STARTED':'RUN_ORIGINAL_EPISODE'}[r['execution_state']]
            result.append(dict(task_id=r['task_id'],repeat=r['repeat'],group=group,
                   sequence=pair['sequence'],original_episode_id=eid(r),action=status,
                   original_state=r['execution_state'],original_lock_ref=r.get('lock_ref'),
                   original_score_ref=r.get('score_ref'),original_request_ref=r.get('request_ref')))
    if len(result)!=len(index) or len({x['original_episode_id'] for x in result})!=len(result):
        raise ValueError('schedule is not a one-to-one continuation')
    return result


def initialize():
    if (RUN/'Recovery_Check.json').exists(): return p.read(RUN/'Recovery_Check.json')
    plan=p.verify(history=False)
    assert fingerprint(plan)==ORIGINAL_PH
    p.check_authorization(plan,p.RUN/'Authorization.json')
    seal=p.read(p.RUN/'Interruption_Report_Seal.json')
    for rel,sha in seal['files'].items():
        if p.sha(REPO/rel)!=sha: raise ValueError('original interruption record changed')
    preserved={str(f.relative_to(REPO)):p.sha(f) for root in (p.RUN,p.OUT)
               for f in root.rglob('*') if f.is_file() and f.name!='run.lock'}
    immutable(RUN/'Original_Preservation.json',preserved)
    audit=p.read(p.RUN/'postrun/Interruption_Audit.json')
    reqpath=p.LIVE/'episodes/omni-row-2652/repeat_0/R/requests.jsonl'
    request_rows=[x for x in rows(reqpath) if x['payload'].get('request_id')==UNKNOWN]
    req=[x['payload'] for x in request_rows if x['kind']=='NO_GOLD_REQUEST']
    assert len(req)==1 and not any(x['kind']=='RAW_RESPONSE' for x in request_rows)
    assert req[0]['wire_sha256']==fingerprint(req[0]['wire'])
    assert Counter(x['kind'] for x in request_rows)['SEND_STARTED']==1
    # Bounded inventory: this run, its reports, and named experiment temporary
    # files only. Do not rummage through unrelated user caches/credentials.
    matches=[]
    for root in (p.RUN,p.OUT):
        for f in root.rglob('*'):
            if f.is_file() and any(s in f.name.lower() for s in ('response','raw','tmp','proxy','transport','stdout')):
                matches.append(dict(path=str(f),sha256=p.sha(f),bytes=f.stat().st_size))
    temp=[]
    for root in (Path('/private/tmp'),Path(os.environ.get('TMPDIR','/private/tmp'))):
        if root.exists():
            temp.extend(str(f) for f in root.iterdir() if p.RUN.name in f.name or 'frozen_package_transfer' in f.name)
    immutable(RUN/'Recovery_Mapping.json',ordered_mapping(
              p.read(p.RUN/'postrun/Actual_Run_States.json'),p.read(p.RUN/'Schedule.json')))
    check=dict(branch='C_NO_COMPLETE_ORIGINAL_RESPONSE',request_id=UNKNOWN,
        original_protocol_sha256=ORIGINAL_PH,wire_sha256=req[0]['wire_sha256'],
        request_log=str(reqpath),request_log_sha256=p.sha(reqpath),event_counts=dict(Counter(x['kind'] for x in request_rows)),
        local_candidates_checked=matches,matching_temporary_paths=temp,
        proxy='direct route; no configured proxy or archived proxy receipt',
        provider_response_id=None,provider_receipt=None,
        provider_query='No available request-level retrieval endpoint/response ID for this archived Chat Completions POST. No invented lookup, no bill-derived answer.',
        supplier_docs=['https://api-docs.deepseek.com/api/create-chat-completion/',
                       'https://api-docs.deepseek.com/quick_start/rate_limit/'],
        provider_lookup_requests=0,found_complete_response=False,
        original_response_status='SEND_UNKNOWN',original_cost_status='UNKNOWN_RESERVED',
        original_unknown_reservation_microusd=19779,no_resend=True,
        diagnosis=dict(observed_send_to_error_seconds=audit['unknown_request_records'][0]['send_to_unknown_seconds'],
           read_timeout_seconds=120,whole_request_timeout_previously_absent=True,
           read_path='http.client.HTTPResponse.read -> chunked body -> SSL read',
           retries='at most 3 CONNECT attempts before send; one POST; no SDK or outer thread pool',
           cause='NOT_FULLY_DETERMINED: heartbeats can reset per-read waiting, but no archived chunk timing proves that caused this interruption. Not attributed to model reasoning.'))
    immutable(RUN/'Recovery_Check.json',check)
    return check


def freeze():
    initialize()
    if (RUN/'Continuation_Freeze.json').exists(): return verify()
    acceptance=p.read(RUN/'Offline_Acceptance.json')
    if not acceptance['passed']: raise ValueError('LOCAL_FAULT_ACCEPTANCE_REQUIRED')
    original=p.read(p.RUN/'postrun/Interruption_Audit.json')
    state=original['ledger_snapshot']
    mapping=p.read(RUN/'Recovery_Mapping.json')
    assert Counter(x['action'] for x in mapping)=={'REUSE_ORIGINAL_LOCK_AND_SCORE':2,
             'SEAL_INFRASTRUCTURE_MISSING':1,'RUN_ORIGINAL_EPISODE':145}
    budget=dict(max_new_actor_requests=580,max_combined_attempts=589,max_new_workers=290,
        max_new_host_scores=145,teacher_requests=0,shared_max_cost_microusd=27000000,
        old_charged_or_reserved_microusd=state['charged_or_reserved_cost_microusd'],
        old_unknown_reservation_microusd=19779,
        child_max_cost_microusd=27000000-state['charged_or_reserved_cost_microusd'],
        max_tokens=580*36864,
        original_active_seconds_to_stop=original['ledger_online_elapsed_to_stop_seconds'],
        remaining_online_seconds=28800-math.ceil(original['ledger_online_elapsed_to_stop_seconds']),
        clock_rule='Only the remaining original 8-hour online allowance; closed-run pause and offline repair excluded by this continuation supplement. No new 8-hour allocation.',
        absolute_deadline_utc=p.read(p.RUN/'Authorization.json')['absolute_deadline_utc'])
    protocol=dict(version='frozen-package-continuation-v1',continuation_id=RUN.name,
        parent_run=p.RUN.name,parent_protocol_sha256=ORIGINAL_PH,
        branch='C_NO_COMPLETE_ORIGINAL_RESPONSE',panel_tasks=37,related_tasks=13,control_tasks=24,
        episodes=148,repeats=2,unchanged='tasks, catalog, skills, actor wire, scorer, four rounds, output budget, order',
        new_rules=dict(isolate_missing_episode=True,no_post_resend=True,
            skip_only_with_cleaned_executor=True,retain_unknown_reservation=True,
            pause_after_consecutive_incomplete_responses=2,pause_after_total_send_unknown=3,
            original_send_unknown_count=1,global_stop=['duplicate_send','identity_conflict','unbounded_cost','ledger_inconsistency','executor_not_cleaned'],
            complete_response_replay=True,full_response_unknown_usage='continue with explicit accounting upper bounds; raw provider usage unmodified; keep full reserve',
            scoring='after each pair has immutable locks or an immutable missing seal; score only locked answers',
            missing_statistics='all 37 tasks / 148 episodes; missing outcome bounds, task-level repeated means; no degenerate incomplete bootstrap'),
        transport=dict(version=TRANSPORT,limits=LIMITS,network_policy=p.read(p.RUN/'Freeze.json')['network_policy'],
            api_type='Chat Completions',stream=False,post_retries=0),budget=budget,
        inputs={name:p.sha(RUN/name) for name in ['Original_Preservation.json','Recovery_Mapping.json','Recovery_Check.json','Offline_Acceptance.json']},
        sources={rel:p.sha(REPO/rel) for rel in FILES})
    immutable(RUN/'Continuation_Freeze.json',protocol)
    immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(protocol)))
    # The current user's instruction explicitly grants these continuation rules;
    # the earlier explicit $27 authorization remains the only money allocation.
    auth=dict(continuation_id=RUN.name,protocol_sha256=fingerprint(protocol),
        parent_protocol_sha256=ORIGINAL_PH,parent_authorization=str(p.RUN/'Authorization.json'),
        parent_authorization_sha256=p.sha(p.RUN/'Authorization.json'),
        user_explicit_continuation_instruction=True,paid_api_authorized=True,
        instruction='修复请求总时限，续跑原冻结评价批次；无法找回原响应则保留基础设施缺失，不重发，继续其他未启动 episode；合计仍受原 USD 27 上限约束。',
        authorization_basis='Existing explicit frozen-37-task $27 grant plus current explicit continuation instruction; no second grant or balance reset.',
        endpoint='https://api.deepseek.com/chat/completions',model='deepseek-flash',
        max_new_actor_requests=580,shared_max_cost_microusd=27000000,
        child_max_cost_microusd=budget['child_max_cost_microusd'],absolute_deadline_utc=budget['absolute_deadline_utc'])
    immutable(RUN/'Continuation_Authorization.json',auth)
    return protocol


def verify():
    p.verify(history=False)
    plan=p.read(RUN/'Continuation_Freeze.json')
    if fingerprint(plan)!=p.read(RUN/'Freeze_Receipt.json')['protocol_sha256']:raise ValueError('continuation protocol drift')
    for rel,digest in plan['sources'].items():
        if p.sha(REPO/rel)!=digest:raise ValueError('continuation source drift: '+rel)
    for name,digest in plan['inputs'].items():
        if p.sha(RUN/name)!=digest:raise ValueError('continuation input drift: '+name)
    for rel,digest in p.read(RUN/'Original_Preservation.json').items():
        if p.sha(REPO/rel)!=digest:raise ValueError('original record overwritten: '+rel)
    return plan


def account(plan):
    b=plan['budget']
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['max_new_actor_requests'],max_tokens=b['max_tokens'],max_tools=b['max_new_workers'],
        max_cost_microusd=b['child_max_cost_microusd'],token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=b['max_new_workers']*15000,
        tool_milliseconds_upper=15000,wall_seconds=b['remaining_online_seconds'])


def pause_reason(events):
    # The original unknown is counted but not made a continuation streak.
    total=1; consecutive=0
    for kind in events:
        if kind=='RESPONSE_COMPLETE':consecutive=0
        elif kind=='SEND_UNKNOWN':total+=1;consecutive+=1
        if consecutive>=2 or total>=3:return 'FROZEN_NETWORK_PAUSE_THRESHOLD'
    return None


def selected_folder(item):
    return episode_folder(p.LIVE if item['action']=='REUSE_ORIGINAL_LOCK_AND_SCORE' else LIVE,
                          item['task_id'],item['repeat'],item['group'])


def seal_missing(item, reason, request_id=None):
    folder=selected_folder(item)
    value=dict(original_episode_id=item['original_episode_id'],continuation_id=RUN.name,
        task_id=item['task_id'],repeat=item['repeat'],group=item['group'],
        execution_state='INFRASTRUCTURE_MISSING',math_verdict=None,reason=reason,
        request_id=request_id,no_resend=True,no_fabricated_feedback=True,
        not_a_math_failure=True,original_request_ref=item.get('original_request_ref'))
    durable_json(folder/'Missing.json',value)
    return value


def score_closed_pair(items, task):
    seals={}; locks={}
    for item in items:
        folder=selected_folder(item)
        if (folder/'Locked.json').exists():
            lock=p.read(folder/'Locked.json');require_lock(lock,folder/'controller.jsonl')
            locks[item['group']]=lock;seals[item['group']]=dict(kind='ANSWER_LOCK',sha256=lock['locked_sha256'])
        elif (folder/'Missing.json').exists():
            seals[item['group']]=dict(kind='INFRASTRUCTURE_MISSING',sha256=p.sha(folder/'Missing.json'))
        else:return
    if len(seals)!=2: raise ValueError('both arms must be sealed before scoring')
    if all((selected_folder(i)/'score.json').exists() or i['group'] not in locks for i in items):return
    ref=p.read(p.RUN/'private/Evaluation_Scoring.json')[task.task_id]
    if ref['problem_sha256']!=fingerprint(task.problem):raise ValueError('scorer input drift')
    for item in items:
        path=selected_folder(item)/'score.json';group=item['group']
        if group not in locks or path.exists():continue
        lock=locks[group];started=time.monotonic()
        result=dict(task_id=task.task_id,group=group,repeat=item['repeat'],locked_sha256=lock['locked_sha256'],
            pair_terminal_seals=seals,scorer_version=SCORER_VERSION,reference_sha256=fingerprint(ref),
            math_verdict=grade_locked(lock,ref['gold_answer']),private_feedback_to_actor=False,
            host_scalar_checks=1,host_seconds=time.monotonic()-started)
        durable_json(path,result)


def run():
    plan=verify();p.check_authorization(p.read(p.RUN/'Freeze.json'),p.RUN/'Authorization.json')
    auth=p.read(RUN/'Continuation_Authorization.json')
    if (auth['protocol_sha256']!=fingerprint(plan) or not auth['user_explicit_continuation_instruction'] or
        auth['parent_authorization_sha256']!=p.sha(p.RUN/'Authorization.json') or
        auth['child_max_cost_microusd']!=plan['budget']['child_max_cost_microusd']):
        raise PermissionError('continuation authorization mismatch')
    LIVE.mkdir(parents=True,exist_ok=True)
    mapping=p.read(RUN/'Recovery_Mapping.json')
    allowed={f'{i["original_episode_id"]}/s{s}' for i in mapping if i['action']=='RUN_ORIGINAL_EPISODE' for s in range(4)}
    assert len(allowed)==580 and UNKNOWN not in allowed
    tasks={t['task_id']:PublicMathTask.parse(t) for t in p.read(p.RUN/'Evaluation_Public_Tasks.json')}
    with (LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        budget=account(plan);timeline=EvidenceStore(LIVE/'continuation.jsonl')
        def health():
            if time.time()>=dt.datetime.fromisoformat(plan['budget']['absolute_deadline_utc']).timestamp() or budget.remaining_seconds<=0:
                raise RuntimeError('CONTINUATION_TIME_ALLOWANCE_EXHAUSTED')
            if p.sha(p.LIVE/'budget.jsonl')!=p.read(p.RUN/'postrun/Interruption_Audit.json')['ledger_sha256']:
                raise RuntimeError('PARENT_LEDGER_DRIFT')
            if budget.snapshot()['charged_or_reserved_cost_microusd']+plan['budget']['old_charged_or_reserved_microusd']>27000000:
                raise RuntimeError('SHARED_MONEY_LIMIT')
            reason=pause_reason([r['kind'] for r in timeline.records()])
            if reason:raise RuntimeError(reason)
            for pending in budget.blocking_requests():
                # Explicit isolation/full-body accounting evidence, not removal
                # of the underlying UNKNOWN or its reservation.
                candidates=[i for i in mapping if pending.startswith(i['original_episode_id']+'/')]
                if len(candidates)!=1:raise RuntimeError('UNMAPPED_PENDING_REQUEST')
                folder=selected_folder(candidates[0]);http=folder/'http'/fingerprint(pending)
                if (folder/'Missing.json').exists():
                    if not (http/'Executor_Cleanup.json').exists() or not p.read(http/'Executor_Cleanup.json')['stopped']:
                        raise RuntimeError('UNVERIFIED_EXECUTOR_CLEANUP')
                elif (http/'Response_Complete.json').exists() and (http/'Executor_Cleanup.json').exists() and p.read(http/'Executor_Cleanup.json')['stopped']:
                    pass
                else:raise RuntimeError('UNRESOLVED_REQUEST_GLOBAL_STOP')
        current=None
        try:
            for pair in p.read(p.RUN/'Schedule.json'):
                verify();task=tasks[pair['task_id']]
                items=[i for i in mapping if i['sequence']==pair['sequence']]
                for item in items:
                    current=item;folder=selected_folder(item)
                    if item['action']=='REUSE_ORIGINAL_LOCK_AND_SCORE':continue
                    if item['action']=='SEAL_INFRASTRUCTURE_MISSING':
                        seal_missing(item,'ORIGINAL_SEND_UNKNOWN_NO_RESPONSE',UNKNOWN);continue
                    if (folder/'Locked.json').exists() or (folder/'Missing.json').exists():continue
                    health()
                    cards=p.base() if item['group']=='B' else p.enhanced()
                    capacity_check(task,p.prior.catalog(cards));local=copy_library(cards,folder)
                    runtime=FrozenOperationRuntime(local,permission=p.read(p.RUN/'permissions'/f'{item["group"]}.json'),
                        run_id=p.RUN.name,task_id=task.task_id,backend=p.prior.old.backend(),
                        journal=folder/'tools.jsonl',budget=budget)
                    client=DeadlineSolver(folder,budget,network_policy=plan['transport']['network_policy'],
                                          health=health,allowed_request_ids=allowed)
                    original_emit=client.emit
                    def emit(kind,payload):
                        original_emit(kind,payload)
                        if kind in {'SEND_UNKNOWN','HTTP_RESPONSE_RECEIVED'}:
                            mapped='RESPONSE_COMPLETE' if kind=='HTTP_RESPONSE_RECEIVED' else kind
                            if not any(r['kind']==mapped and r['payload'].get('request_id')==payload['request_id']
                                       for r in timeline.records()):
                                timeline.append(mapped,payload,time.time())
                    client.emit=emit
                    ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
                    print(canonical(dict(event='EPISODE_START',episode_id=item['original_episode_id'],
                                         sequence=item['sequence'],total_episodes=148)),flush=True)
                    try:
                        lock=ctl.solve(task,episode_id=item['original_episode_id'],sequence=item['sequence'],resume=True)
                        durable_json(folder/'Locked.json',lock)
                    except (SendUnknown,DefinitelyNotSent,ResponseUnusable) as exc:
                        reqs=[r['payload']['request_id'] for r in rows(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
                        seal_missing(item,type(exc).__name__,reqs[-1] if reqs else None)
                    timeline.append('EPISODE_TERMINAL',dict(episode_id=item['original_episode_id'],
                                    state='COMPLETE' if (folder/'Locked.json').exists() else 'INFRASTRUCTURE_MISSING'),time.time())
                    # Score at a valid terminal boundary before a network pause.
                    score_closed_pair(items,task)
                    print(canonical(dict(event='EPISODE_CLOSED',episode_id=item['original_episode_id'],
                                         budget=budget.snapshot())),flush=True)
                    health()
                score_closed_pair(items,task)
            durable_json(LIVE/'Completion.json',dict(status='ALL_PLANNED_UNITS_PROCESSED',
                all_planned_units_processed=True,parent_completion_unchanged=True,
                continuation_protocol_sha256=fingerprint(plan),budget=budget.snapshot()))
        except BaseException as exc:
            durable_json(LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,
                status='PAUSED' if 'FROZEN_NETWORK_PAUSE_THRESHOLD' in str(exc) else 'GLOBAL_STOP',
                error_type=type(exc).__name__,reason=str(exc)[:1000],budget=budget.snapshot()))
            print(canonical(dict(event='CONTINUATION_STOP',reason=str(exc)[:1000])),flush=True)
        verify()
    from report_frozen_package_continuation import report
    return report()


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['initialize','freeze','verify','run','report'])
    args=ap.parse_args()
    if args.command=='initialize':value=initialize()
    elif args.command=='freeze':value=dict(protocol_sha256=fingerprint(freeze()))
    elif args.command=='verify':value=dict(protocol_sha256=fingerprint(verify()),status='VERIFIED')
    elif args.command=='run':value=run()
    else:
        from report_frozen_package_continuation import report
        value=report()
    print(canonical(value))
