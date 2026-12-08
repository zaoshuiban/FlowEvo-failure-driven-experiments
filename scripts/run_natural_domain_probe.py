"""Forty frozen TRAIN tasks, text-only four-slot Actor, no executable tools.

This run-local adapter reuses the controller, bounded replay, durable HTTP
transport, accounting and exact locked-answer scorer. It imports no skill
catalog, library, Worker backend or evaluation-task loader. It never authorizes
itself. The unchanged controller's two syntactic call slots confer no runtime
capability: tools=None, library=None and the persistent Worker budget is zero.
"""
import argparse
from contextlib import contextmanager
from dataclasses import asdict
import datetime as dt
import fcntl
import hashlib
import json
from pathlib import Path
import re
import sys
import time
from unittest.mock import patch

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO/'FlowEvo/src'),
               str(REPO/'runs/taco_function_acquisition_20261120/preparation/python_deps')]

from code_math.no_gold import NoGoldMathController, NoGoldPolicy, PublicMathTask
from failure_evo import math_bounded_protocol as bp
from failure_evo import math_delivery_refinement as refinement
from failure_evo.contracts import canonical, fingerprint
from failure_evo.deadline_solver import DeadlineSolver
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop
from failure_evo.workflow_protocol_v2 import prepare, Limits
from request_time_guard import RunClock, before_actor, actor_transport_guard, NotSentTimeBudget

RUN = REPO/'runs/natural_domain_baseline_probe_20261129'
LIVE = RUN/'real_01'
DEADLINE = '2026-12-03T15:59:59+00:00'
VERSION = 'natural-domain-text-only-four-slot-probe-v1'
POLICY = NoGoldPolicy(mode='actor_tools_diagnostic_v2', actor_requests=4,
                      tool_calls=2, reflection_calls=0)
TASKS_PATH = 'Train/Probe_Tasks.json'
SCHEDULE_PATH = 'Train/Probe_Schedule.json'
SCORING_PATH = 'private/Probe_Scoring.json'
ACTOR = dict(model='deepseek-flash', thinking={'type':'disabled'},
             reasoning_effort='none', temperature=0.0, stream=False, max_tokens=4096)
SYSTEM = (
    'Solve the public mathematical problem using your own reasoning and calculation, '
    'which are always allowed. This is a text-only baseline probe. No external tools, '
    'Python executor, computation operations, library or retrieved skill are available. '
    'The catalog is empty. The inherited calls_allowed field only identifies an internal '
    'protocol slot; it does not make any external operation available in this probe. '
    'Identify the complete requested target and all problem conditions, perform the '
    'required reasoning and calculation, and complete every remaining part before answering. '
    'Follow the current reply_instruction. Use exactly one JSON object with no Markdown, '
    'prose or second object outside it. To give a numerical answer use '
    '{"action":"answer","explanation":"your reasoning or check","answer":"7/12"}. '
    'During the first two scheduled requests you may instead use '
    '{"action":"work","explanation":"your reasoning"}. '
    'The controller decides when to lock the answer; only the fourth response is locked. '
    'There are four scheduled requests and no free retries or correctness feedback. '
    'answer is a scalar string: signed integer, fraction with a positive nonzero '
    'denominator, or finite decimal, at most 256 characters. Do not use whitespace, '
    'formulas, scientific notation, NaN or Infinity in answer. Explanation is optional '
    'and never scored. Before final submission, check that your submitted value agrees '
    'with the problem conditions, your calculation and the complete requested quantity. '
    'For the fourth response use only action and answer, without a derivation. '
    'Prior public records contain deterministic bounded excerpts, not model summaries. '
    'Omissions are marked; do not infer missing values. Full raw responses are archived.')
INSTRUCTIONS = {
    4: 'Identify the complete target and conditions. Reason and calculate. Provide work or a numerical answer; the controller will continue. No external tools are available.',
    3: 'Continue your own reasoning and calculation using the public records. Provide work or a numerical answer. No external tools are available.',
    2: 'Complete the whole requested quantity and provide your current numerical answer. The controller will offer a final check. No external tools are available.',
    1: 'Privately check your calculation, the problem conditions and complete target. Submit exactly one JSON object with only action="answer" and answer as the checked scalar string. This is the last scheduled response. No external tools are available.',
}


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


