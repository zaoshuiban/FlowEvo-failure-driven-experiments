"""One TRAIN-only PLAN/IMPLEMENT/REVISE experiment; no Actor/evaluation entry."""
from contextlib import contextmanager
import argparse
import fcntl
import hashlib
import json
import math
from pathlib import Path
import time
from types import SimpleNamespace
from unittest.mock import patch

import prepare_nonattacking_delivery as p
import training_demand_learning as learning
from failure_evo.contracts import canonical, fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable, HostValidationReviewRequired
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop, IsolatedCodeSandbox, write_json
from failure_evo.run_health import trusted_usage
from failure_evo.deadline_transport import receipt_at
from failure_evo.teacher_deadline_read import post_teacher_with_deadline, VERSION as TRANSPORT_VERSION
from memory.primitive_store import PrimitiveStore
from request_time_guard import RunClock, require_time, TEACHER_POSTPROCESS_SECONDS

STAGES=('PLAN','IMPLEMENT','REVISE')
INPUT_CAP=131072
OUTPUT_CAP=16384
PLAN_BYTES=8192
JOB='board_job_1'
PLAN_FIELDS=('responsibility','raw_parameters','preconditions','relation_construction',
             'counting_algorithm','case_mappings','complexity_and_resources','source_remaining_work')
COMMON=(
    'Learn only the fixed nonattacking-placement duty from raw public board, piece and move conditions. '
    'Construct attack relations, components, classifications and counts inside the model-generated module, '
    'not in host-supplied inputs or the source adapter. A new entry, parameters, internal helpers and core '
    'implementation are allowed. The source adapter only maps raw public inputs, calls once and formats '
    'the return. Preserve all six frozen required cases and the source scope; never drop an adverse case '
    'or shrink scope after feedback. Correct TRAIN references and actual public execution feedback are '
    'disclosed; no future tasks are provided. Do not hardcode a source answer. Sandbox timeout is5s; '
    'the15s accounting reservation is not execution time. Only final content is a delivery. '
    'The16384 generation-token cap includes any reasoning tokens; it does not guarantee final-content space. '
    'Return one complete JSON object, never a patch or fragment. No future evaluation or Actor repeats occur.')
PLAN_SCHEMA={
    'responsibility':'short description of the erroneous operation taken over',
    'raw_parameters':'object/list of raw public parameters and meaning',
    'preconditions':'honest supported scope including all fixed raw cases',
    'relation_construction':'how the module constructs needed relations from raw conditions',
    'counting_algorithm':'short algorithm outline, not Python or a long proof',
    'case_mappings':[{'label':'each of the six frozen case labels','raw_arguments':'representation in proposed interface','mapping':'representation only'}],
    'complexity_and_resources':'time/memory complexity and honest resource limits',
    'source_remaining_work':'what remains outside the program, if any'}


def system_for(stage):
    if stage=='PLAN':return 'Return one concise complete JSON plan under plan_schema. Do not submit Python or an adapter. No external access. Formal content only; internal reasoning is not a delivery.'
    if stage not in STAGES:raise ValueError('UNKNOWN_STAGE')
    return 'Return one complete strict JSON bundle under delivery_schema for the fixed TRAIN computation. Supply complete executable code, source adapter and truthful contract. No external access or answer lookup.'


def stage_instructions(stage):
    if stage=='PLAN':return COMMON+' PLAN only: submit a concise formal plan of at most8192 UTF-8 bytes. Do not also submit Python, an adapter, or a long proof. It will not be executed or compiled.'
    if stage not in STAGES:raise ValueError('UNKNOWN_STAGE')
    return (COMMON+' '+learning.archived.prior.COMMON_INSTRUCTIONS.replace('equally to both conditions','under this disclosed TRAIN permission')+
        ' IMPLEMENT/REVISE: submit the complete original-schema Python bundle. You may correct a mistaken plan using the same TRAIN evidence; it is not an immutable mathematical conclusion. Keep the existing2048 escaped-wire-byte catalog cap including operation ID and SHA metadata; use concise entry/contract text without omitting material preconditions. No field is repaired by the host.')


