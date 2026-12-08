"""Fixed SSH-local Qwen adapter; existing controller, projection, parser and scorer."""
import argparse
from contextlib import contextmanager
from dataclasses import asdict
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import selectors
import shlex
import subprocess
import sys
import time
from unittest.mock import patch
import run_lightweight_actor_probe as old
from failure_evo.contracts import canonical,fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable,require_lock
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.workflow_protocol_v2 import PreparedRequest,Limits,PreflightRejected
from failure_evo.math_scalar_protocol import grade_locked
from code_math.no_gold import PublicMathTask,NoGoldMathController
from request_time_guard import RunClock,NotSentTimeBudget

REPO=Path(__file__).resolve().parents[1]
RUN=REPO/'runs/remote_qwen_train_probe_20261130'
LIVE=RUN/'real_01'
HOST='gpu@100.70.150.104'
REMOTE='/home/gpu/work/flowevo_remote_qwen_train_probe_20261130'
PYTHON='/home/gpu/venvs/gpu312/bin/python'
GENERATION=dict(model='local/Qwen3-1.7B',enable_thinking=False,do_sample=False,
    use_model_defaults=False,max_new_tokens=4096)
read=old.read;sha=old.sha

def prepare_local(messages,*,limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=0,json_output=False):
    if temperature!=0 or json_output or limits.output_tokens!=4096:raise ValueError('FROZEN_LOCAL_LIMITS')
    body=dict(GENERATION,messages=messages);wire=canonical(body);size=len(wire.encode());upper=size+2048
    info=dict(serialized_utf8_bytes=size,conservative_input_token_upper=upper,
        output_token_upper=4096,actual_tokenizer_combined_context_cap=32768)
    if size>limits.wire_bytes or upper>32768:raise PreflightRejected('INPUT_CAP',info)
    return PreparedRequest(wire,hashlib.sha256(wire.encode()).hexdigest(),upper,4096,canonical(info))

@contextmanager
def scope():
    with old.base.scope(),patch.object(old.bp,'prepare',prepare_local):yield

def verify():
    p=read(RUN/'Freeze.json');receipt=read(RUN/'Freeze_Receipt.json')
    if fingerprint(p)!=receipt['protocol_sha256']:raise ValueError('FREEZE_DRIFT')
    for name,h in p['files'].items():
        if name.startswith('private/'):continue
        if '..' in Path(name).parts or Path(name).is_absolute() or 'future' in name.lower():raise ValueError('INVALID_FROZEN_FILE')
        if sha(RUN/name)!=h:raise ValueError('FILE_DRIFT:'+name)
    for name,h in p['sources'].items():
        if sha(REPO/name)!=h:raise ValueError('SOURCE_DRIFT:'+name)
    auth=read(RUN/'Authorization_Record.json')
    if auth.get('protocol_sha256')!=fingerprint(p) or not auth.get('user_authorized'):raise ValueError('AUTHORIZATION_BINDING')
    return p