@contextmanager
def scope():
    """Only a local prompt scope; no parser/dispatch relaxation or new fields."""
    token = refinement.LAST_ERROR.set(None)
    try:
        with patch.multiple(bp, VERSION=refinement.VERSION, SYSTEM=SYSTEM,
                            INSTRUCTIONS=dict(INSTRUCTIONS),
                            parse_action=refinement.parse_action,
                            format_feedback=refinement.format_feedback):
            yield
    finally:
        refinement.LAST_ERROR.reset(token)


def actor_manifest():
    value = dict(version=VERSION, system=SYSTEM,
        system_sha256=hashlib.sha256(SYSTEM.encode()).hexdigest(),
        reply_instructions={str(k):v for k,v in INSTRUCTIONS.items()},
        body_fields=['version','problem','catalog','transcript','remaining_requests',
                     'reply_instruction','calls_allowed'],
        body_version=refinement.VERSION, policy=asdict(POLICY), actor=ACTOR,
        text_only=True, ordinary_reasoning_always_allowed=True, catalog=[],
        registered_operations=0, executable_tool_cap=0, worker_cap=0,
        inherited_syntactic_call_slots=2, syntactic_slots_are_not_permissions=True,
        scheduled_requests=4, final_slot_only=True, bounded_public_record_bytes=4096,
        input_proxy_upper=32768, output_tokens_per_request=4096,
        source_adapter_or_reference_to_actor=False)
    value['actor_protocol_sha256'] = fingerprint(value)
    return value


def check_messages(messages, identity, *, problem, request_id, episode_id):
    if identity != actor_manifest():
        raise ValueError('FROZEN_TEXT_ONLY_ACTOR_PROTOCOL_DRIFT')
    if len(messages)!=2 or messages[0]!={'role':'system','content':SYSTEM}:
        raise ValueError('TEXT_ONLY_SYSTEM_NOT_IN_ACTUAL_WIRE')
    with scope():
        body=bp.validate_actor_messages(messages)
    if body['problem']!=problem or body['catalog']!=[]:
        raise ValueError('TASK_OR_EMPTY_CATALOG_DRIFT')
    slot=4-body['remaining_requests']
    if request_id!=episode_id+f'/s{slot}':
        raise ValueError('REQUEST_OUTSIDE_THIS_EPISODE_OR_SLOT')
    wire=prepare(messages,limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=0.0)
    if {k:v for k,v in wire.body.items() if k!='messages'}!=ACTOR:
        raise ValueError('ACTOR_CONFIGURATION_DRIFT')
    return body


class ProbeSolver(DeadlineSolver):
    def __init__(self,*args,clock,identity,problem,episode_id,**kwargs):
        super().__init__(*args,**kwargs)
        self.clock=clock;self.identity=identity;self.problem=problem;self.episode_id=episode_id

    def generate_no_gold(self,*,messages,policy,request_id):
        if asdict(policy)!=asdict(POLICY):
            raise ValueError('FIXED_FOUR_SLOT_POLICY_REQUIRED')
        check_messages(messages,self.identity,problem=self.problem,
                       request_id=request_id,episode_id=self.episode_id)
        before_actor(self,request_id,self.clock)
        with scope(),actor_transport_guard(self.clock):
            return super().generate_no_gold(messages=messages,policy=policy,request_id=request_id)


