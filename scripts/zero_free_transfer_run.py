"""Freeze/execute/report the ten-task one-repeat B/D/R panel."""
from dataclasses import asdict
import datetime as dt
import fcntl
import json
import math
import time
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import prepare_zero_free_transfer as p
import zero_free_transfer_runtime as runtime
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,require_lock
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.math_scalar_protocol import grade_locked,SCORER_VERSION
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.pilot_runtime import write_json
from failure_evo.run_health import trusted_usage
from code_math.no_gold import PublicMathTask,NoGoldMathController
from run_natural_failure_acquisition import copy_library
from request_time_guard import RunClock,NotSentTimeBudget

def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',model='deepseek-flash',
        tasks=b['tasks'],groups=['B','D','R'],repeats=1,episodes=b['episodes'],
        actor_requests=b['actor_requests'],teacher_requests=0,
        max_formal_workers=b['formal_worker_cap'],preparation_worker_cap=4,preparation_workers_used=4,
        max_host_scores=b['host_scores'],max_cost_microusd=b['max_cost_microusd'],
        wall_seconds=b['wall_seconds'],absolute_deadline_utc=p.DEADLINE,
        data_scope='Frozen10 constructed public problems; actualC5/C6 catalogs; identical frozen pair description and training use forD/R; own Actor record and public tool feedback. No private labels/parameters/answers/scorer code.',
        natural_applicable=0,controlled_structure=5,parameter_variants=1,boundary_controls=4,
        no_global_activation=True,no_learning=True,old_balances_not_reused=True)

def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(p.RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_AUTHORIZATION_REQUIRED')
    if p.read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_AND_BUDGET_AUTHORIZATION_REQUIRED')
    r=p.read(p.RUN/'Authorization_Record.json')
    if not r.get('user_authorized') or r.get('protocol_sha256')!=fingerprint(plan) or r.get('authorization_sha256')!=p.sha(path):raise PermissionError('USER_AUTHORIZATION_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(p.DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')

def freeze():
    if (p.RUN/'Freeze.json').exists():return verify()
    p.verify_initial();panel=p.read(p.RUN/'Panel.private.json');a=p.read(p.RUN/'Acceptance.json')
    assert a['passed'] and a['real_model_requests']==0 and a['real_worker_calls']==4
    assert p.read(p.RUN/'Time_Guard_Acceptance.json')['passed']
    tasks=panel['tasks'];n=len(tasks);ids=[t['task_id'] for t in tasks]
    orders=[['B','D','R'],['R','D','B'],['D','R','B'],['B','R','D'],['R','B','D'],['D','B','R']]
    schedule=[dict(sequence=i*3+j,task_id=t['task_id'],group=g,repeat=0,
        episode_id=f'{p.RUN.name}/{t["task_id"]}/r0/{g}') for i,t in enumerate(tasks) for j,g in enumerate(orders[i%6])]
    immutable(p.RUN/'Schedule.json',schedule)
    for g in ('B','D','R'):
        immutable(p.RUN/'permissions'/f'{g}.json',p.origin.p.prior.permission(p.cards(g),ids,2,'fixed_library_evaluation',p.RUN.name))
    immutable(p.RUN/'Panel_Capacity.json',[dict(task_id=t['task_id'],**runtime.capacity(PublicMathTask(t['task_id'],t['problem']),g)) for t in tasks for g in ('B','D','R')])
    requests=n*12;reserve=requests*math.ceil(36864*1.2)
    budget=dict(tasks=n,episodes=n*3,actor_requests=requests,formal_worker_cap=n*6,preparation_worker_cap=4,
        preparation_workers_used=4,total_worker_cap=n*6+4,host_scores=n*3,fixture_host_scores=4,
        teacher_requests=0,compiler_model_requests=0,input_upper=32768,output_upper=4096,
        max_cost_microusd=math.ceil(reserve/1e6)*1000000,
        supplier_classified_peak_upper_usd=requests*(32768*.30+4096*1.20)/1e6,
        ledger_reservation_upper_microusd=reserve,wall_seconds=14400,absolute_deadline_utc=p.DEADLINE,
        clock_start='First authorized run() after verification, when formal PersistentBudget is created. Preparation and waiting for authorization excluded; no pause/reset thereafter.',
        request_total_seconds=600,cleanup_seconds=10,postprocess_reserve_seconds=30,minimum_presend_remaining_seconds=640)
    immutable(p.RUN/'Budget_Preview.json',budget)
    immutable(p.RUN/'Historical_Costs.json',dict(prior_run=p.origin.RUN.name,
        prior_closure=p.read(p.origin.RUN/'postrun/Closure.json'),
        selected_pair_first_draft_known_usage_peak_usd=.03856908,
        note='Keep complete prior two-source cost and unknown reserve separately. Old costs/balances are not current evaluation expenditure or from-zero project cost.'))
    protocol=p.OUT/'Zero_Free_Transfer_Protocol.md';assert protocol.exists()
    sources=dict(p.read(p.origin.RUN/'Freeze.json')['scripts'])
    sources.update(p.read(p.origin.RUN/'Freeze.json')['inherited'])
    for f in (p.REPO/'FlowEvo/src').rglob('*.py'):sources[str(f.relative_to(p.REPO))]=p.sha(f)
    for name in ['prepare_zero_free_transfer.py','zero_free_transfer_panel.py','zero_free_transfer_runtime.py','zero_free_transfer_run.py','request_time_guard.py','frozen_754_runtime.py','scripts/tests/test_new_transfer_preparation.py']:
        f=p.REPO/(name if name.startswith('scripts/') else 'scripts/'+name);sources[str(f.relative_to(p.REPO))]=p.sha(f)
    sources[str(protocol.relative_to(p.REPO))]=p.sha(protocol)
    files={str(f.relative_to(p.RUN)):p.sha(f) for f in p.RUN.rglob('*') if f.is_file() and f.suffix not in {'.lock','.log'}}
    plan=dict(run_id=p.RUN.name,role=panel['scope'],budget=budget,policy=asdict(p.POLICY),
        actor_model='deepseek-flash',network_policy=p.read(p.origin.RUN/'Freeze.json')['network_policy'],
        groups=dict(B='C5',D='C5+verbatim pair knowledge; new function unregistered',R='C5+same knowledge+unchanged callable'),
        unknown_policy='GLOBAL_STOP_THIS_LINE_NO_RESEND_PRESERVE_RESERVATION',
        insufficient_time_policy='NOT_SENT_TIME_BUDGET before reservation/send; stop this line, retain all planned units.',
        grading='Existing locked exact scalar scorer. Score after all3 answers for a task lock; never feed private labels to Actor.',
        statistics='All10 tasks retained; stratify5 structure/1 parameter/4 controls, natural not estimable. R-B,D-B,R-D paired outcomes. Missing-result bounds separately; cost savings only among complete task comparisons. All controlled items share one known source ancestor; no precision interval from10 templates.',
        no_candidate_or_guide_changes=True,no_extra_repeats=True,sources=sources,files=files)
    immutable(p.RUN/'Freeze.json',plan);immutable(p.RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(p.RUN/'Authorization_Template.json',authorization_expected(plan));return verify()

def verify():
    p.verify_initial();plan=p.read(p.RUN/'Freeze.json')
    assert fingerprint(plan)==p.read(p.RUN/'Freeze_Receipt.json')['protocol_sha256']
    for rel,h in plan['sources'].items():assert p.sha(p.REPO/rel)==h,rel
    for rel,h in plan['files'].items():assert p.sha(p.RUN/rel)==h,rel
    return plan

def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests'],max_tokens=b['actor_requests']*36864,max_tools=b['formal_worker_cap'],
        max_cost_microusd=b['max_cost_microusd'],token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=b['formal_worker_cap']*15000,tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])