def physical_id(stage):
    if stage not in STAGES:raise ValueError('UNKNOWN_STAGE')
    return f'{p.RUN.name}/{JOB}/{stage.lower()}/1'


def wire_for(stage,messages):
    if stage not in STAGES:raise ValueError('UNKNOWN_STAGE')
    wire=dict(model='deepseek-v4-pro',messages=messages,max_tokens=OUTPUT_CAP,
        thinking={'type':'enabled' if stage=='PLAN' else 'disabled'},
        reasoning_effort='high' if stage=='PLAN' else 'none',stream=False,
        response_format={'type':'json_object'})
    if stage!='PLAN':wire['temperature']=0
    return wire


STAGE_CONFIGS={stage:{k:v for k,v in wire_for(stage,[]).items() if k!='messages'} for stage in STAGES}


def stage_messages(stage,formal_plan=None,previous=None,feedback=None):
    if stage not in STAGES:raise ValueError('UNKNOWN_STAGE')
    body=p.base_payload()
    body['stage']=stage;body['instructions']=stage_instructions(stage)
    if stage=='PLAN':
        if any(x is not None for x in (formal_plan,previous,feedback)):raise ValueError('PLAN_HAS_NO_PRIOR_CANDIDATE')
        body['plan_schema']=PLAN_SCHEMA
    else:
        if not formal_plan or formal_plan.get('valid') is not True:raise ValueError('COMPLETE_FORMAL_PLAN_REQUIRED')
        content=formal_plan['formal_content']
        if len(content.encode())>PLAN_BYTES or hashlib.sha256(content.encode()).hexdigest()!=formal_plan['formal_content_sha256']:raise ValueError('FORMAL_PLAN_IDENTITY')
        body['formal_plan']=dict(content=content,sha256=formal_plan['formal_content_sha256'])
        body['delivery_schema']=p.read(p.RUN/'Delivery_Schema.json')
        if stage=='REVISE':
            if previous is None or feedback is None:raise ValueError('REAL_PRIOR_AND_FEEDBACK_REQUIRED')
            if embedded_bytes(feedback)>learning.FEEDBACK_CAP:raise ValueError('FEEDBACK_CAP_NO_DROP')
            body['revision']=dict(previous_delivery=learning.inherited.old.previous_projection(previous),actual_feedback=feedback)
        elif previous is not None or feedback is not None:raise ValueError('INITIAL_CODE_HAS_NO_REVISION_FEEDBACK')
    messages=[dict(role='system',content=system_for(stage)),dict(role='user',content=canonical(body))]
    if len(canonical(wire_for(stage,messages)).encode())+256>INPUT_CAP:raise ValueError('TEACHER_WIRE_CAP')
    return messages


def _strict_object(pairs):
    out={}
    for key,value in pairs:
        if key in out:raise ValueError('DUPLICATE_JSON_KEY:'+key)
        out[key]=value
    return out


def _reject_nonfinite(value):
    raise ValueError('NONFINITE_JSON_VALUE:'+value)


