"""Two-stage fixed-skill evaluation with one shared solving workflow.

No acquisition entry, no automatic resend, no post-development prompt choice.
All mathematical scoring occurs only after each B1/R1 pair is locked.
"""
import argparse
import ast
from contextlib import contextmanager
import fcntl
import inspect
import json
from pathlib import Path
import textwrap
import time
import tempfile

import prepare_shared_workflow_value as p
import shared_skill_workflow as workflow
import artifact_transfer_v2_support as infrastructure
import demand_aligned_observation as observation
import frozen_754_runtime as fixtures
from prepare_natural_failure_acquisition import permission
from run_natural_failure_acquisition import copy_library
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop
from request_time_guard import RunClock, NotSentTimeBudget

VERSION='shared-workflow-fixed-skill-br-two-stage-v1'
STAGES=('development','evaluation')
STAGE_LIMITS={
    'development':dict(tasks=12,episodes=24,actor_requests=96,formal_worker_cap=48),
    'evaluation':dict(tasks=24,episodes=48,actor_requests=192,formal_worker_cap=96),
}


def rows(path):
    path=Path(path)
    if not path.exists():return []
    raw=path.read_bytes()
    if raw and not raw.endswith(b'\n'):raise ValueError('PARTIAL_JOURNAL')
    return [json.loads(line) for line in raw.splitlines() if line.strip()]


def verify_local_identity():
    assert p.read(p.RUN/'Shared_Workflow.json')==workflow.manifest()
    base=p.cards('B1');enhanced=p.cards('R1')
    assert len(base)==5 and len(enhanced)==7
    assert enhanced[:len(base)]==base
    for group in ('B1','R1'):
        cards=p.cards(group)
        for card in cards:
            if p.sha(card['code_path'])!=card['source_sha256']:
                raise ValueError('FROZEN_MODULE_DRIFT')
        if p.resourcepolicy().catalog(cards)!=p.catalog(cards):
            raise ValueError('FROZEN_CATALOG_DRIFT')
    return dict(passed=True,baseline_count=5,enhanced_count=7,
        workflow_sha256=workflow.manifest()['workflow_sha256'])


def folder(item):
    return p.LIVE/item['stage']/'episodes'/item['task_id']/f'repeat_{item["repeat"]}'/item['group']


def validate_schedule(plan):
    schedule=p.read(p.RUN/'Schedule.json')
    assert len(schedule)==72==plan['budget']['episodes']
    assert plan['budget']['actor_requests']==288 and plan['budget']['formal_worker_cap']==144
    assert plan['budget']['wall_seconds']==28800 and plan['budget']['max_cost_microusd']==14000000
    assert [x['sequence'] for x in schedule]==list(range(len(schedule)))
    assert len({x['episode_id'] for x in schedule})==len(schedule)
    assert [x['stage'] for x in schedule]==['development']*24+['evaluation']*48
    tasks={}
    for stage in STAGES:
        limits=STAGE_LIMITS[stage]
        assert all(plan['budget']['stage_budgets'][stage][k]==v for k,v in limits.items())
        public=p.read(p.RUN/stage/'Public_Tasks.json')
        ids=[x['task_id'] for x in public]
        assert len(ids)==len(set(ids))==limits['tasks']
        part=[x for x in schedule if x['stage']==stage]
        assert len(part)==limits['episodes']
        for task_id in ids:
            pair=[x for x in part if x['task_id']==task_id]
            assert len(pair)==2 and {x['group'] for x in pair}=={'B1','R1'}
            assert all(x['repeat']==0 and x['episode_id']==f'{p.RUN.name}/{stage}/{task_id}/r0/{x["group"]}' for x in pair)
        for group in ('B1','R1'):
            grant=p.read(p.RUN/'permissions'/stage/f'{group}.json')
            assert set(grant['task_ids'])==set(ids) and grant['run_id']==p.RUN.name
            expected_scope='development_diagnostic' if stage=='development' else 'fixed_library_evaluation'
            assert grant['scope']==expected_scope and grant['max_calls']==2
            assert set(grant['allowed'])=={c['primitive_id'] for c in p.cards(group)}
        tasks[stage]={x['task_id']:PublicMathTask.parse(x) for x in public}
    assert set(tasks['development']).isdisjoint(tasks['evaluation'])
    return schedule,tasks


def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests'],max_tokens=b['actor_requests']*36864,
        max_tools=b['formal_worker_cap'],max_cost_microusd=b['max_cost_microusd'],
        token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=b['formal_worker_cap']*15000,tool_milliseconds_upper=15000,
        wall_seconds=b['wall_seconds'])


