"""Run-local freeze/authorization and delegation to the existing B/D/R driver.

The closed pair panel and its files are never rebound or written on disk.
Only run-local paths/dependencies are bound for the duration of execution.
"""
import copy
from collections import Counter
from contextlib import contextmanager
from dataclasses import asdict
import datetime as dt
import json
import math
from pathlib import Path
from unittest.mock import patch

import prepare_absorption_transfer as p
import absorption_transfer_runtime as runtime
import zero_free_transfer_run as existing
import frozen_754_runtime as projection
from code_math.no_gold import PublicMathTask
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_bounded_protocol import actor_messages
from failure_evo.pilot_runtime import write_json

def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',model='deepseek-flash',
        tasks=b['tasks'],groups=['B','D','R'],repeats=1,episodes=b['episodes'],
        actor_requests=b['actor_requests'],teacher_requests=0,compiler_model_requests=0,
        max_formal_workers=b['formal_worker_cap'],preparation_worker_cap=4,
        preparation_workers_used=b['preparation_workers_used'],max_host_scores=b['host_scores'],
        max_cost_microusd=b['max_cost_microusd'],wall_seconds=b['wall_seconds'],absolute_deadline_utc=p.DEADLINE,
        data_scope='Frozen10 controlled public problems; actual C5/C6 catalogs; identical frozen absorption description, scope and training examples for D/R; own Actor record and public tool feedback. No private labels, applicability maps, parameters, references, scorer code or source adapter.',
        natural_applicable=0,controlled_structure=5,parameter_variants=1,boundary_controls=4,
        no_global_activation=True,no_learning=True,old_balances_not_reused=True,
        closed_pair_panel_not_rerun=True,old_absorption_unknown_not_queried_or_resent=True)

def verify():
    p.verify_initial();plan=p.read(p.RUN/'Freeze.json')
    assert fingerprint(plan)==p.read(p.RUN/'Freeze_Receipt.json')['protocol_sha256']
    for rel,h in plan['sources'].items(): assert p.sha(p.REPO/rel)==h,rel
    for rel,h in plan['files'].items(): assert p.sha(p.RUN/rel)==h,rel
    return plan

@contextmanager
def execution_scope():
    # The inherited driver has a pair-specific preparation count in its final
    # summary. Project that one metadata field to this run's actual receipt;
    # do not change accounting, scoring, scheduling or request behavior.
    def persist(path,value):
        if Path(path)==p.LIVE/'Completion.json':
            value={**value,'preparation_workers':p.read(p.RUN/'Acceptance.json')['real_worker_calls'],
                   'execution_driver':'unchanged zero_free_transfer_run.run; run-local dependency binding',
                   'paired_panel_rerun':False}
        return immutable(path,value)
    with patch.object(existing,'p',p),patch.object(existing,'runtime',runtime),\
         patch.object(existing,'verify',verify),patch.object(existing,'authorization_expected',authorization_expected),\
         patch.object(existing,'immutable',persist):
        yield

def check_authorization(plan,path):
    with execution_scope(): return existing.check_authorization(plan,path)

def run(authorization):
    with execution_scope(): return existing.run(authorization)

def account(plan):
    with execution_scope(): return existing.account(plan)

