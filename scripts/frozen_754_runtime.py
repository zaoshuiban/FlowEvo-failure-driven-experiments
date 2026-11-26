"""Run-local knowledge projection; existing controller, Worker and transport unchanged."""
import copy
import json
from unittest.mock import patch
import prepare_frozen_754_transfer as p
from failure_evo.contracts import canonical
from failure_evo.deadline_solver import DeadlineSolver
from failure_evo.math_transport import validate_solver_messages
from failure_evo.math_bounded_protocol import actor_messages, RECORD_WIRE_BYTES
from failure_evo.workflow_protocol_v2 import prepare, Limits, PreflightRejected
from code_math.no_gold import PublicMathTask


def project(messages,group):
    if group not in {'B','D','R'}:raise ValueError('UNKNOWN_CONDITION')
    validate_solver_messages(messages,p.POLICY)
    result=copy.deepcopy(messages);body=json.loads(result[1]['content'])
    if body['catalog']!=p.catalog(group):raise ValueError('GROUP_CATALOG_MISMATCH')
    if group in {'D','R'}:body['frozen_skill_knowledge']=p.read(p.RUN/'Frozen_Knowledge.json')
    result[1]['content']=canonical(body)
    return result


def validate_projection(messages,policy,group):
    ordinary=copy.deepcopy(messages);body=json.loads(ordinary[1]['content'])
    if group in {'D','R'}:
        if body.pop('frozen_skill_knowledge',None)!=p.read(p.RUN/'Frozen_Knowledge.json'):
            raise ValueError('FROZEN_KNOWLEDGE_DRIFT')
    elif 'frozen_skill_knowledge' in body:raise ValueError('BASELINE_MUST_NOT_RECEIVE_INCREMENT')
    if body['catalog']!=p.catalog(group):raise ValueError('GROUP_CATALOG_MISMATCH')
    ordinary[1]['content']=canonical(body)
    validate_solver_messages(ordinary,policy)


def capacity(task,group):
    limits=Limits(input_token_upper=p.POLICY.input_upper,output_tokens=p.POLICY.output_tokens)
    bases=[]
    for remaining in (4,3,2,1):
        # Existing constructor reserves all3 replay records. Here additionally
        # bound the new fixed knowledge field in the final actual wire.
        from failure_evo.math_bounded_protocol import _messages,_body
        messages=_messages(_body(task,p.catalog(group),[],remaining))
        body=json.loads(messages[1]['content'])
        if group in {'D','R'}:body['frozen_skill_knowledge']=p.read(p.RUN/'Frozen_Knowledge.json')
        messages[1]['content']=canonical(body)
        bases.append(prepare(messages,limits=limits,temperature=p.POLICY.temperature).input_upper)
    upper=max(bases)+3*RECORD_WIRE_BYTES+2
    result=dict(group=group,full_schedule_input_proxy_upper=upper,input_limit=p.POLICY.input_upper,
                output_limit=p.POLICY.output_tokens,raw_archive_unchanged=True)
    if upper>p.POLICY.input_upper:raise PreflightRejected('KNOWLEDGE_AND_REPLAY_CAPACITY',result)
    return result


class KnowledgeSolver(DeadlineSolver):
    def __init__(self,*args,group,**kwargs):
        super().__init__(*args,**kwargs);self.group=group

    def generate_no_gold(self,*,messages,policy,request_id):
        actual=project(messages,self.group)
        # Local allowlist adds only the identical frozen knowledge field.
        # All original public-field validation, serialization, accounting and
        # durable HTTP behavior are inherited; no policy/authorization bypass.
        with patch('failure_evo.deadline_solver.validate_solver_messages',
                   side_effect=lambda m,pol:validate_projection(m,pol,self.group)):
            return super().generate_no_gold(messages=actual,policy=policy,request_id=request_id)


class FixtureSocket:
    def settimeout(self,value):pass


class FixtureResponse:
    status=200
    def __init__(self,raw):self.raw=raw;self.length=len(raw)
    def read1(self,n):
        block=self.raw[:n];self.raw=self.raw[n:];self.length=len(self.raw);return block
    def getheader(self,name):return None


