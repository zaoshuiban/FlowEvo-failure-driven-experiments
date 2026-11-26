"""Seven focused acceptance checks for the natural math acquisition seam."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
REPO=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(REPO/'scripts'),str(REPO/'FlowEvo/src')]
import prepare_natural_failure_acquisition as p
import check_natural_failure_acquisition as check
import run_natural_failure_acquisition as run
from failure_evo.math_acquisition import validate_public_source,candidate_identity,select_sources,MathAcquisitionAdapter,immutable
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.skill_runtime import bundle_from_cards
from failure_evo.contracts import fingerprint,canonical
from code_math.no_gold import PublicMathTask
from report_natural_failure_acquisition import paired_statistics

class NaturalTests(unittest.TestCase):
    def test_01_private_score_requires_all_durable_locks(self):
        task=PublicMathTask('unlocked','Compute 1+1.')
        with patch.object(run,'read',side_effect=AssertionError('private read')) as reader:
            with self.assertRaises(PermissionError):run.score_task(task,'D',{'B':{}},include_draft=False)
            reader.assert_not_called()
        with patch.object(run,'read',side_effect=AssertionError('private read')) as reader:
            with self.assertRaises(ValueError):run.score_task(task,'D',{'B':{},'B+F':{}},include_draft=False)
            reader.assert_not_called()

    def test_02_math_projection_and_selection_use_only_real_train_evidence(self):
        event=p.read(check.ROOT/'source_event.json')
        source=copy.deepcopy(event['public_source']);source['executed_code']='PRIVATE_SENTINEL'
        with self.assertRaises(ValueError):validate_public_source(source)
        source=copy.deepcopy(event['public_source']);source['training_feedback']['gold']='11'
        with self.assertRaises(ValueError):validate_public_source(source)
        self.assertEqual(select_sources([event]),[])  # Engineering replay cannot become a real source.
        pool=[]
        for i,domain in enumerate(['algebra','algebra','number_theory','counting_and_probability']):
            e=dict(event,origin='DEEPSEEK',sequence=i,source_lineage_id=str(i),capability_family_id=domain);pool.append(e)
        self.assertEqual([e['sequence'] for e in select_sources(pool)],[0,2,3,1])
        self.assertEqual(validate_public_source(event['public_source']),event['public_source'])

    def test_03_real_source_entry_intermediate_and_compiler_chain(self):
        result=p.read(check.ROOT/'jobs/good/result.json');validation=p.read(check.ROOT/'jobs/good/attempt_0/validation.json')
        self.assertEqual(result['status'],'VALIDATED_RESTRICTED_DRAFT')
        self.assertEqual(result['response_kind'],'MOCK_INTERFACE_ONLY')
        self.assertEqual(validation['source']['source_answer'],'11')
        self.assertEqual(validation['source']['execution']['skill_events'][-1]['result_preview'],'10')
        card=result['compiled_operations'][0]
        self.assertEqual(Path(card['code_path']).read_text(),check.CODE)
        self.assertEqual(card['status'],'draft')
        trace=p.read(check.ROOT/'jobs/good/compiler_public_trace.json')
        self.assertTrue(all(not f['executed_code'] for f in trace['verifier_feedback']))
        self.assertNotIn('independent_reference.json',canonical(trace))

    def test_04_failed_source_or_uncalled_entry_not_compiled(self):
        for job in ('wrong','no_call'):
            result=p.read(check.ROOT/f'jobs/{job}/result.json')
            self.assertEqual(result['status'],'NO_VALIDATED_ARTIFACT');self.assertEqual(result['compiled_operations'],[])
        missed=p.read(check.ROOT/'jobs/no_call/attempt_0/source.json')
        self.assertEqual(missed['math_verdict'],'PASS');self.assertFalse(missed['exported_entry_returned'])
        self.assertFalse(missed['passed'])
        # Local compiler rejection must not abort later jobs. Cached fixture
        # responses only: this unit check sends no request and starts no Worker.
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);event=p.read(check.ROOT/'source_event.json')
            validator=SimpleNamespace(validate=lambda *args:p.read(check.ROOT/'jobs/good/attempt_0/validation.json'))
            teacher=SimpleNamespace(request=lambda *args,**kwargs:self.fail('unexpected request'))
            scheduler=SimpleNamespace(phase='train',is_mock=True,teacher=teacher,root=root,max_items=4,
                max_attempts=1,counters=lambda:{'processed_jobs':0},primitive_store=None)
            def cached(job):immutable(root/job/'attempt_0/model_response.json',check.candidate())
            cached('compile_rejected')
            with patch('failure_evo.math_acquisition.compile_verified_operations',return_value=[]):
                result=MathAcquisitionAdapter().acquire(scheduler,event,validator=validator,
                    baseline_catalog=p.catalog(p.l0()),job_id='compile_rejected')
            self.assertEqual(result['status'],'CANDIDATE_COMPILE_FAILED')
            self.assertEqual(result['compiled_operations'],[])
            cached('identity_drift')
            with patch.object(validator,'validate',side_effect=ValueError('SOURCE_VALIDATION_REPLAY_DRIFT')):
                with self.assertRaisesRegex(ValueError,'SOURCE_VALIDATION_REPLAY_DRIFT'):
                    MathAcquisitionAdapter().acquire(scheduler,event,validator=validator,
                        baseline_catalog=p.catalog(p.l0()),job_id='identity_drift')

    def test_05_library_difference_is_only_explicit_draft_and_scoped(self):
        base=p.l0();card=p.read(check.ROOT/'jobs/good/result.json')['compiled_operations'][0]
        per=p.permission([card],['public-eval-fixture'],2,'fixed_library_evaluation',run_id='engineering:scope')
        pack=bundle_from_cards([card],development_permission=per,run_id='engineering:scope',task_id='public-eval-fixture')
        self.assertEqual(len(pack['entries']),1)
        with self.assertRaises(ValueError):bundle_from_cards([card],development_permission=per,run_id='engineering:scope',task_id='not-allowed')
        a=p.catalog(base);b=p.catalog(base+[card])
        self.assertEqual([r for r in b if r['source_sha256'] in {x['source_sha256'] for x in a}],a)
        self.assertEqual(len(b)-len(a),1)

    def test_06_new_catalog_and_all_four_slots_fit_frozen_reservation(self):
        data=p.read(p.RUN/'Data_Split.json')
        self.assertEqual(data['train'],200);self.assertEqual(data['future_evaluation'],200)
        self.assertLessEqual(data['max_augmented_input_proxy'],32768)
        for split in ('Train','FutureEval'):
            for meta in p.read(p.RUN/f'{split}_Metadata.json'):
                self.assertEqual(meta['capacity']['maximum_new_operations'],4)
                self.assertEqual(meta['capacity']['new_entry_wire_bytes'],2048)
        identity,issues=candidate_identity(check.candidate());self.assertEqual(issues,[])
        huge=check.candidate();huge['operations']=copy.deepcopy(huge['operations']);huge['operations']['sum_to']['purpose']='x'*3000
        self.assertIn('NEW_CATALOG_ENTRY_CAP',' '.join(candidate_identity(huge)[1]))

    def test_07_request_budget_and_unverified_pairing_are_explicit(self):
        b=p.budget_preview();self.assertEqual(b['actor_requests'],2464);self.assertEqual(b['learning_model_requests'],12)
        self.assertEqual(b['total_model_requests'],2476);self.assertEqual(b['deterministic_compiler_model_calls'],0)
        self.assertLessEqual(b['ledger_conservative_reservation_upper_usd'],114)
        stats=paired_statistics([dict(B='UNVERIFIED',**{'B+F':'PASS'},family_id='one'),
                                 dict(B='FAIL',**{'B+F':'PASS'},family_id='two')],samples=100)
        self.assertEqual(stats['counts']['confirmed_gain'],1)
        self.assertEqual(stats['unverified_B_correct_F'],1)
        self.assertEqual(stats['mathematical_correctness_bounds_with_unverified'],[.5,1.0])

if __name__=='__main__':unittest.main()