def verify():
    """Hash frozen assets; never parse a reference or read a future payload."""
    plan=read(RUN/'Freeze.json')
    if fingerprint(plan)!=read(RUN/'Freeze_Receipt.json')['protocol_sha256']:
        raise ValueError('PROTOCOL_HASH_DRIFT')
    if plan['run_id']!=RUN.name or plan['policy']!=asdict(POLICY) or plan['actor']!=ACTOR:
        raise ValueError('RUN_OR_ACTOR_IDENTITY_DRIFT')
    b=plan['budget']
    required=dict(tasks=40,episodes=40,actor_requests=160,teacher_requests=0,
                  other_model_requests=0,worker_cap=0,max_cost_microusd=8000000,
                  wall_seconds=7200,absolute_deadline_utc=DEADLINE)
    if any(b.get(k)!=v for k,v in required.items()):
        raise ValueError('FROZEN_PROBE_BUDGET_REQUIRED')
    for name,h in plan['files'].items():
        path=Path(name)
        if path.is_absolute() or '..' in path.parts or any(re.search('future|evaluation',x,re.I) for x in path.parts):
            raise PermissionError('FUTURE_OR_EXTERNAL_PAYLOAD_FORBIDDEN')
        # Reference bytes and hash are checked only after this task is locked.
        if name==SCORING_PATH:continue
        if sha(RUN/path)!=h:raise ValueError('FROZEN_ASSET_DRIFT:'+name)
    for name,h in plan['sources'].items():
        path=Path(name)
        if path.is_absolute() or '..' in path.parts or not (name.startswith('scripts/') or name.startswith('FlowEvo/src/')):
            raise PermissionError('SOURCE_MANIFEST_MUST_CONTAIN_CODE_ONLY')
        if sha(REPO/path)!=h:raise ValueError('FROZEN_SOURCE_DRIFT:'+name)
    if read(RUN/'Actor_Protocol.json')!=actor_manifest():raise ValueError('ACTOR_MANIFEST_DRIFT')
    if plan['actor_protocol_sha256']!=actor_manifest()['actor_protocol_sha256']:
        raise ValueError('ACTOR_PROTOCOL_HASH_DRIFT')
    if not {TASKS_PATH,SCHEDULE_PATH,SCORING_PATH,'Actor_Protocol.json'}<=set(plan['files']):
        raise ValueError('MISSING_FROZEN_PROBE_ASSETS')
    if 'scripts/run_natural_domain_probe.py' not in plan['sources']:
        raise ValueError('RUNNER_NOT_FROZEN')
    return plan


def schedule_and_tasks(plan):
    public=read(RUN/TASKS_PATH);schedule=read(RUN/SCHEDULE_PATH)
    tasks={x['task_id']:PublicMathTask.parse(x) for x in public}
    if len(public)!=40 or len(tasks)!=40 or len(schedule)!=40:
        raise ValueError('EXACTLY_FORTY_TRAIN_TASKS_REQUIRED')
    if [x['sequence'] for x in schedule]!=list(range(40)):
        raise ValueError('FROZEN_SCHEDULE_SEQUENCE_DRIFT')
    if set(tasks)!={x['task_id'] for x in schedule}:
        raise ValueError('SCHEDULE_TASK_IDENTITY_DRIFT')
    for item in schedule:
        if set(item)!={'sequence','task_id','episode_id'} or not re.fullmatch(r'[A-Za-z0-9_.-]+',item['task_id']):
            raise ValueError('PROBE_SCHEDULE_FIELDS_OR_UNSAFE_ID')
        if item['episode_id']!=f'{RUN.name}/train/{item["task_id"]}/r0/TEXT':
            raise ValueError('EPISODE_IDENTITY_DRIFT')
    return schedule,tasks


def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',actor_model='deepseek-flash',
        tasks=40,episodes=40,groups=['TEXT'],repeats=1,max_actor_requests=160,
        max_teacher_requests=0,other_model_requests=0,worker_cap=0,
        max_cost_microusd=b['max_cost_microusd'],wall_seconds=b['wall_seconds'],
        absolute_deadline_utc=b['absolute_deadline_utc'],
        data_scope='Only frozen Train/Probe_Tasks public problems, the common text-only prompt, and own episode bounded public Actor records/structural feedback. No C5, skills, tools, Worker, private answers, references, scoring code or future payloads.',
        unknown_stop_no_resend=True,no_old_balance=True)


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_EXPLICIT_PROBE_AUTHORIZATION_REQUIRED')
    if read(path)!=authorization_expected(plan):
        raise PermissionError('EXACT_RUN_PROTOCOL_BUDGET_AUTHORIZATION_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not (record.get('user_authorized') is True and record.get('protocol_sha256')==fingerprint(plan)
            and record.get('authorization_sha256')==sha(path)):
        raise PermissionError('MATCHING_USER_AUTHORIZATION_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):
        raise PermissionError('AUTHORIZATION_EXPIRED')


def account(plan):
    b=plan['budget']
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=160,max_tokens=160*36864,max_tools=0,max_cost_microusd=b['max_cost_microusd'],
        token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])


def episode_folder(item):
    return LIVE/'episodes'/item['task_id']