def folder(item):return p.LIVE/'episodes'/item['task_id']/item['group']

def score(task_id,schedule):
    entries=[r for r in schedule if r['task_id']==task_id]
    if not all((folder(r)/'Locked.json').exists() for r in entries):return
    ref=p.read(p.RUN/'private/Scoring.json')[task_id]
    locks={r['group']:p.read(folder(r)/'Locked.json') for r in entries}
    for item in entries:
        f=folder(item);lock=locks[item['group']];require_lock(lock,f/'controller.jsonl')
        if not (f/'score.json').exists():immutable(f/'score.json',dict(math_verdict=grade_locked(lock,ref['gold_answer']),scorer_version=SCORER_VERSION,
            reference_sha256=fingerprint(ref),locked_sha256=lock['locked_sha256'],triplet_locks={k:x['locked_sha256'] for k,x in locks.items()},private_feedback_to_actor=False))

def run(authorization):
    plan=verify();check_authorization(plan,authorization);p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,p.DEADLINE);schedule=p.read(p.RUN/'Schedule.json')
        allowed={x['episode_id']+f'/s{i}' for x in schedule for i in range(4)}
        tasks={t['task_id']:PublicMathTask.parse(t) for t in p.read(p.RUN/'Panel_Public_Tasks.json')}
        def health():
            if budget.blocking_requests():raise RuntimeError('SEND_UNKNOWN_OR_PENDING_STOP')
            if clock.remaining()<=0:raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')
        current=None
        try:
            for item in schedule:
                verify();current=item;f=folder(item)
                if (f/'Locked.json').exists():score(item['task_id'],schedule);continue
                health();cs=copy_library(p.cards(item['group']),f)
                tool=FrozenOperationRuntime(cs,permission=p.read(p.RUN/'permissions'/f'{item["group"]}.json'),
                    run_id=p.RUN.name,task_id=item['task_id'],backend=p.origin.p.prior.old.backend(),journal=f/'tools.jsonl',budget=budget)
                client=runtime.Solver(f,budget,group=item['group'],clock=clock,network_policy=plan['network_policy'],health=health,allowed_request_ids=allowed)
                print(canonical(dict(event='EPISODE_START',**item)),flush=True)
                with runtime.scope():
                    ctl=NoGoldMathController(client,f/'controller.jsonl',policy=p.POLICY,tools=tool)
                    locked=ctl.solve(tasks[item['task_id']],episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
                immutable(f/'Locked.json',locked);score(item['task_id'],schedule)
                print(canonical(dict(event='EPISODE_COMPLETE',**item,budget=budget.snapshot())),flush=True)
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),no_auto_resend=True))
            raise
        immutable(p.LIVE/'Completion.json',dict(status='EXECUTION_COMPLETE_USE_REVIEW_PENDING',episodes=len(schedule),budget=budget.snapshot(),preparation_workers=4))
        return p.read(p.LIVE/'Completion.json')

