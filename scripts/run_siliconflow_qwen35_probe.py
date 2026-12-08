"""Frozen40 TRAIN pure-text probe plus4 independent two-request format fixtures.

Old dataset, prompt, controller, scorer and source files are not modified. Only
this run's provider changes. Format stubs do not import or dispatch a Worker.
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

import run_natural_domain_probe as base
from siliconflow_qwen35_probe_provider import (ACTOR,ENDPOINT,MODEL,ROUTING,NETWORK_POLICY,
    SiliconFlowSolver,authorization_grant,provider_manifest,prepare_siliconflow)
from code_math.no_gold import NoGoldMathController,PublicMathTask
from failure_evo import math_bounded_protocol as bp
from failure_evo import math_delivery_refinement as refinement
from failure_evo.contracts import canonical,fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.deadline_transport import receipt_at
from failure_evo.math_acquisition import immutable,require_lock
from failure_evo.math_scalar_protocol import grade_locked,SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop
from failure_evo.workflow_protocol_v2 import Limits
from request_time_guard import RunClock,NotSentTimeBudget

REPO=base.REPO
RUN=REPO/'runs/siliconflow_qwen35_9b_train_probe_20261130'
LIVE=RUN/'real_01'
DEADLINE='2026-12-03T15:59:59+00:00'
VERSION='siliconflow-qwen35-text-only-train40-format4-v1'
POLICY=base.POLICY
SYSTEM=base.SYSTEM
INSTRUCTIONS=dict(base.INSTRUCTIONS)
TASKS_PATH='Train/Probe_Tasks.json'
SCHEDULE_PATH='Train/Probe_Schedule.json'
SCORING_PATH='private/Probe_Scoring.json'
FORMAT_PATH='Format_Fixtures.json'
FORMAT_SYSTEM=(
    'This is a synthetic JSON protocol fixture, not a mathematics benchmark or a real tool. '
    'Follow the public fixture instruction and return exactly one JSON object without Markdown or outside prose. '
    'On the call phase use only action="call", operation_id and arguments. Parameters must preserve their JSON types. '
    'Wait for the actual public FORMAT_STUB_RETURN before using any value. No Python, skill or Worker executes. '
    'On the answer phase use only action="answer" and answer as the scalar string requested by the fixture. '
    'There are exactly two scheduled responses; invalid output consumes its slot and receives no free retry.')

read=base.read
sha=base.sha


@contextmanager
def scope():
    # Same mathematical system/instructions/parser; the actual provider wire is
    # also used in capacity measurement, never the old DeepSeek body proxy.
    with base.scope(),patch.object(bp,'prepare',prepare_siliconflow):
        yield


def actor_manifest():
    value=base.actor_manifest()
    value.pop('actor_protocol_sha256')
    value.update(version=VERSION,actor=ACTOR,endpoint=ENDPOINT,
        unchanged_mathematical_prompt_sha256=hashlib.sha256(SYSTEM.encode()).hexdigest(),
        provider_manifest_sha256=fingerprint(provider_manifest()),
        mathematical_stage=dict(tasks=40,requests=160,scored=True),
        format_stage=dict(fixtures=4,requests_per_fixture=2,requests=8,scored_in_math_accuracy=False,
            system=FORMAT_SYSTEM,system_sha256=hashlib.sha256(FORMAT_SYSTEM.encode()).hexdigest(),
            real_tools=0,worker=0,public_feedback_status='FORMAT_STUB_RETURN'),
        stage_order=['format','train'],performance_gate_between_stages=False,format_readiness_gate=True)
    value['actor_protocol_sha256']=fingerprint(value)
    return value


def check_messages(messages,identity,*,problem,request_id,episode_id):
    if identity!=actor_manifest():raise ValueError('FROZEN_ACTOR_PROTOCOL_DRIFT')
    with scope():body=bp.validate_actor_messages(messages)
    if body['problem']!=problem or body['catalog']!=[]:raise ValueError('PUBLIC_TASK_OR_EMPTY_CATALOG_DRIFT')
    if request_id!=episode_id+f'/s{4-body["remaining_requests"]}':raise ValueError('REQUEST_OUTSIDE_EPISODE_SLOT')
    wire=prepare_siliconflow(messages,limits=Limits(input_token_upper=32768,output_tokens=4096))
    if {k:v for k,v in wire.body.items() if k!='messages'}!=ACTOR:raise ValueError('ACTUAL_PROVIDER_WIRE_DRIFT')
    return body


def format_messages(fixture,phase,*,first_response=None,feedback=None):
    if phase not in (0,1):raise ValueError('EXACTLY_TWO_FORMAT_REQUESTS')
    body=dict(version='synthetic-public-format-v1',fixture_id=fixture['id'],
        phase='call' if phase==0 else 'answer',call_spec=fixture['call_spec'],
        instruction=fixture['first_prompt'] if phase==0 else fixture['second_prompt'])
    if phase==1:
        if first_response is None or feedback is None:raise ValueError('FORMAT_RESPONSE_REQUIRED')
        body['public_record']=bp.public_record(first_response,feedback)
    return [dict(role='system',content=FORMAT_SYSTEM),dict(role='user',content=canonical(body))]


def verify():
    plan=read(RUN/'Freeze.json')
    if fingerprint(plan)!=read(RUN/'Freeze_Receipt.json')['protocol_sha256']:raise ValueError('PROTOCOL_HASH_DRIFT')
    if plan['run_id']!=RUN.name or plan['policy']!=asdict(POLICY) or plan['actor']!=ACTOR:
        raise ValueError('RUN_OR_ACTOR_IDENTITY_DRIFT')
    expected=dict(math_tasks=40,math_requests=160,format_fixtures=4,format_requests=8,
        actor_requests=168,teacher_requests=0,other_model_requests=0,worker_cap=0,
        max_cost_microusd=1500000,wall_seconds=7200,absolute_deadline_utc=DEADLINE)
    if any(plan['budget'].get(k)!=v for k,v in expected.items()):raise ValueError('FROZEN_STAGE_BUDGET_REQUIRED')
    if plan.get('stage_order')!=['format','train'] or plan.get('performance_gate_between_stages') is not False:
        raise ValueError('FROZEN_NONSELECTIVE_STAGE_ORDER_REQUIRED')
    if plan['network_policy']!=NETWORK_POLICY:raise ValueError('NETWORK_POLICY_DRIFT')
    required={TASKS_PATH,SCHEDULE_PATH,SCORING_PATH,FORMAT_PATH,'Actor_Protocol.json','Provider_Manifest.json','Provider_Metadata.json','Pricing_Reference.json'}
    if not required<=set(plan['files']):raise ValueError('REQUIRED_ASSETS_NOT_FROZEN')
    for name,h in plan['files'].items():
        path=Path(name)
        if path.is_absolute() or '..' in path.parts or any(re.search('future|evaluation',x,re.I) for x in path.parts):
            raise PermissionError('FUTURE_OR_EXTERNAL_PAYLOAD_FORBIDDEN')
        if name==SCORING_PATH:continue
        if sha(RUN/path)!=h:raise ValueError('FROZEN_ASSET_DRIFT:'+name)
    for name,h in plan['sources'].items():
        path=Path(name)
        if path.is_absolute() or '..' in path.parts or not (name.startswith('scripts/') or name.startswith('FlowEvo/src/')):
            raise PermissionError('SOURCE_MANIFEST_MUST_CONTAIN_CODE_ONLY')
        if sha(REPO/path)!=h:raise ValueError('FROZEN_SOURCE_DRIFT:'+name)
    if not {'scripts/run_siliconflow_qwen35_probe.py','scripts/siliconflow_qwen35_probe_provider.py','scripts/run_natural_domain_probe.py'}<=set(plan['sources']):
        raise ValueError('RUNNER_CLOSURE_NOT_FROZEN')
    if read(RUN/'Actor_Protocol.json')!=actor_manifest() or read(RUN/'Provider_Manifest.json')!=provider_manifest():
        raise ValueError('FROZEN_ACTOR_OR_PROVIDER_MANIFEST_DRIFT')
    if plan['actor_protocol_sha256']!=actor_manifest()['actor_protocol_sha256']:raise ValueError('ACTOR_PROTOCOL_HASH_DRIFT')
    schedule_and_tasks(plan);format_fixtures()
    return plan


def schedule_and_tasks(plan=None):
    public=read(RUN/TASKS_PATH);schedule=read(RUN/SCHEDULE_PATH)
    tasks={x['task_id']:PublicMathTask.parse(x) for x in public}
    if len(public)!=40 or len(tasks)!=40 or len(schedule)!=40:raise ValueError('EXACTLY_FORTY_TRAIN_TASKS_REQUIRED')
    if [x['sequence'] for x in schedule]!=list(range(40)) or set(tasks)!={x['task_id'] for x in schedule}:
        raise ValueError('FROZEN_TASK_SEQUENCE_DRIFT')
    for item in schedule:
        if set(item)!={'sequence','task_id','episode_id'} or not re.fullmatch(r'[A-Za-z0-9_.-]+',item['task_id']):raise ValueError('SCHEDULE_FIELDS_OR_UNSAFE_ID')
        if item['episode_id']!=f'{RUN.name}/train/{item["task_id"]}/r0/TEXT':raise ValueError('EPISODE_IDENTITY_DRIFT')
    return schedule,tasks


def format_fixtures():
    value=read(RUN/FORMAT_PATH);items=value['fixtures']
    if len(items)!=4 or len({x['id'] for x in items})!=4:raise ValueError('EXACTLY_FOUR_FORMAT_FIXTURES')
    required={'id','call_spec','first_prompt','expected_call_arguments','stub_return','second_prompt','expected_answer'}
    for f in items:
        if not required<=set(f) or not re.fullmatch(r'[A-Za-z0-9_.-]+',f['id']):raise ValueError('FORMAT_FIXTURE_FIELDS_OR_ID')
        if set(f['call_spec'])!={'operation_id','parameters'}:raise ValueError('FORMAT_CALL_SPEC_FIELDS')
        if not isinstance(f['expected_call_arguments'],dict) or not isinstance(f['expected_answer'],str):raise ValueError('FORMAT_REFERENCE_TYPE')
        # Strict existing action parser checks both fixed protocol references.
        refinement.parse_action(canonical(dict(action='call',operation_id=f['call_spec']['operation_id'],arguments=f['expected_call_arguments'])),remaining_requests=4)
        refinement.parse_action(canonical(dict(action='answer',answer=f['expected_answer'])),remaining_requests=1)
    return items


def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint=ENDPOINT,actor_model=MODEL,provider=ROUTING,math_tasks=40,math_episodes=40,
        format_fixtures=4,format_requests=8,max_actor_requests=168,max_math_requests=160,
        max_teacher_requests=0,other_model_requests=0,worker_cap=0,
        max_cost_microusd=b['max_cost_microusd'],max_cost_cny=6,guard_cny_per_ledger_usd=4,wall_seconds=b['wall_seconds'],absolute_deadline_utc=DEADLINE,
        data_scope='The unchanged40 frozen Train public problems, unchanged text-only math prompt, own bounded public records and structural feedback; separately4 frozen synthetic format call/return fixtures. No C5, skills, Python, Worker, private math answers/references/scoring code or Future content.',
        stage_order=['format','train'],no_performance_gate_between_stages=True,
        unknown_stop_no_resend=True,no_old_balance=True)


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_EXPLICIT_PROVIDER_PROBE_AUTHORIZATION_REQUIRED')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_PROVIDER_PROTOCOL_BUDGET_AUTHORIZATION_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not(record.get('user_authorized') is True and record.get('protocol_sha256')==fingerprint(plan) and record.get('authorization_sha256')==sha(path)):
        raise PermissionError('MATCHING_USER_AUTHORIZATION_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')


def account(plan):
    b=plan['budget']
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=168,max_tokens=168*36864,max_tools=0,max_cost_microusd=b['max_cost_microusd'],
        token_rate_microusd_per_million=1000000,model_rates={'siliconflow-actor':[125000,1000000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])


def episode_folder(item):return LIVE/'episodes'/item['task_id']


def check_health(budget,clock,request_folders):
    """Allow only complete, cleaned, still-reserved responses to reach replay.

    SEND_UNKNOWN remains globally blocking. The Solver separately forbids every
    new send until all replayable pending reservations have been settled.
    """
    for request_id in budget.blocking_requests():
        state=budget.request_state(request_id)
        if state.get('status')!='reserved' or request_id not in request_folders:
            raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
        folder=Path(request_folders[request_id])/'http'/fingerprint(request_id)
        if receipt_at(folder,request_id,state['request_hash']) is None:
            raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
        cleanup=folder/'Executor_Cleanup.json'
        if not cleanup.exists() or read(cleanup).get('stopped') is not True:
            raise PilotStop('EXECUTOR_CLEANUP_REQUIRED_BEFORE_REPLAY')
    if clock.remaining()<=0:raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')


def score_locked(item,plan):
    root=episode_folder(item);locked=read(root/'Locked.json');require_lock(locked,root/'controller.jsonl')
    if (root/'score.json').exists():return read(root/'score.json')
    if sha(RUN/SCORING_PATH)!=plan['files'][SCORING_PATH]:raise ValueError('LOCKED_TRAIN_REFERENCE_HASH_DRIFT')
    reference=read(RUN/SCORING_PATH)[item['task_id']]
    began=time.monotonic();verdict=grade_locked(locked,reference['gold_answer'])
    value=dict(task_id=item['task_id'],episode_id=item['episode_id'],math_verdict=verdict,
        scorer_version=SCORER_VERSION,reference_sha256=fingerprint(reference),locked_sha256=locked['locked_sha256'],
        host_seconds=time.monotonic()-began,private_feedback_to_actor=False,scored_after_lock=True)
    immutable(root/'score.json',value);return value


def _format_call_check(text,fixture):
    try:action=refinement.parse_action(text,remaining_requests=4)
    except (ValueError,TypeError,KeyError):
        return False,dict(status='FORMAT_ERROR',error=refinement.format_feedback(4)),None
    expected=dict(action='call',operation_id=fixture['call_spec']['operation_id'],arguments=fixture['expected_call_arguments'])
    correct=canonical(action)==canonical(expected)
    feedback=(dict(status='FORMAT_STUB_RETURN',operation_id=fixture['call_spec']['operation_id'],value=fixture['stub_return']) if correct else
        dict(status='FORMAT_ERROR',error='The call does not match this public fixture operation and requested JSON parameters. No stub return or Worker result was produced.'))
    return correct,feedback,action


def run_format_fixture(fixture,solver,folder,*,episode_id,identity):
    folder=Path(folder);target=folder/'Locked.json'
    if target.exists():
        old=read(target)
        if old['fixture_sha256']!=fingerprint(fixture) or old['episode_id']!=episode_id:raise ValueError('FORMAT_LOCK_IDENTITY_DRIFT')
        return old
    first_messages=format_messages(fixture,0)
    first=solver.generate_no_gold(messages=first_messages,policy=POLICY,request_id=episode_id+'/s0')
    call_ok,feedback,action=_format_call_check(first['text'],fixture)
    second_messages=format_messages(fixture,1,first_response=first['text'],feedback=feedback)
    second=solver.generate_no_gold(messages=second_messages,policy=POLICY,request_id=episode_id+'/s1')
    answer=None;error=None
    try:
        parsed=refinement.parse_action(second['text'],remaining_requests=1)
        if set(parsed)!={'action','answer'} or parsed['action']!='answer':raise ValueError('ANSWER_ONLY_FIELDS_REQUIRED')
        answer=parsed['answer']
    except (ValueError,TypeError,KeyError) as exc:error=type(exc).__name__+':'+str(exc)
    answer_match=answer==fixture['expected_answer']
    answer_ok=call_ok and feedback.get('status')=='FORMAT_STUB_RETURN' and answer_match
    value=dict(episode_id=episode_id,fixture_id=fixture['id'],fixture_sha256=fingerprint(fixture),
        actor_protocol_sha256=identity['actor_protocol_sha256'],model_calls=2,requests=[episode_id+'/s0',episode_id+'/s1'],
        responses=[first,second],call_action=action,call_correct=call_ok,public_feedback=feedback,
        feedback_in_second_wire=second_messages,answer=answer,answer_correct=answer_ok,
        answer_matches_reference=answer_match,answer_error=error,
        passed=call_ok and answer_ok,real_worker_calls=0,real_skill_calls=0,math_score=False,
        meaning='synthetic format and public-return handling only; not autonomous reuse or math accuracy')
    value['locked_sha256']=fingerprint(value);immutable(target,value);return value


def run(authorization):
    plan=verify();check_authorization(plan,authorization)
    schedule,tasks=schedule_and_tasks(plan);fixtures=format_fixtures();identity=actor_manifest()
    LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as handle:
        fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,DEADLINE);current=None
        request_folders={item['episode_id']+f'/s{i}':episode_folder(item) for item in schedule for i in range(4)}
        request_folders.update({f'{RUN.name}/format/{f["id"]}/s{i}':LIVE/'format'/f['id'] for f in fixtures for i in range(2)})
        def health():
            check_health(budget,clock,request_folders)
        try:
            # Fixed finite connection/format gate before any Train dispatch.
            for seq,f in enumerate(fixtures):
                eid=f'{RUN.name}/format/{f["id"]}';current=dict(stage='format',sequence=seq,fixture_id=f['id'],episode_id=eid)
                verify();health();folder=LIVE/'format'/f['id']
                if (folder/'Locked.json').exists():
                    if read(folder/'Locked.json')['fixture_sha256']!=fingerprint(f):raise ValueError('FORMAT_LOCK_DRIFT')
                    continue
                expected_first=format_messages(f,0)
                def validate_format(messages,policy,request_id):
                    if asdict(policy)!=asdict(POLICY) or request_id not in {eid+'/s0',eid+'/s1'}:raise ValueError('FORMAT_REQUEST_ID_OR_POLICY')
                    if len(messages)!=2 or messages[0]!={'role':'system','content':FORMAT_SYSTEM}:raise ValueError('FORMAT_SYSTEM_DRIFT')
                    if request_id.endswith('/s0'):
                        if messages!=expected_first:raise ValueError('FORMAT_FIRST_WIRE_DRIFT')
                    else:
                        firsts=[x['payload']['response'] for x in EvidenceStore(folder/'response_cache.jsonl').records() if x['payload']['request_id']==eid+'/s0']
                        if len(firsts)!=1:raise ValueError('FORMAT_SECOND_WITHOUT_FIRST_RESPONSE')
                        _,fb,_=_format_call_check(firsts[0]['text'],f)
                        if messages!=format_messages(f,1,first_response=firsts[0]['text'],feedback=fb):raise ValueError('FORMAT_SECOND_WIRE_DRIFT')
                solver=SiliconFlowSolver(folder,budget,clock=clock,network_policy=plan['network_policy'],authorization=authorization_grant(budget),
                    health=health,allowed_request_ids={eid+'/s0',eid+'/s1'},message_validator=validate_format)
                print(canonical(dict(event='FORMAT_START',**current)),flush=True)
                run_format_fixture(f,solver,folder,episode_id=eid,identity=identity)
                print(canonical(dict(event='FORMAT_COMPLETE',**current,budget=budget.snapshot())),flush=True)
            if not all(read(LIVE/'format'/f['id']/'Locked.json')['passed'] for f in fixtures):
                raise PilotStop('FORMAT_GATE_FAILED_NO_TRAIN_DISPATCH')
            for item in schedule:
                current=dict(stage='train',**item);verify();health();root=episode_folder(item)
                if (root/'Locked.json').exists():score_locked(item,plan);continue
                task=tasks[item['task_id']];eid=item['episode_id']
                def validator(messages,policy,request_id):
                    if asdict(policy)!=asdict(POLICY):raise ValueError('FOUR_SLOT_POLICY_DRIFT')
                    check_messages(messages,identity,problem=task.problem,request_id=request_id,episode_id=eid)
                solver=SiliconFlowSolver(root,budget,clock=clock,network_policy=plan['network_policy'],authorization=authorization_grant(budget),
                    health=health,allowed_request_ids={eid+f'/s{i}' for i in range(4)},message_validator=validator)
                print(canonical(dict(event='EPISODE_START',**current)),flush=True)
                with scope():
                    bp.capacity_check(task,[])
                    locked=NoGoldMathController(solver,root/'controller.jsonl',policy=POLICY,tools=None,library=None).solve(task,episode_id=eid,sequence=item['sequence'],resume=True)
                if locked['model_calls']!=4 or locked['operator_events'] or locked['tool_seconds']!=0:raise RuntimeError('TEXT_ONLY_EXECUTION_INVARIANT')
                immutable(root/'Locked.json',locked);score_locked(item,plan)
                print(canonical(dict(event='EPISODE_COMPLETE',**current,budget=budget.snapshot())),flush=True)
        except BaseException as exc:
            immutable(LIVE/'interruptions'/f'{time.time_ns()}.json',dict(current=current,error_type=type(exc).__name__,reason=str(exc),
                budget=budget.snapshot(),no_auto_resend=True,all_unfinished_units_retained=True,clock_not_reset=True))
            raise
        result=dict(status='EXECUTION_COMPLETE_ANALYSIS_PENDING',math_episodes=40,format_fixtures=4,budget=budget.snapshot(),
            real_worker_calls=0,registered_math_operations=0,teacher_requests=0,other_model_requests=0,
            mathematical_probe_only=True,format_outcomes_not_math_accuracy=True,future_payload_read=False)
        immutable(LIVE/'Completion.json',result);return result


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command',choices=['manifest','provider-manifest','verify','run'])
    parser.add_argument('--authorization',type=Path)
    args=parser.parse_args()
    result=actor_manifest() if args.command=='manifest' else provider_manifest() if args.command=='provider-manifest' else verify() if args.command=='verify' else run(args.authorization)
    print(canonical(result))
