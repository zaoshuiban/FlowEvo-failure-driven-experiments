"""Fixed archived-skill B/R evaluation; no acquisition or learning entry.

Run-local orchestration uses the established Actor, controller, bounded public
replay, draft permission, Docker Worker and durable deadline transport.
"""
import argparse
import ast
from collections import Counter
import datetime as dt
import fcntl
import json
from pathlib import Path
import time

import prepare_fixed_skill_value as p
import artifact_transfer_v2_support as infrastructure
from prepare_natural_failure_acquisition import permission
import training_demand_runtime as actor_runtime
import demand_aligned_observation as observation
import frozen_754_runtime as fixtures
from catalog_resource_policy import CatalogResourcePolicy
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop, write_json
from failure_evo.run_health import trusted_usage
from run_natural_failure_acquisition import copy_library
from request_time_guard import RunClock, NotSentTimeBudget

VERSION = 'fixed-archived-skill-value-br-v1'


def rows(path):
    path=Path(path)
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()] if path.exists() else []


def resource_policy():
    return CatalogResourcePolicy(p.read(p.RUN/'Resource_Config.json'))


def verify_local_cards():
    base=p.cards('B');enhanced=p.cards('R');policy=resource_policy()
    assert len(base)==5 and 5<len(enhanced)<=8
    for group in ('B','R'):
        cards=p.cards(group)
        for card in cards:
            if p.sha(card['code_path'])!=card['source_sha256']:
                raise ValueError('FROZEN_MODULE_DRIFT')
        if policy.catalog(cards)!=p.catalog(cards):
            raise ValueError('PROJECTED_CATALOG_DRIFT')
    baseline_ids={c['primitive_id'] for c in base}
    assert [c for c in enhanced if c['primitive_id'] in baseline_ids]==base
    return dict(passed=True,baseline_count=len(base),enhanced_count=len(enhanced))


def registered_runtime(cards, *, grant, task_id, folder, budget):
    """Use the established observer and dispatch; one policy for actual catalog."""
    expected=resource_policy().catalog(cards)
    runtime=observation.ObservedRuntime(cards,permission=grant,run_id=p.RUN.name,
        task_id=task_id,backend=infrastructure.backend(),journal=folder/'tools.jsonl',
        observation_journal=folder/'invocation_stages.jsonl',budget=budget)
    if runtime.catalog!=expected:
        raise ValueError('REGISTERED_CATALOG_DRIFT')
    immutable(folder/'Catalog_Registration.json',dict(catalog=runtime.catalog,
        permission_sha256=fingerprint(grant),
        capacity=[resource_policy().check_entry(x,layer='registered_runtime_catalog',raise_on_failure=True)
                  for x in runtime.catalog]))
    return runtime


def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests'],max_tokens=b['actor_requests']*36864,
        max_tools=b['formal_worker_cap'],max_cost_microusd=b['max_cost_microusd'],
        token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=b['formal_worker_cap']*15000,tool_milliseconds_upper=15000,
        wall_seconds=b['wall_seconds'])


def folder(item):
    return p.LIVE/'episodes'/item['task_id']/f'repeat_{item["repeat"]}'/item['group']


def score_pair(task_id, repeat, schedule):
    pair=[x for x in schedule if x['task_id']==task_id and x['repeat']==repeat]
    if len(pair)!=2 or {x['group'] for x in pair}!={'B','R'}:
        raise ValueError('EXACT_BR_PAIR_REQUIRED')
    if not all((folder(x)/'Locked.json').exists() for x in pair):
        return
    reference=p.read(p.RUN/'private/Scoring.json')[task_id]
    locks={x['group']:p.read(folder(x)/'Locked.json') for x in pair}
    for item in pair:
        root=folder(item);locked=locks[item['group']]
        require_lock(locked,root/'controller.jsonl')
        if (root/'score.json').exists():
            continue
        began=time.monotonic()
        verdict=grade_locked(locked,reference['gold_answer'])
        immutable(root/'score.json',dict(task_id=task_id,group=item['group'],repeat=repeat,
            math_verdict=verdict,scorer_version=SCORER_VERSION,
            reference_sha256=fingerprint(reference),locked_sha256=locked['locked_sha256'],
            paired_locks={g:v['locked_sha256'] for g,v in locks.items()},
            host_seconds=time.monotonic()-began,private_feedback_to_actor=False))


