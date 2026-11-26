"""Bounded three-job use of existing reasoning transport, verifier and compiler."""
from contextlib import contextmanager
import datetime as dt
import math
from pathlib import Path
import time
from types import SimpleNamespace
from unittest.mock import patch

import prepare_training_demand_transfer as p
import run_reasoning_gap_acquisition as archived
import run_error_step_acquisition as inherited
import acquisition_feedback_checks as checks
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,HostValidationReviewRequired,validate_public_source
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.math_scalar_protocol import scalar
from failure_evo.pilot_runtime import PilotStop,write_json
from failure_evo.run_health import trusted_usage
from request_time_guard import require_time,TEACHER_POSTPROCESS_SECONDS
from training_demand_runtime import NEW_ENTRY_WIRE_CAP

INPUT_CAP=131072
OUTPUT_CAP=32768
PREVIOUS_CAP=49152
FEEDBACK_CAP=16384
SYSTEM=archived.SYSTEM
INSTRUCTIONS=(inherited.INSTRUCTIONS
 .replace('Initial draft plus at most two real-feedback revisions','Initial draft plus at most one real-feedback revision')
 + ' This run does not include source Actor repeats. It selects three training duties before learning. '
 'Return a complete count or exact rational expectation for the declared raw inputs; the source adapter only maps public '
 'quantities, makes one positional call and formats its return. Helpers inside that entry are allowed. '
 'All six frozen necessary raw parameter cases below must remain supported; do not shrink scope after a counterexample. '
 'Their expected values are withheld until actual validation; correct source references and mathematical explanation are allowed. '
 'No old candidate is a required template. Only your own candidate and actual feedback are supplied on revision. '
 'Thinking is enabled high;32768 tokens includes reasoning and final output. Return one complete final JSON object. '
 'Only final content is parsed; truncation is never repaired. A correct initial candidate ends the job. '
 'The existing2048 escaped-wire-byte directory allocation includes ID and SHA metadata. The common five-tool baseline '
 'plus at most three new entries remains within the existing eight-tool directory and32768 input limit.')

def wire_for(messages):return archived.wire_for(messages)

def base_payload(job):
    if job not in p.SOURCES:raise ValueError('UNFROZEN_JOB')
    event=p.read(p.RUN/'sources'/f'{job}.json');validate_public_source(event['public_source'])
    return dict(version='training-demand-acquisition-v1',job_id=job,instructions=INSTRUCTIONS,
        delivery_schema=archived.prior.DELIVERY_SCHEMA,source=event['public_source'],
        actual_actor_record=p.read(p.RUN/'sources'/f'{job}_Full_Actor_Record.json'),
        source_setting='Historical two-toolL0; currentC5 has not been retested on this failure.',
        host_selected_responsibility=p.RESPONSIBILITIES[job],observed_error=p.ERRORS[job],
        current_five_tool_catalog=p.catalog(p.base()),binding_example=p.read(p.RUN/'Binding_Example.json'),
        allowed_training_reference=p.read(p.RUN/'Allowed_Training_References.json')['public_facts'][job],
        fixed_necessary_raw_cases=[{k:v for k,v in c.items() if k!='expected'}
                                  for c in p.read(p.RUN/'Effective_Validation_Policy.json')['cases'][job]],
        information_condition=p.read(p.RUN/'Training_Reference_Disclosure.json')['actual_information_condition'])

def messages_for(job,previous=None,feedback=None):
    body=base_payload(job)
    if previous is not None:
        if feedback is None or embedded_bytes(feedback)>FEEDBACK_CAP:raise ValueError('BOUNDED_ACTUAL_FEEDBACK_REQUIRED')
        body['revision']=dict(previous_delivery=inherited.old.previous_projection(previous),actual_feedback=feedback)
    messages=[dict(role='system',content=SYSTEM),dict(role='user',content=canonical(body))]
    if len(canonical(wire_for(messages)).encode())+256>INPUT_CAP:raise ValueError('TEACHER_WIRE_CAP')
    return messages

