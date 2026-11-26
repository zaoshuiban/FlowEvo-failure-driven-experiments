"""Targeted zero-API checks of reasoning delivery and the two-source workflow."""
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0]=[str(Path(__file__).resolve().parents[1]),
              str(Path(__file__).resolve().parents[2]/'FlowEvo/src')]
import prepare_reasoning_gap_acquisition as p
import run_reasoning_gap_acquisition as r
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo import math_bounded_protocol as bounded


class Acceptance(unittest.TestCase):
    def test_sources_and_private_projection(self):
        sources=p.read(p.RUN/'Source_Manifest.json')['sources']
        self.assertEqual(len(sources),2)
        self.assertEqual([x['final'] for x in sources],['576','70/93'])
        self.assertEqual([x['independently_verified_answer'] for x in sources],['738','20/31'])
        for job in p.SOURCES:
            body=r.base_payload(job)
            self.assertEqual(len(body['actual_actor_record']['full_public_responses']),4)
            self.assertEqual(len(body['actual_actor_record']['source_catalog']),2)
            self.assertEqual(len(body['current_five_tool_catalog']),5)
            self.assertNotIn('executed_code',canonical(body))
            self.assertNotIn('finite_path_lower',canonical(body))
            self.assertNotIn('def coin_reference',canonical(body))
            self.assertNotIn('archived_deliveries',body)
            other=next(k for k in p.SOURCES if k!=job)
            self.assertNotIn(p.SOURCES[other],canonical(body))
        self.assertTrue(p.verify_initial()['new_model_requests']==0)

    def test_actual_reasoning_wire_feedback_and_usage(self):
        seen=[]
        def intercept(wire,key,*,budget,request_id,policy):
            self.assertEqual(key,'LOCAL_INTERCEPT_NO_SECRET')
            self.assertEqual(wire['thinking'],{'type':'enabled'})
            self.assertEqual(wire['reasoning_effort'],'high')
            self.assertEqual(wire['max_tokens'],32768)
            self.assertNotIn('temperature',wire)
            self.assertFalse(wire['stream'])
            seen.append(wire)
            return dict(id='FAKE_'+request_id,model='deepseek-v4-pro',
                system_fingerprint='LOCAL_FAKE_FINGERPRINT',
                choices=[dict(finish_reason='stop',message=dict(
                    content='{"decision":"propose",',
                    reasoning_content='{"code":"DO_NOT_PARSE_REASONING_FIELD"}'))],
                usage=dict(prompt_tokens=10,completion_tokens=7,total_tokens=17,
                           completion_tokens_details={'reasoning_tokens':3}))
        with tempfile.TemporaryDirectory(prefix='reasoning-wire-') as tmp:
            root=Path(tmp)
            plan=dict(network_policy=p.previous.verify()['network_policy'],budget={'max_tokens':1000000})
            with patch.object(p,'LIVE',root):
                budget=r.account(plan)
                transport=r.ReasoningTeacherTransport(r.teacher_config(plan),root/'channel',budget,authorized=True)
                with patch.object(transport,'deadline_sender',side_effect=intercept),patch(
                        'failure_evo.model_api.configured_api_key',return_value='LOCAL_INTERCEPT_NO_SECRET'):
                    raw,checked=r.request_delivery(transport,'digits',0)
                    self.assertEqual(checked['parse']['error_type'],'JSONDecodeError')
                    self.assertIsNone(checked['candidate'])
                    feedback=r.validate_delivery('digits',0,checked,None,None)['public_feedback']
                    second,_=r.request_delivery(transport,'digits',1,raw,feedback)
                    # Existing completed response can be consumed without another send.
                    replay,_=r.request_delivery(transport,'digits',1,raw,feedback)
                    self.assertEqual(second,replay)
                receipt=p.read(root/'channel/requests/acquire/digits/teacher/1/receipt.json')
                self.assertEqual(receipt['usage']['output_tokens'],7)
                self.assertEqual(receipt['reasoning_tokens'],3)
                self.assertEqual(receipt['price_bound_microusd'],41)
                self.assertEqual(len(seen),2)
                self.assertEqual(p.read(root/'channel/requests/acquire/digits/teacher/1/request.json'),seen[0])
                self.assertTrue((root/'jobs/digits/attempt_0/Full_Provider_Response.json').exists())
                self.assertNotIn('DO_NOT_PARSE_REASONING_FIELD',canonical(seen[1]))
                actual=json.loads(seen[1]['messages'][1]['content'])['revision']['actual_feedback']
                self.assertEqual(actual['checks']['parse']['error_type'],'JSONDecodeError')
                self.assertTrue(all(x['status']=='NOT_EVALUATED' for x in actual['checks']['checks'].values()))
                self.assertFalse(actual['source']['executed'])
        immutable(p.RUN/'preparation/Actual_Reasoning_Wire_Check.json',dict(
            wire_previews=seen,intercepted_requests=2,actual_external_requests=0,
            credential_read=False,worker_calls=0,reasoning_not_candidate=True,
            reasoning_not_replayed=True,usage_not_double_counted=True,replay_without_resend=True))

    def test_truncation_and_no_final_content_are_not_reconstructed(self):
        for finish,content in [('length','{"decision":"decline","reason":"valid final substring"}'),
                               ('stop',None),('stop','')]:
            raw=dict(choices=[dict(finish_reason=finish,message=dict(content=content,
                reasoning_content='{"decision":"propose","code":"valid-looking code"}'))])
            checked=r.parse_delivery(raw)
            self.assertFalse(checked['diagnostic_execution_allowed'])
            self.assertIsNone(checked['candidate'])
            self.assertTrue(all(x['status']=='NOT_EVALUATED' for x in checked['checks'].values()))

    def test_fixed_independent_references_and_capacity(self):
        refs=p.read(p.RUN/'private/Independent_Reference_Facts.json')
        self.assertEqual(len(refs['digits']['cases']),8)
        self.assertEqual(len(refs['absorption']['cases']),8)
        self.assertEqual([x['expected'] for x in refs['digits']['cases']],
                         [1,2,9,8,90,379170,0,80])
        self.assertEqual([x['answer'] for x in refs['absorption']['cases']],
                         ['4/5','20/31','60/121','0','0','1','0','3/10'])
        self.assertTrue(all(x['independent_methods_agree'] for x in refs['absorption']['cases']))
        raw=dict(choices=[dict(finish_reason='length',message=dict(
            content='x'*300000,reasoning_content='s'*400000))])
        projection=r.inherited.old.previous_projection(raw)
        self.assertLessEqual(bounded.embedded_bytes(projection),r.PREVIOUS_CAP)
        self.assertNotIn('reasoning_content',projection)
        feedback={'public_issue':'f'*(r.FEEDBACK_CAP-128)}
        for job in p.SOURCES:
            wire=r.wire_for(r.messages_for(job,raw,feedback))
            self.assertLessEqual(len(canonical(wire).encode())+256,r.INPUT_CAP)

    def test_local_correctness_does_not_qualify_missing_model(self):
        root=p.REPAIR/'real_01/jobs/job_3/attempt_1'
        checked=p.read(root/'Checks.json')
        original=p.read(root/'Validation.json')
        row=original['parameter_checks'][0]
        plan=dict(candidate_identity=checked['identity'],mode='LOCAL_HELPER',
            checks=[row['case']],reference_provenance=[dict(kind='trusted_reference',
                path=str(root/'Independent_Parameter_Reference.json'),
                sha256=p.sha(root/'Independent_Parameter_Reference.json'))],
            semantic_review=original['semantic_review'],
            error_coverage=dict(responsibility_inside_module=False,adapter_does_error_step=True,
                                inputs_contain_solved_step=True),
            raw_input_mapping_review={'representation_only':False},
            frozen_case_disposition=[dict(label=x['label'],status='NOT_MAPPED')
                for x in p.read(p.RUN/'Validation_Policy.json')['cases']['absorption']])
        fake=SimpleNamespace(source=lambda *a,**kw:original['source'])
        with tempfile.TemporaryDirectory(prefix='reasoning-local-') as tmp:
            dest=Path(tmp)
            immutable(dest/'jobs/absorption/attempt_0/Host_Validation_Plan.json',plan)
            with patch.object(p,'LIVE',dest),r.reuse_scope(),patch.object(
                    r.inherited,'parameter_probe',return_value=row),patch.object(
                    r.inherited.old,'compile_probe',side_effect=AssertionError('LOCAL_MUST_NOT_COMPILE')):
                result=r.validate_delivery('absorption',0,checked,fake,None)
        self.assertFalse(result['qualified'])
        self.assertEqual(result['parameter_mode'],'LOCAL_HELPER')
        self.assertTrue(result['parameter_checks'][0]['passed'])
        self.assertIsNone(result['return_ablation'])

    def test_per_source_actor_package_and_unchanged_protocol(self):
        cards=p.base()
        fake=copy.deepcopy(cards[-1])
        fake['primitive_id']='fixture_new_operation'
        # Scope tests use original frozen tasks and no real execution.
        tasks=p.read(p.RUN/'Actor_Public_Tasks.json')
        call_example=p.read(p.RUN/'Actor_Call_Example.json')
        with tempfile.TemporaryDirectory(prefix='reasoning-packages-') as tmp:
            root=Path(tmp)
            immutable(root/'Actor_Public_Tasks.json',tasks)
            immutable(root/'Actor_Call_Example.json',call_example)
            with patch.object(p,'RUN',root),patch.object(p,'base',return_value=cards):
                for job in p.SOURCES:
                    handoff=r.prepare_actor_handoff(dict(job_id=job,qualified=True,card=fake))
                    self.assertEqual(len(handoff['schedule']),4)
                    self.assertEqual(len(handoff['enhanced_cards']),6)
                    self.assertEqual({x['task_id'] for x in handoff['schedule']},{p.SOURCES[job]})
                    self.assertEqual([(x['group'],x['repeat']) for x in handoff['schedule']],
                                     [('B',0),('R',0),('R',1),('B',1)])
        before=(bounded.VERSION,bounded.SYSTEM)
        with delivery_scope(p.example()):
            self.assertEqual(bounded.VERSION,'shared-delivery-refinement-v1')
            self.assertEqual(bounded.parse_action('{"action":"answer","answer":"2"}',remaining_requests=1)['answer'],'2')
        self.assertEqual(before,(bounded.VERSION,bounded.SYSTEM))
        self.assertEqual(p.previous.verify()['actor_policy'],r.inherited.asdict(p.p.POLICY))

    def test_existing_binding_and_closed_branch_preserved(self):
        proof=p.read(p.RUN/'Preparation_Evidence.json')
        self.assertEqual(proof['new_worker_calls'],0)
        self.assertEqual(p.sha(proof['reused_binding_fixture']),proof['reused_fixture_sha256'])
        self.assertTrue(p.read(proof['reused_binding_fixture'])['passed'])
        closure=p.read(p.RUN/'1216_Branch_Closure.json')
        self.assertTrue(closure['autonomous_responsibility_selection_observed'])
        self.assertTrue(closure['mathematical_implementation_failed'])
        self.assertFalse(closure['actual_feedback_revision_corrected_error'])
        p.verify_initial()


if __name__=='__main__':
    p.initialize()
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(
        unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    print(stream.getvalue())
    if result.wasSuccessful():
        immutable(p.RUN/'Offline_Acceptance.json',dict(passed=True,tests=result.testsRun,
            output=stream.getvalue(),real_model_requests=0,new_worker_calls=0,
            test_source_sha256=p.sha(__file__),
            scope='Actual final wire, reasoning/final isolation, usage accounting, JSON/truncation roots, frozen references, local-vs-source distinction, per-source Actor package and unchanged protocol.'))
    raise SystemExit(0 if result.wasSuccessful() else 1)
