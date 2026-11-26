"""Reuse fixed B/D/R projection, refined delivery and existing Worker."""
from contextlib import contextmanager
from unittest.mock import patch
import json

import prepare_zero_free_transfer as p
import frozen_754_runtime as shared
from request_time_guard import RunClock,before_actor,actor_transport_guard
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.contracts import canonical

@contextmanager
def scope():
    with patch.object(shared,'p',p),delivery_scope(p.origin.example()):yield

def capacity(task,group):
    with scope():return shared.capacity(task,group)

class Solver(shared.KnowledgeSolver):
    def __init__(self,*args,clock,**kwargs):
        super().__init__(*args,**kwargs);self.run_clock=clock
    def generate_no_gold(self,*,messages,policy,request_id):
        before_actor(self,request_id,self.run_clock)
        with scope(),actor_transport_guard(self.run_clock):
            return super().generate_no_gold(messages=messages,policy=policy,request_id=request_id)

class FixtureConnection(shared.FixtureConnection):
    def request(self,method,path,body,headers):
        wire=json.loads(body);payload=json.loads(wire['messages'][1]['content'])
        slot=4-payload['remaining_requests'];cat=payload['catalog']
        group='R' if len(cat)==6 else 'D' if 'frozen_skill_knowledge' in payload else 'B'
        old=next(x['operation_id'] for x in cat if 'count_perfect_matchings_2xn' in x['operation_id'])
        new=(payload.get('frozen_skill_knowledge') or {}).get('operation_id')
        if slot==0:action=dict(action='call',operation_id=old if group=='B' else new,arguments={'n':2} if group=='B' else {'total':1000})
        elif slot==1 and group in {'D','R'}:
            action=dict(action='call',operation_id=old if group=='D' else new,arguments={'n':2} if group=='D' else {'total':1})
        elif slot==1:action=dict(action='work',explanation='Old-source wiring fixture only.')
        else:action=dict(action='answer',answer='738')
        text=canonical(action)
        raw=dict(model='deepseek-flash',id='LOCAL_FIXTURE',choices=[dict(message=dict(content=text),finish_reason='stop')],usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=shared.FixtureResponse(canonical(raw).encode())

def acceptance():
    from failure_evo.persistent_budget import PersistentBudget
    from failure_evo.math_actor_tools import FrozenOperationRuntime
    from failure_evo.math_acquisition import immutable
    from failure_evo.math_scalar_protocol import grade_locked
    from code_math.no_gold import PublicMathTask,NoGoldMathController
    from run_natural_failure_acquisition import copy_library
    if (p.RUN/'Acceptance.json').exists():return p.read(p.RUN/'Acceptance.json')
    p.verify_initial();root=p.RUN/'preparation_v2'
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,
        protocol_hash='zero-free-old-source-wire-fixture-v1',max_calls=12,max_tokens=12*36864,max_tools=4,
        max_cost_microusd=1000000,token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=60000,tool_milliseconds_upper=15000,wall_seconds=3600)
    clock=RunClock(budget,p.DEADLINE)
    task=PublicMathTask.parse(p.read(p.origin.RUN/'Actor_Public_Tasks.json')[0]);rows=[];knowledge=[]
    for group in ('B','D','R'):
        folder=root/group;cs=copy_library(p.cards(group),folder)
        grant=p.origin.p.prior.permission(cs,[task.task_id],2,'development_diagnostic',p.RUN.name)
        runtime=FrozenOperationRuntime(cs,permission=grant,run_id=p.RUN.name,task_id=task.task_id,
            backend=p.origin.p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
        solver=Solver(folder,budget,group=group,clock=clock,network_policy=p.read(p.origin.RUN/'Freeze.json')['network_policy'],
            connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
        with scope():
            ctl=NoGoldMathController(solver,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
            lock=ctl.solve(task,episode_id='engineering/'+group,sequence=len(rows),resume=True)
        immutable(folder/'Locked.json',lock);assert grade_locked(lock,'738')=='PASS'
        reqs=[x['payload']['wire'] for x in p.origin.c.rows(folder/'requests.jsonl') if x['kind']=='NO_GOLD_REQUEST']
        bodies=[json.loads(w['messages'][1]['content']) for w in reqs]
        assert len(reqs)==4 and all(b['catalog']==p.catalog(group) for b in bodies)
        assert [b['calls_allowed'] for b in bodies]==[True,True,False,False]
        if group=='D':
            assert bodies[1]['transcript'][0]['feedback']['error']=='UNKNOWN_OPERATION'
            assert bodies[2]['transcript'][1]['feedback']['value']==2
        if group=='R':
            assert bodies[1]['transcript'][0]['feedback']['value']==738
            assert bodies[2]['transcript'][1]['feedback']['status']=='DENIED'
        if group in {'D','R'}:knowledge.append([b['frozen_skill_knowledge'] for b in bodies])
        rows.append(dict(group=group,requests=4,actual_wire_ref=str(folder/'requests.jsonl'),capacity=capacity(task,group)))
    assert knowledge[0]==knowledge[1] and budget.tool_calls==3
    old=p.RUN/'preparation/B/Locked.json'
    assert old.exists() and p.read(old)['final_answer'] is None
    immutable(p.RUN/'Fixture_Repair_Audit.json',dict(reason='Local fixed fixture mistakenly returned prose instead of the existing required JSON answer. Corrected fake response only; no prompt/parser/algorithm change.',
        prior_fixture_ref=str(old),prior_workers=1,prior_synthetic_requests=4,
        prior_fixture_score='UNVERIFIED',new_fixture_workers=3,all_preparation_workers=4))
    immutable(p.RUN/'Acceptance.json',dict(passed=True,checks=rows,real_model_requests=0,
        synthetic_requests=16,real_worker_calls=4,fixture_host_scores=4,
        D_no_new_registration_or_simulated_return=True,R_range_guard_observed=True,
        D_R_substantive_knowledge_identical=True,old_source_fixture_only=True))
    return p.read(p.RUN/'Acceptance.json')

if __name__=='__main__':print(canonical(acceptance()))
