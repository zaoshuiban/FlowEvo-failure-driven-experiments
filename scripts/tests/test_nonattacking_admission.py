"""Focused admission-v2 acceptance; only static work and temporary mock ledgers."""
import ast
import copy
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
import catalog_resource_policy as capacity
import run_nonattacking_admission as r
import acquisition_feedback_checks as legacy_checks
from code_math.no_gold import PublicMathTask
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop
from failure_evo.workflow_protocol_v2 import PreflightRejected

OLD = ROOT / 'runs/nonattacking_archive_validation_v1_20261126'
PRESERVED = {str(p):hashlib.sha256(p.read_bytes()).hexdigest()
             for p in OLD.rglob('*') if p.is_file()}


def read(path):
    return json.loads(Path(path).read_text())


def archive(index):
    folder = OLD / 'archives' / f'attempt_{index}'
    return read(folder/'Normalized_Candidate.json'), read(folder/'Checks.json')['identity']


def card_for(candidate, identity, path):
    """Registration metadata fixture, not a claim of actual compilation."""
    entry = identity['entry_point']
    operation = capacity.CatalogResourcePolicy({'catalog_entry_wire_cap':4096}).project_candidate(candidate, identity)
    path.write_bytes(candidate['code'].encode())
    return dict(primitive_id=operation['operation_id'], source_sha256=identity['source_sha256'],
                helper_name=entry, operation_contracts=candidate['operations'],
                executable_dependencies={}, code_path=str(path), status='draft',
                validation_status='source_verified_dependency_checked')


def local_budget(path):
    return PersistentBudget(path/'budget.jsonl', run_id='ADMISSION_ZERO_MODEL_ACCEPTANCE',
        protocol_hash='local-mock-only', max_calls=0, max_tokens=0, max_tools=18,
        max_cost_microusd=0, token_rate_microusd_per_million=0, tool_cost_upper_microusd=0,
        max_tool_milliseconds=270000, tool_milliseconds_upper=15000, wall_seconds=3600)


