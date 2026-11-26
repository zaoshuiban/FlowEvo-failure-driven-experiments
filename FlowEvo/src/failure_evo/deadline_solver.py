"""Durable response replay adapter; the frozen Actor/controller remains unchanged."""
import json
from pathlib import Path
import time
from .contracts import fingerprint
from .deadline_transport import post_with_deadline, receipt_at, durable_json, LIMITS
from .evidence import EvidenceStore
from .math_transport import validate_solver_messages
from .model_api import configured_api_key
from .workflow_protocol_v2 import prepare, Limits


class ResponseUnusable(RuntimeError):
    """A complete HTTP body was archived but contains no usable Actor response."""


class DeadlineSolver:
    durable_replay = True
    def __init__(self, path, budget, *, network_policy, health=lambda: None,
                 allowed_request_ids=None, limits=None, connection_factory=None,
                 test_key=None, fault=lambda *args: None):
        self.path = Path(path); self.budget = budget; self.network_policy = network_policy
        self.health = health; self.allowed = allowed_request_ids
        self.events = EvidenceStore(self.path/'requests.jsonl')
        self.cache = EvidenceStore(self.path/'response_cache.jsonl')
        self.limits = limits or LIMITS; self.factory = connection_factory
        self.test_key = test_key; self.fault = fault
        if (connection_factory is not None or test_key is not None) and not budget.config['run_id'].startswith('engineering:'):
            raise PermissionError('test transport forbidden in paid namespace')

    def emit(self, kind, payload):
        self.events.append(kind, dict(payload, gold_exposed=False), time.time())
        if kind in {'REQUEST_PROGRESS', 'EXECUTOR_CLEANED', 'SEND_UNKNOWN'}:
            from .contracts import canonical
            print(canonical(dict(event=kind, **payload)), flush=True)

    def generate_no_gold(self, *, messages, policy, request_id):
        if self.allowed is not None and request_id not in self.allowed:
            raise PermissionError('request outside original remaining schedule')
        validate_solver_messages(messages, policy)
        prepared = prepare(messages, limits=Limits(input_token_upper=policy.input_upper,
                           output_tokens=policy.output_tokens), temperature=policy.temperature)
        folder = self.path/'http'/fingerprint(request_id)
        cached = [r['payload'] for r in self.cache.records() if r['payload']['request_id'] == request_id]
        if cached:
            if len(cached) != 1 or cached[0]['wire_sha256'] != prepared.sha256:
                raise ValueError('replay wire identity conflict')
            complete = receipt_at(folder, request_id, prepared.sha256)
            if complete is None: raise ValueError('cached response without complete raw receipt')
            return cached[0]['response']
        complete = receipt_at(folder, request_id, prepared.sha256)
        req = [r['payload'] for r in self.events.records()
               if r['kind'] == 'NO_GOLD_REQUEST' and r['payload']['request_id'] == request_id]
        if req and (len(req) != 1 or req[0]['wire_sha256'] != prepared.sha256):
            raise ValueError('durable request identity conflict')
        if complete is None:
            self.health()
            state = self.budget.request_state(request_id)
            if state is not None:
                # No request reissue on restart, including known-unsent. A new
                # explicit audit must seal this unit; never invent a retry ID.
                raise RuntimeError('existing request without complete response: do not resend')
            if not req:
                self.emit('NO_GOLD_REQUEST', dict(request_id=request_id, wire=prepared.body,
                          wire_sha256=prepared.sha256, preflight=prepared.measures,
                          origin='DEEPSEEK' if self.factory is None else 'LOCAL_FAULT_FIXTURE', channel='solver'))
            self.budget.reserve_network(prepared.input_upper, prepared.output_upper,
                         job_id='math-solver', capability='math-solver', request_id=request_id,
                         request_hash=prepared.sha256, policy=self.network_policy, wire_hash=prepared.sha256)
            complete = post_with_deadline(prepared.body, self.test_key or configured_api_key(),
                         budget=self.budget, request_id=request_id, policy=self.network_policy,
                         folder=folder, emit=self.emit, limits=self.limits, connection_factory=self.factory)
            self.fault('after_response_durable', request_id)
        else:
            cleanup = folder/'Executor_Cleanup.json'
            if not cleanup.exists() or not json.loads(cleanup.read_text())['stopped']:
                # A crash with an unverified executor cannot resume automatically.
                raise RuntimeError('executor cleanup evidence required before replay')
        receipt, raw_bytes = complete
        if not any(r['kind']=='HTTP_RESPONSE_RECEIVED' and r['payload']['request_id']==request_id
                   for r in self.events.records()):
            self.emit('HTTP_RESPONSE_RECEIVED', dict(request_id=request_id,
                      http_status=receipt['http_status'], body_bytes=receipt['body_bytes'],
                      receipt=str(folder/'Response_Complete.json')))
        state = self.budget.request_state(request_id)
        if state is None or not state.get('network_send_started') or state['request_hash'] != prepared.sha256:
            raise ValueError('response lacks matching write-ahead send reservation')
        try:
            raw = json.loads(raw_bytes)
            if receipt['http_status'] != 200 or not isinstance(raw, dict): raise ValueError('HTTP_RESPONSE_UNUSABLE')
            choice = raw['choices'][0]; text = choice['message']['content']
            if not isinstance(text, str): raise ValueError('MISSING_ACTOR_CONTENT')
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            self.budget.settle(request_id)
            self.emit('RESPONSE_UNUSABLE', dict(request_id=request_id, http_status=receipt['http_status'],
                      error_type=type(exc).__name__, body_receipt=str(folder/'Response_Complete.json')))
            raise ResponseUnusable('full HTTP body has no valid Actor envelope') from exc
        if raw.get('model') != prepared.body['model']:
            self.budget.settle(request_id)
            raise RuntimeError('PROVIDER_MODEL_IDENTITY_CONFLICT_GLOBAL_STOP')
        old_raw = [r for r in self.events.records() if r['kind']=='RAW_RESPONSE' and r['payload']['request_id']==request_id]
        if not old_raw:
            self.emit('RAW_RESPONSE', dict(request_id=request_id, response=raw,
                      receipt=str(folder/'Response_Complete.json')))
        elif len(old_raw)!=1 or old_raw[0]['payload']['response'] != raw:
            raise ValueError('raw response conflict')
        usage = raw.get('usage'); observed = False
        if isinstance(usage, dict):
            observed = all(type(usage.get(k)) is int for k in ('prompt_tokens','completion_tokens','total_tokens'))
            if observed and (min(usage[k] for k in ('prompt_tokens','completion_tokens','total_tokens'))<0 or
                usage['prompt_tokens']>prepared.input_upper or usage['completion_tokens']>prepared.output_upper or
                usage['total_tokens']!=usage['prompt_tokens']+usage['completion_tokens']):
                self.budget.settle(request_id)
                raise RuntimeError('USAGE_OUTSIDE_RESERVATION_GLOBAL_STOP')
        if observed:
            self.budget.settle(request_id, usage['total_tokens'])
            status = 'PROVIDER_OBSERVED'
        else:
            self.budget.settle(request_id)
            # The unchanged controller sums numeric counters. Supply explicitly
            # labelled reservation bounds, NEVER synthetic observed usage. Raw
            # bytes/provider_usage remain untouched; reports exclude these from
            # known-token/cost estimates and keep their full money reservation.
            usage = dict(prompt_tokens=prepared.input_upper, completion_tokens=prepared.output_upper,
                         total_tokens=prepared.input_upper+prepared.output_upper)
            status = 'RESERVATION_UPPER_BOUND_NOT_PROVIDER_USAGE'
        result = dict(text=text, usage=usage, provider_usage=raw.get('usage'), usage_accounting=status,
                      model=raw['model'], finish_reason=choice.get('finish_reason'),
                      reasoning_tokens=usage.get('completion_tokens_details',{}).get('reasoning_tokens',0),
                      gold_exposed=False, origin='DEEPSEEK' if self.factory is None else 'LOCAL_FAULT_FIXTURE',
                      request_sha256=prepared.sha256)
        self.emit('REQUEST_FINISHED', dict(request_id=request_id, status='RESPONSE_COMPLETE',
                  accounting_status=status, response_id=raw.get('id')))
        self.cache.append('REPLAYABLE_RESPONSE', dict(request_id=request_id, wire_sha256=prepared.sha256,
                          response=result), time.time())
        durable_json(folder/'Response_Consumption.json', dict(request_id=request_id,
                     wire_sha256=prepared.sha256, cache_response_sha256=fingerprint(result),
                     meaning='one durable response record; deterministic controller reconstruction may read it again'))
        return result
