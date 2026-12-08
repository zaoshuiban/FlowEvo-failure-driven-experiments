"""Bounded remaining-ID continuation, with auditable episode quarantine.

Unknown sends retain their reservation. Only transport-proven, cleaned, missing
responses can be excluded from the cross-episode blocking check. The unchanged
provider still refuses to resend any consumed request ID.
"""
from dataclasses import asdict
import argparse
import datetime as dt
import fcntl
import math
from pathlib import Path
import time

import run_siliconflow_qwen35_probe as old
from failure_evo.contracts import fingerprint, canonical
from failure_evo.deadline_transport import receipt_at
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.network_transport import SendUnknown, DefinitelyNotSent
from failure_evo.persistent_budget import PersistentBudget
from request_time_guard import RunClock

RUN=old.REPO/'runs/siliconflow_qwen35_train_probe_continuation_01_20261201'
LIVE=RUN/'real_01'
UNKNOWN=old.RUN.name+'/train/math-train-number_theory-641/r0/TEXT/s2'
read=old.read
sha=old.sha
MAX_NEW=104
MAX_COMBINED=167
MONEY_CAP=1500000
MAX_CONSECUTIVE_FAILURES=2
MAX_COMBINED_UNKNOWN=3


def remaining_schedule():
    schedule,tasks=old.schedule_and_tasks()
    assert len(schedule)==40 and schedule[13]['episode_id']+'/s2'==UNKNOWN
    return schedule[14:],tasks


def folders_for(schedule,live=LIVE):
    return {x['episode_id']+f'/s{i}':Path(live)/'episodes'/x['task_id'] for x in schedule for i in range(4)}


class ContinuationBudget(PersistentBudget):
    """No ledger mutation/release: filter only individually proven quarantines."""
    def __init__(self,*args,seal_dir,request_folders,**kwargs):
        self.seal_dir=Path(seal_dir)
        self.request_folders=dict(request_folders)
        super().__init__(*args,**kwargs)

    def blocking_requests(self,policy=None):
        blocked=super().blocking_requests(policy)
        result=[]
        for rid in blocked:
            path=self.seal_dir/(fingerprint(rid)+'.json')
            if not path.exists():result.append(rid);continue
            validate_seal(self,rid,read(path))
        return result


def transport_evidence(budget,rid):
    if rid not in budget.request_folders:raise ValueError('SEAL_ID_OUTSIDE_SCHEDULE')
    state=budget.request_state(rid)
    if not state or state.get('status')!='unknown' or not state.get('network_send_started'):
        raise ValueError('SEAL_REQUIRES_SENT_UNKNOWN')
    folder=Path(budget.request_folders[rid])
    http=folder/'http'/fingerprint(rid)
    if (http/'Response_Complete.json').exists() or receipt_at(http,rid,state['request_hash']) is not None:
        raise ValueError('COMPLETE_RESPONSE_MUST_REPLAY_NOT_QUARANTINE')
    cleanup=read(http/'Executor_Cleanup.json')
    if cleanup.get('stopped') is not True or cleanup['cleanup_seconds']>10:
        raise ValueError('SEAL_EXECUTOR_CLEANUP_REQUIRED')
    events=EvidenceStore(folder/'requests.jsonl').records()
    failures=[x for x in events if x['kind']=='SEND_UNKNOWN' and x['payload']['request_id']==rid]
    sends=[x for x in events if x['kind']=='SEND_STARTED' and x['payload']['request_id']==rid]
    if len(failures)!=1 or len(sends)!=1 or not failures[0]['payload'].get('executor_stopped'):
        raise ValueError('SEAL_TRANSPORT_FAILURE_PROOF_REQUIRED')
    identity=read(http/'Request_Identity.json')
    if identity['request_id']!=rid or identity['wire_sha256']!=state['request_hash']:
        raise ValueError('SEAL_WIRE_IDENTITY_CONFLICT')
    return dict(request_id=rid,request_state_sha256=fingerprint(state),
        cleanup_sha256=sha(http/'Executor_Cleanup.json'),
        request_identity_sha256=sha(http/'Request_Identity.json'),
        send_event_hash=sends[0]['record_hash'],failure_event_hash=failures[0]['record_hash'],
        cost_upper_microusd=state['cost_upper_microusd'],
        disposition='MISSING_EPISODE_KEEP_UNKNOWN_AND_RESERVATION_NO_RESEND')