class Session:
    def __init__(self,plan,clock):
        self.plan=plan;self.clock=clock;self.pid=None;self.closed=False
        command=shlex.join(['timeout','--signal=TERM','--kill-after=10s','7200s',PYTHON,'-u','-B',REMOTE+'/qwen_local_probe_worker.py',REMOTE])
        self.err=(LIVE/'remote_stderr.log').open('ab')
        self.proc=subprocess.Popen(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=12',HOST,command],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=self.err,bufsize=0)
        self.selector=selectors.DefaultSelector();self.selector.register(self.proc.stdout,selectors.EVENT_READ)
        self.buffer=b''
        try:
            boot=self.receive(30,'boot');deployment=read(RUN/'Deployment.json')
            if boot.get('kind')!='BOOT' or boot.get('run_id')!=RUN.name or boot.get('worker_sha256')!=deployment['worker_sha256']:raise ValueError('REMOTE_BOOT_IDENTITY')
            self.pid=boot['pid'];ready=self.receive(120,'load')
            if ready.get('kind')!='READY':raise RuntimeError('REMOTE_READY_REQUIRED:'+canonical(ready))
            payload=ready['payload']
            if any(payload[k]!=v for k,v in dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),pid=self.pid,
                worker_sha256=deployment['worker_sha256'],model_identity_sha256=fingerprint(deployment['model_identity'])).items()):
                raise ValueError('REMOTE_IDENTITY_MISMATCH')
            if payload['effective_generation_config']['do_sample'] is not False:raise ValueError('EFFECTIVE_SAMPLING_DRIFT')
            immutable(LIVE/'Remote_Ready.json',payload)
        except BaseException:
            self.close();raise
    def receive(self,seconds,request_id):
        stop=time.monotonic()+seconds;last=time.monotonic()
        while time.monotonic()<stop:
            if b'\n' in self.buffer:
                line,self.buffer=self.buffer.split(b'\n',1)
                return json.loads(line)
            events=self.selector.select(min(1,max(0,stop-time.monotonic())))
            if events:
                block=os.read(self.proc.stdout.fileno(),65536)
                if not block:raise RuntimeError('REMOTE_EOF_RESPONSE_INCOMPLETE')
                self.buffer+=block
                if len(self.buffer)>4194304:raise RuntimeError('RESPONSE_SIZE_CAP')
            if time.monotonic()-last>=15:
                print(canonical(dict(event='WAITING_REMOTE',request_id=request_id,
                    remaining_request_seconds=round(stop-time.monotonic(),1),remaining_run_seconds=round(self.clock.remaining(),1))),flush=True)
                last=time.monotonic()
        raise TimeoutError('TOTAL_REMOTE_REQUEST_DEADLINE')
    def send(self,packet):
        raw=(canonical(packet)+'\n').encode()
        self.proc.stdin.write(raw);self.proc.stdin.flush()
    def close(self):
        if self.closed:return
        began=time.monotonic();clean=False;error=None
        try:
            self.send(dict(command='close'));reply=self.receive(2,'close')
            self.proc.wait(timeout=max(.1,min(2,10-(time.monotonic()-began))))
            clean=reply.get('kind')=='CLOSED' and self.proc.returncode==0
        except Exception as exc:
            error=type(exc).__name__+':'+str(exc)
            # Kill only this run's remote Python PID after checking its command line.
            if self.pid is not None:
                code=("import os,signal,pathlib; p="+str(int(self.pid))+"; f=pathlib.Path('/proc')/str(p)/'cmdline'; "
                    "s=f.read_bytes() if f.exists() else b''; "
                    "assert not s or "+repr(REMOTE.encode())+" in s; "
                    "os.kill(p,signal.SIGKILL) if s else None")
                try:subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=3',HOST,shlex.join(['python3','-c',code])],timeout=max(.1,9.5-(time.monotonic()-began)),check=True,capture_output=True);clean=True
                except Exception:clean=False
            self.proc.kill()
            try:self.proc.wait(timeout=.5)
            except subprocess.TimeoutExpired:pass
        self.selector.close();self.err.close();self.closed=True
        immutable(LIVE/'Executor_Cleanup.json',dict(remote_pid=self.pid,stopped=clean,error=error,
            cleanup_seconds=time.monotonic()-began,ssh_returncode=self.proc.returncode))