class TeacherTransport(inherited.TeacherTransport):
    def __init__(self,*args,clock,**kwargs):super().__init__(*args,**kwargs);self.clock=clock
    def request(self,messages,*,json_output=False):
        if self.role!='teacher' or self.phase!='acquire' or self.job not in p.SOURCES:raise PilotStop('UNFROZEN_MODEL_ENTRY')
        if self.dry or not self.authorized or not json_output:raise PilotStop('AUTHORIZED_JSON_ONLY')
        if self.budget.blocking_requests():raise PilotStop('UNKNOWN_STOP_NO_RESEND')
        self.ordinal+=1
        if self.ordinal not in (1,2):raise PilotStop('TWO_REQUESTS_PER_JOB')
        key=f'acquire/{self.job}/teacher/{self.ordinal}';folder=self.root/'requests'/key
        wire=wire_for(messages);upper=len(canonical(wire).encode())+256
        if upper>INPUT_CAP:raise PilotStop('WIRE_CAP')
        if (folder/'response.json').exists():
            if p.read(folder/'request.json')!=wire or self.budget.request_state(key) is None:raise PilotStop('REPLAY_IDENTITY_CONFLICT')
            return p.read(folder/'response.json')
        if (folder/'request.json').exists() or self.budget.request_state(key):raise PilotStop('NO_AUTOMATIC_REISSUE')
        if len(list((self.root/'requests/acquire').glob('*/teacher/*/request.json')))>=6:raise PilotStop('SIX_TEACHER_CAP')
        require_time(self.clock,key,self.root,postprocess_seconds=TEACHER_POSTPROCESS_SECONDS)
        self.budget.reserve_network(upper,OUTPUT_CAP,job_id='acquire/'+self.job,capability='teacher',
            request_id=key,request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=self.cfg['network'])
        write_json(folder/'request.json',wire)
        from failure_evo.model_api import configured_api_key
        started=time.monotonic()
        # Existing durable, cancellable600-second executor; no retry modification.
        require_time(self.clock,key,self.root,postprocess_seconds=TEACHER_POSTPROCESS_SECONDS,reserved=True)
        raw=self.deadline_sender(wire,configured_api_key(),budget=self.budget,request_id=key,policy=self.cfg['network'])
        write_json(folder/'response.json',raw)
        usage=trusted_usage(raw)
        if raw.get('model')!='deepseek-v4-pro' or not usage:
            self.budget.settle(key);raise PilotStop('MODEL_OR_USAGE_NOT_VERIFIABLE')
        if usage['input_tokens']>upper or usage['output_tokens']>OUTPUT_CAP:
            self.budget.settle(key);raise PilotStop('USAGE_EXCEEDS_BOUND')
        cost=math.ceil((usage['input_tokens']*1320000+usage['output_tokens']*3960000)/1e6)
        self.budget.settle(key,tokens=usage['total_tokens'],cost_microusd=cost)
        reasoning=raw.get('usage',{}).get('completion_tokens_details',{}).get('reasoning_tokens')
        write_json(folder/'receipt.json',dict(request_id=key,wire_sha256=fingerprint(wire),usage=usage,
            provider_usage=raw.get('usage'),reasoning_tokens=reasoning,reasoning_status='REPORTED' if type(reasoning)is int else 'NOT_REPORTED',
            output_includes_reasoning=True,model_response=raw.get('model'),system_fingerprint=raw.get('system_fingerprint'),
            elapsed_seconds=time.monotonic()-started,peak_uncached_microusd=cost))
        return raw

