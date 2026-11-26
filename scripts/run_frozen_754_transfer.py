"""One authorized fixed B/D/R batch, no skill learning or result-driven changes."""
import datetime as dt
import fcntl
import time
import prepare_frozen_754_transfer as p
from frozen_754_runtime import KnowledgeSolver,capacity
from code_math.no_gold import PublicMathTask,NoGoldMathController
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,require_lock
from failure_evo.math_scalar_protocol import grade_locked,SCORER_VERSION
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.persistent_budget import PersistentBudget
from run_natural_failure_acquisition import copy_library


def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests'],max_tokens=b['actor_requests']*36864,max_tools=b['formal_worker_cap'],
        max_cost_microusd=b['max_cost_microusd'],token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=b['formal_worker_cap']*15000,
        tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])


def folder_for(item):return p.LIVE/'episodes'/item['task_id']/f'repeat_{item["repeat"]}'/item['group']


def score_triplet(item,schedule):
    pair=[r for r in schedule if r['task_id']==item['task_id'] and r['repeat']==item['repeat']]
    if not all((folder_for(r)/'Locked.json').exists() for r in pair):return
    locks={r['group']:p.read(folder_for(r)/'Locked.json') for r in pair}
    ref=p.read(p.RUN/'private/Scoring.json')[item['task_id']]
    for r in pair:
        folder=folder_for(r);lock=locks[r['group']]
        require_lock(lock,folder/'controller.jsonl')
        if (folder/'score.json').exists():continue
        started=time.monotonic();verdict=grade_locked(lock,ref['gold_answer'])
        immutable(folder/'score.json',dict(task_id=r['task_id'],group=r['group'],repeat=r['repeat'],
            math_verdict=verdict,scorer_version=SCORER_VERSION,locked_sha256=lock['locked_sha256'],
            triplet_locks={g:v['locked_sha256'] for g,v in locks.items()},seconds=time.monotonic()-started,
            reference_sha256=fingerprint(ref),host_scores=1,private_feedback_to_actor=False))


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization);p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);schedule=p.read(p.RUN/'Schedule.json')
        allowed={r['episode_id']+f'/s{s}' for r in schedule for s in range(4)}
        tasks={x['task_id']:PublicMathTask.parse(x) for x in p.read(p.RUN/'Panel_Public_Tasks.json')}
        def health():
            if budget.blocking_requests():raise RuntimeError('SEND_UNKNOWN_OR_PENDING_GLOBAL_STOP_NO_RESEND')
            if budget.remaining_seconds<=0 or dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(p.DEADLINE):
                raise RuntimeError('ONLINE_OR_ABSOLUTE_DEADLINE')
        current=None
        try:
            for item in schedule:
                p.verify();current=item;folder=folder_for(item)
                if (folder/'Locked.json').exists():score_triplet(item,schedule);continue
                health();task=tasks[item['task_id']];capacity(task,item['group'])
                local=copy_library(p.cards(item['group']),folder)
                runtime=FrozenOperationRuntime(local,permission=p.read(p.RUN/'permissions'/f'{item["group"]}.json'),
                    run_id=p.RUN.name,task_id=task.task_id,backend=p.origin.p.prior.old.backend(),
                    journal=folder/'tools.jsonl',budget=budget)
                client=KnowledgeSolver(folder,budget,group=item['group'],network_policy=plan['network_policy'],
                    health=health,allowed_request_ids=allowed)
                ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
                print(canonical(dict(event='EPISODE_START',**item)),flush=True)
                lock=ctl.solve(task,episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
                immutable(folder/'Locked.json',lock);score_triplet(item,schedule)
                print(canonical(dict(event='EPISODE_COMPLETE',**item,budget=budget.snapshot())),flush=True)
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,
                exception=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),status='GLOBAL_STOP',no_auto_resend=True))
            raise
        result=dict(status='EXECUTION_COMPLETE_HOST_USE_REVIEW_PENDING',episodes=len(schedule),
            protocol_sha256=fingerprint(plan),budget=budget.snapshot(),teacher_requests=0,
            independent_natural_applicable_tasks=0,preparation_workers=3)
        immutable(p.LIVE/'Completion.json',result);p.verify();return result