class StageBudget:
    """Enforce fixed per-stage caps over the same persistent global ledger.

    The global journal remains the only monetary, time, and request ledger.
    These checks cannot turn unused development requests into evaluation calls.
    """
    def __init__(self,budget,stage,limits):
        self.budget=budget;self.stage=stage;self.limits=limits
        self.prefix=f'{p.RUN.name}/{stage}/'

    def __getattr__(self,name):return getattr(self.budget,name)

    def stage_snapshot(self):
        # The existing locked reader validates its hash chain. No new ledger is opened.
        with self.budget._locked() as journal:
            states=PersistentBudget._state(journal)[0]
        selected=[v for k,v in states.items() if k.startswith(self.prefix) and v['status']!='not_sent']
        return dict(stage=self.stage,actor_requests=sum(v['kind']=='model' for v in selected),
            worker_calls=sum(v['kind']=='tool' for v in selected),limits=self.limits)

    def check_new(self,request_id,kind):
        if not isinstance(request_id,str) or not request_id.startswith(self.prefix):
            raise PermissionError('REQUEST_OUTSIDE_STAGE_IDENTITY')
        if self.budget.request_state(request_id) is not None:
            raise PilotStop('EXISTING_STAGE_REQUEST_NO_RESEND')
        state=self.stage_snapshot()
        current=state['actor_requests'] if kind=='model' else state['worker_calls']
        cap=self.limits['actor_requests'] if kind=='model' else self.limits['formal_worker_cap']
        if current>=cap:raise PilotStop('FIXED_STAGE_REQUEST_OR_WORKER_CAP')

    def reserve_network(self,*args,**kwargs):
        self.check_new(kwargs['request_id'],'model')
        return self.budget.reserve_network(*args,**kwargs)

    def tool(self,**kwargs):
        self.check_new(kwargs['request_id'],'tool')
        return self.budget.tool(**kwargs)


def registered_runtime(cards,*,grant,task_id,root,budget):
    expected=p.resourcepolicy().catalog(cards)
    runtime=observation.ObservedRuntime(cards,permission=grant,run_id=p.RUN.name,task_id=task_id,
        backend=infrastructure.backend(),journal=root/'tools.jsonl',
        observation_journal=root/'invocation_stages.jsonl',budget=budget)
    if runtime.catalog!=expected:raise ValueError('REGISTERED_CATALOG_DRIFT')
    immutable(root/'Catalog_Registration.json',dict(catalog=runtime.catalog,
        permission_sha256=fingerprint(grant),
        capacity=[p.resourcepolicy().check_entry(x,layer='registered_runtime_catalog',raise_on_failure=True)
            for x in runtime.catalog]))
    return runtime


def score_pair(item,schedule):
    pair=[x for x in schedule if x['stage']==item['stage'] and x['task_id']==item['task_id'] and x['repeat']==item['repeat']]
    assert len(pair)==2 and {x['group'] for x in pair}=={'B1','R1'}
    if not all((folder(x)/'Locked.json').exists() for x in pair):return
    reference=p.read(p.RUN/item['stage']/'private/Scoring.json')[item['task_id']]
    locks={x['group']:p.read(folder(x)/'Locked.json') for x in pair}
    for x in pair:
        root=folder(x);lock=locks[x['group']]
        require_lock(lock,root/'controller.jsonl')
        if (root/'score.json').exists():continue
        began=time.monotonic()
        verdict=grade_locked(lock,reference['gold_answer'])
        immutable(root/'score.json',dict(stage=x['stage'],task_id=x['task_id'],group=x['group'],repeat=x['repeat'],
            math_verdict=verdict,scorer_version=SCORER_VERSION,reference_sha256=fingerprint(reference),
            locked_sha256=lock['locked_sha256'],paired_locks={g:v['locked_sha256'] for g,v in locks.items()},
            host_seconds=time.monotonic()-began,private_feedback_to_actor=False))


