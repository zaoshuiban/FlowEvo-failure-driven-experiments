"""Run-local OpenRouter/Groq adapter; immutable old transport/controller retained.

The production connection is a fixed endpoint, not a configurable test transport.
Only local engineering namespaces may supply a fake connection/key. No SDK,
redirect, generated-code execution, provider fallback or implicit POST retry.
"""
from dataclasses import asdict
from decimal import Decimal, InvalidOperation
import copy
import hashlib
import http.client
import json
import os
from pathlib import Path
import ssl
import sys
import time

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO/'FlowEvo/src'))
from failure_evo.contracts import canonical, fingerprint
from failure_evo.deadline_transport import post_with_deadline, receipt_at, durable_json, LIMITS
from failure_evo.deadline_solver import ResponseUnusable
from failure_evo.evidence import EvidenceStore
from failure_evo.workflow_protocol_v2 import Limits, PreparedRequest, PreflightRejected
from failure_evo.network_transport import DEFAULT_POLICY
from request_time_guard import require_time, ACTOR_POSTPROCESS_SECONDS

VERSION = 'openrouter-groq-durable-actor-v1'
ENDPOINT = 'https://openrouter.ai/api/v1/chat/completions'
MODEL = 'meta-llama/llama-3.1-8b-instruct'
ROUTING = dict(only=['groq'], allow_fallbacks=False, require_parameters=True)
ACTOR = dict(model=MODEL, temperature=0.0, stream=False, max_tokens=4096, provider=ROUTING)
NETWORK_POLICY = copy.deepcopy(DEFAULT_POLICY)


def provider_manifest():
    return dict(version=VERSION, endpoint=ENDPOINT, request_model=MODEL,
        routing=copy.deepcopy(ROUTING), actor=copy.deepcopy(ACTOR),
        expected_response_models=[MODEL], expected_response_providers=['Groq'],
        missing_response_provider='ROUTING_ENFORCED_RESPONSE_PROVIDER_NOT_REPORTED',
        unexpected_reported_model_or_provider='GLOBAL_STOP_IDENTITY_REVIEW_REQUIRED_NO_ALIAS_INFERENCE',
        response_identity_basis='Expected literal model slug and provider name from frozen public endpoints metadata; no claimed guarantee of a response alias. Missing provider is explicitly unconfirmed, never inferred from routing alone.',
        pricing_microusd_per_million=dict(input=50000,output=80000,cache_read=25000),
        pricing_basis='frozen OpenRouter Groq endpoints metadata; estimates are not billing receipts',
        provider_cost_policy='Finite nonnegative numeric usage.cost is compared exactly in Decimal USD with the request reservation; excess stops globally and retains the reservation. Missing/invalid cost stays unknown. No quote or provider report is settled as a final bill.',
        input_proxy_upper=32768,output_tokens=4096,stream=False,
        native_tools_or_response_format=False,credential_env='OPENROUTER_API_KEY',
        metadata_ref='Provider_Metadata.json', network_policy=copy.deepcopy(NETWORK_POLICY))


def reported_cost_observation(usage,cost_upper_microusd):
    """Keep provider-reported money distinct from quotes, ledger and bills."""
    result=dict(status='NOT_REPORTED_COST_UNKNOWN_RESERVATION_RETAINED',
        currency='USD',source='raw_response.usage.cost',
        cost_upper_microusd=cost_upper_microusd,provider_reported_cost_usd_decimal=None,
        exceeds_reservation=False,settled_as_actual_cost=False,is_billing_receipt=False)
    if not isinstance(usage,dict) or 'cost' not in usage or usage['cost'] is None:
        return result
    value=usage['cost']
    if type(value) not in (int,float):
        return dict(result,status='INVALID_PROVIDER_COST_RESERVATION_RETAINED',reported_type=type(value).__name__)
    try:
        amount=Decimal(str(value))
    except (InvalidOperation,ValueError):
        return dict(result,status='INVALID_PROVIDER_COST_RESERVATION_RETAINED',reported_type=type(value).__name__)
    if not amount.is_finite() or amount<0:
        return dict(result,status='INVALID_PROVIDER_COST_RESERVATION_RETAINED',reported_type=type(value).__name__)
    excess=amount>Decimal(cost_upper_microusd)/Decimal(1000000)
    return dict(result,status='PROVIDER_REPORTED_COST_EXCEEDS_RESERVATION' if excess else 'PROVIDER_REPORTED_COST_WITHIN_RESERVATION',
        provider_reported_cost_usd_decimal=str(amount),exceeds_reservation=excess)


