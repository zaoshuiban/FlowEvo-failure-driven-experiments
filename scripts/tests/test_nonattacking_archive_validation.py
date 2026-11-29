"""Focused archive-only acceptance; no provider calls or candidate execution."""
import ast
import copy
from contextlib import redirect_stdout
import hashlib
import io
import json
from pathlib import Path
import socket
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'scripts'), str(ROOT / 'FlowEvo/src')]
import archive_bundle_adapter as a
import run_nonattacking_archive_validation as r
from acquisition_feedback_checks import strict_parse
from failure_evo.contracts import canonical, fingerprint
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop
from failure_evo.runtime import BudgetExhausted

OLD = ROOT / 'runs/nonattacking_delivery_v1_20261126'
PRESERVED = [OLD/'real_01/Completion.json', OLD/'real_01/budget.jsonl', OLD/'Authorization_Record.json']
PRESERVED += [OLD/'real_01/jobs/board_job_1'/f'attempt_{i}'/name
              for i in (0, 1) for name in ('Full_Provider_Response.json','Checks.json','Validation.json')]
PRESERVED_HASHES = {str(p):hashlib.sha256(p.read_bytes()).hexdigest() for p in PRESERVED}


def read(path):
    return json.loads(Path(path).read_text())


def archive(attempt):
    return read(OLD / 'real_01/jobs/board_job_1' / f'attempt_{attempt}/Full_Provider_Response.json')


def with_content(value, *, finish='stop', content_is_text=False):
    provider = archive(0)
    provider['choices'][0]['message']['content'] = value if content_is_text else json.dumps(value, ensure_ascii=False)
    provider['choices'][0]['finish_reason'] = finish
    return provider


def fixture_budget(root):
    return PersistentBudget(root / 'budget.jsonl', run_id='ARCHIVE_VALIDATION_TEST', protocol_hash='mock-only',
        max_calls=0, max_tokens=0, max_tools=18, max_cost_microusd=0,
        token_rate_microusd_per_million=0, tool_cost_upper_microusd=0,
        max_tool_milliseconds=270000, tool_milliseconds_upper=15000, wall_seconds=3600)