class Acceptance(unittest.TestCase):
    def test_01_single_policy_all_entry_layers_and_legacy_default(self):
        default = capacity.CatalogResourcePolicy()
        raised = capacity.CatalogResourcePolicy({'catalog_entry_wire_cap':4096})
        self.assertEqual(default.config['catalog_entry_wire_cap'], 2048)
        self.assertEqual(raised.config['catalog_entry_wire_cap'], 4096)
        for i in (0,1):
            candidate, identity = archive(i)
            before = copy.deepcopy(candidate)
            legacy = legacy_checks.inspect_candidate(candidate)
            old = default.inspect_candidate(candidate)
            new = raised.inspect_candidate(candidate)
            self.assertEqual(legacy['checks']['actor_catalog']['status'], 'REJECTED')
            self.assertEqual(old['checks']['actor_catalog']['status'], 'REJECTED')
            self.assertEqual(new['checks']['actor_catalog']['status'], 'PASS')
            for name in ('module_safety','entry_binding','contract','source_adapter','source_arguments'):
                self.assertEqual(new['checks'][name], legacy['checks'][name])
            entry = raised.project_candidate(candidate, identity)
            self.assertEqual(set(entry), {'operation_id','source_sha256','contract_sha256','contract'})
            self.assertEqual(embedded_bytes(entry), 2145)
            self.assertFalse(default.check_entry(entry)['passed'])
            self.assertTrue(raised.check_entry(entry)['passed'])
            with tempfile.TemporaryDirectory(prefix='admission-capacity-fixture-') as temp:
                card = card_for(candidate, identity, Path(temp)/'unchanged_module.py')
                self.assertTrue(raised.check_compiled(card, identity)['passed'])
                self.assertEqual(raised.catalog([card]), [entry])
                with patch.object(capacity,'FrozenOperationRuntime',return_value=SimpleNamespace(catalog=[entry])) as constructor:
                    registered=raised.register_runtime([card],run_id='MOCK_ONLY')
                    self.assertEqual(registered.catalog_resource_policy,raised.config)
                    self.assertEqual(registered.catalog_capacity_receipts[0]['limit'],4096)
                    self.assertEqual(constructor.call_count,1)
                with patch.object(capacity,'FrozenOperationRuntime') as constructor:
                    with self.assertRaises(ValueError):
                        default.register_runtime([card],run_id='MOCK_ONLY')
                    constructor.assert_not_called()
                with self.assertRaises((ValueError, PreflightRejected)):
                    default.catalog([card])
                preview = raised.capacity_preview(PublicMathTask('OLD_DEVELOPMENT_FIXTURE','Compute the fixed development count.'),[card])
                self.assertEqual(preview['catalog'], [entry])
                self.assertEqual(preview['capacity']['input_limit'],32768)
                self.assertLessEqual(preview['capacity']['full_schedule_input_proxy_upper'],32768)
            self.assertEqual(candidate, before)
            self.assertEqual(legacy_checks.inspect_candidate(candidate)['checks']['actor_catalog']['status'], 'REJECTED')
        # Raising a resource cap must not convert a safety rejection into an
        # execution permission. This is a static fixture, never executed.
        unsafe, _ = archive(0)
        unsafe['code'] = 'import os\n' + unsafe['code']
        result = raised.inspect_candidate(unsafe)
        self.assertEqual(result['checks']['module_safety']['status'],'REJECTED')
        self.assertFalse(result['diagnostic_execution_allowed'])

    def test_02_total_request_guard_remains_independent(self):
        policy = capacity.CatalogResourcePolicy({'catalog_entry_wire_cap':4096})
        candidate, identity = archive(0)
        with tempfile.TemporaryDirectory(prefix='admission-total-capacity-') as temp:
            card = card_for(candidate, identity, Path(temp)/'fixture.py')
            # Eight individually acceptable entries can exceed the unchanged
            # input envelope after the three bounded replay records are reserved.
            cards=[]
            for i in range(8):
                current=copy.deepcopy(card)
                current['primitive_id'] += '_fixture_'+str(i)
                current['operation_contracts'][identity['entry_point']]['purpose'] += ' ' + 'x'*1000
                cards.append(current)
            entries=policy.catalog(cards)
            self.assertEqual(len(entries),8)
            self.assertTrue(all(embedded_bytes(e)<=4096 for e in entries))
            with self.assertRaises(PreflightRejected):
                policy.capacity_preview(PublicMathTask('OLD_CAPACITY_FIXTURE','Use the given public conditions.'),cards)
            with self.assertRaises((ValueError,PreflightRejected)):
                policy.catalog(cards+[copy.deepcopy(cards[0])])
        self.assertEqual(policy.config['full_request_input_proxy_cap'],32768)
        self.assertEqual(policy.config['actor_max_catalog_entries'],8)

    def test_03_reused_evidence_bound_without_reexecution(self):
        verified=[]
        for index in (0,1):
            value=r.verify_reused_evidence(index)
            verified.append(value)
            self.assertTrue(value['reuse_allowed'])
            self.assertFalse(value['same_run_required_by_compiler'])
            self.assertEqual(value['sandbox_timeout_seconds'],5)
            self.assertEqual(len(value['proof']),7)
            self.assertTrue(value['source']['passed'])
            self.assertEqual(value['source']['source_answer'],'68')
            self.assertTrue(all(not p['new_execution'] and p['new_request_id'] is None for p in value['proof']))
            self.assertTrue(all(str(OLD) in p['receipt_ref'] for p in value['proof']))
            self.assertEqual([x['case']['expected'] for x in value['parameter_rows']],[15,22,412,1,0,68])
            for path,sha in value['references'].items():
                self.assertEqual(hashlib.sha256(Path(path).read_bytes()).hexdigest(),sha)
        self.assertNotEqual(verified[0]['identity']['source_sha256'],verified[1]['identity']['source_sha256'])
        # A changed reference in a projected receipt fails the original identity
        # checks. No files are changed and no parameter check is re-dispatched.
        original_read=r.read
        old_validation=OLD/'real_01/jobs/board_job_1/attempt_0/Validation.json'
        altered=copy.deepcopy(original_read(old_validation))
        altered['parameter_checks'][0]['case']['expected']=999
        def tampered_read(path):
            return copy.deepcopy(altered) if Path(path)==old_validation else original_read(path)
        with patch.object(r,'read',side_effect=tampered_read):
            with self.assertRaises((AssertionError,ValueError)):
                r.verify_reused_evidence(0)

    def test_04_return_none_requires_real_successful_entry(self):
        receipt=read(OLD/'real_01/jobs/board_job_1/attempt_0/source.json')
        identity=receipt['source_identity']
        execution_input=read(OLD/'real_01/execution/executions/acquire_validation/board_job_1/attempt_0/source/1/input.json')
        # The positive fixture is based on a real old call but modified only in
        # memory to simulate the ablation; it is not recorded as new evidence.
        receipt['ablation']=True
        receipt['source_answer']=None
        receipt['math_verdict']='NO_FINAL'
        receipt['passed']=False
        receipt['execution']['stdout']='{"answer":"None"}\n'
        for event in receipt['execution']['skill_events']:
            event['ablate_return']=True
        execution_input['bundle']['entries']['learned_op']['ablate_return']=True
        self.assertTrue(r.strict_ablation_pass(receipt,identity,execution_input)['passed'])
        alternatives=[]
        for status in ('EVALUATOR_ERROR','DENIED','TIME_LIMIT'):
            bad=copy.deepcopy(receipt);bad['execution']['status']=status
            alternatives.append((status,bad,copy.deepcopy(execution_input)))
        bad=copy.deepcopy(receipt);bad['execution']['passed']=False
        alternatives.append(('execution_failed',bad,copy.deepcopy(execution_input)))
        bad=copy.deepcopy(receipt);bad['execution']['skill_events']=[]
        alternatives.append(('not_called',bad,copy.deepcopy(execution_input)))
        bad=copy.deepcopy(receipt);bad['execution']['skill_events']=[e for e in bad['execution']['skill_events'] if e['event']!='returned']
        alternatives.append(('not_returned',bad,copy.deepcopy(execution_input)))
        inp=copy.deepcopy(execution_input);inp['bundle']['entries']['learned_op']['ablate_return']=False
        alternatives.append(('not_ablated',copy.deepcopy(receipt),inp))
        bad=copy.deepcopy(receipt);bad['source_identity']['adapter_sha256']='0'*64
        alternatives.append(('wrong_source_identity',bad,copy.deepcopy(execution_input)))
        bad=copy.deepcopy(receipt);bad['math_verdict']='PASS';bad['source_answer']='68';bad['execution']['stdout']='{"answer":"68"}\n'
        alternatives.append(('answer_bypass',bad,copy.deepcopy(execution_input)))
        for name,bad,inp in alternatives:
            with self.subTest(name=name):
                self.assertFalse(r.strict_ablation_pass(bad,identity,inp)['passed'])

    def test_05_only_four_remaining_checks_and_five_second_execution(self):
        with tempfile.TemporaryDirectory(prefix='admission-budget-') as temp:
            shared=local_budget(Path(temp));budget=r.AdmissionBudget(shared)
            with self.assertRaises(PermissionError):
                budget.reserve_network(1,1,request_id='forbidden')
            for wrong in ('source','no_attack_small','knight_near_maximum'):
                with self.assertRaises(PilotStop):
                    budget.tool(request_id=f'worker/acquire_validation/board_job_1/attempt_0/{wrong}/1',job_id='x',capability='tool')
            for index in (0,1):
                for label in ('source_return_none','compiled_probe'):
                    budget.tool(request_id=f'worker/acquire_validation/board_job_1/attempt_{index}/{label}/1',job_id='x',capability='tool')
            with self.assertRaises(PilotStop):
                budget.tool(request_id='worker/acquire_validation/board_job_1/attempt_0/compiled_probe/1',job_id='x',capability='tool')
            self.assertEqual(shared.snapshot()['tool_calls'],4)
            self.assertEqual(shared.snapshot()['calls'],0)
            self.assertEqual(shared.config['max_tools'],18)
            self.assertEqual(shared.config['tool_milliseconds_upper'],15000)
        plan=read(OLD/'Freeze.json')
        with patch.object(r,'IsolatedCodeSandbox') as constructor:
            r.make_sandbox(plan,object())
            self.assertEqual(constructor.call_args.kwargs['timeout_seconds'],5)

    def test_06_no_models_frozen_selection_and_old_records(self):
        tree=ast.parse(Path(r.__file__).read_text())
        call_names={n.func.id if isinstance(n.func,ast.Name) else n.func.attr for n in ast.walk(tree)
                    if isinstance(n,ast.Call) and isinstance(n.func,(ast.Name,ast.Attribute))}
        self.assertFalse(call_names & {'request_stage','request_delivery','run_evaluation','post_teacher_with_deadline','configured_api_key','freeze_panel'})
        self.assertEqual(r.ORDER,(('IMPLEMENT',0),('REVISE',1)))
        self.assertNotEqual(r.RUN,r.OLD)
        both=[dict(stage='IMPLEMENT',qualified=True),dict(stage='REVISE',qualified=True)]
        self.assertEqual(r.choose_first(both)['stage'],'IMPLEMENT')
        self.assertEqual(r.choose_first([dict(both[0],qualified=False),both[1]])['stage'],'REVISE')
        self.assertIsNone(r.choose_first([dict(x,qualified=False) for x in both]))
        for path,sha in PRESERVED.items():
            self.assertEqual(hashlib.sha256(Path(path).read_bytes()).hexdigest(),sha)
        self.assertEqual(legacy_checks.inspect_candidate(archive(0)[0])['checks']['actor_catalog']['status'],'REJECTED')


if __name__ == '__main__':
    output=io.StringIO()
    with patch.object(socket,'socket',side_effect=AssertionError('NO_NETWORK_OR_WORKER_IN_ACCEPTANCE')):
        result=unittest.TextTestRunner(stream=output,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    text=output.getvalue();print(text)
    destination=r.RUN/'Zero_Model_Acceptance.json'
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(dict(passed=result.wasSuccessful(),tests=result.testsRun,output=text,
        new_model_requests=0,new_worker_calls=0,network_sockets=0,mock_only=True,
        test_source_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()),ensure_ascii=False,indent=2))
    raise SystemExit(0 if result.wasSuccessful() else 1)

