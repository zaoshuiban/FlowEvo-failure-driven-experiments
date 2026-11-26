"""Thin run-local binding to the already tested B/D/R controller and transport."""
import json
from contextlib import contextmanager
from unittest.mock import patch

import prepare_absorption_transfer as p
import zero_free_transfer_runtime as existing
import frozen_754_runtime as shared
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.contracts import canonical

@contextmanager
def scope():
    with patch.object(existing, 'p', p), patch.object(shared, 'p', p), delivery_scope(p.origin.example()):
        yield

class Solver(existing.Solver):
    def generate_no_gold(self, **kwargs):
        with scope(): return super().generate_no_gold(**kwargs)

def capacity(task, group):
    with scope(): return shared.capacity(task, group)

class FixtureConnection(shared.FixtureConnection):
    def request(self, method, path, body, headers):
        wire=json.loads(body);payload=json.loads(wire['messages'][1]['content'])
        slot=4-payload['remaining_requests'];cat=payload['catalog']
        group='R' if len(cat)==6 else 'D' if 'frozen_skill_knowledge' in payload else 'B'
        old=next(x['operation_id'] for x in cat if 'count_perfect_matchings_2xn' in x['operation_id'])
        new=(payload.get('frozen_skill_knowledge') or {}).get('operation_id')
        args=dict(step_a=3,step_b=7,prob_a_num=2,prob_a_den=3,small_coin_period=5,large_coin_period=10)
        if slot==0: action=dict(action='call',operation_id=old if group=='B' else new,arguments={'n':2} if group=='B' else args)
        elif slot==1 and group=='D': action=dict(action='call',operation_id=old,arguments={'n':2})
        elif slot==1 and group=='R': action=dict(action='call',operation_id=new,arguments={**args,'step_a':0})
        elif slot==1: action=dict(action='work',explanation='Old source fixture only.')
        else: action=dict(action='answer',answer='20/31')
        raw=dict(model='deepseek-flash',id='LOCAL_FIXTURE',choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
                 usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=shared.FixtureResponse(canonical(raw).encode())

def acceptance():
    from failure_evo.persistent_budget import PersistentBudget
    from failure_evo.math_actor_tools import FrozenOperationRuntime
    from failure_evo.math_acquisition import immutable
    from failure_evo.math_scalar_protocol import grade_locked
    from code_math.no_gold import PublicMathTask,NoGoldMathController
    from run_natural_failure_acquisition import copy_library
    from request_time_guard import RunClock
    if (p.RUN/'Acceptance.json').exists(): return p.read(p.RUN/'Acceptance.json')
    p.verify_initial();root=p.RUN/'preparation_importable_entry'
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,protocol_hash='absorption-old-source-bdr-fixture-v1',
        max_calls=12,max_tokens=12*36864,max_tools=4,max_cost_microusd=1000000,token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=60000,tool_milliseconds_upper=15000,wall_seconds=3600)
    clock=RunClock(budget,p.DEADLINE)
    task=PublicMathTask.parse(p.read(p.acquisition.RUN/'Actor_Public_Tasks.json')[0])
    rows=[];knowledge=[]
    for group in ('B','D','R'):
        f=root/group;cs=copy_library(p.cards(group),f)
        grant=p.origin.p.prior.permission(cs,[task.task_id],2,'development_diagnostic',p.RUN.name)
        tool=FrozenOperationRuntime(cs,permission=grant,run_id=p.RUN.name,task_id=task.task_id,
            backend=p.origin.p.prior.old.backend(),journal=f/'tools.jsonl',budget=budget)
        solver=Solver(f,budget,group=group,clock=clock,network_policy=p.read(p.acquisition.RUN/'Freeze.json')['network_policy'],
            connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
        with scope():
            lock=NoGoldMathController(solver,f/'controller.jsonl',policy=p.POLICY,tools=tool).solve(task,episode_id='engineering/'+group,sequence=len(rows),resume=True)
        immutable(f/'Locked.json',lock)
        verdict=grade_locked(lock,'20/31');immutable(f/'Fixture_Score.json',dict(verdict=verdict,fixture=True))
        assert verdict=='PASS'
        wires=[x['payload']['wire'] for x in p.origin.c.rows(f/'requests.jsonl') if x['kind']=='NO_GOLD_REQUEST']
        bodies=[json.loads(w['messages'][1]['content']) for w in wires]
        assert len(wires)==4 and all(b['catalog']==p.catalog(group) for b in bodies)
        assert [b['calls_allowed'] for b in bodies]==[True,True,False,False]
        if group=='D':
            assert bodies[1]['transcript'][0]['feedback']['error']=='UNKNOWN_OPERATION'
            assert bodies[2]['transcript'][1]['feedback']['value']==2
        if group=='R':
            assert bodies[1]['transcript'][0]['feedback']['value']=='20/31'
            assert bodies[2]['transcript'][1]['feedback']['status']!='OK'
        if group in {'D','R'}: knowledge.append([b['frozen_skill_knowledge'] for b in bodies])
        rows.append(dict(group=group,actual_wire_ref=str(f/'requests.jsonl'),capacity=capacity(task,group),
            transcript=lock['public_transcript']))
    assert knowledge[0]==knowledge[1] and budget.tool_calls<=4
    logs=[x for g in ('B','D','R') for x in p.origin.c.rows(root/g/'tools.jsonl') if x['kind']=='FROZEN_CALL_FINISHED']
    assert len(logs)==budget.tool_calls
    prior=p.RUN/'preparation/budget.jsonl'
    if prior.exists():
        prior_rows=p.origin.c.rows(prior)
        assert not any(x['kind'] in {'SEND_STARTED','TOOL_RESERVED'} for x in prior_rows)
        assert any(x['kind']=='NOT_SENT' and x['payload']['reason']=='STARTING_EXECUTOR' for x in prior_rows)
        immutable(p.RUN/'Fixture_Invocation_Audit.json',dict(
            prior_ref=str(prior),prior_status='NOT_SENT_STARTING_EXECUTOR',prior_real_workers=0,prior_real_model_requests=0,
            reason='Initial local fixture was invoked via stdin, which Python spawn cannot re-import. Switched invocation to the existing file-based CLI; no transport, prompt, candidate or scoring change.',
            old_records_preserved=True,new_fixture_root=str(root),prior_synthetic_reservations=1))
    result=dict(passed=True,checks=rows,real_model_requests=0,synthetic_requests=12,real_worker_calls=budget.tool_calls,
        fixture_root=str(root),prior_unsent_fixture_reservations=1 if prior.exists() else 0,
        preparation_worker_cap=4,fixture_host_scores=3,D_R_substantive_knowledge_identical=True,
        D_unregistered_no_simulated_return=True,R_frozen_guard_observed=True,
        only_old_source_fixtures=True,no_new_panel_tuning=True,worker_receipts=logs)
    immutable(p.RUN/'Acceptance.json',result)
    return result