def parse_plan(raw,expected_labels=None):
    result=dict(valid=False,status='PLAN_DELIVERY_FAILED',provider_sha256=fingerprint(raw),
        formal_content=None,formal_content_sha256=None,plan=None,worker_calls=0,
        reasoning_used_as_plan=False,mathematics_verified=False)
    try:
        choices=raw.get('choices',[])
        if len(choices)!=1:raise ValueError('ONE_PROVIDER_CHOICE_REQUIRED')
        choice=choices[0];text=choice.get('message',{}).get('content')
        if choice.get('finish_reason')!='stop':raise ValueError('INCOMPLETE_PROVIDER_DELIVERY:'+str(choice.get('finish_reason')))
        if not isinstance(text,str) or not text.strip():raise ValueError('NONEMPTY_FINAL_CONTENT_REQUIRED')
        result.update(formal_content=text,formal_content_sha256=hashlib.sha256(text.encode()).hexdigest())
        if len(text.encode())>PLAN_BYTES:raise ValueError('PLAN_8192_UTF8_BYTE_CAP')
        value=json.loads(text,object_pairs_hook=_strict_object,parse_constant=_reject_nonfinite)
        if not isinstance(value,dict):raise ValueError('PLAN_OBJECT_REQUIRED')
        if any(not value.get(k) or not isinstance(value[k],(str,list,dict)) for k in PLAN_FIELDS):raise ValueError('INCOMPLETE_PLAN_FIELDS')
        if not isinstance(value['raw_parameters'],(dict,list)):raise ValueError('RAW_PARAMETER_DEFINITIONS_REQUIRED')
        cases=value['case_mappings']
        if not isinstance(cases,list) or len(cases)!=6 or any(not isinstance(x,dict) or not x.get('label') or not x.get('raw_arguments') or not x.get('mapping') for x in cases):raise ValueError('SIX_CASE_REPRESENTATIONS_REQUIRED')
        if expected_labels is None:expected_labels=[x['label'] for x in p.read(p.RUN/'Effective_Validation_Policy.json')['cases'][JOB]]
        if len({x['label'] for x in cases})!=6 or {x['label'] for x in cases}!=set(expected_labels):raise ValueError('FROZEN_CASE_LABELS_REQUIRED')
        result.update(valid=True,status='COMPLETE_FORMAL_PLAN',plan=value,error=None)
    except (ValueError,TypeError,KeyError) as exc:
        result['error']=dict(type=type(exc).__name__,message=str(exc))
        if isinstance(exc,json.JSONDecodeError):result['error'].update(position=exc.pos,line=exc.lineno,column=exc.colno)
    return result


def prepare_previews():
    wire=wire_for('PLAN',stage_messages('PLAN'))
    immutable(p.RUN/'Request_Previews/PLAN.json',wire)
    # Dynamic formal outputs are slots in a template, not simulated real requests.
    for stage in ('IMPLEMENT','REVISE'):
        immutable(p.RUN/'Request_Previews'/f'{stage}_Template.json',dict(
            actual_request=False,stage=stage,request_id=physical_id(stage),
            fixed_train_payload=p.base_payload(),system=system_for(stage),instructions=stage_instructions(stage),
            delivery_schema=p.read(p.RUN/'Delivery_Schema.json'),
            exact_builder='run_nonattacking_delivery.stage_messages + wire_for',
            builder_source_sha256=p.sha(Path(__file__)),configuration={k:v for k,v in wire_for(stage,[]) .items() if k!='messages'},
            dynamic_slots=['formal_plan.content (exact new PLAN final content, <=8192 UTF8 bytes)','formal_plan.sha256']+
                (['revision.previous_delivery (existing bounded FINAL-content projection only)','revision.actual_feedback (existing public validation, <=16384 escaped bytes)'] if stage=='REVISE' else []),
            input_proxy_cap=INPUT_CAP,measurement='serialized actual wire UTF8 bytes +256; not provider token count',
            cap_failure_policy='NOT_SENT; never truncate TRAIN, plan or actual feedback to fit'))
    b=dict(currency='USD',hard_ceiling=2,requests=3,actor=0,workers=18,wall_seconds=7200,
        actual_plan_input_upper=len(canonical(wire).encode())+256,input_cap_each=INPUT_CAP,output_cap_each=OUTPUT_CAP,
        input_measurement='serialized actual wire UTF8 bytes +256 conservative proxy, not observed supplier tokens',
        maximum_peak_uncached_usd=3*(INPUT_CAP*1.32+OUTPUT_CAP*3.96)/1e6,
        maximum_conservative_ledger_usd=3*math.ceil((INPUT_CAP+OUTPUT_CAP)*3.96)/1e6,
        later_actual_wires_not_yet_available=True,old_unknown_reserve_not_released_or_credited=.234777,
        old_teacher_sends=4,historical_max_teacher_sends=7,compiler_model_calls=0)
    assert b['maximum_conservative_ledger_usd']<=2
    immutable(p.RUN/'Budget_Preview.json',b)
    return b


def rows(path):
    return [json.loads(line) for line in Path(path).read_text().splitlines()] if Path(path).exists() else []


