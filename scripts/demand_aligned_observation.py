"""Opt-in observations and contract-derived return meaning; no new executor.

Strict parsing, the four-slot controller, request transport, original numerical
guards, module bytes and Docker backend are reused. Historical defaults/files
are never modified. Semantic reviews are host-only, explicitly NOT_EVALUATED
until a reviewer supplies evidence after answer locking.
"""
import copy
import hashlib
import json
import re
import time
from contextlib import contextmanager
from unittest.mock import patch

import prepare_demand_aligned_diagnostic as p
import training_demand_runtime as previous_runtime
from failure_evo import math_bounded_protocol as bp
from failure_evo.contracts import fingerprint
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_acquisition import immutable
from failure_evo.evidence import EvidenceStore

VERSION = 'demand-aligned-observation-v1'
FEEDBACK_BYTES = 1536  # Fits inside the unchanged 4096-byte record reservation.


def clarify_common_cards(cards):
    """Clarify existing adj[v][u] behavior. No signature/schema/algorithm change."""
    result=copy.deepcopy(cards)
    for c in result:
        if c['helper_name']!='count_hamiltonian_paths':continue
        contract=c['operation_contracts'][c['helper_name']]
        contract['purpose']=('Count vertex sequences visiting every vertex exactly once, '
            'following True entries adj[v][u] from v to u. Symmetric matrices represent '
            'undirected graphs; reverse sequences are counted separately.')
        contract['parameters']['adj']=('Boolean n-by-n adjacency matrix: adj[v][u] permits '
            'the step v to u. Use a symmetric matrix for an undirected graph. '
            'Asymmetric entries are read directionally, as in the original implementation; '
            'self-loops are unused. Existing size/type limits are unchanged.')
        contract['output']=('Integer count of complete vertex sequences satisfying the '
            'supplied directed adjacency entries; opposite traversal orders are distinct.')
    return result


@contextmanager
def scope():
    # Original shared reminder is reused verbatim, not a new prompt intervention.
    with previous_runtime.scope():
        with patch.multiple(bp, PUBLIC_FEEDBACK_KEYS=bp.PUBLIC_FEEDBACK_KEYS|{'quantity'},
                            FEEDBACK_WIRE_BYTES=FEEDBACK_BYTES):
            yield


def return_meaning(card):
    contract=card['operation_contracts'][card['helper_name']]
    return dict(purpose=contract['purpose'],output=contract['output'])


def inspect_intent(text, catalog):
    """Evidence only: never decode a fragment into an executable action."""
    call_markers=[m.start() for m in re.finditer(r'"action"\s*:\s*"call"',text)]
    mentions=[dict(operation_id=x['operation_id'],offsets=[m.start() for m in re.finditer(re.escape(x['operation_id']),text)])
              for x in catalog if x['operation_id'] in text]
    return dict(explicit_call_marker_offsets=call_markers,operation_mentions=mentions,
                recognizable_call_intent=bool(call_markers and mentions),
                mentions_alone_not_execution=True,inspection_only_no_dispatch=True)


class ObservedRuntime(FrozenOperationRuntime):
    """Decorate the existing invocation path and retain the full Worker receipt."""
    def __init__(self,*args,observation_journal,**kwargs):
        self.observations=EvidenceStore(observation_journal)
        self._observed_call_id=None
        self.original_backend=kwargs['backend']
        owner=self

        class Backend:
            def manifest(self):return owner.original_backend.manifest()
            @contextmanager
            def __call__(self,module):
                with owner.original_backend(module) as actual:
                    class Proxy:
                        def call(self,request):
                            call_id=owner._observed_call_id
                            owner.observations.append('WORKER_CALL_ENTERED',dict(call_id=call_id,
                                module=str(module),module_sha256=p.sha(module),request_sha256=fingerprint(request)),time.time())
                            raw=actual.call(request)
                            owner.observations.append('RAW_WORKER_RECEIPT',dict(call_id=call_id,
                                receipt=raw,receipt_sha256=fingerprint(raw)),time.time())
                            return raw
                    yield Proxy()
        kwargs['backend']=Backend()
        super().__init__(*args,**kwargs)

    def invoke(self,action,*,call_id):
        self._observed_call_id=call_id
        try:
            public=super().invoke(action,call_id=call_id)
        except BaseException as exc:
            self.observations.append('INVOCATION_INTERRUPTED',dict(call_id=call_id,
                error_type=type(exc).__name__,reason=str(exc)[:500]),time.time())
            raise
        finally:
            self._observed_call_id=None
        result=copy.deepcopy(public)
        card=self.cards.get(action['operation_id'])
        if result.get('status')=='OK' and 'value' in result and card is not None:
            result['quantity']=return_meaning(card)
            assert result['value']==public['value']
        self.observations.append('PUBLIC_RETURN_PREPARED',dict(call_id=call_id,
            operation_id=action['operation_id'],public_result=result,
            original_public_sha256=fingerprint(public),value_unmodified=True,
            mathematical_semantics_from_frozen_contract_only=True),time.time())
        return result


