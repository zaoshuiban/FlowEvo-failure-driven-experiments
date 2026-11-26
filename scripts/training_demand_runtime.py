"""One shared reminder; original parser, replay, Worker and transport unchanged."""
from contextlib import contextmanager
import json
from unittest.mock import patch

import prepare_training_demand_transfer as p
import frozen_754_runtime as fixtures
from failure_evo import math_bounded_protocol as protocol
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.deadline_solver import DeadlineSolver
from failure_evo.contracts import canonical,fingerprint
from request_time_guard import RunClock,before_actor,actor_transport_guard

VERSION='natural-demand-shared-reminder-v1'
REMINDER=(' Before calling, check the problem conditions against the tool assumptions; after receiving a return, '
          'confirm the quantity it represents and complete the remaining parts of the problem before submitting the final answer.')
NEW_ENTRY_WIRE_CAP=2048

@contextmanager
def scope():
    with delivery_scope(p.example()):
        with patch.object(protocol,'SYSTEM',protocol.SYSTEM+REMINDER):yield

def capacity(task,cards):
    with scope():return protocol.capacity_check(task,p.catalog(cards))

class Solver(DeadlineSolver):
    def __init__(self,*args,clock,expected_catalog,**kwargs):
        super().__init__(*args,**kwargs);self.clock=clock;self.expected_catalog=expected_catalog
    def generate_no_gold(self,*,messages,policy,request_id):
        if json.loads(messages[1]['content'])['catalog']!=self.expected_catalog:
            raise ValueError('GROUP_CATALOG_DRIFT')
        before_actor(self,request_id,self.clock)
        with scope(),actor_transport_guard(self.clock):
            return super().generate_no_gold(messages=messages,policy=policy,request_id=request_id)

class FixtureConnection(fixtures.FixtureConnection):
    def request(self,method,path,body,headers):
        wire=json.loads(body);public=json.loads(wire['messages'][1]['content'])
        slot=4-public['remaining_requests'];cat=public['catalog']
        old=next(x['operation_id'] for x in cat if 'count_perfect_matchings_2xn' in x['operation_id'])
        new_id=p.read(p.closed.RUN/'Increment/Cards.json')[0]['primitive_id']
        if slot==0:action=dict(action='call',operation_id=new_id,arguments=dict(step_a=3,step_b=7,prob_a_num=2,prob_a_den=3,small_coin_period=5,large_coin_period=10))
        elif slot==1:action=dict(action='call',operation_id=old,arguments={'n':2})
        else:action=dict(action='answer',answer='20/31')
        raw=dict(model='deepseek-flash',id='LOCAL_OLD_FIXTURE',choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
                 usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=fixtures.FixtureResponse(canonical(raw).encode())

def acceptance():
    from failure_evo.persistent_budget import PersistentBudget
    from failure_evo.math_actor_tools import FrozenOperationRuntime
    from failure_evo.math_acquisition import immutable
    from failure_evo.math_scalar_protocol import grade_locked
    from code_math.no_gold import PublicMathTask,NoGoldMathController
    from run_natural_failure_acquisition import copy_library
    if (p.RUN/'Acceptance.json').exists():return p.read(p.RUN/'Acceptance.json')
    p.verify_initial();root=p.RUN/'preparation'
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,protocol_hash=VERSION,
        max_calls=8,max_tokens=8*36864,max_tools=4,max_cost_microusd=1000000,token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=60000,tool_milliseconds_upper=15000,wall_seconds=3600)
    clock=RunClock(budget,p.DEADLINE)
    task=PublicMathTask.parse(next(x for x in p.read(p.ancestor.RUN/'Actor_Public_Tasks.json') if x['task_id']=='omni-row-2363'))
    rows=[];systems=[]
    for group in ('B','R'):
        # Old qualified artifact is only a registration fixture, not this run's increment.
        cards=p.base()+(p.read(p.closed.RUN/'Increment/Cards.json') if group=='R' else [])
        folder=root/group;cs=copy_library(cards,folder)
        grant=p.p.prior.permission(cs,[task.task_id],2,'development_diagnostic',p.RUN.name)
        worker=FrozenOperationRuntime(cs,permission=grant,run_id=p.RUN.name,task_id=task.task_id,
            backend=p.p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
        solver=Solver(folder,budget,clock=clock,expected_catalog=p.catalog(cs),
            network_policy=p.read(p.closed.RUN/'Freeze.json')['network_policy'],
            connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
        with scope():
            lock=NoGoldMathController(solver,folder/'controller.jsonl',policy=p.POLICY,tools=worker).solve(
                task,episode_id='engineering/'+group,sequence=len(rows),resume=True)
        immutable(folder/'Locked.json',lock);assert grade_locked(lock,'20/31')=='PASS'
        wires=[x['payload']['wire'] for x in p.c.rows(folder/'requests.jsonl') if x['kind']=='NO_GOLD_REQUEST']
        bodies=[json.loads(w['messages'][1]['content']) for w in wires]
        assert len(wires)==4 and [b['calls_allowed'] for b in bodies]==[True,True,False,False]
        assert all(b['catalog']==p.catalog(cs) for b in bodies)
        first=bodies[1]['transcript'][0]['feedback']
        assert first['error']=='UNKNOWN_OPERATION' if group=='B' else first['value']=='20/31'
        assert bodies[2]['transcript'][1]['feedback']['value']==2
        systems.append(wires[0]['messages'][0]['content'])
        rows.append(dict(group=group,wire_ref=str(folder/'requests.jsonl'),capacity=capacity(task,cs),
            first_call=first,subsequent_actual_worker_return=2,final_answer='20/31'))
    assert systems[0]==systems[1] and systems[0].endswith(REMINDER) and budget.tool_calls==3
    immutable(p.RUN/'Acceptance.json',dict(passed=True,old_fixture_only=True,checks=rows,
        real_model_requests=0,synthetic_requests=8,real_worker_calls=3,preparation_worker_cap=4,
        fixture_scores=2,group_isolation_verified=True,shared_prompt_sha256=fingerprint(systems[0]),
        old_absorption_fixture_not_in_evaluation_package=True,transport_unchanged=True))
    return p.read(p.RUN/'Acceptance.json')