class StageTransport:
    def __init__(self,*,root,budget,clock,network_policy,authorized,verify=lambda:None,sender=None,key_provider=None):
        self.root=Path(root);self.budget=budget;self.clock=clock;self.policy=network_policy
        self.authorized=authorized;self.verify=verify;self.sender=sender or post_teacher_with_deadline
        self.key_provider=key_provider

    def _settle(self,stage,wire,raw):
        rid=physical_id(stage);state=self.budget.request_state(rid);usage=trusted_usage(raw)
        if raw.get('model')!='deepseek-v4-pro' or not usage:raise PilotStop('COMPLETE_RESPONSE_MODEL_OR_USAGE_UNVERIFIABLE_RESERVE_RETAINED')
        upper=len(canonical(wire).encode())+256
        if usage['input_tokens']>upper or usage['output_tokens']>OUTPUT_CAP:raise PilotStop('PROVIDER_USAGE_EXCEEDS_FROZEN_BOUND')
        cost=math.ceil((usage['input_tokens']*1320000+usage['output_tokens']*3960000)/1e6)
        if state['status']!='settled':self.budget.settle(rid,tokens=usage['total_tokens'],cost_microusd=cost)
        folder=self.root/'requests'/rid
        immutable(folder/'response.json',raw)
        immutable(folder/'usage_receipt.json',dict(request_id=rid,wire_sha256=fingerprint(wire),
            provider_response_id=raw.get('id'),model=raw.get('model'),system_fingerprint=raw.get('system_fingerprint'),
            usage=usage,provider_usage=raw.get('usage'),peak_uncached_microusd=cost,
            reasoning_tokens=raw.get('usage',{}).get('completion_tokens_details',{}).get('reasoning_tokens'),
            response_sha256=fingerprint(raw),transport_version=TRANSPORT_VERSION))
        return raw

    def request_stage(self,stage,messages):
        if not self.authorized:raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED')
        self.verify();rid=physical_id(stage);wire=wire_for(stage,messages);folder=self.root/'requests'/rid
        upper=len(canonical(wire).encode())+256
        if upper>INPUT_CAP:raise PilotStop('NOT_SENT_INPUT_CAP')
        state=self.budget.request_state(rid)
        if (folder/'request.json').exists():
            if p.read(folder/'request.json')!=wire or not state:raise PilotStop('REPLAY_WIRE_OR_LEDGER_CONFLICT')
            complete=receipt_at(self.root/'http'/fingerprint(rid),rid,fingerprint(wire))
            if complete is not None:
                receipt,body=complete
                if receipt['http_status']!=200:raise PilotStop('COMPLETE_HTTP_ERROR')
                raw=json.loads(body)
                return self._settle(stage,wire,raw)
            raise PilotStop('NO_TRUSTED_COMPLETE_RECEIPT_NO_RESEND')
        if state:raise PilotStop('REQUEST_ID_ALREADY_RESERVED_NO_RESEND')
        if self.budget.blocking_requests():raise PilotStop('SEND_UNKNOWN_OR_PENDING_STOP_NO_RESEND')
        if sum(x['kind']=='RESERVED' and x['payload']['kind']=='model' for x in rows(self.budget.path))>=3:raise PilotStop('THREE_PHYSICAL_SEND_CAP')
        require_time(self.clock,rid,self.root,postprocess_seconds=TEACHER_POSTPROCESS_SECONDS)
        self.budget.reserve_network(upper,OUTPUT_CAP,job_id=JOB,capability='teacher',request_id=rid,
            request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=self.policy)
        immutable(folder/'request.json',wire)
        if self.key_provider is None:
            from failure_evo.model_api import configured_api_key
            key=configured_api_key()
        else:key=self.key_provider()
        require_time(self.clock,rid,self.root,postprocess_seconds=TEACHER_POSTPROCESS_SECONDS,reserved=True)
        events=EvidenceStore(self.root/'transport.jsonl')
        def emit(k,v):
            events.append(k,v,time.time())
            if k in ('REQUEST_PROGRESS','SEND_UNKNOWN','EXECUTOR_CLEANED'):print(canonical(dict(event=k,**v)),flush=True)
        receipt,body=self.sender(wire,key,budget=self.budget,request_id=rid,policy=self.policy,
            folder=self.root/'http'/fingerprint(rid),emit=emit)
        # Trust only the same durable identity proof used by crash recovery.
        complete=receipt_at(self.root/'http'/fingerprint(rid),rid,fingerprint(wire))
        if complete is None or complete[1]!=body:raise PilotStop('UNTRUSTED_OR_INCOMPLETE_RESPONSE_STOP')
        if receipt['http_status']!=200:raise PilotStop('COMPLETE_HTTP_ERROR')
        return self._settle(stage,wire,json.loads(body))


class ValidationBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,name):return getattr(self.shared,name)
    def tool(self,**kwargs):
        rid=kwargs['request_id']
        if f'acquire_validation/{JOB}/' not in rid:raise PilotStop('VALIDATION_ONLY_NO_ACTOR_WORKER')
        attempt=next((f'attempt_{i}' for i in (0,1) if f'/attempt_{i}/' in rid),None)
        if attempt is None:raise PilotStop('CODE_ATTEMPT_REQUIRED_PLAN_HAS_NO_WORKER')
        used=[x['payload'] for x in rows(self.shared.path) if x['kind']=='RESERVED' and x['payload']['kind']=='tool']
        if len(used)>=18 or sum(f'/{attempt}/' in x['request_id'] for x in used)>=9:raise PilotStop('VALIDATION_9_PER_CANDIDATE_18_TOTAL')
        return self.shared.tool(**kwargs)


@contextmanager
def reused_validation_scope():
    with patch.object(learning,'p',p):yield


def request_candidate(transport,attempt,formal_plan,previous=None,feedback=None):
    if attempt not in (0,1):raise ValueError('TWO_CODE_CANDIDATES_ONLY')
    stage='IMPLEMENT' if attempt==0 else 'REVISE'
    class CompatibleTransport:
        root=transport.root
        def context(self,phase,job,role):
            if (phase,job,role)!=('acquire',JOB,'teacher'):raise ValueError('TEACHER_ONLY')
        def request(self,messages,*,json_output):
            if not json_output:raise ValueError('JSON_ONLY')
            raw=transport.request_stage(stage,messages)
            # Existing request_delivery reads this compatibility reference. It
            # is an archive alias, never a network identity or another send.
            alias=self.root/'requests/acquire'/JOB/'teacher'/str(attempt+1)
            immutable(alias/'request.json',wire_for(stage,messages))
            immutable(alias/'Physical_Request_Binding.json',dict(stage=stage,request_id=physical_id(stage),
                physical_request_ref=str(self.root/'requests'/physical_id(stage)/'request.json'),archive_alias_only=True))
            return raw
    with reused_validation_scope(),patch.object(learning,'messages_for',lambda job,prev=None,fb=None:stage_messages(stage,formal_plan,prev,fb)),patch.object(learning,'wire_for',lambda messages:wire_for(stage,messages)):
        return learning.request_delivery(CompatibleTransport(),JOB,attempt,previous,feedback)


def account(plan):
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=3,max_tokens=3*(INPUT_CAP+OUTPUT_CAP),max_tools=18,max_cost_microusd=2000000,
        token_rate_microusd_per_million=3960000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=18*15000,tool_milliseconds_upper=15000,wall_seconds=7200)


def finish(status,budget,**fields):
    value=dict(status=status,run_id=p.RUN.name,budget=budget.snapshot(),actor_requests=0,
        teacher_stage_requests=sum(x['kind']=='RESERVED' and x['payload']['kind']=='model' for x in rows(budget.path)),
        future_evaluation='NOT_MEASURED',source_actor='NOT_MEASURED',compiler_model_requests=0,
        original_unknown_preserved_usd=.234777,old_teacher_sends=4,**fields)
    immutable(p.LIVE/'Completion.json',value)
    return value