def freeze():
    if (p.RUN/'Freeze.json').exists(): return verify()
    p.verify_initial();panel=p.read(p.RUN/'Panel.private.json');a=p.read(p.RUN/'Acceptance.json')
    assert a['passed'] and a['real_model_requests']==0 and a['real_worker_calls']<=4
    assert p.read(p.RUN/'Offline_Checks.json')['passed']
    tasks=panel['tasks'];n=len(tasks);assert n==10
    ids=[t['task_id'] for t in tasks]
    orders=[['B','D','R'],['R','D','B'],['D','R','B'],['B','R','D'],['R','B','D'],['D','B','R']]
    schedule=[dict(sequence=i*3+j,task_id=t['task_id'],group=g,repeat=0,
        episode_id=f'{p.RUN.name}/{t["task_id"]}/r0/{g}') for i,t in enumerate(tasks) for j,g in enumerate(orders[i%6])]
    immutable(p.RUN/'Schedule.json',schedule)
    for g in ('B','D','R'):
        immutable(p.RUN/'permissions'/f'{g}.json',p.origin.p.prior.permission(p.cards(g),ids,2,'fixed_library_evaluation',p.RUN.name))
    immutable(p.RUN/'Panel_Capacity.json',[dict(task_id=t['task_id'],**runtime.capacity(PublicMathTask(t['task_id'],t['problem']),g)) for t in tasks for g in ('B','D','R')])
    previews=[]
    with runtime.scope():
        for g in ('B','D','R'):
            fixture=p.origin.c.rows(Path(a['fixture_root'])/g/'requests.jsonl')
            wire=copy.deepcopy(next(x['payload']['wire'] for x in fixture if x['kind']=='NO_GOLD_REQUEST'))
            wire['messages']=projection.project(actor_messages(PublicMathTask(tasks[0]['task_id'],tasks[0]['problem']),p.catalog(g),[],remaining_requests=4),g)
            projection.validate_projection(wire['messages'],p.POLICY,g)
            previews.append(dict(group=g,wire=wire,preview_only=True,network_send_started=False))
    immutable(p.RUN/'Actor_Request_Previews.json',previews)
    requests=n*12;reserve=requests*math.ceil(36864*1.2)
    budget=dict(tasks=n,episodes=n*3,actor_requests=requests,formal_worker_cap=n*6,preparation_worker_cap=4,
        preparation_workers_used=a['real_worker_calls'],total_worker_cap=n*6+4,
        planned_remaining_worker_cap=n*6,unused_preparation_allowance_not_transferred=True,
        host_scores=n*3,fixture_host_scores=a['fixture_host_scores'],
        teacher_requests=0,compiler_model_requests=0,retrieval_model_requests=0,scoring_model_requests=0,
        input_upper=32768,output_upper=4096,max_cost_microusd=math.ceil(reserve/1e6)*1000000,
        supplier_classified_peak_upper_usd=requests*(32768*.30+4096*1.20)/1e6,
        ledger_reservation_upper_microusd=reserve,wall_seconds=14400,absolute_deadline_utc=p.DEADLINE,
        clock_start='First authorized run() after verification creates formal PersistentBudget. Preparation and authorization wait excluded; no pause or reset thereafter.',
        request_total_seconds=600,read_timeout_seconds=120,cleanup_seconds=10,postprocess_reserve_seconds=30,
        minimum_presend_remaining_seconds=640,unknown_send='GLOBAL_STOP_NO_AUTOMATIC_RESEND')
    immutable(p.RUN/'Budget_Preview.json',budget)
    immutable(p.RUN/'Historical_Costs.json',dict(
        acquisition_closed_ref=str(p.acquisition.RUN/'postrun/Closure.json'),
        acquisition_closed=p.read(p.acquisition.RUN/'postrun/Closure.json'),
        prior_two_gap_closed_ref=str(p.origin.RUN/'postrun/Closure.json'),
        prior_two_gap_closed=p.read(p.origin.RUN/'postrun/Closure.json'),
        selected_replacement_teacher_known_peak_usd=.10759056,
        note='Selected replacement cost alone is not full acquisition cost. Earlier first draft, failed delivery/revision choices and unknown reserve remain separately attributed. No historical remaining allowance or unknown reservation is transferred.'))
    protocol=p.OUT/'Absorption_Transfer_Protocol.md';assert protocol.exists()
    sources=dict(p.read(p.pair.RUN/'Freeze.json')['sources'])
    for name in ('prepare_absorption_transfer.py','absorption_transfer_panel.py','absorption_transfer_runtime.py',
                 'absorption_transfer_run.py','reasoning_gap_references.py','tests/test_absorption_transfer.py'):
        f=p.REPO/'scripts'/name;sources[str(f.relative_to(p.REPO))]=p.sha(f)
    sources[str(protocol.relative_to(p.REPO))]=p.sha(protocol)
    files={str(f.relative_to(p.RUN)):p.sha(f) for f in p.RUN.rglob('*') if f.is_file() and f.suffix not in {'.lock','.log'}}
    plan=dict(run_id=p.RUN.name,role=panel['scope'],budget=budget,policy=asdict(p.POLICY),
        actor_model='deepseek-flash',network_policy=p.read(p.pair.RUN/'Freeze.json')['network_policy'],
        groups=dict(B='C5',D='C5+unchanged absorption knowledge; new entry unregistered',R='C5+identical knowledge+unchanged guarded callable'),
        actor_seed='No seed field used/supported by frozen client; temperature0 is not a reproducibility guarantee.',
        unknown_policy='GLOBAL_STOP_THIS_PANEL_NO_RESEND_PRESERVE_RESERVATION',
        insufficient_time_policy='NOT_SENT_TIME_BUDGET before reservation/send; retain all planned units.',
        grading='Same locked exact scalar scorer. Grade only after all3 answers for a task are locked. No score/label/reference in Actor requests.',
        statistics='All10 tasks retained. First stratify5 controlled structures,1 parameter variation,4 controls; natural NOT_ESTIMABLE. R-B,D-B,R-D paired full answers. Unverified/missing bounds and complete-pair costs separately. One known ancestor, no precision interval based on10 templates.',
        causal_limit='R-D is entry availability plus invocation path/context, not an isolated pure-code causal effect; D/R examples include20/31 unchanged.',
        closed_pair_result_ref=str(p.pair.RUN/'postrun/Final_Result.json'),closed_pair_not_rerun=True,
        no_candidate_or_guide_changes=True,no_extra_repeats=True,no_teacher=True,
        sources=sources,files=files)
    immutable(p.RUN/'Freeze.json',plan);immutable(p.RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(p.RUN/'Authorization_Template.json',authorization_expected(plan))
    return verify()

def result_snapshot():
    """Read-only full-panel extraction, including missing units. No scoring/API."""
    plan=verify();records=[];schedule=p.read(p.RUN/'Schedule.json')
    meta={t['task_id']:t for t in p.read(p.RUN/'Panel.private.json')['tasks']}
    from failure_evo.run_health import trusted_usage
    from failure_evo.math_acquisition import require_lock
    for item in schedule:
        f=p.LIVE/'episodes'/item['task_id']/item['group'];t=meta[item['task_id']]
        row=dict(item,kind=t['kind'],stratum=t['stratum'],source_family=t['source_family'],
            structure_family=t['structure_family'],status='NOT_STARTED',calls=[],answer=None)
        req=p.origin.c.rows(f/'requests.jsonl') if (f/'requests.jsonl').exists() else []
        if req:row['status']='INFRASTRUCTURE_MISSING'
        if (f/'Locked.json').exists():
            lock=p.read(f/'Locked.json');require_lock(lock,f/'controller.jsonl')
            row.update(status='UNVERIFIED',answer=lock['final_answer'],lock_sha256=lock['locked_sha256'])
            if (f/'score.json').exists():row['status']=p.read(f/'score.json')['math_verdict']
        if (f/'tools.jsonl').exists():row['calls']=p.origin.c.rows(f/'tools.jsonl')
        raw=[x['payload']['response'] for x in req if x['kind']=='RAW_RESPONSE']
        usage=[trusted_usage(x) for x in raw];known=[u for u in usage if u]
        row['usage']=dict(complete_responses=len(raw),known_usage_responses=len(known),unknown_usage_responses=len(raw)-len(known),
            input_tokens=sum(x['input_tokens'] for x in known),output_tokens=sum(x['output_tokens'] for x in known))
        row['usage']['peak_uncached_usd']=(row['usage']['input_tokens']*.3+row['usage']['output_tokens']*1.2)/1e6
        row['request_archive_ref']=str(f/'requests.jsonl');row['tool_archive_ref']=str(f/'tools.jsonl')
        row['semantic_use_review']='PENDING_INDEPENDENT_HOST_REVIEW' if row['calls'] else 'NO_DISPATCH_RECORD'
        records.append(row)
    pairs=[]
    for tid,t in meta.items():
        gs={r['group']:r for r in records if r['task_id']==tid}
        for a,b in [('R','B'),('D','B'),('R','D')]:
            av,bv=gs[a]['status'],gs[b]['status'];known=av in {'PASS','FAIL'} and bv in {'PASS','FAIL'}
            outcome=('BOTH_PASS' if av==bv=='PASS' else 'BOTH_FAIL' if av==bv=='FAIL' else 'ONLY_'+a if av=='PASS' else 'ONLY_'+b) if known else 'UNVERIFIED_OR_MISSING'
            def interval(v):return (1,1) if v=='PASS' else (0,0) if v=='FAIL' else (0,1)
            al,au=interval(av);bl,bu=interval(bv)
            pairs.append(dict(task_id=tid,kind=t['kind'],stratum=t['stratum'],comparison=a+'-'+b,outcome=outcome,
                difference_bounds=[al-bu,au-bl],cost_comparison_eligible=all(gs[g]['usage']['complete_responses']==4 and gs[g]['usage']['known_usage_responses']==4 for g in (a,b))))
    result=dict(run_id=p.RUN.name,records=records,pairs=pairs,planned_tasks=len(meta),planned_episodes=len(schedule),
        natural_transfer='NOT_ESTIMABLE',known_source_families=1,
        groups={g:dict(Counter(r['status'] for r in records if r['group']==g)) for g in ('B','D','R')},
        budget=account(plan).snapshot() if (p.LIVE/'budget.jsonl').exists() else 'NOT_STARTED',
        no_new_requests_or_scores=True,extracted_utc=dt.datetime.now(dt.timezone.utc).isoformat())
    write_json(p.RUN/'postrun/Result_Snapshot.json',result)
    return result
