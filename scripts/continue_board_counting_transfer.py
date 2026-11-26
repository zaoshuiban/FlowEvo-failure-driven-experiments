"""Linked continuation: preserve TRAIN, acquire within the original send/fee/time caps."""
from contextlib import contextmanager, ExitStack
from dataclasses import asdict
import argparse
import datetime as dt
import fcntl
import json
import math
from pathlib import Path
import shutil
import time
from types import SimpleNamespace
from unittest.mock import patch

import board_counting_run as old
from failure_evo.contracts import canonical, fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable, HostValidationReviewRequired
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop, IsolatedCodeSandbox, write_json
from failure_evo.run_health import trusted_usage
from failure_evo.deadline_transport import receipt_at
from failure_evo.teacher_deadline_read import post_teacher_with_deadline, VERSION as TRANSPORT_VERSION
from memory.primitive_store import PrimitiveStore
from request_time_guard import RunClock, require_time, TEACHER_POSTPROCESS_SECONDS, NotSentTimeBudget

PARENT=old.p.RUN
REPO=old.p.REPO
RUN=REPO/'runs/board_counting_continuation_20261126'
LIVE=RUN/'real_01'
OUT=REPO/'reports/board_counting_continuation_20261126'
OLD_UNKNOWN='acquire/board_job_1/teacher/1'
ATTEMPTS={'board_job_1':1,'board_job_2':2}
read=old.p.read
sha=old.p.sha
rows=old.rows


def physical(job,attempt):return f'{RUN.name}/acquire/{job}/teacher/{attempt+1}'


