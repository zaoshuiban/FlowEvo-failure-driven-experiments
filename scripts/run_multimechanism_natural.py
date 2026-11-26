"""Authorized learning -> package -> host panel review -> fixed paired runs."""
import datetime as dt
import fcntl
import json
import time
from pathlib import Path
import prepare_multimechanism_natural as p
import multimechanism_learning as learning
import multimechanism_panel as panel
from code_math.no_gold import PublicMathTask,NoGoldMathController
from failure_evo.contracts import canonical,fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable,require_lock,HostValidationReviewRequired
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import VERSION,capacity_check
from failure_evo.math_scalar_protocol import grade_locked,SCORER_VERSION
from failure_evo.math_stream import DurableSolver
from failure_evo.network_transport import DefinitelyNotSent
from failure_evo.pilot_runtime import write_json
from failure_evo.runtime import BudgetExhausted
from run_natural_failure_acquisition import copy_library,known_unsent_lock


def records(path):return EvidenceStore(path).records() if Path(path).exists() else []


def episode_folder(root,task_id,repeat,group):return Path(root)/'episodes'/task_id/f'repeat_{repeat}'/group


def score_pair(task,repeat,locks,*,root=None,reference_loader=None):
    root=Path(root or p.LIVE)
    if set(locks)!={'B','R'}:raise PermissionError('BOTH_GROUP_LOCKS_BEFORE_PRIVATE_SCORING')
    for arm,lock in locks.items():require_lock(lock,episode_folder(root,task.task_id,repeat,arm)/'controller.jsonl')
    references=reference_loader() if reference_loader else p.read(p.RUN/'private/Evaluation_Scoring.json')
    ref=references[task.task_id]
    if ref['problem_sha256']!=fingerprint(task.problem):raise ValueError('SCORING_PROBLEM_DRIFT')
    scores={}
    for arm,lock in locks.items():
        path=episode_folder(root,task.task_id,repeat,arm)/'score.json'
        identity=dict(task_id=task.task_id,group=arm,repeat=repeat,locked_sha256=lock['locked_sha256'],
            all_final_locks={g:v['locked_sha256'] for g,v in locks.items()},scorer_version=SCORER_VERSION,
            reference_sha256=fingerprint(ref))
        if path.exists():
            stored=p.read(path)
            if any(stored[k]!=v for k,v in identity.items()):raise ValueError('SCORE_IDENTITY_DRIFT')
            scores[arm]=stored;continue
        started=time.monotonic()
        scores[arm]=dict(identity,math_verdict=grade_locked(lock,ref['gold_answer']),
            private_feedback_to_actor=False,host_scalar_checks=1,host_seconds=time.monotonic()-started)
        immutable(path,scores[arm])
    return scores


def episode(task,scheduled,group,plan,budget,health):
    repeat=scheduled['repeat'];folder=episode_folder(p.LIVE,task.task_id,repeat,group)
    cards=p.base() if group=='B' else p.read(p.RUN/'Enhanced/Cards.json')
    capacity_check(task,p.prior.catalog(cards));local=copy_library(cards,folder)
    runtime=FrozenOperationRuntime(local,permission=p.read(p.RUN/'permissions'/f'{group}.json'),
        run_id=p.RUN.name,task_id=task.task_id,backend=p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
    client=DurableSolver(folder,budget,health=health,network_policy=plan['network_policy'],mode=VERSION)
    controller=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
    eid=f'{p.RUN.name}/{task.task_id}/r{repeat}/{group}'
    try:lock=controller.solve(task,episode_id=eid,sequence=scheduled['sequence'],resume=True)
    except DefinitelyNotSent as exc:lock=known_unsent_lock(controller,client,task,eid,scheduled['sequence'],exc)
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
        phase='learning';current=None
        try:
            if not (p.LIVE/'Completion.json').exists():
                if not (p.RUN/'Package_Freeze.json').exists():
                    qualified=learning.acquire(plan,budget,health)
                    package=panel.freeze_package(plan,qualified)
                    if package is None:
                        from report_multimechanism_natural import report
                        return report()
                phase='panel'
                panel.verify_package(plan)
                if not (p.RUN/'Panel_Freeze.json').exists():
                    pending=panel.prepare_candidates()
                    if not (p.RUN/'selection/private/Host_Panel_Review.json').exists():
                        write_json(p.LIVE/'Host_Review_Pending.json',dict(pending,authorization_unchanged=True,
                            no_user_reauthorization_required=True,no_actor_evaluation_started=True))
                        return pending
                    panel.freeze_panel()
                frozen=panel.verify_panel(plan);phase='evaluation'
                limited=learning.StageBudget(budget,'evaluation',frozen['worker_cap'])
                tasks={x['task_id']:PublicMathTask.parse(x) for x in p.read(p.RUN/'Evaluation_Public_Tasks.json')}
                for scheduled in p.read(p.RUN/'Schedule.json'):
                    p.verify(history=False);panel.verify_panel(plan)
                    task=tasks[scheduled['task_id']];locks={}
                    for group in scheduled['groups']:
                        health();current=dict(scheduled,group=group)
                        locks[group]=episode(task,scheduled,group,plan,limited,health)
                    score_pair(task,scheduled['repeat'],locks)
                    immutable(p.LIVE/'pairs'/f'{scheduled["sequence"]:03d}.json',
                        dict(task_id=task.task_id,repeat=scheduled['repeat'],locks={g:v['locked_sha256'] for g,v in locks.items()}))
                    if (scheduled['sequence']+1)%8==0:
                        print(canonical(dict(phase=phase,paired_repeats=scheduled['sequence']+1,budget=budget.snapshot())),flush=True)
                immutable(p.LIVE/'Completion.json',dict(status='MODEL_EXECUTION_COMPLETE',
                    tasks=frozen['tasks'],episodes=frozen['episodes'],new_mechanisms=len(panel.verify_package(plan)['new_mechanisms']),
                    panel_sha256=fingerprint(frozen),budget=budget.snapshot()))
            p.verify()
        except HostValidationReviewRequired as exc:
            record=dict(status='TRAINING_REFERENCE_REVIEW_REQUIRED',plan_path=str(exc),phase=phase,
                source_scope='Frozen old training only',authorization_unchanged=True,no_user_reauthorization_required=True,
                no_future_problem_loading=True,budget=budget.snapshot())
            write_json(p.LIVE/'Host_Review_Pending.json',record);return record
        except BaseException as exc:
            write_json(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(status='GLOBAL_STOP',phase=phase,
                current=current,exception=type(exc).__name__,reason=str(exc)[:1200],budget=budget.snapshot(),no_auto_resend=True))
            raise
    from report_multimechanism_natural import report
    return report()