def prepare_openrouter(messages, *, limits=Limits(input_token_upper=32768,output_tokens=4096),
                       temperature=0.0, json_output=False):
    if temperature != 0.0 or json_output or limits.output_tokens != 4096 or limits.input_token_upper != 32768:
        raise ValueError('FROZEN_OPENROUTER_ACTOR_LIMITS_REQUIRED')
    body = dict(copy.deepcopy(ACTOR), messages=copy.deepcopy(messages))
    wire = canonical(body); size = len(wire.encode('utf-8')); upper = size + limits.envelope_margin
    measures = dict(protocol=VERSION,serialized_utf8_bytes=size,conservative_input_token_upper=upper,
        provider_input_tokens=None,output_token_upper=limits.output_tokens,
        estimate_method='UTF8 byte upper proxy plus envelope margin; NOT tokenizer count',limits=asdict(limits))
    if size > limits.wire_bytes:raise PreflightRejected('WIRE_BYTES_LIMIT',measures)
    if upper > limits.input_token_upper:raise PreflightRejected('INPUT_TOKEN_UPPER_LIMIT',measures)
    return PreparedRequest(wire,hashlib.sha256(wire.encode()).hexdigest(),upper,limits.output_tokens,canonical(measures))


class FixedOpenRouterConnection(http.client.HTTPSConnection):
    def __init__(self, timeout):
        super().__init__('openrouter.ai',443,timeout=timeout,context=ssl.create_default_context())
        self.auto_open=0
    def request(self,method,url,body=None,headers=None,*,encode_chunked=False):
        if method!='POST' or url!='/chat/completions' or encode_chunked:
            raise PermissionError('FIXED_OPENROUTER_POST_PATH_REQUIRED')
        return super().request('POST','/api/v1/chat/completions',body=body,headers=headers or {},encode_chunked=False)


def openrouter_connection(policy,timeout):
    if policy!=NETWORK_POLICY:raise PermissionError('FROZEN_DIRECT_NETWORK_POLICY_REQUIRED')
    return FixedOpenRouterConnection(timeout)


def authorization_grant(budget):
    return dict(run_id=budget.config['run_id'],protocol_hash=budget.config['protocol_hash'],
                endpoint=ENDPOINT,actor_model=MODEL,provider_routing_sha256=fingerprint(ROUTING),paid_api_authorized=True)