def validate_seal(budget,rid,record):
    if record!=transport_evidence(budget,rid):raise ValueError('QUARANTINE_PROOF_DRIFT')


def seal_unknown(budget,rid):
    record=transport_evidence(budget,rid)
    immutable(budget.seal_dir/(fingerprint(rid)+'.json'),record)
    return record


def pause_reason(combined_unknown,consecutive_failures):
    if combined_unknown>=MAX_COMBINED_UNKNOWN:return 'CUMULATIVE_SEND_UNKNOWN_LIMIT'
    if consecutive_failures>=MAX_CONSECUTIVE_FAILURES:return 'CONSECUTIVE_TRANSPORT_EPISODE_FAILURE_LIMIT'
    return None


def prepare():
    if (RUN/'Supplement.json').exists():return verify()
    parent=old.verify();old.check_authorization(parent,old.RUN/'Authorization.json')
    budget=old.account(parent);snapshot=budget.snapshot();state=budget.request_state(UNKNOWN)
    assert snapshot['calls']==63 and snapshot['tool_calls']==0
    assert budget.blocking_requests()==[UNKNOWN] and state['status']=='unknown'
    assert state['cost_upper_microusd']==5015 and state['network_send_started']
    folder=old.LIVE/'episodes/math-train-number_theory-641/http'/fingerprint(UNKNOWN)
    assert read(folder/'Executor_Cleanup.json')['stopped']
    assert receipt_at(folder,UNKNOWN,state['request_hash']) is None
    assert not (folder/'Response_Complete.json').exists()
    schedule,_=remaining_schedule();assert len(schedule)==26
    original,_=old.schedule_and_tasks()
    assert all((old.episode_folder(x)/'Locked.json').exists() for x in original[:13])
    assert all(not old.episode_folder(x).exists() for x in schedule)
    rows=EvidenceStore(old.LIVE/'budget.jsonl').records()
    interruption=sorted((old.LIVE/'interruptions').glob('*.json'))[-1]
    elapsed=int(interruption.stem)/1e9-rows[0]['at']
    remaining=math.floor(7200-elapsed)
    assert remaining==5493 and remaining>=640
    prior={str(f.relative_to(old.REPO)):sha(f) for f in old.RUN.rglob('*') if f.is_file() and f.suffix!='.lock'}
    immutable(RUN/'Parent_Records.json',prior)
    immutable(RUN/'Remaining_Schedule.json',schedule)
    immutable(RUN/'Parent_Response_Check.json',dict(request_id=UNKNOWN,checked_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        complete_response_found=False,query_model_requests=0,no_provider_lookup_interface_claimed=True,
        action='SEAL_PARENT_EPISODE_AND_CONTINUE_ORIGINAL_UNSTARTED_IDS'))
    immutable(RUN/'Budget_Baseline.json',dict(parent_snapshot=snapshot,parent_unknown_state=state,
        combined_cap_cny=6,combined_cap_microusd=MONEY_CAP,
        parent_cost_reserved_microusd=snapshot['charged_or_reserved_cost_microusd'],
        child_cost_cap_microusd=MONEY_CAP-snapshot['charged_or_reserved_cost_microusd'],
        max_new_calls=MAX_NEW,max_combined_calls=MAX_COMBINED,
        original_wall_deadline_unix=rows[0]['payload']['deadline'],
        original_elapsed_seconds_to_interruption=elapsed,
        max_child_wall_seconds=remaining,absolute_deadline_utc=old.DEADLINE,
        time_policy='New user-authorized continuation window; original closed wall clock preserved. Only unused active-time allowance is assigned; inactive gap is excluded by this supplement.',
        no_money_reset=True,old_unknown_reservation_retained=True))
    acceptance=read(RUN/'Acceptance.json')
    assert acceptance['passed'] and acceptance['real_model_requests']==0
    for name,h in acceptance['sources'].items():assert sha(old.REPO/name)==h
    protocol='''# Qwen3.5-9B 原40题自动续跑补充

用户于北京时间2026-12-01明确要求“中断之后自动继续跑”。新补充授权孤立传输失败后封存该局并继续其余未启动原题，不声称旧协议已经允许跳过。

原13题锁定与评分、格式夹具、原第14题两份完整响应及第三轮SEND_UNKNOWN、旧账本与结案均只读保留。一次本地核对仍无第14题完整未知响应；不查询式重发，不补造响应，不从s3无回应续解。运行原第15—40题，顺序、逻辑ID、题面、Actor、enable_thinking=false、四轮、4096输出、32768输入、空目录、评分完全不变。26题最多新增104次请求，累计最多167次；不借用原未知局未发送的最后一轮。格式夹具、Teacher、Worker和Future均不再运行。

所有费用继续共用原¥6：旧全部预留¥1.2146，其中未知¥0.02006，均不释放；子账本上限¥4.7854。每次发送核验原记录哈希、累计请求和累计费用。原两小时日历时窗已到期：本次新的用户指令授权一个单独记录的续跑时窗，上限为7200减原实际运行1706.429943秒，取整5493秒。旧时钟不改写；两次运行的执行时间合计最多两小时，停机等待不计入本段，这是新补充的时间政策差异。新段一旦开始不得暂停或重置，绝对截止仍为北京时间2026-12-03 23:59:59，发送前仍需640秒。

完整响应可靠保存且执行器清理后可原样重放，同一稳定ID不再次POST。发送未知只有在有真实传输失败事件、发送证据、固定请求身份、清理回执、没有完整响应且费用已完整预留时，才追加独立封存证明；原UNKNOWN账本状态不变，封存只允许其他原定ID继续。金额不明而上界可靠的保留预留；身份、金额、账本或清理冲突全局停止。

续跑中孤立的SEND_UNKNOWN自动封存当前episode并进入下一题。已明确未发送且连接尝试耗尽的异常也保存为基础设施缺失，不再发送该ID。连续两局传输失败，或原批次与续跑累计三个SEND_UNKNOWN时暂停；数学FAIL、UNVERIFIED不会触发这项网络暂停。最多三次发送前连接尝试、300秒读取、600秒整请求、10秒清理保持不变，不新增POST重试。

全40题始终保留。若26题均取得完整结果，则最终39局结束、1局基础设施缺失；UNVERIFIED仍与数学FAIL分开。结果不用于改提示、换题或扩样。联合报告只在完整面板框架中列已完成、未完成、未启动和计费未知，不把缺失请求当作效率收益。
'''
    (RUN/'Protocol.md').write_text(protocol)
    files=['Parent_Records.json','Remaining_Schedule.json','Budget_Baseline.json','Parent_Response_Check.json','Protocol.md','Acceptance.json']
    plan=dict(version='qwen35-original40-auto-continue-v1',run_id=RUN.name,parent_run=old.RUN.name,
        parent_protocol_sha256=fingerprint(parent),unknown_request=UNKNOWN,
        max_new_requests=MAX_NEW,max_combined_requests=MAX_COMBINED,remaining_episodes=26,
        parent_complete_prefix=13,parent_missing_sequence=13,
        files={n:sha(RUN/n) for n in files},sources={n:sha(old.REPO/n) for n in (
            'scripts/continue_siliconflow_qwen35_probe.py','scripts/test_siliconflow_qwen35_continuation.py')},
        cumulative_unknown_limit=3,consecutive_transport_episode_failure_limit=2,
        parent_money_shared=True,new_bounded_continuation_time_window=True,
        teacher_requests=0,worker_calls=0,post_send_retry=False)
    immutable(RUN/'Supplement.json',plan)
    immutable(RUN/'Authorization_Record.json',dict(user_authorized=True,user_statement='中断之后自动继续跑',
        supplement_sha256=fingerprint(plan),authorization_type='DIRECT_TASK_SCOPE_NOT_SEPARATE_SHA_APPROVAL',
        scope='Original unstarted26 only; proven cleaned missing-response episodes automatically sealed; shared original6CNY and unused active-time allocation.',
        recorded_utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    return verify()


def verify():
    parent=old.verify();plan=read(RUN/'Supplement.json');auth=read(RUN/'Authorization_Record.json')
    assert plan['parent_protocol_sha256']==fingerprint(parent)
    assert auth['user_authorized'] and auth['supplement_sha256']==fingerprint(plan)
    assert auth['user_statement']=='中断之后自动继续跑'
    for name,h in plan['files'].items():assert sha(RUN/name)==h
    for name,h in plan['sources'].items():assert sha(old.REPO/name)==h
    for name,h in read(RUN/'Parent_Records.json').items():assert sha(old.REPO/name)==h
    schedule,_=remaining_schedule();assert schedule==read(RUN/'Remaining_Schedule.json')
    assert all(not old.episode_folder(x).exists() for x in schedule)
    return plan


def account(plan):
    b=read(RUN/'Budget_Baseline.json');schedule,_=remaining_schedule()
    return ContinuationBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=MAX_NEW,max_tokens=MAX_NEW*36864,max_tools=0,max_cost_microusd=b['child_cost_cap_microusd'],
        token_rate_microusd_per_million=1000000,model_rates={'siliconflow-actor':[125000,1000000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,
        wall_seconds=b['max_child_wall_seconds'],seal_dir=LIVE/'quarantined_requests',request_folders=folders_for(schedule))


def score(item):
    folder=LIVE/'episodes'/item['task_id'];locked=read(folder/'Locked.json')
    require_lock(locked,folder/'controller.jsonl')
    if (folder/'score.json').exists():return read(folder/'score.json')
    parent=old.verify();assert sha(old.RUN/old.SCORING_PATH)==parent['files'][old.SCORING_PATH]
    ref=read(old.RUN/old.SCORING_PATH)[item['task_id']];start=time.monotonic()
    row=dict(task_id=item['task_id'],episode_id=item['episode_id'],continuation_run=RUN.name,
        math_verdict=old.grade_locked(locked,ref['gold_answer']),scorer_version=old.SCORER_VERSION,
        reference_sha256=fingerprint(ref),locked_sha256=locked['locked_sha256'],
        host_seconds=time.monotonic()-start,private_feedback_to_actor=False,scored_after_lock=True)
    immutable(folder/'score.json',row);return row


def run():
    plan=verify();baseline=read(RUN/'Budget_Baseline.json');schedule,tasks=remaining_schedule()
    LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,baseline['absolute_deadline_utc']);current=None
        folders=folders_for(schedule);consecutive=0;halt=None
        def health():
            verify();old.check_health(budget,clock,folders)
            snap=budget.snapshot()
            assert snap['calls']+63<=MAX_COMBINED
            assert snap['charged_or_reserved_cost_microusd']+baseline['parent_cost_reserved_microusd']<=MONEY_CAP
        try:
            for item in schedule:
                current=dict(stage='train_continuation',**item)
                folder=LIVE/'episodes'/item['task_id'];eid=item['episode_id'];task=tasks[item['task_id']]
                if (folder/'Locked.json').exists():score(item);consecutive=0;continue
                if (folder/'Sealed_Episode.json').exists():
                    sealed=read(folder/'Sealed_Episode.json')
                    assert sealed['episode_id']==eid and sealed['task_id']==item['task_id']
                    consecutive+=1
                else:
                    health()
                    def validate(messages,policy,request_id):
                        assert asdict(policy)==asdict(old.POLICY)
                        old.check_messages(messages,old.actor_manifest(),problem=task.problem,request_id=request_id,episode_id=eid)
                    solver=old.SiliconFlowSolver(folder,budget,clock=clock,network_policy=old.NETWORK_POLICY,
                        authorization=old.authorization_grant(budget),allowed_request_ids={eid+f'/s{i}' for i in range(4)},
                        message_validator=validate,health=health)
                    print(canonical(dict(event='EPISODE_START',**current)),flush=True)
                    try:
                        with old.scope():
                            old.bp.capacity_check(task,[])
                            locked=old.NoGoldMathController(solver,folder/'controller.jsonl',policy=old.POLICY,tools=None,library=None).solve(
                                task,episode_id=eid,sequence=item['sequence'],resume=True)
                        assert locked['model_calls']==4 and not locked['operator_events'] and locked['tool_seconds']==0
                        immutable(folder/'Locked.json',locked);score(item);consecutive=0
                        print(canonical(dict(event='EPISODE_COMPLETE',**current,budget=budget.snapshot())),flush=True)
                        continue
                    except SendUnknown:
                        pending=[rid for rid in super(ContinuationBudget,budget).blocking_requests() if rid.startswith(eid+'/')]
                        assert len(pending)==1
                        proof=seal_unknown(budget,pending[0]);consecutive+=1
                        sealed=dict(**item,reason='SEND_UNKNOWN',request_id=pending[0],proof_sha256=fingerprint(proof),
                            verdict='INFRASTRUCTURE_INCOMPLETE',no_resend=True,fees_reserved=True)
                    except DefinitelyNotSent:
                        states=[(rid,budget.request_state(rid)) for rid in folders if rid.startswith(eid+'/')]
                        missing=[(rid,s) for rid,s in states if s and s['status']=='not_sent']
                        assert len(missing)==1 and not missing[0][1].get('network_send_started')
                        consecutive+=1
                        sealed=dict(**item,reason='NOT_SENT_CONNECTION_EXHAUSTED',request_id=missing[0][0],
                            verdict='INFRASTRUCTURE_INCOMPLETE',no_resend=True,fees_reserved=False)
                    immutable(folder/'Sealed_Episode.json',sealed)
                    print(canonical(dict(event='EPISODE_SEALED_AUTOCONTINUE',**sealed)),flush=True)
                unknown=1+len([rid for rid in budget.snapshot()['unknown_or_pending_requests'] if budget.request_state(rid)['status']=='unknown'])
                halt=pause_reason(unknown,consecutive)
                if halt:break
                health()
        except BaseException as exc:
            immutable(LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,error_type=type(exc).__name__,
                reason=str(exc),budget=budget.snapshot(),no_auto_resend=True,parent_unknown_retained=True))
            raise
        completed=sum((LIVE/'episodes'/x['task_id']/'Locked.json').exists() for x in schedule)
        sealed_n=sum((LIVE/'episodes'/x['task_id']/'Sealed_Episode.json').exists() for x in schedule)
        result=dict(status='PAUSED_NETWORK_FAILURE_LIMIT' if halt else 'ALL_REMAINING_IDS_PROCESSED',pause_reason=halt,
            parent_run=old.RUN.name,continuation_run=RUN.name,completed_new=completed,
            completed_joint=13+completed,infrastructure_missing_joint=1+sealed_n,
            not_started_joint=26-completed-sealed_n,all_planned_ids_processed=completed+sealed_n==26,
            all40_complete=False,budget=budget.snapshot(),parent_unknown=UNKNOWN,parent_unchanged=True,
            teacher_requests=0,worker_calls=0,future_payload_reads=0)
        immutable(LIVE/'Completion.json',result);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','verify','run'])
    args=parser.parse_args();result=prepare() if args.command=='prepare' else verify() if args.command=='verify' else run()
    print(canonical(result))