class Solver:
    durable_replay=True
    def __init__(self,path,budget,session,clock,allowed,validator):
        self.path=Path(path);self.path.mkdir(parents=True,exist_ok=True)
        self.budget=budget;self.session=session;self.clock=clock;self.allowed=set(allowed);self.validator=validator
        self.events=EvidenceStore(self.path/'requests.jsonl')
    def generate_no_gold(self,*,messages,policy,request_id):
        if request_id not in self.allowed or asdict(policy)!=asdict(old.POLICY):raise ValueError('UNREGISTERED_REQUEST_OR_POLICY')
        self.validator(messages,request_id)
        prepared=prepare_local(messages);folder=self.path/'responses'/fingerprint(request_id)
        state=self.budget.request_state(request_id)
        if state is not None:
            if state['status']!='settled' or state['request_hash']!=prepared.sha256:raise RuntimeError('PENDING_REQUEST_NO_RESEND')
            saved=read(folder/'Response.json')
            if saved['request_sha256']!=prepared.sha256:raise ValueError('REPLAY_HASH')
            return saved
        if self.budget.blocking_requests():raise RuntimeError('UNKNOWN_OR_PENDING_GLOBAL_STOP')
        if self.clock.remaining()<640:
            self.events.append('NOT_SENT_TIME_BUDGET',dict(request_id=request_id,remaining=self.clock.remaining()),time.time())
            raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')
        stage='train' if '/train/' in request_id else 'integration'
        self.budget.reserve(prepared.input_upper,4096,job_id=stage,capability='remote-local-actor',request_id=request_id,request_hash=prepared.sha256)
        immutable(folder/'Request.json',dict(request_id=request_id,body=prepared.body,request_sha256=prepared.sha256,preflight=prepared.measures))
        self.events.append('REMOTE_DISPATCH',dict(request_id=request_id,wire_sha256=prepared.sha256,stage=stage),time.time())
        try:
            self.session.send(dict(request_id=request_id,request_sha256=prepared.sha256,body=prepared.body))
            packet=self.session.receive(600,request_id)
            if packet.get('kind')!='RESULT':raise RuntimeError('REMOTE_ERROR:'+canonical(packet))
            raw=packet['payload'];immutable(folder/'Raw_Response.json',raw)
            if raw['request_id']!=request_id or raw['request_sha256']!=prepared.sha256:raise ValueError('RESPONSE_IDENTITY')
            if raw['model_identity_sha256']!=fingerprint(read(RUN/'Model_Identity.json')) or raw['do_sample'] is not False or raw['enable_thinking'] is not False:raise ValueError('RESPONSE_MODEL_CONFIG')
            usage=raw['usage']
            if usage['prompt_tokens']>prepared.input_upper or usage['completion_tokens']>4096 or usage['total_tokens']!=usage['prompt_tokens']+usage['completion_tokens']:raise ValueError('USAGE_BOUNDS')
            response=dict(text=raw['text'],usage=usage,model=raw['model'],finish_reason=raw['finish_reason'],
                request_sha256=prepared.sha256,response_id=request_id,reasoning_tokens=0,
                reasoning_tokens_accounting='THINKING_DISABLED',gold_exposed=False,origin='REMOTE_LOCAL_QWEN',
                generation_seconds=raw['generation_seconds'])
            immutable(folder/'Response.json',response)
            self.budget.settle(request_id,usage['total_tokens'],cost_microusd=0)
            self.events.append('RESPONSE_COMPLETE',dict(request_id=request_id,response_sha256=fingerprint(response)),time.time())
            return response
        except BaseException:
            self.budget.settle(request_id);raise