def score_locked(item,plan):
    root=episode_folder(item);locked=read(root/'Locked.json')
    require_lock(locked,root/'controller.jsonl')
    if (root/'score.json').exists():return read(root/'score.json')
    if sha(RUN/SCORING_PATH)!=plan['files'][SCORING_PATH]:
        raise ValueError('LOCKED_TRAIN_REFERENCE_HASH_DRIFT')
    reference=read(RUN/SCORING_PATH)[item['task_id']]
    began=time.monotonic();verdict=grade_locked(locked,reference['gold_answer'])
    result=dict(task_id=item['task_id'],episode_id=item['episode_id'],math_verdict=verdict,
        scorer_version=SCORER_VERSION,reference_sha256=fingerprint(reference),
        locked_sha256=locked['locked_sha256'],host_seconds=time.monotonic()-began,
        private_feedback_to_actor=False,scored_after_lock=True)
    immutable(root/'score.json',result);return result


def run(authorization):
    plan=verify();check_authorization(plan,authorization)
    schedule,tasks=schedule_and_tasks(plan);identity=read(RUN/'Actor_Protocol.json')
    LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,DEADLINE);current=None
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if clock.remaining()<=0:raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')
        try:
            for item in schedule:
                current=item;verify();health();root=episode_folder(item)
                if (root/'Locked.json').exists():
                    score_locked(item,plan);continue
                task=tasks[item['task_id']]
                solver=ProbeSolver(root,budget,clock=clock,identity=identity,problem=task.problem,
                    episode_id=item['episode_id'],network_policy=plan['network_policy'],health=health,
                    allowed_request_ids={item['episode_id']+f'/s{i}' for i in range(4)})
                print(canonical(dict(event='EPISODE_START',**item)),flush=True)
                with scope():
                    bp.capacity_check(task,[])
                    locked=NoGoldMathController(solver,root/'controller.jsonl',policy=POLICY,
                        tools=None,library=None).solve(task,episode_id=item['episode_id'],
                            sequence=item['sequence'],resume=True)
                if locked['model_calls']!=4 or locked['operator_events'] or locked['tool_seconds']!=0:
                    raise RuntimeError('TEXT_ONLY_EXECUTION_INVARIANT')
                immutable(root/'Locked.json',locked);score_locked(item,plan)
                print(canonical(dict(event='EPISODE_COMPLETE',**item,budget=budget.snapshot())),flush=True)
        except BaseException as exc:
            immutable(LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,
                error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),
                no_auto_resend=True,all_unfinished_units_retained=True,clock_not_reset=True))
            raise
        result=dict(status='EXECUTION_COMPLETE_ANALYSIS_PENDING',episodes=40,budget=budget.snapshot(),
            real_worker_calls=0,registered_operations=0,teacher_requests=0,other_model_requests=0,
            training_probe_only=True,future_payload_read=False)
        immutable(LIVE/'Completion.json',result);return result


class FixtureSocket:
    def settimeout(self,value):pass


class FixtureResponse:
    status=200
    def __init__(self,raw):self.raw=raw;self.length=len(raw)
    def read1(self,n):
        result=self.raw[:n];self.raw=self.raw[n:];self.length=len(self.raw);return result
    def getheader(self,name):return None