def development_gate(schedule,budget,identity):
    """Protocol/completion/infrastructure gate; never read an answer or a score.

    No accuracy, tool-use count, return value or other mathematical outcome
    determines whether the already frozen evaluation panel proceeds.
    """
    p.verify()
    if budget.blocking_requests():raise PilotStop('DEVELOPMENT_UNKNOWN_OR_PENDING')
    part=[x for x in schedule if x['stage']=='development']
    receipts=[]
    for item in part:
        root=folder(item);lock=p.read(root/'Locked.json')
        require_lock(lock,root/'controller.jsonl')
        assert lock['episode_id']==item['episode_id'] and lock['model_calls']==4
        events=rows(root/'requests.jsonl')
        expected={item['episode_id']+f'/s{i}' for i in range(4)}
        wires={x['payload']['request_id']:x['payload']['wire'] for x in events if x['kind']=='NO_GOLD_REQUEST'}
        sends=[x['payload']['request_id'] for x in events if x['kind']=='SEND_STARTED']
        raw=[x['payload']['request_id'] for x in events if x['kind']=='RAW_RESPONSE']
        assert set(wires)==expected and len(sends)==len(raw)==4 and set(sends)==set(raw)==expected
        for request_id,wire in wires.items():
            body=workflow.check_messages(wire['messages'],identity)
            assert body['catalog']==p.catalog(p.cards(item['group']))
            assert wire['model']=='deepseek-flash' and wire['max_tokens']==4096
            assert wire['thinking']=={'type':'disabled'} and wire['reasoning_effort']=='none' and wire['stream'] is False
            assert body['remaining_requests']==4-int(request_id.rsplit('/s',1)[1])
        receipts.append(dict(episode_id=item['episode_id'],locked_sha256=lock['locked_sha256'],
            complete_request_ids=sorted(expected),request_archive_sha256=p.sha(root/'requests.jsonl')))
    result=dict(passed=True,stage='development',episodes=len(part),complete_actor_responses=4*len(part),
        protocol_and_completion_verified=True,no_unknown_or_pending=True,
        mathematics_or_call_rate_used_for_decision=False,score_files_read=False,
        no_prompt_or_task_selection_after_outcomes=True,workflow_sha256=identity['workflow_sha256'],
        evidence=receipts)
    target=p.LIVE/'Development_Protocol_Gate.json'
    if target.exists():
        if p.read(target)!=result:raise ValueError('DEVELOPMENT_GATE_IDENTITY_DRIFT')
    else:immutable(target,result)
    return result


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization);verify_local_identity()
    schedule,tasks=validate_schedule(plan);identity=p.read(p.RUN/'Shared_Workflow.json')
    p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lockfile:
        fcntl.flock(lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,p.DEADLINE)
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if clock.remaining()<=0:raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')
        current=None;gated=False
        try:
            for item in schedule:
                current=item;p.verify();health()
                if item['stage']=='evaluation' and not gated:
                    development_gate(schedule,budget,identity);gated=True
                root=folder(item)
                if (root/'Locked.json').exists():
                    score_pair(item,schedule);continue
                local=copy_library(p.cards(item['group']),root)
                stage_budget=StageBudget(budget,item['stage'],plan['budget']['stage_budgets'][item['stage']])
                grant=p.read(p.RUN/'permissions'/item['stage']/f'{item["group"]}.json')
                runtime=registered_runtime(local,grant=grant,task_id=item['task_id'],root=root,budget=stage_budget)
                allowed={x['episode_id']+f'/s{i}' for x in schedule if x['stage']==item['stage'] for i in range(4)}
                solver=workflow.Solver(root,stage_budget,clock=clock,expected_catalog=p.catalog(local),
                    workflow_identity=identity,network_policy=plan['network_policy'],health=health,
                    allowed_request_ids=allowed)
                print(canonical(dict(event='EPISODE_START',**item)),flush=True)
                with workflow.scope():
                    p.resourcepolicy().capacity_preview(tasks[item['stage']][item['task_id']],local)
                    locked=NoGoldMathController(solver,root/'controller.jsonl',policy=p.POLICY,tools=runtime).solve(
                        tasks[item['stage']][item['task_id']],episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
                immutable(root/'Locked.json',locked);score_pair(item,schedule)
                print(canonical(dict(event='EPISODE_COMPLETE',**item,budget=budget.snapshot(),stage_budget=stage_budget.stage_snapshot())),flush=True)
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,
                error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),
                no_auto_resend=True,all_unfinished_units_retained=True,clock_not_reset=True))
            raise
        immutable(p.LIVE/'Completion.json',dict(status='EXECUTION_COMPLETE_SEMANTIC_REVIEW_PENDING',
            episodes=len(schedule),budget=budget.snapshot(),
            stages={s:StageBudget(budget,s,plan['budget']['stage_budgets'][s]).stage_snapshot() for s in STAGES},
            teacher_requests=0,acquisition_revision_compilation_model_requests=0,
            preparation_workers=p.read(p.RUN/'Acceptance.json')['real_worker_calls'],
            learning_during_evaluation=False,global_activation=False,
            development_results_used_to_modify_design=False))
        return p.read(p.LIVE/'Completion.json')