def report():
    """Outcome-independent extraction. Tool semantic review remains explicit."""
    plan=verify();schedule=p.read(p.RUN/'Schedule.json');meta={t['task_id']:t for t in p.read(p.RUN/'Panel.private.json')['tasks']};records=[]
    for item in schedule:
        f=folder(item);row=dict(item,kind=meta[item['task_id']]['kind'],stratum=meta[item['task_id']]['stratum'],status='NOT_STARTED',calls=[])
        if (f/'requests.jsonl').exists():row['status']='INFRASTRUCTURE_MISSING'
        if (f/'Locked.json').exists():
            locked=p.read(f/'Locked.json');require_lock(locked,f/'controller.jsonl');row.update(status='LOCKED_UNVERIFIED',answer=locked['final_answer'],lock_sha256=locked['locked_sha256'])
            if (f/'score.json').exists():row['status']=p.read(f/'score.json')['math_verdict']
        if (f/'tools.jsonl').exists():row['calls']=p.origin.c.rows(f/'tools.jsonl')
        req=p.origin.c.rows(f/'requests.jsonl') if (f/'requests.jsonl').exists() else []
        raw=[x['payload']['response'] for x in req if x['kind']=='RAW_RESPONSE']
        valid=[trusted_usage(x) for x in raw];known=[x for x in valid if x]
        row['usage']=dict(complete_responses=len(raw),known_usage_responses=len(known),
            unknown_usage_responses=len(raw)-len(known),
            input_tokens=sum(x['input_tokens'] for x in known),output_tokens=sum(x['output_tokens'] for x in known))
        row['usage']['peak_uncached_usd']=(row['usage']['input_tokens']*.30+row['usage']['output_tokens']*1.20)/1e6
        row['requests_ref']=str(f/'requests.jsonl');records.append(row)
    pairs=[]
    for tid,t in meta.items():
        group={r['group']:r for r in records if r['task_id']==tid}
        for a,b in [('R','B'),('D','B'),('R','D')]:
            av,bv=group[a]['status'],group[b]['status'];known=av in {'PASS','FAIL'} and bv in {'PASS','FAIL'}
            outcome=('BOTH_PASS' if av==bv=='PASS' else 'BOTH_FAIL' if av==bv=='FAIL' else 'ONLY_'+a if av=='PASS' else 'ONLY_'+b) if known else 'UNVERIFIED_OR_MISSING'
            def interval(x):return (1,1) if x=='PASS' else (0,0) if x=='FAIL' else (0,1)
            al,au=interval(av);bl,bu=interval(bv)
            complete_cost=all(group[g]['usage']['complete_responses']==4 and group[g]['usage']['known_usage_responses']==4 for g in (a,b))
            pairs.append(dict(task_id=tid,comparison=a+'-'+b,kind=t['kind'],stratum=t['stratum'],outcome=outcome,difference_bounds=[al-bu,au-bl],cost_comparison_eligible=complete_cost))
    result=dict(run_id=p.RUN.name,records=records,pairs=pairs,natural_transfer='NOT_ESTIMABLE',
        source_families=1,semantic_call_review='REQUIRED: inspect parameters, actual return, followup use and final target independently; a control call alone is not misuse.',
        budget=account(plan).snapshot() if (p.LIVE/'budget.jsonl').exists() else 'NOT_STARTED',no_new_requests_or_scores=True)
    write_json(p.OUT/'Zero_Free_Transfer_Result.json',result);return dict(records=len(records),status='DERIVED_RESULTS_REQUIRE_SEMANTIC_REVIEW')
