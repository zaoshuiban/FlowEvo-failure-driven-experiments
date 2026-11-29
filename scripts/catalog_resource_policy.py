"""Opt-in, run-scoped catalog resource policy; historical checkers stay intact.

Every new catalog gate uses one configuration and the existing escaped-wire
measurement. This wrapper changes no algorithm, contract, permission, shared
default, model transport or complete-request input limit.
"""
import copy
import hashlib
from pathlib import Path

import acquisition_feedback_checks as original_checks
from failure_evo import math_bounded_protocol as protocol
from failure_evo.artifact_import import validate_contract
from failure_evo.contracts import fingerprint
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.workflow_protocol_v2 import Limits, prepare

VERSION = 'catalog-resource-policy-v1'
DEFAULT_ENTRY_WIRE_CAP = 2048
DEFAULT_MAX_ENTRIES = 8
DEFAULT_INPUT_PROXY_CAP = 32768
METRIC = 'existing embedded_bytes: canonical JSON escaped inside outer wire content'
ENTRY_FIELDS = {'operation_id', 'source_sha256', 'contract_sha256', 'contract'}


class CatalogResourcePolicy:
    def __init__(self, config=None):
        supplied = dict(config or {})
        expected = dict(version=VERSION,
                        catalog_entry_wire_cap=DEFAULT_ENTRY_WIRE_CAP,
                        actor_max_catalog_entries=DEFAULT_MAX_ENTRIES,
                        full_request_input_proxy_cap=DEFAULT_INPUT_PROXY_CAP)
        if set(supplied) - set(expected):
            raise ValueError('UNKNOWN_CATALOG_RESOURCE_CONFIGURATION')
        expected.update(supplied)
        if expected['version'] != VERSION:
            raise ValueError('UNKNOWN_CATALOG_RESOURCE_VERSION')
        cap = expected['catalog_entry_wire_cap']
        if type(cap) is not int or cap <= 0:
            raise ValueError('POSITIVE_CATALOG_ENTRY_WIRE_CAP_REQUIRED')
        if (expected['actor_max_catalog_entries'] != DEFAULT_MAX_ENTRIES
                or expected['full_request_input_proxy_cap'] != DEFAULT_INPUT_PROXY_CAP):
            raise ValueError('EXISTING_COUNT_AND_FULL_INPUT_LIMITS_MUST_REMAIN')
        self.config = expected

    def check_entry(self, entry, *, layer='catalog_entry', raise_on_failure=False):
        if not isinstance(entry, dict) or set(entry) != ENTRY_FIELDS:
            raise ValueError('NONPUBLIC_CATALOG_FIELD')
        if not isinstance(entry['operation_id'], str) or not entry['operation_id']:
            raise ValueError('CATALOG_OPERATION_ID_REQUIRED')
        validate_contract(entry['contract'])
        if fingerprint(entry['contract']) != entry['contract_sha256']:
            raise ValueError('CATALOG_CONTRACT_DRIFT')
        observed = protocol.embedded_bytes(entry)
        cap = self.config['catalog_entry_wire_cap']
        result = dict(passed=observed <= cap, actual_wire_bytes=observed,
                      limit=cap, layer=layer, policy_version=VERSION,
                      policy_sha256=fingerprint(self.config), metric=METRIC,
                      operation_id=entry['operation_id'],
                      entry_sha256=fingerprint(entry))
        if not result['passed'] and raise_on_failure:
            raise ValueError(f'CATALOG_ENTRY_CAPACITY:{observed}>{cap}:{layer}')
        return result

    def inspect_candidate(self, candidate):
        """Reuse all old checks; re-evaluate ONLY the resource-policy gate.

        The original 2048 outcome remains as a labelled observation. It is not
        a hidden precondition of this new policy, nor is any other failure
        erased. Diagnostic execution permission is computed by the unchanged
        original checker and is never promoted here.
        """
        report = original_checks.inspect_candidate(candidate)
        legacy = copy.deepcopy(report['checks']['actor_catalog'])
        receipt = None
        if report['checks']['contract']['status'] == 'PASS':
            normalized = report['candidate']
            entry = normalized['entry_point']
            contract = normalized['operations'][entry]
            # Identical placeholder projection as the historical static gate.
            row = dict(operation_id='primitive_math_explicit_computation_' + entry + '_' + 'f' * 64,
                       source_sha256='f' * 64,
                       contract_sha256=fingerprint(contract), contract=contract)
            receipt = self.check_entry(row, layer='candidate_static_catalog')
            new_check = dict(status='PASS' if receipt['passed'] else 'REJECTED',
                             actual_wire_bytes=receipt['actual_wire_bytes'],
                             limit=receipt['limit'], resource_policy_version=VERSION)
            if not receipt['passed']:
                new_check.update(error_type='ValueError',
                                 message=f"ACTOR_CATALOG_CAP_{receipt['limit']}")
            report['checks']['actor_catalog'] = new_check
        report['catalog_resource_policy'] = dict(config=copy.deepcopy(self.config),
            legacy_actor_catalog=legacy, static_entry_receipt=receipt,
            only_catalog_capacity_rechecked=True,
            original_diagnostic_execution_permission_preserved=True)
        return report

    def project_candidate(self, candidate, identity):
        """Same ID/metadata projection used by the existing compile_probe."""
        entry = identity['entry_point']
        contract = candidate['operations'][entry]
        if (candidate['entry_point'] != entry
                or hashlib.sha256(candidate['code'].encode('utf-8')).hexdigest() != identity['source_sha256']
                or fingerprint(contract) != identity['contract_sha256']):
            raise ValueError('CANDIDATE_PROJECTION_IDENTITY_DRIFT')
        operation = ('primitive_math_explicit_' + identity['contract_sha256'][:12]
                     + '_' + entry + '_' + identity['source_sha256'][:10])
        return dict(operation_id=operation, source_sha256=identity['source_sha256'],
                    contract_sha256=identity['contract_sha256'], contract=copy.deepcopy(contract))

    def catalog(self, cards):
        """Original public projection plus explicit per-entry resource gates."""
        if not isinstance(cards, (list, tuple)) or len(cards) > self.config['actor_max_catalog_entries']:
            raise ValueError('CATALOG_BOUND')
        projected = []
        for card in cards:
            contract = card['operation_contracts'][card['helper_name']]
            row = dict(operation_id=card['primitive_id'], source_sha256=card['source_sha256'],
                       contract_sha256=fingerprint(contract), contract=copy.deepcopy(contract))
            self.check_entry(row, layer='library_actor_catalog', raise_on_failure=True)
            projected.append(row)
        if len({row['operation_id'] for row in projected}) != len(projected):
            raise ValueError('DUPLICATE_CATALOG_OPERATION_ID')
        return sorted(projected, key=lambda row: row['operation_id'])

    def check_compiled(self, card, identity):
        """Verify saved code/entry/contract/dependencies and actual catalog size."""
        entry = identity['entry_point']
        if (card['helper_name'] != entry
                or card.get('target_entry_point', entry) != entry
                or card['source_sha256'] != identity['source_sha256']
                or fingerprint(card['operation_contracts'][entry]) != identity['contract_sha256']
                or fingerprint(card.get('executable_dependencies', {})) != identity['dependency_sha256']):
            raise ValueError('COMPILED_IDENTITY_DRIFT')
        source_bytes = Path(card['code_path']).read_bytes()
        if hashlib.sha256(source_bytes).hexdigest() != identity['source_sha256']:
            raise ValueError('COMPILED_SOURCE_BYTES_DRIFT')
        row = self.catalog([card])[0]
        receipt = self.check_entry(row, layer='compiled_real_catalog', raise_on_failure=True)
        return dict(receipt, source_bytes_verified=True, entry_verified=True,
                    contract_verified=True, dependency_verified=True,
                    source_path=card['code_path'], projected_entry=row)

    def register_runtime(self, cards, **kwargs):
        """Reuse original permission/bundle registration, without invocation."""
        expected = self.catalog(cards)
        runtime = FrozenOperationRuntime(cards, **kwargs)
        if runtime.catalog != expected:
            raise ValueError('REGISTERED_ACTOR_CATALOG_DRIFT')
        # Preserve the actual dispatch class and permission behavior. The new
        # policy is attached for a caller's mandatory complete-request preview.
        runtime.catalog_resource_policy = copy.deepcopy(self.config)
        runtime.catalog_capacity_receipts = [self.check_entry(row, layer='registered_runtime_catalog',
                                                raise_on_failure=True) for row in runtime.catalog]
        return runtime

    def capacity_preview(self, task, cards):
        """Prepare a real wire locally and reserve all three bounded replays.

        Call inside the existing shared Actor prompt scope when that version is
        required. Passing entry checks or having <=8 cards never exempts this
        total-request guard. No Actor, transport, credential or model is used.
        """
        projected = self.catalog(cards)
        capacity = protocol.capacity_check(task, projected)
        if capacity['input_limit'] != self.config['full_request_input_proxy_cap']:
            raise ValueError('FULL_REQUEST_INPUT_LIMIT_DRIFT')
        messages = protocol.actor_messages(task, projected, [], remaining_requests=4)
        prepared = prepare(messages, limits=Limits(input_token_upper=self.config['full_request_input_proxy_cap'],
                                                   output_tokens=4096), temperature=0.0)
        return dict(policy=copy.deepcopy(self.config), catalog=projected,
                    entries=[self.check_entry(row, layer='full_request_catalog', raise_on_failure=True)
                             for row in projected],
                    capacity=capacity,
                    first_request=dict(messages=messages, wire=prepared.body,
                        wire_sha256=prepared.sha256, input_proxy_upper=prepared.input_upper,
                        input_metric=prepared.measures['estimate_method'], sent=False),
                    future_replay_capacity_reserved=True,
                    entry_count_does_not_imply_total_request_fit=True, model_requests=0)