def prepare():
    if (RUN/'Continuation_Freeze.json').exists():return verify()
    root=old.verify();old.verify_jobs();old.check_authorization(root,PARENT/'Authorization.json')
    assert read(RUN/'Transport_Acceptance.json')['passed']
    old_budget=old.account(root);snapshot=old_budget.snapshot()
    assert snapshot['calls']==49 and snapshot['tool_calls']==0 and old_budget.blocking_requests()==[OLD_UNKNOWN]
    original_rows=rows(PARENT/'real_01/budget.jsonl')
    deadline=original_rows[0]['payload']['deadline']
    assert deadline-time.time()>790
    original_http=PARENT/'real_01/channel/http'/fingerprint(OLD_UNKNOWN)
    wire=read(PARENT/'real_01/channel/requests/acquire/board_job_1/teacher/1/request.json')
    recovered=receipt_at(original_http,OLD_UNKNOWN,fingerprint(wire))
    if recovered is not None:raise RuntimeError('TRUSTED_ORIGINAL_FOUND_USE_REPLAY_BRANCH_BEFORE_FREEZING')
    candidates=[f for f in PARENT.rglob('*response*') if f.is_file() and '/train/' not in str(f)]
    assert candidates==[original_http/'response.partial.bin']
    immutable(RUN/'Original_Response_Recovery_Audit.json',dict(
        original_request_id=OLD_UNKNOWN,wire_sha256=fingerprint(wire),
        scope='One bounded read-only inspection of original transport/request directory, raw cache names, .tmp files and available receipt markers. Direct stdlib HTTP path has no SDK/proxy cache.',
        response_files=[dict(path=str(f),bytes=f.stat().st_size,sha256=sha(f)) for f in candidates],
        temporary_files=[str(f) for f in PARENT.rglob('*.tmp')],complete_response_found=False,
        provider_response_id=None,request_level_retrieval='No accessible identity-bound receipt endpoint is documented for this Chat Completion and no provider response ID was obtained. No invented query, balance-based answer inference or new POST used for lookup.',
        official_docs=['https://api-docs.deepseek.com/api/create-chat-completion/','https://api-docs.deepseek.com/quick_start/rate_limit/'],
        old_unknown_state_and_reserve_preserved=True,new_send_is_replacement_not_replay=True,
        late_original_rule='Preserve identity and chronology; do not replace a newly evaluated candidate based on favorable outcomes. No ongoing polling.'))
    assets=['Baseline/Cards.json','Baseline_Manifest.json','Train_Records.json','Train_Public_Tasks.json',
        'Selected_Learning_Jobs.json','Effective_Validation_Policy.json','Allowed_Training_References.json',
        'Binding_Example.json','Future_Public_Tasks.json','Future_Task_Manifest.json','Future_Schedule.json',
        'Schedule.json','Panel_Freeze.json','private/Future_Scoring.json','private/Training_References.json',
        'sources/board_job_1.json','sources/board_job_2.json']
    for rel in assets:
        target=RUN/rel;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(PARENT/rel,target);assert sha(target)==sha(PARENT/rel)
    mapping=dict(original_run=PARENT.name,original_protocol_sha256=fingerprint(root),
        training=[dict(task_id=x['task_id'],action='REUSE_LOCKED_ORIGINAL_NO_MODEL_NO_RESCORE',
            lock=str(PARENT/'real_01/train'/x['task_id']/'Locked.json'),score=str(PARENT/'real_01/train'/x['task_id']/'score.json'))
            for x in read(PARENT/'Train_Records.json')],
        jobs=[dict(job_id=j,old_sends=1 if j=='board_job_1' else 0,new_sends_cap=n,
            new_request_ids=[physical(j,i) for i in range(n)],
            reason='Unknown old send consumes one of two per-job sends; only one complete replacement opportunity remains.' if j=='board_job_1' else 'Initial plus one feedback revision if needed.') for j,n in ATTEMPTS.items()],
        future_original_episode_ids=[x['episode_id'] for x in read(RUN/'Schedule.json')],
        original_unknown=OLD_UNKNOWN,original_unknown_reservation_microusd=234777,
        global_unknown_exception='Only this explicitly archived original request is excluded from new-run blocking; its full reserve is subtracted from the remaining shared ceiling. Any new unknown stops immediately.')
    immutable(RUN/'Continuation_Mapping.json',mapping)
    # Preserve the entire closed archive, including Completion and the original budget.
    immutable(RUN/'Original_Archive_Manifest.json',{str(f.relative_to(PARENT)):sha(f) for f in PARENT.rglob('*') if f.is_file() and f.suffix not in ('.lock',) and '__pycache__' not in str(f)})
    immutable(RUN/'Combined_Budget_Baseline.json',dict(original_snapshot=snapshot,
        original_budget_path=str(PARENT/'real_01/budget.jsonl'),original_budget_sha256=sha(PARENT/'real_01/budget.jsonl'),
        original_completion_sha256=sha(PARENT/'real_01/Completion.json'),
        absolute_deadline_epoch=deadline,absolute_deadline_utc=dt.datetime.fromtimestamp(deadline,dt.timezone.utc).isoformat(),
        old_elapsed_time_not_reset=True,old_charge_and_reserve_not_released=True,
        continuation_cost_ceiling_microusd=14000000-snapshot['charged_or_reserved_cost_microusd'],
        combined_cost_ceiling_microusd=14000000,teacher_new_cap=3,teacher_combined_cap=4,
        actor_new_cap=192,model_new_cap=195,model_combined_cap=244,
        validation_worker_new_cap=27,formal_worker_new_cap=96,worker_new_cap=123,
        parameter_cases_unchanged=6,source_score_new_cap=6,future_score_new_cap=48))
    for job in ATTEMPTS:
        immutable(RUN/'Teacher_Request_Previews'/f'{job}.json',old.learning.wire_for(old.teacher_messages(job)))
    assert read(RUN/'Teacher_Request_Previews/board_job_1.json')==wire
    new_ids=[physical(j,i) for j,n in ATTEMPTS.items() for i in range(n)]
    original_ids={x['payload']['request_id'] for x in original_rows if x['kind']=='RESERVED'}
    assert len(new_ids)==len(set(new_ids))==3 and not set(new_ids)&original_ids
    schedule=read(RUN/'Schedule.json')
    assert len(schedule)==48 and schedule==read(PARENT/'Schedule.json')
    assert len({x['task_id'] for x in schedule})==24
    assert all((PARENT/'real_01/train'/x['task_id']/'Locked.json').exists() for x in read(RUN/'Train_Records.json'))
    upper=192*math.ceil(36864*1.2)+3*math.ceil(163840*3.96)
    assert snapshot['charged_or_reserved_cost_microusd']+upper<=14000000
    immutable(RUN/'Continuation_Acceptance.json',dict(passed=True,real_model_requests=0,worker_calls=0,
        training_locks_reused=12,training_runner_not_called=True,original_future_schedule_equal=True,
        unique_new_teacher_ids=new_ids,old_unknown_id_not_reused=True,original_teacher_wire_equal=True,
        model_total_upper=49+195,teacher_total_upper=1+3,worker_new_upper=123,
        remaining_conservative_reservation_upper_microusd=upper,
        combined_conservative_reservation_upper_microusd=snapshot['charged_or_reserved_cost_microusd']+upper,
        original_deadline_utc=dt.datetime.fromtimestamp(deadline,dt.timezone.utc).isoformat(),
        inherited_actor_and_worker_sources_verified=True,all_private_and_public_assets_identical=True))
    scripts=['scripts/continue_board_counting_transfer.py','FlowEvo/src/failure_evo/teacher_deadline_read.py',
             'tests/test_teacher_deadline_read.py']
    files=[f for f in RUN.rglob('*') if f.is_file() and 'offline_fixtures' not in str(f)
           and f.name not in {'Transport_Acceptance_Sandbox_Blocked.json','Prepare_Output.json'}]
    plan=dict(run_id=RUN.name,version='board-continuation-original-four-sends-v1',
        parent_run=PARENT.name,parent_protocol_sha256=fingerprint(root),
        budget=dict(root['budget'],teacher_requests=3,actor_requests=192,validation_workers=27,
            formal_worker_cap=96,total_worker_cap=123,max_model_requests=195,
            max_cost_microusd=14000000-snapshot['charged_or_reserved_cost_microusd']),
        parent_protocol_unchanged=True,wire_unchanged=True,streaming_unchanged=False if wire['stream'] else True,
        teacher_read_transport_version=TRANSPORT_VERSION,teacher_read_policy='Wait under same600s total deadline, no separate120s idle cutoff; existing10s cleanup.',
        actor_transport_unchanged=True,policy=root['policy'],network_policy=root['network_policy'],worker=root['worker'],
        absolute_deadline_utc=read(RUN/'Combined_Budget_Baseline.json')['absolute_deadline_utc'],
        per_job_new_sends=ATTEMPTS,new_unknown_stops=True,old_unknown_retained=OLD_UNKNOWN,
        files={str(f.relative_to(RUN)):sha(f) for f in files},sources={f:sha(REPO/f) for f in scripts})
    immutable(RUN/'Continuation_Freeze.json',plan)
    immutable(RUN/'Continuation_Freeze_Receipt.json',dict(sha256=fingerprint(plan)))
    # Current explicit user direction authorizes repair and a linked continuation;
    # choose the original four-send option, not a fifth or a new fee envelope.
    immutable(RUN/'Continuation_Authorization.json',dict(user_authorized=True,
        source='Current user instruction: 处理这次中断，沿用已经冻结的实验继续做；新的发送按一次新请求记录；原未知占1次，原上限下最多3次新发送。',
        original_authorization_ref=str(PARENT/'Authorization.json'),original_authorization_sha256=sha(PARENT/'Authorization.json'),
        continuation_protocol_sha256=fingerprint(plan),endpoint='https://api.deepseek.com/chat/completions',
        additional_money_authorized=0,combined_ceiling_usd=14,new_teacher_sends=3,combined_teacher_sends=4,
        new_actor_cap=192,original_clock_not_reset=True,unchanged_data_scope=read(PARENT/'Authorization.json')['data_scope']))
    OUT.mkdir(parents=True,exist_ok=True)
    return verify()