def request_delivery(transport,job,attempt,previous=None,feedback=None):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}';messages=messages_for(job,previous,feedback);wire=wire_for(messages)
    immutable(folder/'Teacher_Wire_Preview.json',wire)
    transport.context('acquire',job,'teacher');transport.ordinal=attempt
    raw=transport.request(messages,json_output=True)
    actual=p.read(transport.root/'requests/acquire'/job/'teacher'/str(attempt+1)/'request.json')
    if actual!=wire:raise ValueError('ACTUAL_WIRE_DRIFT')
    immutable(folder/'Full_Provider_Response.json',raw)
    checked=archived.parse_delivery(raw);immutable(folder/'Checks.json',checked)
    message=raw['choices'][0]['message']
    immutable(folder/'Provider_Delivery_Fields.json',dict(content=message.get('content'),reasoning_content=message.get('reasoning_content'),
        finish_reason=raw['choices'][0].get('finish_reason'),model=raw.get('model'),usage=raw.get('usage'),
        candidate_parse_source='FINAL_CONTENT_ONLY',reasoning_used_as_candidate=False))
    immutable(folder/'Feedback_Delivery_Receipt.json',dict(wire_sha256=fingerprint(wire),actual_request_ref=str(transport.root/'requests/acquire'/job/'teacher'/str(attempt+1)/'request.json'),
        feedback=feedback,raw_sha256=fingerprint(raw),future_data_in_request=False))
    return raw,checked

@contextmanager
def validation_scope():
    ns=SimpleNamespace(RUN=p.RUN,LIVE=p.LIVE,SOURCES=p.SOURCES,read=p.read,sha=p.sha,parent=SimpleNamespace(prior=p.p.prior))
    with patch.object(inherited.old,'p',ns):yield

class ValidationBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,k):return getattr(self.shared,k)
    def tool(self,**kwargs):
        rid=kwargs['request_id'];job=next(j for j in p.SOURCES if '/'+j+'/' in rid)
        used=[x for x in p.c.rows(self.shared.path) if x['kind']=='RESERVED' and x['payload']['kind']=='tool']
        if len(used)>=54 or sum('/'+job+'/' in x['payload']['request_id'] for x in used)>=18:raise PilotStop('VALIDATION_WORKER_CAP')
        return self.shared.tool(**kwargs)