class FixtureConnection(fixtures.FixtureConnection):
    def request(self,method,path,body,headers):
        wire=json.loads(body);public=json.loads(wire['messages'][1]['content'])
        workflow.check_messages(wire['messages'],p.read(p.RUN/'Shared_Workflow.json'))
        slot=4-public['remaining_requests'];catalog=public['catalog']
        new=next(c['primitive_id'] for c in p.cards('R1') if c['helper_name']=='count_nonattacking_placements')
        mod=next(c['primitive_id'] for c in p.cards('R1') if c['helper_name']=='mod_rem_expectation')
        if slot==0:action=dict(action='call',operation_id=new,arguments=dict(height=8,width=8,pieces=51,leap_lengths=[5,6]))
        elif slot==1:action=dict(action='call',operation_id=mod,
            arguments=dict(weights=[1,2,4,8,16,32],upper=100,modulus=64))
        else:action=dict(action='answer',answer='68')
        raw=dict(model='deepseek-flash',id='LOCAL_SHARED_WORKFLOW_FIXTURE',
            choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
            usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=fixtures.FixtureResponse(canonical(raw).encode())


def offline_controller_checks():
    """Pure controller fixtures; no connection, Worker, gold or grade function."""
    identity=p.read(p.RUN/'Shared_Workflow.json')
    work=dict(action='work',explanation='Local protocol fixture; not a task solution.')
    call=dict(action='call',operation_id='unregistered-local-fixture',arguments={})
    cases=[
        ('late_third_slot_call',[work,work,call,dict(action='answer',answer='68')],'68',2),
        ('late_final_slot_call',[work,work,dict(action='answer',answer='7'),call],None,3),
        ('submission_not_explanation',[work,work,dict(action='answer',answer='7',explanation='The computed number is 8.'),dict(action='answer',answer='9')],'9',None),
    ]
    result=[]
    with tempfile.TemporaryDirectory(prefix='shared-workflow-local-controller-') as temporary:
        for name,actions,expected,invalid_slot in cases:
            class Client:
                def __init__(self):self.index=0;self.messages=[]
                def generate_no_gold(self,*,messages,policy,request_id):
                    workflow.check_messages(messages,identity)
                    self.messages.append(messages)
                    text=canonical(actions[self.index]);self.index+=1
                    return dict(text=text,usage=dict(prompt_tokens=0,completion_tokens=0,total_tokens=0),
                        origin='LOCAL_CONTROLLER_FIXTURE',model='NONE',finish_reason='stop',reasoning_tokens=0)
            client=Client()
            with workflow.scope():
                locked=NoGoldMathController(client,Path(temporary)/(name+'.jsonl'),policy=p.POLICY,tools=None).solve(
                    PublicMathTask('old-local-interface-fixture','Old local syntax fixture; no new mathematical task.'),
                    episode_id='local-controller/'+name,sequence=len(result))
            assert client.index==locked['model_calls']==4 and locked['final_answer']==expected
            assert not locked['operator_events']
            if invalid_slot is not None:
                assert locked['public_transcript'][invalid_slot]['feedback']['status']=='FORMAT_ERROR'
            result.append(dict(case=name,passed=True,local_client_messages=4,final_answer=locked['final_answer'],
                no_extra_rounds=True,no_worker_dispatch=True))
    return dict(passed=True,cases=result,local_controller_messages=12,network_requests=0,worker_calls=0,
        scoring_calls=0,first_slot_work_allowed_not_required=True,late_calls_rejected_without_extra_rounds=True,
        host_does_not_choose_answer_from_explanation=True)


def offline_stage_budget_checks():
    """Local fake ledger only; a reservation in this fixture is not a dispatch."""
    class Ledger:
        def __init__(self,stage=None,kind=None,count=0):
            self.rows=[];self.delegations=[]
            for index in range(count):self.add(f'{p.RUN.name}/{stage}/fixture/{kind}{index}',kind)
        def add(self,key,kind):
            self.rows.append(dict(kind='RESERVED',payload=dict(request_id=key,kind=kind)))
        @contextmanager
        def _locked(self):yield self.rows
        def request_state(self,key):return PersistentBudget._state(self.rows)[0].get(key)
        def reserve_network(self,*args,**kwargs):
            key=kwargs['request_id'];self.delegations.append(('model',key));self.add(key,'model');return key
        def tool(self,**kwargs):
            key=kwargs['request_id'];self.delegations.append(('tool',key));self.add(key,'tool');return key
    checks=[]
    for stage,kind,cap in [('development','model',96),('development','tool',48),
                           ('evaluation','model',192),('evaluation','tool',96)]:
        ledger=Ledger(stage,kind,cap);view=StageBudget(ledger,stage,STAGE_LIMITS[stage])
        key=f'{p.RUN.name}/{stage}/fixture/extra'
        try:
            view.reserve_network(0,0,request_id=key) if kind=='model' else view.tool(request_id=key)
        except PilotStop as exc:assert str(exc)=='FIXED_STAGE_REQUEST_OR_WORKER_CAP'
        else:raise AssertionError('STAGE_LIMIT_NOT_ENFORCED')
        assert not ledger.delegations
        checks.append(dict(case=f'{stage}_{kind}_cap_no_borrow',passed=True,cap=cap))
    ledger=Ledger();view=StageBudget(ledger,'development',STAGE_LIMITS['development'])
    try:view.reserve_network(0,0,request_id=f'{p.RUN.name}/evaluation/fixture/wrong')
    except PermissionError:pass
    else:raise AssertionError('STAGE_PREFIX_NOT_ENFORCED')
    assert not ledger.delegations
    checks.append(dict(case='wrong_stage_prefix',passed=True))
    key=f'{p.RUN.name}/development/fixture/existing';ledger.add(key,'model')
    try:view.reserve_network(0,0,request_id=key)
    except PilotStop as exc:assert str(exc)=='EXISTING_STAGE_REQUEST_NO_RESEND'
    else:raise AssertionError('EXISTING_ID_NOT_REJECTED')
    assert not ledger.delegations
    checks.append(dict(case='existing_request_identity_no_resend',passed=True))
    ledger=Ledger('development','model',96)
    view=StageBudget(ledger,'evaluation',STAGE_LIMITS['evaluation'])
    key=f'{p.RUN.name}/evaluation/fixture/allowed'
    assert view.reserve_network(0,0,request_id=key)==key
    assert view.stage_snapshot()['actor_requests']==1 and len(ledger.delegations)==1
    checks.append(dict(case='evaluation_own_budget_available_after_development',passed=True))
    return dict(passed=True,checks=checks,fake_ledger_only=True,real_model_requests=0,
        real_worker_calls=0,formal_budget_reservations=0)


def acceptance():
    """Exactly two old-fixture Worker calls; no new task, API or model."""
    target=p.RUN/'Acceptance.json'
    if target.exists():return p.read(target)
    verify_local_identity();root=p.RUN/'preparation'
    if (root/'budget.jsonl').exists():
        raise RuntimeError('PREPARATION_ALREADY_ATTEMPTED_NO_AUTOMATIC_RERUN')
    pure_checks=offline_controller_checks()
    immutable(root/'Offline_Controller_Checks.json',pure_checks)
    stage_checks=offline_stage_budget_checks()
    immutable(root/'Offline_Stage_Budget_Checks.json',stage_checks)
    source=p.read(p.REPO/'runs/nonattacking_admission_v2_20261127/sources/board_job_1.json')['public_source']
    task=PublicMathTask('old-development-fixture-453',source['problem'])
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,protocol_hash=VERSION,
        max_calls=8,max_tokens=8*36864,max_tools=2,max_cost_microusd=1000000,
        token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=30000,tool_milliseconds_upper=15000,wall_seconds=3600)
    clock=RunClock(budget,p.DEADLINE);identity=p.read(p.RUN/'Shared_Workflow.json')
    network=p.read(p.REPO/'runs/board_counting_failure_transfer_20261126/Freeze.json')['network_policy']
    evidence=[];systems=[]
    for group in ('B1','R1'):
        local_root=root/group;local=copy_library(p.cards(group),local_root)
        grant=permission(local,[task.task_id],2,'development_diagnostic',p.RUN.name)
        immutable(local_root/'Permission.json',grant)
        runtime=registered_runtime(local,grant=grant,task_id=task.task_id,root=local_root,budget=budget)
        solver=workflow.Solver(local_root,budget,clock=clock,expected_catalog=p.catalog(local),
            workflow_identity=identity,network_policy=network,
            connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
        with workflow.scope():
            capacity=p.resourcepolicy().capacity_preview(task,local)
            locked=NoGoldMathController(solver,local_root/'controller.jsonl',policy=p.POLICY,tools=runtime).solve(
                task,episode_id='engineering/'+group,sequence=len(evidence),resume=True)
        immutable(local_root/'Locked.json',locked)
        verdict=grade_locked(locked,'68')
        immutable(local_root/'Fixture_Score.json',dict(verdict=verdict,fixture=True))
        assert verdict=='PASS'
        request_events=rows(local_root/'requests.jsonl')
        wires=[e['payload']['wire'] for e in request_events if e['kind']=='NO_GOLD_REQUEST']
        bodies=[workflow.check_messages(w['messages'],identity) for w in wires]
        assert len(wires)==4 and [b['calls_allowed'] for b in bodies]==[True,True,False,False]
        assert all(b['catalog']==p.catalog(local) for b in bodies)
        assert all(w['model']=='deepseek-flash' and w['thinking']=={'type':'disabled'} and
            w['reasoning_effort']=='none' and w['max_tokens']==4096 and not w['stream'] for w in wires)
        if group=='B1':
            assert bodies[1]['transcript'][0]['feedback']['error']=='UNKNOWN_OPERATION'
            assert bodies[2]['transcript'][1]['feedback']['error']=='UNKNOWN_OPERATION'
        else:
            assert bodies[1]['transcript'][0]['feedback']['value']==68
            assert bodies[2]['transcript'][1]['feedback']['value']=='63/2'
        finished=[e for e in rows(local_root/'tools.jsonl') if e['kind']=='FROZEN_CALL_FINISHED']
        entered=[e for e in rows(local_root/'invocation_stages.jsonl') if e['kind']=='WORKER_CALL_ENTERED']
        raw=[e for e in rows(local_root/'invocation_stages.jsonl') if e['kind']=='RAW_WORKER_RECEIPT']
        expected_calls=0 if group=='B1' else 2
        assert len(finished)==len(entered)==len(raw)==expected_calls
        assert all(e['payload']['worker_status']=='OK' for e in finished)
        assert all(e['payload']['origin']=='LOCAL_FAULT_FIXTURE' for e in request_events if e['kind']=='NO_GOLD_REQUEST')
        systems.append(wires[0]['messages'][0])
        evidence.append(dict(group=group,wire_ref=str(local_root/'requests.jsonl'),wire_sha256=p.sha(local_root/'requests.jsonl'),
            worker_ref=str(local_root/'tools.jsonl'),observation_ref=str(local_root/'invocation_stages.jsonl'),
            full_schedule_capacity=capacity['capacity'],real_worker_calls=expected_calls,
            returned_values=[] if group=='B1' else [68,'63/2'],return_in_followup=group=='R1',
            B1_both_new_entries_rejected_before_worker=group=='B1',actual_workflow_identity_verified=True,
            second_unrelated_call_is_registration_fixture_not_problem_solving=True))
    assert systems[0]==systems[1] and budget.tool_calls==2
    tree=ast.parse(textwrap.dedent(inspect.getsource(FrozenOperationRuntime._invoke)))
    assert any(isinstance(n,ast.keyword) and n.arg=='timeout' and isinstance(n.value,ast.Constant) and n.value.value==5 for n in ast.walk(tree))
    result=dict(passed=True,real_model_requests=0,synthetic_requests=8,real_worker_calls=2,
        preparation_worker_cap=2,fixture_host_scores=2,old_source_fixture_only=True,
        pure_controller_checks=pure_checks,consecutive_first_two_slot_calls_verified=True,
        independent_stage_budget_checks=stage_checks,
        common_tool_prior_receipt_ref=str(p.REPO/'runs/fixed_skill_value_20261127/preparation/B/tools.jsonl'),
        common_tool_prior_receipt_sha256=p.sha(p.REPO/'runs/fixed_skill_value_20261127/preparation/B/tools.jsonl'),
        new_evaluation_tasks_used_for_tuning=False,unchanged_algorithms=True,
        workflow_sha256=identity['workflow_sha256'],system_sha256=identity['system_sha256'],
        actual_wire_workflow_verified=True,first_two_slots_allow_call=True,
        no_preliminary_work_only_slot=True,no_new_schema_fields=True,
        network_socket_created=False,no_secret_read=True,
        actual_worker_timeout_seconds=5,accounting_reservation_seconds=15,
        group_isolation_verified=True,actual_catalog_verified=True,checks=evidence)
    immutable(target,result);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['acceptance','run'])
    parser.add_argument('--authorization',type=Path)
    args=parser.parse_args()
    print(canonical(run(args.authorization) if args.command=='run' else acceptance()))
