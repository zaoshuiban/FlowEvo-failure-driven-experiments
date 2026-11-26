"""Bounded zero-model checks for condition isolation and honest validation states."""
import copy
import io
import json
import math
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[2]/'FlowEvo/src')]
import prepare_responsibility_diagnostic as p
import run_responsibility_diagnostic as r
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo import math_bounded_protocol as bounded


class Acceptance(unittest.TestCase):
    def test_initial_conditions_differ_only_by_responsibility(self):
        a,b=r.base_payload('A'),r.base_payload('B')
        differing={k for k in a if a[k]!=b[k]}
        self.assertEqual(differing,{'condition','responsibility_instruction'})
        for body in (a,b):
            text=canonical(body)
            self.assertNotIn('count_square_coprime',text)
            self.assertNotIn('limits = [1000, 333, 111, 12, 1]',text)
            self.assertNotIn('archived_deliveries',body)
            self.assertNotIn('after safe execution',text)
            self.assertIn('freely choose a new entry',body['instructions'])
            self.assertIn('internal helpers',body['instructions'])
            self.assertEqual(body['allowed_training_reference']['source_answer'],'43')
            self.assertNotIn('executed_code',text)
        self.assertNotIn('whole-count responsibility',a['information_condition'])
        immutable(p.RUN/'preparation/Input_Equality_Check.json',dict(differences=sorted(differing),
            common_materials_equal=True,old_candidate_absent=True,private_reference_code_absent=True,
            A_math_reference_sha256=fingerprint(a['allowed_training_reference']),B_math_reference_sha256=fingerprint(b['allowed_training_reference'])))

    def test_actual_wires_keep_conditions_separate_and_parse_root(self):
        seen=[]
        def intercept(wire,key,**kwargs):
            self.assertEqual(key,'LOCAL_INTERCEPT_NO_SECRET')
            condition=json.loads(wire['messages'][1]['content'])['condition'];seen.append(wire)
            return dict(model='deepseek-v4-pro',choices=[dict(finish_reason='stop',
                message={'content':'{"marker":"'+condition+'_ONLY",'})],
                usage={'prompt_tokens':1,'completion_tokens':1,'total_tokens':2})
        with tempfile.TemporaryDirectory(prefix='responsibility-wires-') as tmp:
            root=Path(tmp);budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:responsibility-wires',protocol_hash='fixture',
                max_calls=4,max_tokens=4*(r.INPUT_CAP+r.OUTPUT_CAP),max_tools=0,max_cost_microusd=3000000,
                token_rate_microusd_per_million=3960000,tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=120)
            transport=r.inherited.TeacherTransport(r.teacher_config({'network_policy':p.read(p.previous.RUN/'Freeze.json')['network_policy']}),root/'channel',budget,authorized=True)
            with patch.object(p,'LIVE',root),r.reuse_scope(),patch.object(transport,'deadline_sender',side_effect=intercept),patch('failure_evo.model_api.configured_api_key',return_value='LOCAL_INTERCEPT_NO_SECRET'):
                for condition in ('A','B'):
                    raw,checked=r.inherited.request_delivery(transport,condition,0)
                    self.assertEqual(checked['parse']['status'],'REJECTED')
                    self.assertEqual(checked['parse']['error_type'],'JSONDecodeError')
                    feedback=r.public_feedback(checked,{'status':'NOT_EXECUTED'},[],[],{},{},None,None,[])
                    r.inherited.request_delivery(transport,condition,1,raw,feedback)
        self.assertEqual(len(seen),4)
        for i,wire in enumerate(seen):
            body=json.loads(wire['messages'][1]['content']);owner='A' if i<2 else 'B';other='B' if i<2 else 'A'
            self.assertEqual(body['condition'],owner)
            self.assertNotIn(other+'_ONLY',canonical(wire))
            if i%2:
                fb=body['revision']['actual_feedback']
                self.assertEqual(fb['checks']['parse']['error_type'],'JSONDecodeError')
                self.assertEqual(fb['source']['executed'],False)
                self.assertTrue(all(x['status']=='NOT_EVALUATED' for x in fb['checks']['checks'].values()))
            self.assertEqual(wire['model'],'deepseek-v4-pro');self.assertEqual(wire['max_tokens'],12288)
        immutable(p.RUN/'preparation/Actual_Wire_Isolation_Fixture.json',dict(wires=seen,synthetic_teacher_responses=4,
            real_model_requests=0,real_workers=0,real_credential_read=False,scope='Actual transport serialization locally intercepted; no network.'))

    def test_binding_example_has_real_single_call_receipt(self):
        fixture=p.read(p.RUN/'preparation/Binding_Fixture_Result.json')
        self.assertTrue(fixture['passed']);self.assertEqual(fixture['model_calls'],0);self.assertEqual(fixture['worker_calls'],1)
        events=fixture['source']['execution']['skill_events']
        self.assertEqual(sum(x['event']=='started' for x in events),1)
        self.assertEqual(sum(x['event']=='returned' for x in events),1)
        self.assertEqual(fixture['source']['source_answer'],'2')
        self.assertEqual(fixture['example_sha256'],p.sha(p.RUN/'Binding_Example.json'))
        self.assertNotIn('1216',p.read(p.RUN/'Binding_Example.json')['source_adapter_code'])

    def test_feedback_distinguishes_actual_partial_return_and_not_executed(self):
        for i in (0,1):
            folder=p.previous.LIVE/'jobs/lcm_1216'/f'attempt_{i}'
            checked=p.read(folder/'Checks.json');source=p.read(folder/'Validation.json')['source']
            feedback=r.public_feedback(checked,source,[],[],{},{},None,None,[])
            self.assertEqual(feedback['source']['executed'],i==1)
            self.assertEqual(feedback['error_step_coverage']['provenance']['source_worker_executed'],i==1)
            self.assertNotIn('after safe execution',canonical(feedback))
            if i:
                self.assertEqual(feedback['partial_exported_returns'][0]['result_preview'],'21')
                self.assertIsNone(feedback['source']['submitted'])
                self.assertEqual(feedback['source']['verdict'],'UNVERIFIED')
            else:self.assertEqual(feedback['partial_exported_returns'],[])
        immutable(p.RUN/'preparation/Feedback_State_Check.json',dict(old_receipts_read_only=True,
            NOT_EXECUTED_not_described_as_execution=True,partial21_not_compared_to43=True,
            old_source_files_unchanged=True,real_model_requests=0,new_worker_calls=0))

    def test_local_checks_execute_without_qualifying_full_capability(self):
        checked=p.read(p.previous.LIVE/'jobs/lcm_1216/attempt_0/Checks.json')
        self.assertFalse(checked['source_execution_allowed'])
        cases=[dict(label='local_'+str(n),arguments={'limit':n,'p':3},
                    expected=sum(math.isqrt(m)**2==m and math.gcd(m,3)==1 for m in range(1,n+1))) for n in (1,3,10)]
        self.assertEqual([x['expected'] for x in cases],[1,1,2])
        plan=dict(candidate_identity=checked['identity'],mode='LOCAL_HELPER',checks=cases,
            reference_provenance=[],
            semantic_review=dict(source_model_valid=False,guide_contract_accurate=False,no_source_answer_bypass=False,resource_limits_reviewed=True),
            error_coverage=dict(coverage_verdict='ERROR_STEP_REMAINS_EXTERNAL',adapter_does_error_step=True,inputs_contain_solved_step=True),
            full_predicate_disposition=[dict(case=x,status='NOT_MAPPED') for x in p.read(p.RUN/'Validation_Policy.json')['full_predicate_policy']['logical_cases']])
        observed=[]
        def probe(validator,candidate,identity,case,job,folder):
            observed.append(case)
            return dict(case=case,executed=True,passed=True,status='VERIFIED',output={'returned':case['expected']},
                provenance='LOCAL_FAKE_WORKER_FOR_CONTROL_FLOW_ONLY',execution={'identity':'LOCAL_FAKE'})
        with tempfile.TemporaryDirectory(prefix='responsibility-local-check-') as tmp:
            root=Path(tmp);reference=root/'independent_local_reference.json'
            immutable(reference,dict(method='Enumerate positive m through limit; exact isqrt square and gcd(m,3)==1.',cases=cases,candidate_used_as_reference=False))
            plan['reference_provenance']=[dict(kind='enumeration',path=str(reference),sha256=p.sha(reference))]
            immutable(root/'jobs/A/attempt_0/Host_Validation_Plan.json',plan)
            with patch.object(p,'LIVE',root),r.reuse_scope(),patch.object(r.inherited,'parameter_probe',side_effect=probe),patch.object(r.inherited.old,'compile_probe',side_effect=AssertionError('LOCAL_HELPER_MUST_NOT_COMPILE')):
                result=r.validate_delivery('A',0,checked,None,None)
        self.assertEqual(len(observed),3);self.assertEqual(result['full_predicate_checks'],[])
        self.assertEqual(len(result['local_helper_checks']),3);self.assertFalse(result['qualified'])
        self.assertEqual(result['source']['status'],'NOT_EXECUTED');self.assertIsNone(result['return_ablation'])

    def test_frozen_priority_and_unchanged_common_actor_protocol(self):
        for aa,bb,expected in [(True,True,'A'),(True,False,'A'),(False,True,'B'),(False,False,None)]:
            self.assertEqual(r.select_condition([{'job_id':'A','qualified':aa},{'job_id':'B','qualified':bb}]),expected)
        original=(bounded.VERSION,bounded.SYSTEM,dict(bounded.INSTRUCTIONS),bounded.parse_action)
        with delivery_scope(p.example()):
            self.assertEqual(bounded.VERSION,'shared-delivery-refinement-v1')
            self.assertEqual(bounded.parse_action('{"action":"answer","answer":"2"}',remaining_requests=1)['answer'],'2')
        self.assertEqual(original,(bounded.VERSION,bounded.SYSTEM,dict(bounded.INSTRUCTIONS),bounded.parse_action))
        cards=p.base()
        with tempfile.TemporaryDirectory(prefix='responsibility-no-artifact-') as tmp:
            with patch.object(p,'RUN',Path(tmp)),patch.object(p,'base',return_value=cards):
                handoff=r.prepare_actor_handoff([dict(job_id='A',qualified=False),dict(job_id='B',qualified=False)])
        self.assertEqual(handoff['schedule'],[]);self.assertEqual(handoff['max_actor_requests'],0)


if __name__=='__main__':
    p.initialize();stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    print(stream.getvalue())
    if result.wasSuccessful():
        immutable(p.RUN/'Offline_Acceptance.json',dict(passed=True,tests=result.testsRun,output=stream.getvalue(),
            synthetic_teacher_responses=4,real_model_requests=0,real_worker_calls_in_tests=0,
            real_preparation_workers_reused=1,test_source_sha256=p.sha(__file__),
            scope='Input difference, actual wire isolation and JSON root, one actual old source-binding fixture, truthful execution provenance, narrow-helper local checks, fixed selection and existing Actor protocol. No new skill algorithm.'))
    raise SystemExit(0 if result.wasSuccessful() else 1)
