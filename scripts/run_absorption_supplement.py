"""Exactly one new send (or trusted old response), then immediate fixed validation."""
import datetime as dt
import fcntl
import json
import math
import time
from unittest.mock import patch

import prepare_absorption_supplement as p
import run_reasoning_gap_acquisition as prior
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,HostValidationReviewRequired
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import IsolatedCodeSandbox,write_json
from failure_evo.run_health import trusted_usage
from failure_evo.evidence import EvidenceStore
from failure_evo.deadline_solver import DeadlineSolver
from failure_evo.deadline_transport import receipt_at
from memory.primitive_store import PrimitiveStore
from request_time_guard import RunClock,require_time,guarded_post,before_actor,actor_transport_guard,TEACHER_POSTPROCESS_SECONDS
from failure_evo.math_delivery_refinement import delivery_scope

def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=17,max_tokens=b['max_tokens'],max_tools=19,max_cost_microusd=2000000,
        token_rate_microusd_per_million=1200000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=19*15000,tool_milliseconds_upper=15000,wall_seconds=14400)

class LearningBudget:
    def __init__(self,budget):self.shared=budget
    def __getattr__(self,k):return getattr(self.shared,k)
    def tool(self,**kwargs):
        used=sum(x['kind']=='RESERVED' and x['payload']['kind']=='tool' and x['payload']['request_id'].startswith('worker/') for x in p.c.rows(self.shared.path))
        if used>=11:raise RuntimeError('ELEVEN_VALIDATION_WORKER_CAP')
        return self.shared.tool(**kwargs)

def delivery(plan,budget,clock):
    folder=p.LIVE/'jobs/absorption/attempt_0';rawpath=folder/'Full_Provider_Response.json'
    if rawpath.exists():return p.read(rawpath),p.read(folder/'Checks.json')
    request=p.LIVE/'channel/requests'/p.NEW_ID
    primary=p.LIVE/'Primary_Response_Selection.json'
    if not primary.exists():
        old=p.check_old_response()
        immutable(p.LIVE/'Before_Send_Receipt_Check.json',{k:v for k,v in old.items() if k not in {'wire','raw'}})
        immutable(primary,dict(primary='RECOVERED_ORIGINAL' if 'raw' in old else 'NEW_REPLACEMENT',
            old_request_id=p.OLD_ID,new_request_id=p.NEW_ID,selected_before_new_send=True,no_quality_selection=True))
        if 'raw' in old:immutable(p.LIVE/'Recovered_Original_Response.json',old['raw'])
    wire=p.read(p.RUN/'Teacher_Request_Preview.json')
    if p.read(primary)['primary']=='RECOVERED_ORIGINAL':raw=p.read(p.LIVE/'Recovered_Original_Response.json')
    elif (request/'response.json').exists():
        raw=p.read(request/'response.json')
        complete=receipt_at(p.LIVE/'channel/http'/fingerprint(p.NEW_ID),p.NEW_ID,fingerprint(wire))
        if complete is None or json.loads(complete[1])!=raw:raise RuntimeError('RESPONSE_REPLAY_IDENTITY_CONFLICT')
        cleanup=p.read(p.LIVE/'channel/http'/fingerprint(p.NEW_ID)/'Executor_Cleanup.json')
        if not cleanup['stopped']:raise RuntimeError('EXECUTOR_NOT_CLEANED')
        usage=trusted_usage(raw)
        if not usage:raise RuntimeError('UNKNOWN_USAGE_STOP')
        price=math.ceil((usage['input_tokens']*1320000+usage['output_tokens']*3960000)/1e6)
        budget.settle(p.NEW_ID,tokens=usage['total_tokens'],cost_microusd=price)
    else:
        if budget.blocking_requests() or budget.request_state(p.NEW_ID) is not None:raise RuntimeError('UNKNOWN_OR_PREVIOUS_ATTEMPT_NO_RESEND')
        require_time(clock,p.NEW_ID,p.LIVE/'channel',postprocess_seconds=TEACHER_POSTPROCESS_SECONDS)
        upper=len(canonical(wire).encode())+256
        assert upper<=131072 and wire['max_tokens']==32768
        budget.reserve_network(upper,32768,job_id='supplement/absorption',capability='teacher',
            request_id=p.NEW_ID,request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=plan['network_policy'])
        immutable(request/'request.json',wire)
        from failure_evo.model_api import configured_api_key
        events=EvidenceStore(p.LIVE/'channel/transport.jsonl')
        def emit(kind,payload):
            events.append(kind,payload,time.time())
            if kind in {'REQUEST_PROGRESS','EXECUTOR_CLEANED','SEND_UNKNOWN'}:print(canonical(dict(event=kind,**payload)),flush=True)
        receipt,body=guarded_post(wire,configured_api_key(),clock=clock,postprocess_seconds=TEACHER_POSTPROCESS_SECONDS,
            budget=budget,request_id=p.NEW_ID,policy=plan['network_policy'],folder=p.LIVE/'channel/http'/fingerprint(p.NEW_ID),emit=emit)
        if receipt['http_status']!=200:
            budget.settle(p.NEW_ID);raise RuntimeError('HTTP_RESPONSE_UNUSABLE')
        raw=json.loads(body);immutable(request/'response.json',raw)
        usage=trusted_usage(raw)
        if not usage:
            budget.settle(p.NEW_ID);raise RuntimeError('UNKNOWN_USAGE_STOP')
        assert raw.get('model')=='deepseek-v4-pro'
        price=math.ceil((usage['input_tokens']*1320000+usage['output_tokens']*3960000)/1e6)
        budget.settle(p.NEW_ID,tokens=usage['total_tokens'],cost_microusd=price)
        immutable(request/'receipt.json',dict(request_id=p.NEW_ID,wire_sha256=fingerprint(wire),usage=usage,
            provider_usage=raw.get('usage'),cost_bound_microusd=price,not_invoice=True,old_unknown_unchanged=True))
    immutable(folder/'Full_Provider_Response.json',raw)
    checked=prior.parse_delivery(raw);immutable(folder/'Checks.json',checked)
    choice=raw.get('choices',[{}])[0];message=choice.get('message',{})
    immutable(folder/'Provider_Delivery_Fields.json',dict(content=message.get('content'),reasoning_content=message.get('reasoning_content'),finish_reason=choice.get('finish_reason'),model=raw.get('model'),system_fingerprint=raw.get('system_fingerprint'),usage=raw.get('usage'),candidate_parse_source='FINAL_CONTENT_ONLY'))
    immutable(folder/'Feedback_Identity.json',dict(wire_sha256=fingerprint(wire),
        original_unknown_wire_sha256=fingerprint(p.read(p.origin.LIVE/'channel/requests'/p.OLD_ID/'request.json')),
        accurate_feedback_unchanged=True,primary=p.read(primary),new_send_cap=1))
    return raw,checked