def validate_schedule(plan):
    schedule=p.read(p.RUN/'Schedule.json')
    public=p.read(p.RUN/'Public_Tasks.json')
    ids=[t['task_id'] for t in public]
    assert len(ids)==len(set(ids))
    assert len(schedule)==len(ids)*2==plan['budget']['episodes']
    assert len(schedule)*4==plan['budget']['actor_requests']
    assert len(schedule)*2==plan['budget']['formal_worker_cap']
    assert [x['sequence'] for x in schedule]==list(range(len(schedule)))
    assert len({x['episode_id'] for x in schedule})==len(schedule)
    assert all(x['repeat']==0 for x in schedule)
    for task_id in ids:
        pair=[x for x in schedule if x['task_id']==task_id]
        assert len(pair)==2 and {x['group'] for x in pair}=={'B','R'}
    for group in ('B','R'):
        grant=p.read(p.RUN/'permissions'/f'{group}.json')
        assert set(grant['task_ids'])==set(ids) and grant['run_id']==p.RUN.name
        assert grant['scope']=='fixed_library_evaluation' and grant['max_calls']==2
        assert set(grant['allowed'])=={c['primitive_id'] for c in p.cards(group)}
    return schedule,{t['task_id']:PublicMathTask.parse(t) for t in public}


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization);verify_local_cards()
    schedule,tasks=validate_schedule(plan)
    p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():
            return p.read(p.LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,p.DEADLINE)
        def health():
            if budget.blocking_requests():
                raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if clock.remaining()<=0:
                raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')
        allowed={x['episode_id']+f'/s{i}' for x in schedule for i in range(4)}
        current=None
        try:
            for item in schedule:
                current=item;p.verify();root=folder(item)
                if (root/'Locked.json').exists():
                    score_pair(item['task_id'],item['repeat'],schedule)
                    continue
                health()
                local=copy_library(p.cards(item['group']),root)
                grant=p.read(p.RUN/'permissions'/f'{item["group"]}.json')
                runtime=registered_runtime(local,grant=grant,task_id=item['task_id'],folder=root,budget=budget)
                solver=actor_runtime.Solver(root,budget,clock=clock,expected_catalog=p.catalog(local),
                    network_policy=plan['network_policy'],health=health,allowed_request_ids=allowed)
                print(canonical(dict(event='EPISODE_START',**item)),flush=True)
                with observation.scope():
                    resource_policy().capacity_preview(tasks[item['task_id']],local)
                    locked=NoGoldMathController(solver,root/'controller.jsonl',policy=p.POLICY,tools=runtime).solve(
                        tasks[item['task_id']],episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
                immutable(root/'Locked.json',locked)
                score_pair(item['task_id'],item['repeat'],schedule)
                print(canonical(dict(event='EPISODE_COMPLETE',**item,budget=budget.snapshot())),flush=True)
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,
                error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),
                no_auto_resend=True,all_unfinished_units_retained=True))
            raise
        immutable(p.LIVE/'Completion.json',dict(status='EXECUTION_COMPLETE_SEMANTIC_REVIEW_PENDING',
            episodes=len(schedule),budget=budget.snapshot(),teacher_requests=0,
            acquisition_revision_compilation_model_requests=0,
            preparation_workers=p.read(p.RUN/'Acceptance.json')['real_worker_calls'],
            learning_during_evaluation=False,global_activation=False))
        return p.read(p.LIVE/'Completion.json')