class FixtureConnection:
    """Local fixed responses only; never creates a network socket."""
    def __init__(self,*args):self.sock=FixtureSocket()
    def connect(self):pass
    def close(self):pass
    def request(self,method,path,body,headers):
        wire=json.loads(body);payload=json.loads(wire['messages'][1]['content'])
        slot=4-payload['remaining_requests'];cat=payload['catalog']
        group='R' if len(cat)==6 else 'D' if 'frozen_skill_knowledge' in payload else 'B'
        old=next(x['operation_id'] for x in cat if 'count_perfect_matchings_2xn' in x['operation_id'])
        new=(payload.get('frozen_skill_knowledge') or {}).get('operation_id')
        if slot==0:action=dict(action='call',operation_id=old if group=='B' else new,arguments={'n':10})
        elif slot==1 and group in {'D','R'}:
            action=dict(action='call',operation_id=old if group=='D' else new,arguments={'n':10 if group=='D' else 1001})
        else:action=dict(action='answer',explanation='Local old754 wiring fixture; no real model response.',answer='7921')
        raw=dict(model='deepseek-flash',id='LOCAL_FIXTURE',choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
                 usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=FixtureResponse(canonical(raw).encode())
    def getresponse(self):return self.response


def acceptance():
    from failure_evo.persistent_budget import PersistentBudget
    from failure_evo.math_actor_tools import FrozenOperationRuntime
    from failure_evo.math_acquisition import immutable
    from failure_evo.math_scalar_protocol import grade_locked
    from code_math.no_gold import NoGoldMathController
    from run_natural_failure_acquisition import copy_library
    dest=p.RUN/'Acceptance.json'
    if dest.exists():return p.read(dest)
    p.verify_initial();root=p.RUN/'preparation'
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,
        protocol_hash='frozen754-old-fixture-v1',max_calls=12,max_tokens=12*36864,max_tools=10,
        max_cost_microusd=1000000,token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=150000,tool_milliseconds_upper=15000,wall_seconds=3600)
    task=PublicMathTask.parse(p.read(p.origin.RUN/'Actor_Public_Tasks.json')[0]);checks=[];notes=[]
    for group in ('B','D','R'):
        folder=root/group;local=copy_library(p.cards(group),folder)
        grant=p.origin.p.prior.permission(local,[task.task_id],2,'development_diagnostic',p.RUN.name)
        runtime=FrozenOperationRuntime(local,permission=grant,run_id=p.RUN.name,task_id=task.task_id,
            backend=p.origin.p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
        client=KnowledgeSolver(folder,budget,group=group,network_policy=p.read(p.origin.RUN/'Freeze.json')['network_policy'],
            connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
        ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
        lock=ctl.solve(task,episode_id='engineering/'+group,sequence=len(checks),resume=True)
        immutable(folder/'Locked.json',lock)
        assert grade_locked(lock,'7921')=='PASS'
        reqs=[r['payload']['wire'] for r in p.origin.c.rows(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
        bodies=[json.loads(w['messages'][1]['content']) for w in reqs]
        assert len(bodies)==4 and all(b['catalog']==p.catalog(group) for b in bodies)
        assert [b['calls_allowed'] for b in bodies]==[True,True,False,False]
        if group=='D':
            assert bodies[1]['transcript'][0]['feedback']==dict(status='DENIED',operation_id=p.added()[0]['primitive_id'],error='UNKNOWN_OPERATION')
            assert bodies[2]['transcript'][1]['feedback']['value']==89
        if group=='R':
            assert bodies[1]['transcript'][0]['feedback']['value']==7921
            assert bodies[2]['transcript'][1]['feedback']['status']=='DENIED'
        if group in {'D','R'}:notes.append([b['frozen_skill_knowledge'] for b in bodies])
        checks.append(dict(group=group,actual_serialized_requests=4,capacity=capacity(task,group),
            unknown_new_function_denied=group=='D',new_function_range_guard_observed=group=='R',
            old_or_new_worker_return_delivered=True,request_ref=str(folder/'requests.jsonl')))
    assert notes[0]==notes[1] and budget.tool_calls==3
    ordinary=actor_messages(task,p.catalog('D'),[],remaining_requests=4)
    tampered=project(ordinary,'D');body=json.loads(tampered[1]['content']);body['private_gold']='7921';tampered[1]['content']=canonical(body)
    denied=False
    try:validate_projection(tampered,p.POLICY,'D')
    except ValueError:denied=True
    assert denied
    result=dict(passed=True,real_model_requests=0,synthetic_requests=12,real_worker_calls=3,
        preparation_worker_cap=10,fixture_host_scores=3,no_key_read=True,network_socket_created=False,
        actual_wire_knowledge_D_equals_R=True,private_field_injection_denied=True,checks=checks,
        generic_transport_unchanged=True,candidate_algorithm_unchanged=True,new_panel_used_for_fixtures=False)
    immutable(dest,result);return result


if __name__=='__main__':print(canonical(acceptance()))