def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization);p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,p.DEADLINE)
        def health():
            if budget.blocking_requests():raise RuntimeError('UNKNOWN_OR_PENDING_STOP')
            if clock.remaining()<=0:raise RuntimeError('TIME_LIMIT')
        class GuardedActor(DeadlineSolver):
            def generate_no_gold(self,*,messages,policy,request_id):
                before_actor(self,request_id,clock)
                with actor_transport_guard(clock):return super().generate_no_gold(messages=messages,policy=policy,request_id=request_id)
        try:
            with patch.object(prior,'p',p),prior.reuse_scope(),patch.object(prior,'DeadlineSolver',GuardedActor):
                raw,checked=delivery(plan,budget,clock)
                host=p.LIVE/'jobs/absorption/attempt_0/Host_Validation_Plan.json'
                if host.exists() and p.read(host)['mode']=='FULL_ERROR':
                    rows=p.read(host)['checks']
                    assert len(rows)==8 and all('expected' in x and not x.get('unsupported') for x in rows),'NO_NARROWING_OR_ERROR_EXPECTATIONS_FOR_OLD_CASES'
                box=IsolatedCodeSandbox(image=p.read(p.origin.RUN/'Freeze.json')['worker']['image'],budget=LearningBudget(budget),root=p.LIVE/'execution',timeout_seconds=5,absolute_deadline=p.DEADLINE)
                box.root.mkdir(parents=True,exist_ok=True)
                validator=prior.inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:'20/31',root=box.root)
                store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'))
                validation=prior.validate_delivery('absorption',0,checked,validator,store)
                result=dict(job_id='absorption',qualified=validation['qualified'],status=validation['status'],attempts=1,
                    validation_ref=str(p.LIVE/'jobs/absorption/attempt_0/Validation.json'))
                if result['qualified']:result['card']=validation['card']
                immutable(p.LIVE/'jobs/absorption/Result.json',result)
                handoff=prior.prepare_actor_handoff(result)
                with delivery_scope(p.example()):prior.run_actors(plan,budget,handoff,health)
                immutable(p.RUN/'Qualified_Draft_Manifest.json',dict(artifacts=[result] if result['qualified'] else [],old_unknown_unchanged=True,scope='TRAINING_DEVELOPMENT_DRAFT'))
                immutable(p.LIVE/'Completion.json',dict(status='SUPPLEMENT_COMPLETE_HOST_REVIEW_PENDING',result=result,
                    budget=budget.snapshot(),actor_episodes=len(handoff['schedule']),old_unknown_preserved=True,
                    primary=p.read(p.LIVE/'Primary_Response_Selection.json'),no_new_pair_panel_access=True))
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(path=str(exc),requires_user_approval=False,
                scope='Map same8 frozen raw conditions without solving state model in host; no algorithm edit or new cases.'))
            return dict(status='HOST_REFERENCE_REVIEW_PENDING',path=str(exc))
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),no_resend=True));raise
        return p.read(p.LIVE/'Completion.json')