def verify():
    old.verify();old.verify_jobs()
    plan=read(RUN/'Continuation_Freeze.json')
    assert fingerprint(plan)==read(RUN/'Continuation_Freeze_Receipt.json')['sha256']
    for rel,h in plan['sources'].items():
        if sha(REPO/rel)!=h:raise ValueError('CONTINUATION_CODE_DRIFT:'+rel)
    for rel,h in plan['files'].items():
        if sha(RUN/rel)!=h:raise ValueError('CONTINUATION_INPUT_DRIFT:'+rel)
    for rel,h in read(RUN/'Original_Archive_Manifest.json').items():
        if sha(PARENT/rel)!=h:raise ValueError('ORIGINAL_ARCHIVE_CHANGED:'+rel)
    auth=read(RUN/'Continuation_Authorization.json')
    if not auth['user_authorized'] or auth['continuation_protocol_sha256']!=fingerprint(plan):raise PermissionError('CONTINUATION_AUTHORIZATION_REQUIRED')
    if auth['original_authorization_sha256']!=sha(PARENT/'Authorization.json'):raise PermissionError('ORIGINAL_AUTHORIZATION_DRIFT')
    old.check_authorization(old.verify(),PARENT/'Authorization.json')
    return plan


class CombinedBudget:
    def __init__(self,shared):self.shared=shared;self.origin=read(RUN/'Combined_Budget_Baseline.json')
    def __getattr__(self,name):return getattr(self.shared,name)
    @property
    def remaining_seconds(self):return max(0,min(self.shared.remaining_seconds,self.origin['absolute_deadline_epoch']-time.time()))
    def check(self):
        if sha(self.origin['original_budget_path'])!=self.origin['original_budget_sha256']:raise PilotStop('OLD_LEDGER_CHANGED')
        if self.remaining_seconds<=0:raise NotSentTimeBudget('ORIGINAL_CLOCK_EXPIRED')
    def reserve_network(self,*args,**kwargs):self.check();return self.shared.reserve_network(*args,**kwargs)
    def tool(self,**kwargs):self.check();return self.shared.tool(**kwargs)
    def snapshot(self):
        s=self.shared.snapshot();previous=self.origin['original_snapshot']
        s['combined_calls']=s['calls']+previous['calls']
        s['combined_charged_or_reserved_cost_microusd']=s['charged_or_reserved_cost_microusd']+previous['charged_or_reserved_cost_microusd']
        s['retained_original_unknown']=[OLD_UNKNOWN];s['original_clock_remaining_seconds']=self.remaining_seconds
        assert s['combined_calls']<=244 and s['combined_charged_or_reserved_cost_microusd']<=14000000
        return s