class OpenRouterSolver:
    """Small provider adaptation of DeadlineSolver's durable state machine.

    Intentional changes are body, endpoint/key, explicit time guard and response
    identity/accounting observations. Production does not use the old test hook.
    """
    durable_replay=True
    def __init__(self,path,budget,*,clock,network_policy,authorization,
                 allowed_request_ids,message_validator,health=lambda:None,
                 connection_factory=None,test_key=None,fault=lambda *args:None):
        self.path=Path(path);self.budget=budget;self.clock=clock;self.network_policy=network_policy
        self.authorization=authorization;self.allowed=set(allowed_request_ids);self.validator=message_validator
        self.health=health;self.events=EvidenceStore(self.path/'requests.jsonl')
        self.cache=EvidenceStore(self.path/'response_cache.jsonl');self.limits=dict(LIMITS);self.fault=fault
        self.factory=connection_factory;self.test_key=test_key
        if network_policy!=NETWORK_POLICY:raise PermissionError('NETWORK_POLICY_DRIFT')
        self.engineering=budget.config['run_id'].startswith('engineering:')
        if (connection_factory is not None or test_key is not None) and not self.engineering:
            raise PermissionError('TEST_TRANSPORT_FORBIDDEN_IN_PAID_NAMESPACE')
        if self.engineering and (connection_factory is None or test_key is None):
            raise PermissionError('ENGINEERING_REQUIRES_LOCAL_TRANSPORT_AND_FAKE_KEY')
        if not self.engineering and authorization!=authorization_grant(budget):
            raise PermissionError('MATCHING_PROVIDER_RUN_AUTHORIZATION_REQUIRED')

    def emit(self,kind,payload):
        self.events.append(kind,dict(payload,gold_exposed=False),time.time())
        if kind in {'REQUEST_PROGRESS','EXECUTOR_CLEANED','SEND_UNKNOWN'}:
            print(canonical(dict(event=kind,**payload)),flush=True)

    def generate_no_gold(self,*,messages,policy,request_id):
        if request_id not in self.allowed:raise PermissionError('REQUEST_OUTSIDE_FROZEN_SCHEDULE')
        self.validator(messages,policy,request_id)
        prepared=prepare_openrouter(messages,limits=Limits(input_token_upper=policy.input_upper,
                                         output_tokens=policy.output_tokens),temperature=policy.temperature)
        folder=self.path/'http'/fingerprint(request_id)
        cached=[r['payload'] for r in self.cache.records() if r['payload']['request_id']==request_id]
        if cached:
            if len(cached)!=1 or cached[0]['wire_sha256']!=prepared.sha256:raise ValueError('REPLAY_WIRE_IDENTITY_CONFLICT')
            if receipt_at(folder,request_id,prepared.sha256) is None:raise ValueError('CACHE_WITHOUT_RAW_COMPLETE_RECEIPT')
            cleanup=json.loads((folder/'Executor_Cleanup.json').read_text())
            if not cleanup.get('stopped'):raise RuntimeError('EXECUTOR_CLEANUP_REQUIRED_BEFORE_REPLAY')
            return cached[0]['response']
        complete=receipt_at(folder,request_id,prepared.sha256)
        req=[r['payload'] for r in self.events.records() if r['kind']=='NO_GOLD_REQUEST' and r['payload']['request_id']==request_id]
        if req and (len(req)!=1 or req[0]['wire_sha256']!=prepared.sha256):raise ValueError('DURABLE_REQUEST_IDENTITY_CONFLICT')
        if complete is None:
            self.health()
            # The outer runner may admit an identity-proven durable response
            # for replay. That allowance never authorizes a new send while a
            # different reservation still needs settlement.
            if self.budget.blocking_requests():
                raise RuntimeError('PENDING_RESPONSE_MUST_REPLAY_BEFORE_NEW_SEND')
            require_time(self.clock,request_id,self.path,postprocess_seconds=ACTOR_POSTPROCESS_SECONDS,limits=self.limits)
            if self.budget.request_state(request_id) is not None:raise RuntimeError('EXISTING_REQUEST_NO_RESPONSE_DO_NOT_RESEND')
            if not req:self.emit('NO_GOLD_REQUEST',dict(request_id=request_id,wire=prepared.body,
                wire_sha256=prepared.sha256,preflight=prepared.measures,origin='LOCAL_FAULT_FIXTURE' if self.engineering else 'OPENROUTER',channel='solver'))
            self.budget.reserve_network(prepared.input_upper,prepared.output_upper,job_id='lightweight-probe',
                capability='openrouter-actor',request_id=request_id,request_hash=prepared.sha256,
                policy=self.network_policy,wire_hash=prepared.sha256)
            durable_json(folder/'Provider_Endpoint.json',dict(request_id=request_id,wire_sha256=prepared.sha256,
                endpoint=ENDPOINT,model=MODEL,routing=ROUTING,adapter_version=VERSION,
                model_request_headers_archived=False,credential_archived=False))
            require_time(self.clock,request_id,folder,postprocess_seconds=ACTOR_POSTPROCESS_SECONDS,limits=self.limits,reserved=True)
            key=self.test_key if self.engineering else os.environ.get('OPENROUTER_API_KEY','').strip()
            complete=post_with_deadline(prepared.body,key,budget=self.budget,request_id=request_id,
                policy=self.network_policy,folder=folder,emit=self.emit,limits=self.limits,
                connection_factory=self.factory if self.engineering else openrouter_connection)
            self.fault('after_response_durable',request_id)
        else:
            if not (folder/'Executor_Cleanup.json').exists() or not json.loads((folder/'Executor_Cleanup.json').read_text()).get('stopped'):
                raise RuntimeError('EXECUTOR_CLEANUP_REQUIRED_BEFORE_REPLAY')
        receipt,raw_bytes=complete
        if not any(r['kind']=='HTTP_RESPONSE_RECEIVED' and r['payload']['request_id']==request_id for r in self.events.records()):
            self.emit('HTTP_RESPONSE_RECEIVED',dict(request_id=request_id,http_status=receipt['http_status'],body_bytes=receipt['body_bytes'],receipt=str(folder/'Response_Complete.json')))
        state=self.budget.request_state(request_id)
        if state is None or not state.get('network_send_started') or state['request_hash']!=prepared.sha256:
            raise ValueError('RESPONSE_WITHOUT_WRITE_AHEAD_SEND_RESERVATION')
        try:
            raw=json.loads(raw_bytes)
            if receipt['http_status']!=200 or not isinstance(raw,dict):raise ValueError('HTTP_RESPONSE_UNUSABLE')
            choice=raw['choices'][0];text=choice['message']['content']
            if not isinstance(text,str):raise ValueError('MISSING_ACTOR_CONTENT')
        except (ValueError,KeyError,IndexError,TypeError) as exc:
            self.budget.settle(request_id)
            self.emit('RESPONSE_UNUSABLE',dict(request_id=request_id,http_status=receipt['http_status'],error_type=type(exc).__name__,body_receipt=str(folder/'Response_Complete.json')))
            raise ResponseUnusable('full HTTP body has no valid Actor envelope') from exc
        old_raw=[r for r in self.events.records() if r['kind']=='RAW_RESPONSE' and r['payload']['request_id']==request_id]
        if not old_raw:self.emit('RAW_RESPONSE',dict(request_id=request_id,response=raw,receipt=str(folder/'Response_Complete.json')))
        elif len(old_raw)!=1 or old_raw[0]['payload']['response']!=raw:raise ValueError('RAW_RESPONSE_CONFLICT')
        reported_provider=raw.get('provider')
        if raw.get('model')!=MODEL or (reported_provider is not None and reported_provider!='Groq'):
            self.budget.settle(request_id)
            self.emit('PROVIDER_IDENTITY_CONFLICT',dict(request_id=request_id,reported_model=raw.get('model'),reported_provider=reported_provider,expected_model=MODEL,expected_provider='Groq',no_alias_inference=True))
            raise RuntimeError('PROVIDER_MODEL_IDENTITY_CONFLICT_GLOBAL_STOP')
        identity_status='RESPONSE_PROVIDER_CONFIRMED' if reported_provider=='Groq' else 'ROUTING_ENFORCED_RESPONSE_PROVIDER_NOT_REPORTED'
        usage=raw.get('usage');observed=False
        cost_observation=reported_cost_observation(usage,state['cost_upper_microusd'])
        self.emit('PROVIDER_REPORTED_COST',dict(request_id=request_id,**cost_observation))
        if cost_observation['exceeds_reservation']:
            # No settlement releases any part of the original reservation.
            # The immutable raw response already contains the provider value.
            self.budget.settle(request_id)
            raise RuntimeError('PROVIDER_COST_OUTSIDE_RESERVATION_GLOBAL_STOP')
        if isinstance(usage,dict):
            observed=all(type(usage.get(k)) is int for k in ('prompt_tokens','completion_tokens','total_tokens'))
            if observed and (min(usage[k] for k in ('prompt_tokens','completion_tokens','total_tokens'))<0 or usage['prompt_tokens']>prepared.input_upper or usage['completion_tokens']>prepared.output_upper or usage['total_tokens']!=usage['prompt_tokens']+usage['completion_tokens']):
                self.budget.settle(request_id);raise RuntimeError('USAGE_OUTSIDE_RESERVATION_GLOBAL_STOP')
        if observed:
            self.budget.settle(request_id,usage['total_tokens']);status='PROVIDER_OBSERVED'
        else:
            self.budget.settle(request_id)
            usage=dict(prompt_tokens=prepared.input_upper,completion_tokens=prepared.output_upper,total_tokens=prepared.input_upper+prepared.output_upper)
            status='RESERVATION_UPPER_BOUND_NOT_PROVIDER_USAGE'
        details=usage.get('completion_tokens_details')
        reported_reasoning=details.get('reasoning_tokens') if isinstance(details,dict) else None
        reasoning_observed=type(reported_reasoning) is int and reported_reasoning>=0
        result=dict(text=text,usage=usage,provider_usage=raw.get('usage'),usage_accounting=status,
            provider_reported_cost=cost_observation,
            model=raw['model'],provider=reported_provider,provider_identity_status=identity_status,
            finish_reason=choice.get('finish_reason'),system_fingerprint=raw.get('system_fingerprint'),
            response_id=raw.get('id'),provider_reasoning_tokens=reported_reasoning if reasoning_observed else None,
            reasoning_tokens=reported_reasoning if reasoning_observed else 0,
            reasoning_tokens_accounting='PROVIDER_OBSERVED' if reasoning_observed else 'NOT_REPORTED_ZERO_COMPATIBILITY_COUNTER_NOT_OBSERVED',
            gold_exposed=False,origin='LOCAL_FAULT_FIXTURE' if self.engineering else 'OPENROUTER',request_sha256=prepared.sha256)
        self.emit('REQUEST_FINISHED',dict(request_id=request_id,status='RESPONSE_COMPLETE',accounting_status=status,response_id=raw.get('id'),provider_identity_status=identity_status))
        self.cache.append('REPLAYABLE_RESPONSE',dict(request_id=request_id,wire_sha256=prepared.sha256,response=result),time.time())
        durable_json(folder/'Response_Consumption.json',dict(request_id=request_id,wire_sha256=prepared.sha256,
            cache_response_sha256=fingerprint(result),meaning='one durable response record; deterministic controller reconstruction may read it again'))
        return result
