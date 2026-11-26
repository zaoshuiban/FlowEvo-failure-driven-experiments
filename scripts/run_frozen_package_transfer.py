"""One authorized fixed batch. No acquisition, selection or prompt adaptation."""
import datetime as dt
import fcntl
import time
import prepare_frozen_package_transfer as p
from code_math.no_gold import PublicMathTask,NoGoldMathController
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import VERSION,capacity_check
from failure_evo.math_stream import DurableSolver
from failure_evo.network_transport import DefinitelyNotSent
from failure_evo.pilot_runtime import write_json
from failure_evo.runtime import BudgetExhausted
from run_natural_failure_acquisition import copy_library,known_unsent_lock
from run_multimechanism_natural import episode_folder,score_pair

def episode(task,scheduled,group,plan,budget,health):
    folder=episode_folder(p.LIVE,task.task_id,scheduled['repeat'],group)
    cards=p.base() if group=='B' else p.enhanced()
    capacity_check(task,p.prior.catalog(cards))
    local=copy_library(cards,folder)
    runtime=FrozenOperationRuntime(local,permission=p.read(p.RUN/'permissions'/f'{group}.json'),
        run_id=p.RUN.name,task_id=task.task_id,backend=p.prior.old.backend(),
        journal=folder/'tools.jsonl',budget=budget)
    client=DurableSolver(folder,budget,health=health,network_policy=plan['network_policy'],mode=VERSION)
    ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
    eid=f'{p.RUN.name}/{task.task_id}/r{scheduled["repeat"]}/{group}'
    try:lock=ctl.solve(task,episode_id=eid,sequence=scheduled['sequence'],resume=True)
    except DefinitelyNotSent as exc:lock=known_unsent_lock(ctl,client,task,eid,scheduled['sequence'],exc)
    immutable(folder/'Locked.json',lock)
    return lock

def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization)
    p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        budget=p.account(plan)
        def health():
            if time.time()>=dt.datetime.fromisoformat(plan['budget']['absolute_deadline_utc']).timestamp() or budget.remaining_seconds<=0:
                raise BudgetExhausted('ABSOLUTE_OR_ONLINE_DEADLINE')
            if budget.blocking_requests():raise RuntimeError('SEND_UNKNOWN_OR_PENDING_GLOBAL_STOP')
        current=None
        try:
            if not (p.LIVE/'Completion.json').exists():
                tasks={r['task_id']:PublicMathTask.parse(r) for r in p.read(p.RUN/'Evaluation_Public_Tasks.json')}
                for scheduled in p.read(p.RUN/'Schedule.json'):
                    p.verify(history=False);task=tasks[scheduled['task_id']];locks={}
                    for group in scheduled['groups']:
                        health();current=dict(scheduled,group=group)
                        locks[group]=episode(task,scheduled,group,plan,budget,health)
                    score_pair(task,scheduled['repeat'],locks,root=p.LIVE,
                        reference_loader=lambda:p.read(p.RUN/'private/Evaluation_Scoring.json'))
                    immutable(p.LIVE/'pairs'/f'{scheduled["sequence"]:03d}.json',
                        dict(task_id=task.task_id,repeat=scheduled['repeat'],
                             locks={g:v['locked_sha256'] for g,v in locks.items()}))
                    print(canonical(dict(paired_repeats=scheduled['sequence']+1,
                        total_paired_repeats=len(tasks)*2,budget=budget.snapshot())),flush=True)
                immutable(p.LIVE/'Completion.json',dict(status='MODEL_EXECUTION_COMPLETE',
                    tasks=len(tasks),episodes=len(tasks)*4,protocol_sha256=fingerprint(plan),
                    budget=budget.snapshot()))
            p.verify()
        except BaseException as exc:
            write_json(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(status='GLOBAL_STOP',
                current=current,exception=type(exc).__name__,reason=str(exc)[:1200],
                budget=budget.snapshot(),no_auto_resend=True))
            raise
    from report_frozen_package_transfer import report
    return report()