def account(plan):
    b=read(RUN/'Combined_Budget_Baseline.json')
    shared=PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=195,max_tokens=192*36864+3*163840,max_tools=123,
        max_cost_microusd=b['continuation_cost_ceiling_microusd'],token_rate_microusd_per_million=1200000,
        model_rates={'teacher':[3960000,3960000]},tool_cost_upper_microusd=0,
        max_tool_milliseconds=123*15000,tool_milliseconds_upper=15000,wall_seconds=43200)
    # The wrapper/clock enforce the original fixed end even though the physical
    # child ledger is opened now; its nominal lifetime cannot extend execution.
    return CombinedBudget(shared)


class WorkerBudget:
    def __init__(self,budget,phase):self.shared=budget;self.phase=phase
    def __getattr__(self,name):return getattr(self.shared,name)
    def tool(self,**kwargs):
        rid=kwargs['request_id'];used=[x['payload'] for x in rows(self.shared.path) if x['kind']=='RESERVED' and x['payload']['kind']=='tool']
        if self.phase=='validation':
            assert 'acquire_validation' in rid
            job=next(j for j in ATTEMPTS if '/'+j+'/' in rid)
            if sum('acquire_validation' in x['request_id'] for x in used)>=27 or sum('/'+job+'/' in x['request_id'] for x in used)>=9*ATTEMPTS[job]:raise PilotStop('VALIDATION_PHASE_CAP')
        elif '/future/' not in rid or sum('/future/' in x['request_id'] for x in used)>=96:raise PilotStop('FUTURE_PHASE_CAP')
        return self.shared.tool(**kwargs)


def teacher_folder(job,attempt):return LIVE/'channel/requests/acquire'/job/'teacher'/str(attempt+1)


def settle_response(budget,job,attempt,raw,wire):
    usage=trusted_usage(raw);rid=physical(job,attempt)
    if raw.get('model')!='deepseek-v4-pro' or not usage:budget.settle(rid);raise PilotStop('MODEL_OR_USAGE_UNVERIFIABLE')
    upper=len(canonical(wire).encode())+256
    if usage['input_tokens']>upper or usage['output_tokens']>32768:budget.settle(rid);raise PilotStop('USAGE_EXCEEDS_BOUND')
    cost=math.ceil((usage['input_tokens']*1320000+usage['output_tokens']*3960000)/1e6)
    if budget.request_state(rid)['status']!='settled':budget.settle(rid,tokens=usage['total_tokens'],cost_microusd=cost)
    folder=teacher_folder(job,attempt);write_json(folder/'response.json',raw)
    immutable(folder/'receipt.json',dict(request_id=rid,wire_sha256=fingerprint(wire),usage=usage,
        provider_usage=raw.get('usage'),model_response=raw.get('model'),system_fingerprint=raw.get('system_fingerprint'),
        reasoning_tokens=raw.get('usage',{}).get('completion_tokens_details',{}).get('reasoning_tokens'),
        peak_uncached_microusd=cost,original_unknown_not_settled=True,transport_version=TRANSPORT_VERSION))