def run():
    plan=verify();LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        if (LIVE/'budget.jsonl').exists():raise RuntimeError('CONSUMED_RUN_REQUIRES_EXPLICIT_RECOVERY_NO_AUTO_RESTART')
        budget=PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
            max_calls=172,max_tokens=172*36864,max_tools=0,max_cost_microusd=0,
            token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,
            max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=7200)
        clock=RunClock(budget,plan['absolute_deadline_utc']);session=None;current=None
        try:
            session=Session(plan,clock)
            fixtures=read(RUN/'Format_Fixtures.json')['fixtures'];format_results=[]
            for f in fixtures:
                eid=f'{RUN.name}/integration/{f["id"]}';current=eid;folder=LIVE/'integration'/f['id']
                def valid(messages,rid):
                    if messages[0]!={'role':'system','content':old.FORMAT_SYSTEM}:raise ValueError('FORMAT_SYSTEM_DRIFT')
                    if rid.endswith('/s0') and messages!=old.format_messages(f,0):raise ValueError('FORMAT_INITIAL_DRIFT')
                    if rid.endswith('/s1'):
                        first=read(folder/'responses'/fingerprint(eid+'/s0')/'Response.json')['text']
                        _,fb,_=old._format_call_check(first,f)
                        if messages!=old.format_messages(f,1,first_response=first,feedback=fb):raise ValueError('FORMAT_FOLLOWUP_DRIFT')
                solver=Solver(folder,budget,session,clock,[eid+'/s0',eid+'/s1'],valid)
                result=old.run_format_fixture(f,solver,folder,episode_id=eid,identity=read(RUN/'Actor_Protocol.json'))
                format_results.append(result);print(canonical(dict(event='FORMAT_FINISHED',fixture=f['id'],passed=result['passed'])),flush=True)
            fixture=PublicMathTask('engineering-product','Compute the product of 17 and 23.')
            schedule=read(RUN/'Train/Probe_Schedule.json');tasks={x['task_id']:PublicMathTask.parse(x) for x in read(RUN/'Train/Probe_Tasks.json')}
            work=[dict(sequence=-1,task_id=fixture.task_id,episode_id=f'{RUN.name}/integration/controller',task=fixture)]
            work += [dict(**x,task=tasks[x['task_id']]) for x in schedule]
            for item in work:
                task=item['task'];eid=item['episode_id'];current=eid
                root=LIVE/('integration' if item['sequence']==-1 else 'episodes')/task.task_id
                def valid_math(messages,rid):
                    with scope():body=old.bp.validate_actor_messages(messages)
                    if body['problem']!=task.problem or body['catalog'] or rid!=eid+f'/s{4-body["remaining_requests"]}':raise ValueError('MATH_WIRE_DRIFT')
                solver=Solver(root,budget,session,clock,[eid+f'/s{i}' for i in range(4)],valid_math)
                print(canonical(dict(event='EPISODE_START',episode_id=eid,sequence=item['sequence'])),flush=True)
                with scope():
                    locked=NoGoldMathController(solver,root/'controller.jsonl',policy=old.POLICY,tools=None,library=None).solve(task,episode_id=eid,sequence=item['sequence'],resume=True)
                if locked['model_calls']!=4 or locked['operator_events'] or locked['tool_seconds']!=0:raise ValueError('FOUR_SLOT_TEXT_ONLY_INVARIANT')
                immutable(root/'Locked.json',locked);require_lock(locked,root/'controller.jsonl')
                if item['sequence']==-1:
                    gate=dict(engineering_chain='PASS',format_fixtures_passed=sum(x['passed'] for x in format_results),
                        format_fixtures_total=4,fixture_final_delivery=locked['delivery_status'],
                        synthetic_scalar_score=grade_locked(locked,'391'),real_worker_calls=0,
                        continue_train=True,basis='All12 bounded requests completed with matching identity, token bounds, accounting and the unchanged controller. Model format performance is reported separately; no semantic threshold screens Train tasks.')
                    immutable(LIVE/'Integration_Result.json',gate);print(canonical(dict(event='INTEGRATION_COMPLETE',**gate)),flush=True)
                    continue
                if sha(RUN/'private/Probe_Scoring.json')!=plan['files']['private/Probe_Scoring.json']:raise ValueError('SCORING_HASH')
                reference=read(RUN/'private/Probe_Scoring.json')[task.task_id]
                score=dict(task_id=task.task_id,math_verdict=grade_locked(locked,reference['gold_answer']),
                    scorer_version='exact-scalar-v2',locked_sha256=locked['locked_sha256'],
                    reference_sha256=fingerprint(reference),private_feedback_to_actor=False)
                immutable(root/'score.json',score)
                print(canonical(dict(event='EPISODE_COMPLETE',sequence=item['sequence'],task_id=task.task_id,
                    verdict=score['math_verdict'],calls=budget.calls,remaining_seconds=round(clock.remaining(),1))),flush=True)
            result=dict(status='EXECUTION_COMPLETE_ANALYSIS_PENDING',math_episodes=40,integration_requests=12,
                budget=budget.snapshot(),external_model_api_requests=0,future_content_reads=0,teacher_requests=0)
            immutable(LIVE/'Completion.json',result);return result
        except BaseException as exc:
            immutable(LIVE/'Interruption.json',dict(current=current,error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),automatic_retry=False))
            raise
        finally:
            if session is not None:session.close()

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['verify','run']);args=parser.parse_args()
    result=verify() if args.command=='verify' else run()
    print(canonical(result if args.command=='run' else dict(status='VERIFIED',protocol_sha256=fingerprint(result))))
