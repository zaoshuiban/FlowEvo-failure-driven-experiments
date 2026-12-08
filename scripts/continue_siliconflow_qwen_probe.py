"""User-authorized remaining-ID continuation; keep parent records and unknown intact."""
from dataclasses import asdict
import argparse
import datetime as dt
import fcntl
import math
import time
from pathlib import Path

import run_siliconflow_qwen_probe as old
from failure_evo.math_acquisition import immutable,require_lock
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.contracts import fingerprint,canonical
from failure_evo.evidence import EvidenceStore
from request_time_guard import RunClock

RUN=old.REPO/'runs/siliconflow_qwen36_train_probe_continuation_01_20261130'
LIVE=RUN/'real_01'
UNKNOWN=old.RUN.name+'/train/math-train-number_theory-607/r0/TEXT/s0'
read=old.read
sha=old.sha


def remaining_schedule():
    schedule,tasks=old.schedule_and_tasks()
    assert len(schedule)==40 and schedule[10]['episode_id']+'/s0'==UNKNOWN
    return schedule[11:],tasks


def prepare():
    if (RUN/'Supplement.json').exists():return verify()
    parent=old.verify();old.check_authorization(parent,old.RUN/'Authorization.json')
    budget=old.account(parent);snapshot=budget.snapshot();state=budget.request_state(UNKNOWN)
    assert snapshot['calls']==49 and snapshot['tool_calls']==0
    assert budget.blocking_requests()==[UNKNOWN] and state['status']=='unknown'
    assert state['cost_upper_microusd']==21873 and state['network_send_started']
    folder=old.LIVE/'episodes/math-train-number_theory-607/http'/fingerprint(UNKNOWN)
    assert read(folder/'Executor_Cleanup.json')['stopped']
    assert not (folder/'Response_Complete.json').exists()
    schedule,tasks=remaining_schedule();assert len(schedule)==29
    original_schedule,_=old.schedule_and_tasks()
    assert all((old.episode_folder(x)/'Locked.json').exists() for x in original_schedule[:10])
    assert all(not old.episode_folder(x).exists() for x in schedule)
    opened=EvidenceStore(old.LIVE/'budget.jsonl').records()[0]['payload']
    deadline=opened['deadline']
    seconds=math.floor(deadline-time.time());assert seconds>=640
    prior_files={str(f.relative_to(old.REPO)):sha(f) for f in old.LIVE.rglob('*') if f.is_file() and f.suffix!='.lock'}
    immutable(RUN/'Parent_Records.json',prior_files)
    immutable(RUN/'Remaining_Schedule.json',schedule)
    immutable(RUN/'Budget_Baseline.json',dict(parent_snapshot=snapshot,parent_unknown_state=state,
        parent_opened=opened,combined_cap_cny=30,combined_cap_microusd=7500000,
        parent_cost_reserved_microusd=snapshot['charged_or_reserved_cost_microusd'],
        child_cost_cap_microusd=7500000-snapshot['charged_or_reserved_cost_microusd'],
        max_new_calls=116,max_combined_calls=165,parent_deadline_unix=deadline,
        effective_deadline_utc=dt.datetime.fromtimestamp(deadline,dt.timezone.utc).isoformat(),
        max_child_wall_seconds=seconds,no_balance_reset=True,no_deadline_extension=True))
    protocol='''# 原 Qwen 40 题探针续跑补充

用户明确要求“继续运行后面的题目”。该补充仅允许封存第11题的原 SEND_UNKNOWN，运行原清单第12—40题；不声称原协议本已允许跳过。

原10题结果、8份格式响应、第11题发送、费用预留、原 Completion 与报告保持字节不变。新目录引用原逻辑 episode/request ID；这些 ID 从未发送。第11题不重发，不从 s1 继续，不以另题替代。新的派发限定在剩余29题。

Actor、非思考设置、完整题面、四轮提示、输出4096、输入32768、空目录、评分与顺序完全复用。无额外夹具、Teacher、Worker、Future。最多29×4=116次新增；累计最多165次（含旧未知1次），不挪用该题余下3轮。

子账本上限从原¥30总额扣除全部原已用/预留金额，不释放旧未知；每次发送检查父账本哈希、子账本与累计预算。有效截止仍为原 RUN_OPENED+7200秒，北京时间23:30:41；准备、用户等待和本次续跑不延长原时钟。发送前仍要求≥640秒。保持120秒读取、600秒总请求、10秒清理上限。

新出现SEND_UNKNOWN或其他身份/计费/网络故障仍停止，不自动重发或再次跳过。数学答错和合法协议反馈照原预算推进。最终联合统计保留40题：如剩余均完成，为39题完整、1题基础设施缺失，不宣称40题全部完成。
'''
    (RUN/'Protocol.md').write_text(protocol)
    files=['Parent_Records.json','Remaining_Schedule.json','Budget_Baseline.json','Protocol.md']
    plan=dict(version='explicit-remaining-train-IDs-v1',run_id=RUN.name,
        parent_run=old.RUN.name,parent_protocol_sha256=fingerprint(parent),unknown_request=UNKNOWN,
        max_new_requests=116,max_combined_requests=165,remaining_episodes=29,
        original_episode_ids_preserved=True,parent_record_hashes_sha256=sha(RUN/'Parent_Records.json'),
        files={x:sha(RUN/x) for x in files},
        sources={'scripts/continue_siliconflow_qwen_probe.py':sha(__file__)},
        no_new_budget=True,no_new_time_window=True,new_unknown_stops=True)
    immutable(RUN/'Supplement.json',plan)
    immutable(RUN/'Authorization_Record.json',dict(user_authorized=True,user_statement='继续运行后面的题目',
        supplement_sha256=fingerprint(plan),scope='Continue original positions12..40 only; retain unknown11; shared original money and deadline',
        recorded_utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    return verify()


def verify():
    old_plan=old.verify();plan=read(RUN/'Supplement.json');auth=read(RUN/'Authorization_Record.json')
    assert plan['parent_protocol_sha256']==fingerprint(old_plan)
    assert auth['user_authorized'] and auth['supplement_sha256']==fingerprint(plan)
    assert auth['user_statement']=='继续运行后面的题目'
    for name,digest in plan['files'].items():assert sha(RUN/name)==digest
    for name,digest in plan['sources'].items():assert sha(old.REPO/name)==digest
    for name,digest in read(RUN/'Parent_Records.json').items():assert sha(old.REPO/name)==digest
    schedule,_=remaining_schedule();assert schedule==read(RUN/'Remaining_Schedule.json')
    assert all(not old.episode_folder(x).exists() for x in schedule)
    return plan


def account(plan):
    b=read(RUN/'Budget_Baseline.json')
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=116,max_tokens=116*36864,max_tools=0,max_cost_microusd=b['child_cost_cap_microusd'],
        token_rate_microusd_per_million=4500000,model_rates={'siliconflow-actor':[750000,4500000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,
        wall_seconds=b['max_child_wall_seconds'])


def score(item,plan):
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
        if list((LIVE/'interruptions').glob('*.json')):raise RuntimeError('CONTINUATION_INTERRUPTED_NO_AUTO_RETRY')
        budget=account(plan);clock=RunClock(budget,baseline['effective_deadline_utc']);current=None
        folders={x['episode_id']+f'/s{i}':LIVE/'episodes'/x['task_id'] for x in schedule for i in range(4)}
        def health():
            verify()
            old.check_health(budget,clock,folders)
            snap=budget.snapshot()
            assert snap['calls']+baseline['parent_snapshot']['calls']<=165
            assert snap['charged_or_reserved_cost_microusd']+baseline['parent_cost_reserved_microusd']<=7500000
        try:
            for item in schedule:
                current=dict(stage='train_continuation',**item);health()
                folder=LIVE/'episodes'/item['task_id'];eid=item['episode_id'];task=tasks[item['task_id']]
                if (folder/'Locked.json').exists():score(item,plan);continue
                def validate(messages,policy,request_id):
                    assert asdict(policy)==asdict(old.POLICY)
                    old.check_messages(messages,old.actor_manifest(),problem=task.problem,request_id=request_id,episode_id=eid)
                solver=old.SiliconFlowSolver(folder,budget,clock=clock,network_policy=old.NETWORK_POLICY,
                    authorization=old.authorization_grant(budget),allowed_request_ids={eid+f'/s{i}' for i in range(4)},
                    message_validator=validate,health=health)
                print(canonical(dict(event='EPISODE_START',**current)),flush=True)
                with old.scope():
                    old.bp.capacity_check(task,[])
                    locked=old.NoGoldMathController(solver,folder/'controller.jsonl',policy=old.POLICY,tools=None,library=None).solve(
                        task,episode_id=eid,sequence=item['sequence'],resume=True)
                assert locked['model_calls']==4 and not locked['operator_events'] and locked['tool_seconds']==0
                immutable(folder/'Locked.json',locked);score(item,plan)
                print(canonical(dict(event='EPISODE_COMPLETE',**current,budget=budget.snapshot())),flush=True)
        except BaseException as exc:
            immutable(LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,error_type=type(exc).__name__,
                reason=str(exc),budget=budget.snapshot(),parent_unknown_retained=True,original_clock_not_reset=True,no_auto_resend=True))
            raise
        result=dict(status='REMAINING29_COMPLETE_ORIGINAL40_HAS_ONE_MISSING',parent_run=old.RUN.name,
            continuation_run=RUN.name,completed_new=29,completed_joint=39,infrastructure_missing_joint=1,
            not_started_joint=0,budget=budget.snapshot(),parent_unknown=UNKNOWN,parent_unchanged=True,
            teacher_requests=0,worker_calls=0,future_payload_reads=0)
        immutable(LIVE/'Completion.json',result);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','verify','run'])
    args=parser.parse_args();result=prepare() if args.command=='prepare' else verify() if args.command=='verify' else run()
    print(canonical(result))