def reconcile_durable(budget):
    for job,n in ATTEMPTS.items():
        for attempt in range(n):
            f=teacher_folder(job,attempt)
            if not(f/'request.json').exists():continue
            wire=read(f/'request.json');rid=physical(job,attempt)
            if (f/'response.json').exists():
                settle_response(budget,job,attempt,read(f/'response.json'),wire);continue
            complete=receipt_at(LIVE/'channel/http'/fingerprint(rid),rid,fingerprint(wire))
            if complete:
                receipt,body=complete
                if receipt['http_status']!=200:raise PilotStop('DURABLE_HTTP_ERROR')
                settle_response(budget,job,attempt,json.loads(body),wire)


class Teacher(old.learning.TeacherTransport):
    def request(self,messages,*,json_output=False):
        if not self.authorized or self.dry or not json_output or self.phase!='acquire' or self.role!='teacher':raise PilotStop('AUTHORIZED_TEACHER_ONLY')
        verify();self.ordinal+=1;attempt=self.ordinal-1;job=self.job
        if job not in ATTEMPTS or not 0<=attempt<ATTEMPTS[job]:raise PilotStop('PER_JOB_ORIGINAL_SEND_CAP')
        rid=physical(job,attempt);folder=teacher_folder(job,attempt);wire=old.learning.wire_for(messages)
        if (folder/'response.json').exists():
            if read(folder/'request.json')!=wire:raise PilotStop('REPLAY_WIRE_DRIFT')
            return read(folder/'response.json')
        if self.budget.blocking_requests():raise PilotStop('NEW_UNKNOWN_STOP_NO_RESEND')
        if (folder/'request.json').exists() or self.budget.request_state(rid):raise PilotStop('REQUEST_ALREADY_CONSUMED')
        if len(list((LIVE/'channel/requests/acquire').glob('*/teacher/*/request.json')))>=3:raise PilotStop('THREE_NEW_TEACHER_SEND_CAP')
        upper=len(canonical(wire).encode())+256
        if upper>131072:raise PilotStop('TEACHER_WIRE_CAP')
        require_time(self.clock,rid,self.root,postprocess_seconds=TEACHER_POSTPROCESS_SECONDS)
        self.budget.reserve_network(upper,32768,job_id='acquire/'+job,capability='teacher',request_id=rid,
            request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=self.cfg['network'])
        write_json(folder/'request.json',wire)
        from failure_evo.model_api import configured_api_key
        require_time(self.clock,rid,self.root,postprocess_seconds=TEACHER_POSTPROCESS_SECONDS,reserved=True)
        events=EvidenceStore(self.root/'transport.jsonl')
        def emit(k,v):
            events.append(k,v,time.time())
            if k in ('REQUEST_PROGRESS','SEND_UNKNOWN','EXECUTOR_CLEANED'):print(canonical(dict(event=k,**v)),flush=True)
        receipt,body=post_teacher_with_deadline(wire,configured_api_key(),budget=self.budget,request_id=rid,
            policy=self.cfg['network'],folder=self.root/'http'/fingerprint(rid),emit=emit)
        if receipt['http_status']!=200:self.budget.settle(rid);raise PilotStop('TEACHER_HTTP_STATUS_'+str(receipt['http_status']))
        try:raw=json.loads(body)
        except ValueError:self.budget.settle(rid);raise
        settle_response(self.budget,job,attempt,raw,wire)
        return raw