class FixtureConnection(fixtures.FixtureConnection):
    """Only local deterministic old-source responses; no network or live model."""
    def request(self,method,path,body,headers):
        wire=json.loads(body);public=json.loads(wire['messages'][1]['content'])
        slot=4-public['remaining_requests'];catalog=public['catalog']
        new=next(c['primitive_id'] for c in p.cards('R') if c['helper_name']=='count_nonattacking_placements')
        baseline=next(c['operation_id'] for c in catalog if 'count_perfect_matchings_2xn' in c['operation_id'])
        is_r=any(c['operation_id']==new for c in catalog)
        if slot==0:
            action=dict(action='call',operation_id=new,
                arguments=dict(height=8,width=8,pieces=51,leap_lengths=[5,6]))
        elif slot==1 and not is_r:
            action=dict(action='call',operation_id=baseline,arguments=dict(n=2))
        elif slot==1:
            action=dict(action='work',explanation='Old fixed development fixture only.')
        else:
            action=dict(action='answer',answer='68')
        raw=dict(model='deepseek-flash',id='LOCAL_FIXED_SKILL_VALUE_FIXTURE',
            choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
            usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=fixtures.FixtureResponse(canonical(raw).encode())


def acceptance():
    """Two genuine old-fixture calls; no new-panel problem is used for tuning."""
    target=p.RUN/'Acceptance.json'
    if target.exists():
        return p.read(target)
    verify_local_cards()
    root=p.RUN/'preparation'
    if (root/'budget.jsonl').exists():
        raise RuntimeError('PREPARATION_ALREADY_ATTEMPTED: preserve receipts; no automatic rerun')
    source=p.read(p.REPO/'runs/nonattacking_admission_v2_20261127/sources/board_job_1.json')['public_source']
    task=PublicMathTask('old-development-fixture-453',source['problem'])
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,
        protocol_hash=VERSION,max_calls=8,max_tokens=8*36864,max_tools=2,
        max_cost_microusd=1000000,token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=30000,
        tool_milliseconds_upper=15000,wall_seconds=3600)
    clock=RunClock(budget,p.DEADLINE)
    network=p.read(p.REPO/'runs/board_counting_failure_transfer_20261126/Freeze.json')['network_policy']
    evidence=[];systems=[]
    for group in ('B','R'):
        local_root=root/group;local=copy_library(p.cards(group),local_root)
        grant=permission(local,[task.task_id],2,'development_diagnostic',p.RUN.name)
        immutable(local_root/'Permission.json',grant)
        runtime=registered_runtime(local,grant=grant,task_id=task.task_id,folder=local_root,budget=budget)
        solver=actor_runtime.Solver(local_root,budget,clock=clock,expected_catalog=p.catalog(local),
            network_policy=network,connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
        with observation.scope():
            capacity=resource_policy().capacity_preview(task,local)
            locked=NoGoldMathController(solver,local_root/'controller.jsonl',policy=p.POLICY,tools=runtime).solve(
                task,episode_id='engineering/'+group,sequence=len(evidence),resume=True)
        immutable(local_root/'Locked.json',locked)
        verdict=grade_locked(locked,'68')
        immutable(local_root/'Fixture_Score.json',dict(verdict=verdict,fixture=True))
        assert verdict=='PASS'
        wires=[e['payload']['wire'] for e in rows(local_root/'requests.jsonl') if e['kind']=='NO_GOLD_REQUEST']
        bodies=[json.loads(w['messages'][1]['content']) for w in wires]
        assert len(wires)==4 and [b['calls_allowed'] for b in bodies]==[True,True,False,False]
        assert all(b['catalog']==p.catalog(local) for b in bodies)
        assert all(w['model']=='deepseek-flash' and w['thinking']=={'type':'disabled'} and
                   w['reasoning_effort']=='none' and w['max_tokens']==4096 and not w['stream'] for w in wires)
        if group=='B':
            assert bodies[1]['transcript'][0]['feedback']['error']=='UNKNOWN_OPERATION'
            assert bodies[2]['transcript'][1]['feedback']['value']==2
        else:
            assert bodies[1]['transcript'][0]['feedback']['value']==68
        finished=[e for e in rows(local_root/'tools.jsonl') if e['kind']=='FROZEN_CALL_FINISHED']
        assert len(finished)==1 and finished[0]['payload']['worker_status']=='OK'
        assert len([e for e in rows(local_root/'invocation_stages.jsonl') if e['kind']=='RAW_WORKER_RECEIPT'])==1
        systems.append(wires[0]['messages'][0])
        evidence.append(dict(group=group,wire_ref=str(local_root/'requests.jsonl'),
            worker_ref=str(local_root/'tools.jsonl'),observation_ref=str(local_root/'invocation_stages.jsonl'),
            full_schedule_capacity=capacity['capacity'],real_worker_calls=1,
            returned_value=2 if group=='B' else 68,return_in_followup=True,
            B_new_entry_rejected_before_worker=group=='B'))
    assert systems[0]==systems[1] and budget.tool_calls==2
    from failure_evo.math_actor_tools import FrozenOperationRuntime
    import inspect,textwrap
    tree=ast.parse(textwrap.dedent(inspect.getsource(FrozenOperationRuntime._invoke)))
    assert any(isinstance(n,ast.keyword) and n.arg=='timeout' and isinstance(n.value,ast.Constant) and n.value.value==5 for n in ast.walk(tree))
    actual=[e for group in ('B','R') for e in rows(root/group/'requests.jsonl') if e['kind']=='NO_GOLD_REQUEST']
    assert len(actual)==8 and all(e['payload']['origin']=='LOCAL_FAULT_FIXTURE' for e in actual)
    result=dict(passed=True,real_model_requests=0,synthetic_requests=8,real_worker_calls=2,
        preparation_worker_cap=2,fixture_host_scores=2,old_source_fixture_only=True,
        unchanged_algorithms=True,common_system_sha256=fingerprint(systems[0]),
        formal_panel_used_for_fixtures=False,network_socket_created=False,no_secret_read=True,
        actual_worker_timeout_seconds=5,accounting_reservation_seconds=15,
        group_isolation_verified=True,actual_catalog_verified=True,
        semantic_applicability_not_tested_on_formal_tasks=True,checks=evidence,
        modular_skill_math_validation='Prior qualified source/parameter/compiled receipts reused; not retested here')
    immutable(target,result)
    return result


def report():
    """Complete schedule extraction; semantic use is deliberately not inferred."""
    plan=p.verify();schedule,_=validate_schedule(plan)
    baseline={c['primitive_id'] for c in p.cards('B')};records=[]
    for item in schedule:
        root=folder(item)
        row=dict(item,status='NOT_RUN',answer=None,calls=[],semantic_use='NOT_MEASURED')
        request_rows=rows(root/'requests.jsonl')
        if request_rows:
            row['status']='INFRASTRUCTURE_MISSING'
        if (root/'Locked.json').exists():
            locked=p.read(root/'Locked.json');require_lock(locked,root/'controller.jsonl')
            row.update(status='UNVERIFIED',answer=locked['final_answer'],locked_sha256=locked['locked_sha256'])
            if (root/'score.json').exists():
                row['status']=p.read(root/'score.json')['math_verdict']
        tool_rows=rows(root/'tools.jsonl');observations=rows(root/'invocation_stages.jsonl')
        delivered=[e['payload']['wire'] for e in request_rows if e['kind']=='NO_GOLD_REQUEST']
        row['catalog_delivered']=bool(delivered) and all(json.loads(w['messages'][1]['content'])['catalog']==p.catalog(p.cards(item['group'])) for w in delivered)
        row['calls']=tool_rows;row['raw_worker_receipts']=[e for e in observations if e['kind']=='RAW_WORKER_RECEIPT']
        row['public_returns']=[e for e in observations if e['kind']=='PUBLIC_RETURN_PREPARED']
        starts={e['payload']['call_id']:e['payload'] for e in tool_rows if e['kind']=='FROZEN_CALL_STARTED'}
        entered=[e for e in observations if e['kind']=='WORKER_CALL_ENTERED']
        receipts=row['raw_worker_receipts']
        for stream in (entered,receipts):
            assert len({e['payload']['call_id'] for e in stream})==len(stream), 'DUPLICATE_WORKER_OBSERVATION'
            assert all(e['payload']['call_id'] in starts for e in stream), 'WORKER_RECEIPT_WITHOUT_IDENTITY'
        def is_increment(event):
            return starts[event['payload']['call_id']]['operation_id'] not in baseline
        row['worker_call_entries']=len(entered)
        row['complete_worker_receipts']=len(receipts)
        row['new_skill_worker_entries']=sum(is_increment(e) for e in entered)
        row['new_skill_executions']=sum(is_increment(e) for e in receipts)
        row['new_skill_successful_returns']=sum(is_increment(e) and e['payload']['receipt'].get('status')=='OK' for e in receipts)
        row['execution_count_definition']='Complete raw Worker receipts, linked to frozen call identity. Entry without receipt is separately counted; no numerical/semantic correctness inferred.'
        row['completed_worker_calls']=sum(e['kind']=='FROZEN_CALL_FINISHED' for e in tool_rows)
        row['dispatch_seconds']=sum(e['payload'].get('seconds',0) for e in tool_rows if e['kind']=='FROZEN_CALL_FINISHED')
        row['worker_seconds']=sum(e['payload'].get('worker_seconds',0) for e in tool_rows if e['kind']=='FROZEN_CALL_FINISHED')
        row['semantic_use']='PENDING_HOST_REVIEW' if row['public_returns'] else 'NO_RECORDED_DISPATCH'
        raw=[e['payload']['response'] for e in request_rows if e['kind']=='RAW_RESPONSE']
        usage=[trusted_usage(v) for v in raw];known=[v for v in usage if v]
        row['usage']=dict(complete_responses=len(raw),known_usage_responses=len(known),
            unknown_usage_responses=len(raw)-len(known),input_tokens=sum(v['input_tokens'] for v in known),
            output_tokens=sum(v['output_tokens'] for v in known))
        sends=[e['payload']['request_id'] for e in request_rows if e['kind']=='SEND_STARTED']
        assert len(sends)==len(set(sends)), 'DUPLICATE_REQUEST_SEND'
        row['actual_request_attempts']=len(sends)
        row['prepared_requests']=sum(e['kind']=='NO_GOLD_REQUEST' for e in request_rows)
        row['known_usage_peak_price_estimate_usd']=(row['usage']['input_tokens']*plan['budget']['peak_input_usd_per_million']+row['usage']['output_tokens']*plan['budget']['peak_output_usd_per_million'])/1e6
        row['cost_estimate_excludes_unknown_usage_and_preserves_reservation']=True
        row['request_archive_ref']=str(root/'requests.jsonl');row['tools_archive_ref']=str(root/'tools.jsonl')
        row['observation_archive_ref']=str(root/'invocation_stages.jsonl')
        records.append(row)
    pairs=[]
    for task_id in dict.fromkeys(x['task_id'] for x in schedule):
        both={x['group']:x for x in records if x['task_id']==task_id}
        b,r=both['B']['status'],both['R']['status']
        known=b in {'PASS','FAIL'} and r in {'PASS','FAIL'}
        outcome=('BOTH_PASS' if b==r=='PASS' else 'BOTH_FAIL' if b==r=='FAIL' else 'ONLY_R' if r=='PASS' else 'ONLY_B') if known else 'UNVERIFIED_OR_MISSING'
        def bounds(status):return (1,1) if status=='PASS' else (0,0) if status=='FAIL' else (0,1)
        bl,bu=bounds(b);rl,ru=bounds(r)
        pairs.append(dict(task_id=task_id,outcome=outcome,difference_bounds=[rl-bu,ru-bl],
            new_skill_executions=both['R']['new_skill_executions'],
            complete_cost_pair=all(both[g]['usage']['complete_responses']==4 and both[g]['usage']['known_usage_responses']==4 for g in ('B','R'))))
    result=dict(run_id=p.RUN.name,records=records,pairs=pairs,planned_tasks=len(pairs),
        planned_episodes=len(schedule),groups={g:dict(Counter(x['status'] for x in records if x['group']==g)) for g in ('B','R')},
        pair_counts=dict(Counter(x['outcome'] for x in pairs)),
        budget=account(plan).snapshot() if (p.LIVE/'budget.jsonl').exists() else 'NOT_STARTED',
        semantic_review='REQUIRED: applicability, raw argument meaning, numerical result, delivery and final use; no automatic correctness inference from Worker OK.',
        no_new_requests_workers_or_scores=True,no_missing_units_removed=True,
        extraction_utc=dt.datetime.now(dt.timezone.utc).isoformat())
    write_json(p.RUN/'postrun/Result_Snapshot.json',result)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['acceptance','run','report'])
    parser.add_argument('--authorization',type=Path)
    args=parser.parse_args()
    result=run(args.authorization) if args.command=='run' else globals()[args.command]()
    print(canonical(result))