def call_stages(raw, *, remaining, catalog, tool_events, observations, call_id,
                followup_feedback=None, baseline_ids=(), semantic_review=None,
                delivered_catalog=None):
    """Build independent stage facts. No private fields go into public feedback."""
    intent=inspect_intent(raw,catalog)
    for mention in intent['operation_mentions']:
        mention['tool_origin']='COMMON_C5' if mention['operation_id'] in baseline_ids else 'INCREMENT'
    error=None
    try: action=bp.parse_action(raw,remaining_requests=remaining)
    except (ValueError,TypeError,KeyError) as exc:
        action=None;error=dict(type=type(exc).__name__,message=str(exc))
        if isinstance(exc,json.JSONDecodeError):error.update(position=exc.pos,line=exc.lineno,column=exc.colno)
    legal=bool(action and action.get('action')=='call')
    op=action.get('operation_id') if legal else None
    starts=[e['payload'] for e in tool_events if e['kind']=='FROZEN_CALL_STARTED' and e['payload'].get('call_id')==call_id]
    entered=[e for e in observations if e['kind']=='WORKER_CALL_ENTERED' and e['payload'].get('call_id')==call_id]
    receipts=[e['payload'] for e in observations if e['kind']=='RAW_WORKER_RECEIPT' and e['payload'].get('call_id')==call_id]
    public=[e['payload']['public_result'] for e in observations if e['kind']=='PUBLIC_RETURN_PREPARED' and e['payload'].get('call_id')==call_id]
    assert len(entered)<=1 and len(receipts)<=1, 'DUPLICATE_WORKER_EXECUTION'
    if starts: guard='ACCEPTED'
    elif public and public[-1].get('status')=='DENIED':guard='REJECTED_OR_PERMISSION_DENIED'
    else:guard='NOT_EVALUATED'
    semantic=semantic_review or {}
    return dict(raw_sha256=hashlib.sha256(raw.encode()).hexdigest(),
        catalog_delivered=None if delivered_catalog is None else delivered_catalog==catalog,
        expected_catalog_sha256=fingerprint(catalog),
        delivered_catalog_sha256=fingerprint(delivered_catalog) if delivered_catalog is not None else None,
        call_intent=intent,legal_call_message=legal,parser_error=error,
        operation_id=op,tool_origin=('COMMON_C5' if op in baseline_ids else
            'INCREMENT' if op in {c['operation_id'] for c in catalog} else 'UNREGISTERED') if op else None,
        parameter_guard=guard,worker_call_entered=bool(entered),complete_raw_worker_receipt=bool(receipts),
        worker_status=receipts[0]['receipt'].get('status') if receipts else
            'INCOMPLETE_RECEIPT' if entered else 'NOT_EXECUTED',
        result_delivered_to_actor=bool(public and followup_feedback==public[-1] and receipts),
        public_feedback_omitted=bool(isinstance(followup_feedback,dict) and followup_feedback.get('omitted')),
        returned_value=receipts[0]['receipt'].get('value') if receipts else None,
        parameters_match_problem=semantic.get('parameters_match_problem','NOT_EVALUATED'),
        return_mathematically_correct=semantic.get('return_mathematically_correct','NOT_EVALUATED'),
        remaining_task_completed=semantic.get('remaining_task_completed','NOT_EVALUATED'),
        final_verdict=semantic.get('final_verdict','NOT_EVALUATED'),
        semantic_checks_are_host_only=True,call_success_not_task_success=True)