@contextmanager
def reused_context(plan):
    deadline=plan['absolute_deadline_utc']
    ns=SimpleNamespace(RUN=RUN,OUT=OUT,LIVE=LIVE,REPO=REPO,DEADLINE=deadline,read=read,sha=sha,
        SOURCES={x['job_id']:x['source_task'] for x in old.jobs()},base=old.base,catalog=old.catalog,
        c=old.prior.c,p=old.prior.p,POLICY=old.POLICY)
    runtime=SimpleNamespace(Solver=old.actor_runtime.Solver,scope=old.observation.scope,capacity=old.capacity)
    with ExitStack() as stack:
        stack.enter_context(patch.object(old.learning,'p',ns))
        stack.enter_context(patch.object(old.learning,'messages_for',old.teacher_messages))
        stack.enter_context(patch.object(old.existing,'p',ns))
        stack.enter_context(patch.object(old.existing,'runtime',runtime))
        stack.enter_context(patch.object(old.existing,'verify',verify))
        stack.enter_context(patch.object(old.existing,'FrozenOperationRuntime',old.observed_runtime))
        stack.enter_context(patch.object(old.existing,'EvaluationBudget',lambda shared,cap:WorkerBudget(shared,'future')))
        yield


def run():
    plan=verify();LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,plan['absolute_deadline_utc'])
        reconcile_durable(budget)
        def health():
            budget.check()
            if budget.blocking_requests():raise PilotStop('NEW_UNKNOWN_STOP_NO_RESEND')
        results=[]
        try:
            with reused_context(plan):
                transport=Teacher(dict(absolute_deadline_utc=plan['absolute_deadline_utc'],network=plan['network_policy']),LIVE/'channel',budget,authorized=True,clock=clock)
                box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=WorkerBudget(budget,'validation'),
                    root=LIVE/'execution',timeout_seconds=5,absolute_deadline=plan['absolute_deadline_utc'])
                box.root.mkdir(parents=True,exist_ok=True)
                refs=read(RUN/'private/Training_References.json')
                validator=old.learning.inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:refs[tid]['gold_answer'],root=box.root)
                store=PrimitiveStore(str(LIVE/'library/primitives.json'),str(LIVE/'library/modules'))
                for job in ATTEMPTS:
                    dest=LIVE/'jobs'/job/'Result.json'
                    if dest.exists():result=read(dest)
                    else:
                        previous=feedback=None
                        for attempt in range(ATTEMPTS[job]):
                            health();print(canonical(dict(event='TEACHER_DELIVERY_START',job=job,attempt=attempt,request_id=physical(job,attempt))),flush=True)
                            raw,checked=old.learning.request_delivery(transport,job,attempt,previous,feedback)
                            if (checked.get('candidate') or {}).get('decision')=='decline':
                                result=dict(job_id=job,qualified=False,status='MODEL_DECLINED',attempts=attempt+1,reason=checked['candidate'].get('reason'));break
                            validation=old.learning.validate_delivery(job,attempt,checked,validator,store)
                            result=dict(job_id=job,qualified=validation['qualified'],status=validation['status'],attempts=attempt+1,
                                validation_ref=str(LIVE/'jobs'/job/f'attempt_{attempt}'/'Validation.json'))
                            if validation['qualified']:result['card']=validation['card'];break
                            previous,feedback=raw,validation['public_feedback']
                        immutable(dest,result)
                    results.append(result)
                immutable(LIVE/'Learning_Results.json',results)
                package=old.existing.freeze_package(plan,results)
                if package:old.existing.run_evaluation(plan,budget,clock,health)
            result=dict(status='EXECUTION_COMPLETE_SEMANTIC_REVIEW_PENDING' if package else 'ACQUISITION_NO_QUALIFIED_PACKAGE',
                results=results,qualified_count=sum(x['qualified'] for x in results),future_episodes=48 if package else 0,
                budget=budget.snapshot(),original_training_reused=12,training_rerun=0,original_unknown_preserved=True)
            immutable(LIVE/'Completion.json',result);return result
        except HostValidationReviewRequired as exc:
            write_json(LIVE/'Host_Review_Pending.json',dict(status='CANDIDATE_PARAMETER_BINDING_REVIEW_REQUIRED',path=str(exc),
                user_approval_needed=False,original_clock_continues=True,budget=budget.snapshot()))
            return dict(status='CANDIDATE_PARAMETER_BINDING_REVIEW_REQUIRED',path=str(exc))
        except BaseException as exc:
            immutable(LIVE/'interruptions'/str(time.time_ns()),dict(error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),unknown_reserve_preserved=True,no_auto_resend=True))
            raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','verify','run']);args=parser.parse_args()
    value=prepare() if args.command=='prepare' else verify() if args.command=='verify' else run()
    print(canonical(value))