class Acceptance(unittest.TestCase):
    def test_01_lossless_single_wrapper_and_original_bytes(self):
        sources = []
        for attempt in (0, 1):
            provider = archive(attempt)
            untouched = copy.deepcopy(provider)
            content = provider['choices'][0]['message']['content']
            original = strict_parse(content)['delivery_schema']
            normalized = a.normalize_archived_response(provider)
            self.assertTrue(normalized['accepted'], normalized)
            self.assertEqual(normalized['candidate'], original)
            self.assertEqual(provider, untouched)
            audit = normalized['audit']
            self.assertEqual(audit['field_path'], '/delivery_schema')
            self.assertEqual(audit['original_content_sha256'], hashlib.sha256(content.encode()).hexdigest())
            self.assertEqual(audit['normalized_object_sha256'], fingerprint(original))
            for field, label in [('code', 'source'), ('source_adapter_code', 'adapter')]:
                before = original[field].encode('utf-8')
                after = normalized['candidate'][field].encode('utf-8')
                self.assertEqual(after, before)
                self.assertEqual(audit[f'{label}_sha256'], hashlib.sha256(before).hexdigest())
                self.assertEqual(audit[f'{label}_utf8_bytes'], len(before))
                self.assertTrue(audit[f'{label}_bytes_unchanged'])
            sources.append(audit['source_sha256'])
        self.assertNotEqual(*sources)
        # Nonalgorithmic fixture: unknown metadata and original newline bytes must
        # survive. This candidate is never statically admitted or executed.
        obj = copy.deepcopy(original)
        obj['audit_only_unknown_field'] = {'kept': [None, 7, '原文']}
        obj['code'] = obj['code'].replace('\n', '\r\n')
        changed = a.normalize_archived_response(with_content({'delivery_schema': obj}))
        self.assertTrue(changed['accepted'])
        self.assertEqual(changed['candidate'], obj)
        self.assertEqual(changed['candidate']['code'].encode(), obj['code'].encode())

    def test_02_invalid_archives_not_rebuilt(self):
        inner = strict_parse(archive(0)['choices'][0]['message']['content'])['delivery_schema']
        missing = copy.deepcopy(inner)
        missing.pop('source_adapter_code')
        unclear_entry = copy.deepcopy(inner)
        unclear_entry['entry_point'] = None
        duplicate = '{"delivery_schema":' + canonical(inner) + ',"delivery_schema":' + canonical(inner) + '}'
        cases = {
            'extra_conflicting_outer_field': with_content({'delivery_schema': inner, 'code': 'other'}),
            'duplicate_key': with_content(duplicate, content_is_text=True),
            'double_wrapper': with_content({'delivery_schema': {'delivery_schema': inner}}),
            'missing_adapter': with_content({'delivery_schema': missing}),
            'unclear_entry': with_content({'delivery_schema': unclear_entry}),
            'partial_json': with_content('{"delivery_schema":', content_is_text=True),
            'length_finish': with_content({'delivery_schema': inner}, finish='length'),
            'not_an_object': with_content([inner]),
            'reasoning_only': with_content('', content_is_text=True),
        }
        cases['reasoning_only']['choices'][0]['message']['reasoning_content'] = canonical({'delivery_schema': inner})
        for name, provider in cases.items():
            with self.subTest(name=name):
                result = a.normalize_archived_response(provider)
                self.assertFalse(result['accepted'], result)
                self.assertIsNone(result['candidate'])
                self.assertTrue(result['audit']['rejection'])

    def test_03_path_feedback_and_future_prompt_do_not_mutate_archive(self):
        provider = archive(0)
        diagnosis = a.diagnose_bundle_structure(provider)
        self.assertEqual(diagnosis['execution_status'], 'NOT_EXECUTED')
        self.assertTrue(any(d['code'] == 'BUNDLE_WRAPPER_MISMATCH'
            and d['actual_path'] == '/delivery_schema/code' and d['expected_path'] == '/code'
            for d in diagnosis['diagnostics']))
        missing = {'entry_point': 'f'}
        missing_diag = a.diagnose_bundle_structure(with_content(missing))
        self.assertFalse(any(d['code'] == 'BUNDLE_WRAPPER_MISMATCH' for d in missing_diag['diagnostics']))
        original = read(OLD / 'real_01/channel/requests/nonattacking_delivery_v1_20261126/board_job_1/implement/1/request.json')['messages']
        frozen = copy.deepcopy(original)
        updated = a.top_level_teacher_messages(original)
        self.assertEqual(original, frozen)
        self.assertNotEqual(updated, original)
        self.assertIn(a.TOP_LEVEL_BUNDLE_INSTRUCTION, updated[0]['content'])
        self.assertNotIn('Return one complete strict JSON bundle under delivery_schema', updated[0]['content'])
        old_user = strict_parse(original[1]['content'])
        new_user = strict_parse(updated[1]['content'])
        old_instruction = old_user.pop('instructions')
        new_instruction = new_user.pop('instructions')
        self.assertEqual(old_user, new_user)
        self.assertIn(a.TOP_LEVEL_BUNDLE_INSTRUCTION, new_instruction)
        self.assertIn(old_instruction, new_instruction)
        self.assertEqual(a.top_level_teacher_messages(updated), updated)
        for value, expected_code in [('x' * 16001, 'SOURCE_LENGTH_EXCEEDED'),
                                     ('def broken(:\n', 'SOURCE_SYNTAX_ERROR')]:
            direct = strict_parse(provider['choices'][0]['message']['content'])['delivery_schema']
            direct['code'] = value
            diagnostic = a.diagnose_bundle_structure(with_content(direct))
            self.assertTrue(any(d['code'] == expected_code for d in diagnostic['diagnostics']))
            self.assertFalse(any(d['code'] == 'BUNDLE_WRAPPER_MISMATCH' for d in diagnostic['diagnostics']))

    def test_04_original_six_references_and_candidate_isolation(self):
        policy = read(OLD / 'Effective_Validation_Policy.json')
        cases = policy['cases']['board_job_1']
        self.assertEqual([x['label'] for x in cases], [
            'no_attack_small', 'orthogonal_neighbors', 'knight_small',
            'quagga_maximum', 'quagga_impossible', 'knight_near_maximum'])
        self.assertEqual([x['expected'] for x in cases], ['15', '22', '412', '1', '0', '68'])
        saved_cases = copy.deepcopy(cases)
        normalized = [a.normalize_archived_response(archive(i)) for i in (0, 1)]
        self.assertNotEqual(normalized[0]['audit']['source_sha256'], normalized[1]['audit']['source_sha256'])
        second = copy.deepcopy(normalized[1])
        normalized[0]['candidate']['source_arguments']['height'] = -1
        self.assertEqual(normalized[1], second)
        self.assertEqual(read(OLD / 'Effective_Validation_Policy.json')['cases']['board_job_1'], saved_cases)
        if (r.RUN / 'Effective_Validation_Policy.json').exists():
            self.assertEqual(read(r.RUN / 'Effective_Validation_Policy.json')['cases']['board_job_1'], saved_cases)

    def test_05_worker_budget_and_five_second_sandbox(self):
        with tempfile.TemporaryDirectory(prefix='nonattack-archive-budget-') as temp:
            shared = fixture_budget(Path(temp))
            guard = r.ArchiveValidationBudget(shared)
            with self.assertRaises((PilotStop, PermissionError, ValueError)):
                guard.reserve_network(1, 1, request_id='forbidden')
            for attempt in (0, 1):
                for n in range(9):
                    guard.tool(request_id=f'worker/acquire_validation/board_job_1/attempt_{attempt}/check_{n}/1',
                               job_id='board_job_1', capability='tool')
                with self.assertRaises((PilotStop, BudgetExhausted)):
                    guard.tool(request_id=f'worker/acquire_validation/board_job_1/attempt_{attempt}/tenth/1',
                               job_id='board_job_1', capability='tool')
            self.assertEqual(shared.snapshot()['tool_calls'], 18)
            self.assertEqual(shared.snapshot()['calls'], 0)
        with tempfile.TemporaryDirectory(prefix='nonattack-archive-bad-id-') as temp:
            guard = r.ArchiveValidationBudget(fixture_budget(Path(temp)))
            for request_id in ('actor/1', 'worker/acquire_validation/other/attempt_0/x/1', 'worker/acquire_validation/board_job_1/attempt_2/x/1'):
                with self.assertRaises((PilotStop, ValueError)):
                    guard.tool(request_id=request_id, job_id='board_job_1', capability='tool')
        # Constructor is mocked: this asserts the enforced execution time, not a
        # real sandbox launch. The accounting reservation remains 15 seconds.
        cfg = read(OLD / 'Execution_Config.json')
        plan = dict(worker=cfg['worker'], absolute_deadline_utc='2026-11-30T15:59:59+00:00')
        with patch.object(r, 'IsolatedCodeSandbox') as constructor:
            r.make_sandbox(plan, object())
            self.assertEqual(constructor.call_args.kwargs['timeout_seconds'], 5)

    def test_06_archive_entry_has_no_model_or_future_schedule(self):
        tree = ast.parse(Path(r.__file__).read_text())
        calls = {n.func.id if isinstance(n.func, ast.Name) else n.func.attr
                 for n in ast.walk(tree) if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))}
        forbidden = {'request_delivery', 'request_stage', 'run_evaluation', 'configured_api_key',
                     'post_teacher_with_deadline', 'freeze_panel', 'teacher_messages'}
        self.assertFalse(calls & forbidden)
        self.assertEqual(r.OLD.resolve(), OLD.resolve())
        self.assertNotEqual(r.RUN.resolve(), r.OLD.resolve())
        self.assertTrue(str(r.LIVE.resolve()).startswith(str(r.RUN.resolve()) + '/'))
        self.assertEqual(r.ORDER, (('IMPLEMENT', 0), ('REVISE', 1)))
        # Even a successful first archive must not suppress the second. Only a
        # local validation substitute is used: no candidate or Worker runs.
        with tempfile.TemporaryDirectory(prefix='archive-only-run-') as temp:
            target = Path(temp)
            live = target / 'real_01'
            for i in (0, 1):
                folder = target / 'archives' / f'attempt_{i}'
                folder.mkdir(parents=True)
                (folder/'Checks.json').write_text(json.dumps(dict(identity={'fixture_index':i}, diagnostic_execution_allowed=True)))
            (target/'private').mkdir()
            (target/'private/Training_References.json').write_text('{"omni-row-453":{"gold_answer":"68"}}')
            calls = []
            def validation(job, index, checked, validator, store):
                calls.append((index, checked['identity']['fixture_index']))
                value = dict(qualified=True, source={'math_verdict':'PASS'}, card={'mock_only':True})
                path = live/'jobs/board_job_1'/f'attempt_{index}/Validation.json'
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_text(json.dumps(value))
                return value
            plan = {'selection':'FIRST_ALL_CHECKS_PASS_IN_GENERATION_ORDER_BOTH_ALWAYS_VALIDATE'}
            with patch.object(r, 'RUN', target), patch.object(r, 'LIVE', live), \
                 patch.object(r, 'verify', return_value=plan), \
                 patch.object(r, 'make_sandbox', return_value=SimpleNamespace(root=live/'execution')), \
                 patch.object(r, 'PrimitiveStore', return_value=object()), \
                 patch.object(r.learning.inherited.old, 'ScopedSourceValidator', return_value=object()), \
                 patch.object(r.learning, 'validate_delivery', side_effect=validation):
                with redirect_stdout(io.StringIO()):
                    result = r.run()
            self.assertEqual(calls, [(0, 0), (1, 1)])
            self.assertEqual(result['selected']['attempt'], 0)
            self.assertEqual(result['qualified_count'], 2)
            self.assertEqual(result['budget']['calls'], 0)
            self.assertEqual(result['budget']['tool_calls'], 0)
        # File identities are checked after all pure/offline test actions.
        protected = read(OLD / 'Old_Protected_Identities.json')
        protected.update(PRESERVED_HASHES)
        for path, digest in protected.items():
            self.assertEqual(hashlib.sha256(Path(path).read_bytes()).hexdigest(), digest)


if __name__ == '__main__':
    stream = io.StringIO()
    with patch.object(socket, 'socket', side_effect=AssertionError('NO_NETWORK_IN_ACCEPTANCE')):
        result = unittest.TextTestRunner(stream=stream, verbosity=2).run(
            unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    output = stream.getvalue()
    print(output)
    destination = r.RUN / 'Zero_Model_Acceptance.json'
    destination.parent.mkdir(parents=True, exist_ok=True)
    destination.write_text(json.dumps(dict(passed=result.wasSuccessful(), tests=result.testsRun,
        output=output, new_model_requests=0, new_worker_calls=0, network_sockets=0,
        test_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), mock_only=True),
        ensure_ascii=False, indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)