def validate_delivery(job,attempt,checked,validator,store):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}';dest=folder/'Validation.json'
    if dest.exists():return p.read(dest)
    source=dict(status='NOT_EXECUTED',reason='NO_SAFE_COMPLETE_ENTRY');rows=[];review={};coverage={};compiled=None;ablation=None
    passed=False;mode='NOT_EVALUATED';entry_capacity=None
    frozen=p.read(p.RUN/'Effective_Validation_Policy.json')['cases'][job]
    dispositions=[dict(label=c['label'],status='NOT_EXECUTED') for c in frozen]
    if checked['diagnostic_execution_allowed']:
        candidate=checked['candidate'];identity=checked['identity']
        if checked['source_execution_allowed']:
            source=validator.source(p.read(p.RUN/'sources'/f'{job}.json'),candidate,identity,job,folder)
        else:source=dict(status='NOT_EXECUTED',reason=dict(source_arguments=checked['checks']['source_arguments'],source_adapter=checked['checks']['source_adapter']))
        hostpath=folder/'Host_Validation_Plan.json'
        if not hostpath.exists():
            immutable(folder/'Host_Review_Required.json',dict(candidate_identity=identity,source_executed=bool(source.get('execution')),
                raw_cases=frozen,fields=['mode','checks','semantic_review','error_coverage','raw_input_mapping_review','frozen_case_disposition','reference_provenance'],
                scope='Representation-only binding of fixed6 rawcases; no code/adapter changes, no extra cases, no future material.',user_approval_needed=False))
            raise HostValidationReviewRequired(str(hostpath))
        host=p.read(hostpath)
        if host['candidate_identity']!=identity:raise ValueError('HOST_IDENTITY_DRIFT')
        mode=host['mode'];cases=host['checks'];dispositions=host['frozen_case_disposition'];labels={x['label'] for x in frozen}
        if {x['label'] for x in dispositions}!=labels or len(dispositions)!=6:raise ValueError('KEEP_ALL_SIX_CASES')
        if len(cases)>6 or len({x['label'] for x in cases})!=len(cases):raise ValueError('SIX_PARAMETER_CAP')
        if mode=='FULL_ERROR' and {x['label'] for x in cases}!=labels:raise ValueError('ALL_REQUIRED_CASES')
        if mode not in {'FULL_ERROR','LOCAL_HELPER','UNAVAILABLE'}:raise ValueError('BAD_MODE')
        for ref in host['reference_provenance']:
            if p.sha(ref['path'])!=ref['sha256'] or ref['sha256'] in {identity['source_sha256'],identity['adapter_sha256']}:
                raise ValueError('REFERENCE_IDENTITY_OR_CANDIDATE_REFERENCE')
        for case in cases:
            match=next(x for x in frozen if x['label']==case['label'])
            if mode=='FULL_ERROR' and ('expected' not in case or scalar(str(case['expected']))!=scalar(match['expected'])):
                raise ValueError('FROZEN_EXPECTATION_CHANGED')
            inherited.old.job_argument_guard(job,case['arguments'])
            rows.append(inherited.parameter_probe(validator,candidate,identity,case,job+'/'+folder.name,folder/'parameters'))
        review=host['semantic_review'];coverage=host['error_coverage']
        required=('source_model_valid','guide_contract_accurate','no_source_answer_bypass','resource_limits_reviewed')
        if not all(type(review.get(k)) is bool for k in required):raise ValueError('EXPLICIT_REVIEW_REQUIRED')
        covered=(coverage.get('responsibility_inside_module') is True and coverage.get('adapter_does_error_step') is False
                 and coverage.get('inputs_contain_solved_step') is False and host['raw_input_mapping_review'].get('representation_only') is True)
        # Same deterministic metadata identity used by compile_verified_operations.
        entry=identity['entry_point'];op='primitive_math_explicit_'+identity['contract_sha256'][:12]+'_'+entry+'_'+identity['source_sha256'][:10]
        projected=dict(operation_id=op,source_sha256=identity['source_sha256'],contract_sha256=identity['contract_sha256'],contract=candidate['operations'][entry])
        entry_capacity=dict(actual_wire_bytes=embedded_bytes(projected),limit=NEW_ENTRY_WIRE_CAP)
        entry_capacity['passed']=entry_capacity['actual_wire_bytes']<=NEW_ENTRY_WIRE_CAP
        passed=(bool(source.get('passed')) and mode=='FULL_ERROR' and covered and len(rows)==6
                and all(x['executed'] and x['passed'] for x in rows) and all(review[k] for k in required)
                and checked['checks']['actor_catalog']['status']=='PASS' and entry_capacity['passed']
                and isinstance(candidate.get('usage_guide'),dict))
        if passed:
            ablation=validator.source(p.read(p.RUN/'sources'/f'{job}.json'),candidate,identity,job,folder,ablate=True)
            passed=ablation['math_verdict']!='PASS'
        if passed:
            with validation_scope():compiled=inherited.old.compile_probe(job,attempt,candidate,identity,rows,validator,store)
            passed=compiled['passed']
            if passed and embedded_bytes(p.catalog([compiled['card']])[0])>NEW_ENTRY_WIRE_CAP:raise ValueError('COMPILED_CATALOG_IDENTITY_CAP')
    feedback=inherited.old.public_validation(checked,source,rows,review,ablation,compiled)
    feedback.update(source_reference=p.read(p.RUN/'Allowed_Training_References.json')['public_facts'][job],
        error_step_coverage=dict(review=coverage,provenance='STATIC_HOST_REVIEW; numerical values only in actual Worker records'),
        parameter_mode=mode,frozen_case_disposition=dispositions,entry_capacity=entry_capacity,
        revision_instruction='Replace the complete implementation as needed to eliminate actual errors; keep the fixed required scope and cases. NOT_EXECUTED/guard/static issues are not numerical failures.')
    if embedded_bytes(feedback)>FEEDBACK_CAP:raise ValueError('FEEDBACK_CAP_NO_SILENT_DROP')
    result=dict(job_id=job,attempt=attempt,qualified=bool(passed),status='QUALIFIED_ERROR_STEP_DRAFT' if passed else 'NOT_QUALIFIED',
        parse=checked['parse'],checks=checked['checks'],source=source,parameter_mode=mode,parameter_checks=rows,
        frozen_case_disposition=dispositions,semantic_review=review,error_coverage=coverage,entry_capacity=entry_capacity,
        return_ablation=ablation,compiled=compiled,card=compiled['card'] if passed else None,public_feedback=feedback,compiler_model_requests=0)
    immutable(dest,result);return result