class FixtureConnection:
    """Engineering-only local object; no network socket or Worker exists."""
    def __init__(self,*args):self.sock=FixtureSocket()
    def connect(self):pass
    def close(self):pass
    def request(self,method,path,body,headers):
        wire=json.loads(body);public=json.loads(wire['messages'][1]['content'])
        slot=4-public['remaining_requests']
        if slot==0:action=dict(action='call',operation_id='unregistered_fixture_operation',arguments={})
        elif slot==1:action=dict(action='work',explanation='Local fixture only; own reasoning remains permitted without tools.')
        elif slot==2:action=dict(action='answer',explanation='Fixture disagreement does not let the host select an answer.',answer='5')
        else:action=dict(action='answer',answer='68')
        raw=dict(model='deepseek-flash',id=f'LOCAL_PROBE_FIXTURE_s{slot}',
            choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
            usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=FixtureResponse(canonical(raw).encode())
    def getresponse(self):return self.response


def acceptance():
    """Old public fixture only; zero real API, Worker and model-scoring requests."""
    target=RUN/'Acceptance.json'
    if target.exists():
        result=read(target)
        if result['runner_sha256']!=sha(__file__) or result['actor_protocol_sha256']!=actor_manifest()['actor_protocol_sha256']:
            raise ValueError('ACCEPTANCE_IDENTITY_DRIFT')
        return result
    root=RUN/'preparation/text_only_fixture'
    if (root/'budget.jsonl').exists():raise RuntimeError('PARTIAL_FIXTURE_REQUIRES_READ_ONLY_AUDIT')
    old=REPO/'runs/board_counting_failure_transfer_20261126/Train_Public_Tasks.json'
    task=PublicMathTask.parse(next(x for x in read(old) if x['task_id']=='omni-row-453'))
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+RUN.name,protocol_hash=VERSION,
        max_calls=4,max_tokens=4*36864,max_tools=0,max_cost_microusd=1000000,
        token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=3600)
    clock=RunClock(budget,DEADLINE);eid='engineering/probe/old453';identity=actor_manifest()
    net=read(REPO/'runs/shared_workflow_skill_value_20261129/Freeze.json')['network_policy']
    solver=ProbeSolver(root,budget,clock=clock,identity=identity,problem=task.problem,episode_id=eid,
        network_policy=net,allowed_request_ids={eid+f'/s{i}' for i in range(4)},
        connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
    with scope():
        capacity=bp.capacity_check(task,[])
        ctl=NoGoldMathController(solver,root/'controller.jsonl',policy=POLICY,tools=None,library=None)
        locked=ctl.solve(task,episode_id=eid,sequence=0,resume=True)
        before=budget.snapshot();replayed=ctl.solve(task,episode_id=eid,sequence=0,resume=True)
    immutable(root/'Locked.json',locked)
    events=EvidenceStore(root/'requests.jsonl').records()
    wires=[x['payload'] for x in events if x['kind']=='NO_GOLD_REQUEST']
    assert len(wires)==4 and len([x for x in events if x['kind']=='SEND_STARTED'])==4
    bodies=[check_messages(x['wire']['messages'],identity,problem=task.problem,
        request_id=x['request_id'],episode_id=eid) for x in wires]
    assert all(b['catalog']==[] for b in bodies)
    assert bodies[1]['transcript'][0]['feedback']=={'status':'DENIED','error':'NO_OPERATIONS_AVAILABLE'}
    assert bodies[2]['transcript'][1]['action']=='work'
    assert locked['draft_answer']=='5' and locked['final_answer']=='68' and grade_locked(locked,'68')=='PASS'
    assert locked['model_calls']==4 and locked['operator_events']==[] and locked['tool_seconds']==0
    assert replayed==locked and before==budget.snapshot() and budget.tool_calls==0
    refused=False
    try:budget.tool(request_id='engineering/probe/forbidden',request_hash=fingerprint('forbidden'))
    except Exception as exc:
        from failure_evo.runtime import BudgetExhausted
        if not isinstance(exc,BudgetExhausted):raise
        refused=True
    assert refused and budget.tool_calls==0
    denied=False
    try:check_authorization({},None)
    except PermissionError:denied=True
    assert denied
    result=dict(passed=True,version=VERSION,runner_sha256=sha(__file__),
        actor_protocol_sha256=identity['actor_protocol_sha256'],old_fixture_path=str(old),
        old_fixture_sha256=sha(old),old_fixture_task_id=task.task_id,
        fixture_provider_envelopes=4,real_model_requests=0,real_network_requests=0,
        real_worker_calls=0,fixture_host_scores=1,teacher_requests=0,
        empty_catalog_in_all_actual_wires=True,no_runtime_or_library=True,
        attempted_call_denied_without_dispatch=True,work_accepted=True,
        last_slot_only_lock=True,host_did_not_select_from_explanation_or_draft=True,
        complete_lock_replay_no_resend=True,worker_zero_budget_enforced=True,
        absent_authorization_rejected=True,capacity=capacity,
        evidence=dict(requests=str(root/'requests.jsonl'),requests_sha256=sha(root/'requests.jsonl'),
            controller=str(root/'controller.jsonl'),controller_sha256=sha(root/'controller.jsonl'),
            budget=str(root/'budget.jsonl'),budget_sha256=sha(root/'budget.jsonl')))
    immutable(target,result);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['manifest','verify','acceptance','run'])
    parser.add_argument('--authorization',type=Path)
    args=parser.parse_args()
    result=(run(args.authorization) if args.command=='run' else
            acceptance() if args.command=='acceptance' else
            verify() if args.command=='verify' else actor_manifest())
    print(canonical(result))