def interrupted_state(budget,root):
    """HTTP completion and unknown billing are separate evidence layers."""
    blocked=budget.blocking_requests();details=[]
    for rid in blocked:
        state=budget.request_state(rid)
        request=Path(root)/'requests'/rid/'request.json'
        complete=None
        if request.exists():
            complete=receipt_at(Path(root)/'http'/fingerprint(rid),rid,fingerprint(p.read(request)))
        details.append(dict(request_id=rid,network_send_started=bool(state.get('network_send_started')),
            http_response_complete=complete is not None,fee_reservation_retained=True))
    if any(x['network_send_started'] and not x['http_response_complete'] for x in details):status='SEND_UNKNOWN'
    elif any(x['http_response_complete'] for x in details):status='COMPLETE_RESPONSE_DELIVERY_FAILED'
    else:status='NOT_SENT_OR_LOCAL_STOP'
    return status,details


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization)
    p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,plan['absolute_deadline_utc'])
        transport=StageTransport(root=p.LIVE/'channel',budget=budget,clock=clock,
            network_policy=plan['network_policy'],authorized=True,verify=p.verify)
        try:
            raw=transport.request_stage('PLAN',stage_messages('PLAN'))
            formal=parse_plan(raw)
            immutable(p.LIVE/'plan/Full_Provider_Response.json',raw)
            immutable(p.LIVE/'plan/Plan_Check.json',formal)
            if not formal['valid']:return finish('PLAN_DELIVERY_FAILED',budget,stage_state='COMPLETE_RESPONSE_DELIVERY_FAILED',formal_plan_complete=False,qualified=False)
            box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=ValidationBudget(budget),root=p.LIVE/'execution',
                timeout_seconds=5,absolute_deadline=plan['absolute_deadline_utc'])
            box.root.mkdir(parents=True,exist_ok=True)
            refs=p.read(p.RUN/'private/Training_References.json')
            validator=learning.inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:refs[tid]['gold_answer'],root=box.root)
            store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'))
            previous=feedback=None;results=[]
            for attempt in (0,1):
                raw,checked=request_candidate(transport,attempt,formal,previous,feedback)
                with reused_validation_scope():validation=learning.validate_delivery(JOB,attempt,checked,validator,store)
                state='QUALIFIED_DRAFT' if validation['qualified'] else ('COMPLETE_CANDIDATE_VALIDATION_FAILED' if checked.get('candidate') else 'COMPLETE_RESPONSE_DELIVERY_FAILED')
                record=dict(stage=STAGES[attempt+1],physical_request_id=physical_id(STAGES[attempt+1]),candidate_attempt=attempt,
                    status=state,qualified=validation['qualified'],validation_ref=str(p.LIVE/'jobs'/JOB/f'attempt_{attempt}'/'Validation.json'))
                immutable(p.LIVE/'jobs'/JOB/f'attempt_{attempt}'/'Stage_Result.json',record);results.append(record)
                if validation['qualified']:
                    immutable(p.LIVE/'Qualified_Draft_Manifest.json',dict(card=validation['card'],identity=checked['identity'],
                        source_task='omni-row-453',validation_ref=record['validation_ref'],permission_scope='training_support_only',
                        global_activation=False,future_evaluation_permission=False))
                    return finish('QUALIFIED_DRAFT',budget,formal_plan_complete=True,qualified=True,results=results)
                previous,feedback=raw,validation['public_feedback']
            return finish(results[-1]['status'],budget,formal_plan_complete=True,qualified=False,results=results)
        except HostValidationReviewRequired as exc:
            value=dict(status='HOST_REPRESENTATION_REVIEW_REQUIRED',path=str(exc),user_approval_needed=False,
                clock_not_reset=True,budget=budget.snapshot(),no_further_model_until_validation=True)
            write_json(p.LIVE/'Host_Review_Pending.json',value);return value
        except BaseException as exc:
            status,details=interrupted_state(budget,transport.root)
            value=dict(status=status,response_accounting_evidence=details,
                error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),no_auto_resend=True,
                clock_not_reset=True)
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',value)
            raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['previews','run']);parser.add_argument('--authorization',type=Path)
    args=parser.parse_args();result=prepare_previews() if args.command=='previews' else run(args.authorization)
    print(canonical(result))
