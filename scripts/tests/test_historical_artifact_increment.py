"""Focused boundary checks. Mock responses/gates are not learning evidence.

Real Worker checks and import provenance are supplied by the offline preparation.
"""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

REPO=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(REPO/'FlowEvo/src'))
sys.path.insert(0,str(REPO/'scripts'))
import prepare_historical_artifact_increment as driver
from failure_evo.acquisition_selectors import (validate_training_evidence, classify_learning_opportunity,
                                              choose_learning_action, select, eligible_failure)
from failure_evo.artifact_import import validate_artifact, validation_projection
from failure_evo.math_actor_tools import FrozenOperationRuntime, actor_messages
from failure_evo.math_transport import validate_solver_messages
from failure_evo.math_stream import DurableSolver
from failure_evo.contracts import canonical, fingerprint
from failure_evo.skill_runtime import bundle_from_cards
from core.schemas import ExecutionTrace, VerifierFeedback, AttemptRecord
from compiler.admission import admit_compiled_trace, existing_dedup_keys
from memory.skill_registry import SkillRegistry
from code_math.no_gold import PublicMathTask, NoGoldMathController, NoGoldPolicy

def raw(text):
    return dict(id='MOCK_INTERFACE_ONLY',model='deepseek-flash',choices=[dict(message=dict(content=text),finish_reason='stop')],
                usage=dict(prompt_tokens=40,completion_tokens=10,total_tokens=50))

class IncrementTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
        self.m=driver.read(driver.RUN/'Artifact_Manifest.json')
        self.receipt=driver.read(driver.RUN/'entry_validation_ref.json')
        self.baseline=driver.read(driver.RUN/'Baseline_Manifest.json')
        self.card=driver.read(driver.RUN/'import_result.json')['compiled_operations'][0]
    def tearDown(self):self.tmp.cleanup()
    def record(self,**updates):
        r=dict(problem_id='p',data_role='train',success=False,execution_confirmed=True,
            capability_family_id='test',capability_status='CAPABILITY_STATUS_UNKNOWN',
            evidence_qualification=dict(evidence_valid=True,acquisition_eligible=False,compatibility='COMPATIBLE',
                input_contract_valid=True,expected_result_trusted=True,reproduced=True),
            final_source_sha256='s',dependency_bundle_sha256='d',scoring_suite_sha256='v',evidence_id='e')
        return dict(r,**updates)
    def client(self,outputs,name='client'):
        calls=[];iterator=iter(outputs)
        def send(wire):calls.append(wire);return raw(next(iterator))
        b=driver.budget(self.p/(name+'.budget'),'engineering:'+name,'test',calls=3,tools=0)
        c=DurableSolver(self.p/name,b,engineering=True,sender=send,mode='actor_tools_v1')
        return c,calls
    def fake_runtime(self):
        catalog=[dict(operation_id=self.card['primitive_id'],source_sha256=self.card['source_sha256'],
                      contract_sha256=self.m['contract_sha256'],contract=self.m['operation_contract'])]
        return SimpleNamespace(catalog=catalog,permission={'mock_boundary':True},backend=SimpleNamespace(manifest=lambda:{'mock':True}),
            invoke=lambda action,call_id:dict(status='OK',operation_id=action['operation_id'],value=2),
            events=SimpleNamespace(records=lambda:[]))
    def call(self):return canonical(dict(action='call',operation_id=self.card['primitive_id'],arguments=dict(nums=[1,2,3],ops=['+','*'])))

    def test_01_recovery_changes_action_not_validity(self):
        failed=self.record()
        self.assertTrue(eligible_failure(failed))
        self.assertEqual(choose_learning_action(classify_learning_opportunity(failed)), 'bounded_check')
        restored=self.record(success=True,recovered_failure=True)
        self.assertTrue(validate_training_evidence(restored));self.assertTrue(eligible_failure(restored))
        self.assertEqual(choose_learning_action(classify_learning_opportunity(restored)), 'reuse_recovery')
        self.assertTrue(eligible_failure(self.record(capability_status='EXISTING_CAPABILITY_REUSE_GAP')))
        broken=self.record();broken['evidence_qualification']['input_contract_valid']=False
        self.assertFalse(validate_training_evidence(broken))
        self.assertEqual(classify_learning_opportunity(broken),'EVIDENCE_INVALID_OR_INCOMPLETE')
        self.assertFalse(validate_training_evidence(self.record(data_role='evaluation')))

    def test_02_current_file_is_not_prelearning_baseline(self):
        self.assertTrue(Path(self.m['source_path']).exists())
        validate_artifact(self.m,self.baseline)
        changed=dict(self.m,baseline_membership='baseline')
        with self.assertRaisesRegex(ValueError,'BASELINE_MEMBERSHIP'):validate_artifact(changed,self.baseline)
        self.assertEqual(self.baseline['definition'],'共同基础库＋归档产物增量实验')

    def test_03_outcome_independent_common_pool(self):
        pool=[self.record(problem_id='failed'),self.record(problem_id='success',success=True)]
        chosen,_=select(pool,'G+U',2,'fixed')
        self.assertEqual({r['problem_id'] for r in chosen},{'failed','success'})
        chosen,_=select(pool,'G+F',2,'fixed');self.assertEqual([r['problem_id'] for r in chosen],['failed'])
        self.assertEqual(select(pool,'G',2,'fixed')[0],[])

    def test_04_teacher_free_import_and_restart_counts(self):
        scheduler=driver.scheduler(self.p)
        first=scheduler.import_verified_artifact(self.m,self.receipt,self.baseline)
        self.assertEqual(first['teacher_attempts'],0);self.assertEqual(first['new_algorithm_generations'],0)
        self.assertEqual(first['compiled_operations'][0]['status'],'draft')
        self.assertEqual(first['compiled_operations'][0]['source_sha256'],self.m['source_sha256'])
        second=driver.scheduler(self.p)
        self.assertEqual(second.import_verified_artifact(dict(self.m,imported_at='later'),self.receipt,self.baseline),first)
        self.assertEqual(second.counters(),dict(processed_jobs=1,imports=1,independent_sources=1,teacher_requests=0))

    def test_05_dedup_shadow_and_validation_are_distinct(self):
        code='def add_one(x):\n    return x + 1\n'
        fb=VerifierFeedback(benchmark='mbpp',task_id='fixture',passed=True,executed_code='assert add_one(1) == 2')
        contract={k:v for k,v in self.m['operation_contract'].items() if k not in {'input_schema','length_relations'}}
        trace=ExecutionTrace(trace_id='mock-trace',task_id='fixture',family='mbpp',benchmark='mbpp',query='Add one to x.',
            success=True,code_history=[code],verifier_feedback=[fb],validated_entry_point='add_one',
            attempts=[AttemptRecord(attempt_index=0,stage='engineering',candidate_code=code,verifier_feedback=fb)],
            independent_source_ids=['fixture-lineage'],operation_contracts={'add_one':contract})
        registry=SkillRegistry(str(self.p/'registry.json'),skills_root=str(self.p/'skills'))
        kwargs=dict(provenance='teacher_acquisition_success',registry=registry,timeout_seconds=1,validate_operation_draft=True)
        good=SimpleNamespace(allowed=True,checks={'fresh_world_source_replay':True,'static_safety_scan':True},metrics={},reasons=[])
        with patch('compiler.admission.GateKeeper.validate',return_value=good):
            first=admit_compiled_trace(trace,**kwargs)
            duplicate=admit_compiled_trace(trace,dedup_keys=existing_dedup_keys(registry),**kwargs)
            self.assertTrue(first.admitted);self.assertFalse(duplicate.admitted)
            self.assertTrue(duplicate.operation_draft_allowed);self.assertFalse(duplicate.registry_entry_added)
        bad=SimpleNamespace(allowed=False,checks={'fresh_world_source_replay':False,'static_safety_scan':True},metrics={},reasons=['mock actual replay failure boundary'])
        with patch('compiler.admission.GateKeeper.validate',return_value=bad):
            denied=admit_compiled_trace(trace,dedup_keys=existing_dedup_keys(registry),**kwargs)
            self.assertFalse(denied.operation_draft_allowed)
        with patch('compiler.admission.GateKeeper.validate',return_value=good):
            shadow=admit_compiled_trace(trace,force_shadow=True,**kwargs)
            self.assertFalse(shadow.admitted);self.assertTrue(shadow.operation_draft_allowed)
            no_contract=trace.model_copy(update={'operation_contracts':{}})
            missing=admit_compiled_trace(no_contract,dedup_keys=existing_dedup_keys(registry),**kwargs)
            self.assertTrue(missing.source_validated);self.assertFalse(missing.operation_draft_allowed)
        unvalidated=admit_compiled_trace(trace,force_shadow=True,**{k:v for k,v in kwargs.items() if k!='validate_operation_draft'})
        self.assertFalse(unvalidated.operation_draft_allowed)

    def test_06_unknown_lineage_never_borrows_trace_ids(self):
        scheduler=driver.scheduler(self.p)
        first=scheduler.import_verified_artifact(self.m,self.receipt,self.baseline)
        card=scheduler.primitive_store.get(first['compiled_operations'][0]['primitive_id'])
        card.primitive_id='unknown-fixture';card.independent_source_ids=['UNKNOWN'];card.source_trace_ids=['trace-a']
        source=Path(card.code_path).read_text()
        a=scheduler.primitive_store.observe_candidate(card,source)
        card.source_trace_ids=['trace-b'];b=scheduler.primitive_store.observe_candidate(card,source)
        self.assertEqual(a.support_count,0);self.assertEqual(b.support_count,0);self.assertEqual(b.status,'draft')
        with self.assertRaisesRegex(ValueError,'EVALUATION'):
            scheduler.primitive_store.observe_support(b.primitive_id,dict(data_role='evaluation',sha256=b.source_sha256))

    def test_07_draft_scope_identity_and_bounded_execution(self):
        per=driver.grant(self.card,'run',['task'],1)
        kwargs=dict(development_permission=per,run_id='run',task_id='task')
        self.assertTrue(bundle_from_cards([self.card],**kwargs)['entries'])
        for delta in [dict(run_id='other'),dict(task_id='other')]:
            with self.assertRaises(ValueError):bundle_from_cards([self.card],**dict(kwargs,**delta))
        with self.assertRaises(ValueError):bundle_from_cards([self.card],training_support=(self.card['primitive_id'],self.card['source_sha256']))
        mutated=copy.deepcopy(self.card);mutated['operation_contracts'][mutated['helper_name']]['purpose']='changed'
        with self.assertRaises(ValueError):bundle_from_cards([mutated],**kwargs)
        calls=[]
        class Worker:
            def __enter__(self):return self
            def __exit__(self,*args):pass
            def call(self,request):calls.append(request);return dict(status='OK',value=2)
        class Backend:
            def manifest(self):return dict(origin='MOCK_INTERFACE_ONLY')
            def __call__(self,path):return Worker()
        rt=FrozenOperationRuntime([self.card],permission=per,run_id='run',task_id='task',backend=Backend(),journal=self.p/'tools')
        action=json.loads(self.call())
        self.assertEqual(rt.invoke(action,call_id='one')['value'],2)
        self.assertEqual(rt.invoke(action,call_id='one')['value'],2);self.assertEqual(len(calls),1)
        self.assertEqual(rt.invoke(action,call_id='two')['error'],'TOOL_BUDGET_EXHAUSTED')
        action['arguments']['nums']=[1]
        self.assertEqual(rt.invoke(action,call_id='bad')['status'],'DENIED');self.assertEqual(len(calls),1)
        # Real Worker status is projected without traceback/private execution text.
        per2=driver.grant(self.card,'other-run',['task'],1)
        class ErrorWorker(Worker):
            def call(self,request):return dict(status='RUNTIME_ERROR',error='ValueError: unsupported',traceback='PRIVATE_TRACEBACK_SENTINEL')
        class ErrorBackend(Backend):
            def __call__(self,path):return ErrorWorker()
        err=FrozenOperationRuntime([self.card],permission=per2,run_id='other-run',task_id='task',backend=ErrorBackend(),journal=self.p/'error-tools')
        result=err.invoke(json.loads(self.call()),call_id='error')
        self.assertEqual(result['status'],'RUNTIME_ERROR');self.assertNotIn('PRIVATE_',canonical(result))

    def test_08_actor_continues_and_tool_value_is_not_answer(self):
        client,wires=self.client([self.call(),canonical(dict(action='final',answer='123'))])
        task=PublicMathTask('task','Public interface fixture, no private answer.')
        ctl=NoGoldMathController(client,self.p/'controller',policy=driver.POLICY,tools=self.fake_runtime())
        result=ctl.solve(task,episode_id='episode',sequence=0,resume=True)
        self.assertEqual(result['final_output'],'The answer is 123');self.assertEqual(result['model_calls'],2)
        body=json.loads(wires[1]['messages'][1]['content'])
        self.assertEqual(body['transcript'][0]['feedback']['value'],2)
        self.assertEqual(ctl.solve(task,episode_id='episode',sequence=0,resume=True),result)
        self.assertEqual(len(wires),2)

    def test_09_private_projection_cannot_reach_compiler_or_channel(self):
        contaminated=dict(self.receipt,executed_code='PRIVATE_EXECUTED_CODE_SENTINEL',reference_answer='PRIVATE_REFERENCE_SENTINEL')
        projected=validation_projection(contaminated,self.m)
        self.assertNotIn('PRIVATE_',canonical(projected))
        imported=driver.scheduler(self.p).import_verified_artifact(self.m,contaminated,self.baseline)
        self.assertNotIn('PRIVATE_',canonical(imported))
        messages=actor_messages(PublicMathTask('task','Public problem'),[],[],remaining_requests=3)
        validate_solver_messages(messages,driver.POLICY)
        body=json.loads(messages[1]['content']);body['executed_code']='PRIVATE_EXECUTED_CODE_SENTINEL'
        messages[1]['content']=canonical(body)
        with self.assertRaises(ValueError):validate_solver_messages(messages,driver.POLICY)
        messages[0]['content']='arbitrary system prompt'
        with self.assertRaises(ValueError):validate_solver_messages(messages,driver.POLICY)

    def test_10_equal_caps_final_slot_and_unknown_no_resend(self):
        task=PublicMathTask('t','Public problem')
        for name,tools in [('G',None),('R',self.fake_runtime())]:
            client,wires=self.client([self.call()]*3,name)
            result=NoGoldMathController(client,self.p/(name+'.ctl'),policy=driver.POLICY,tools=tools).solve(task,episode_id=name,sequence=0,resume=True)
            self.assertEqual(result['model_calls'],3);self.assertEqual(len(wires),3)
            self.assertEqual(result['actor_status'],'ACTOR_BUDGET_EXHAUSTED');self.assertEqual(result['final_output'],'')
            self.assertEqual(result['public_transcript'][-1]['feedback']['error'],'FINAL_REQUEST_SLOT_RESERVED')
        b=driver.budget(self.p/'unknown.budget','engineering:unknown','test',calls=3,tools=0);sent=[]
        def unknown(wire):sent.append(wire);raise OSError('mock ambiguous send')
        client=DurableSolver(self.p/'unknown',b,engineering=True,sender=unknown,mode='actor_tools_v1')
        messages=actor_messages(task,[],[],remaining_requests=3)
        with self.assertRaises(OSError):client.generate_no_gold(messages=messages,policy=driver.POLICY,request_id='unknown')
        with self.assertRaises(RuntimeError):client.generate_no_gold(messages=messages,policy=driver.POLICY,request_id='unknown')
        self.assertEqual(len(sent),1)

if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(IncrementTests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    summary=dict(passed=result.wasSuccessful(),tests_run=result.testsRun,
        failed=[t.id() for t,_ in result.failures+result.errors],paid_model_requests=0,
        mock_scope='Actor delivery and gate/policy boundaries only; no model learning claim.',
        real_worker_jobs=driver.read(driver.RUN/'prepared.json')['real_worker_jobs'])
    # Acceptance may be rewritten before stage2 freeze only.
    if (driver.RUN/'Stage2_Freeze.json').exists():
        if not result.wasSuccessful():sys.exit(1)
    else:(driver.RUN/'acceptance.json').write_text(canonical(summary)+'\n')
    sys.exit(0 if result.wasSuccessful() else 1)
