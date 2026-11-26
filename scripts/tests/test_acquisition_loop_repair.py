"""Targeted acceptance; no real network calls or extra Worker jobs."""
import copy
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import repair_acquisition_loop as p
import acquisition_feedback_checks as checks
import acquisition_loop_revision as rev
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.pilot_runtime import PilotTransport, write_json
from failure_evo.persistent_budget import PersistentBudget


def raw(job,attempt=0):
    return p.read(p.RUN/'archive'/job/f'attempt_{attempt}'/'Full_Provider_Response.json')


class FeedbackAcceptance(unittest.TestCase):
    def test_wording_is_not_execution_gate_and_source_range_is_separate(self):
        factor=checks.parse_delivery(raw('job_1'))
        hotel=checks.parse_delivery(raw('job_2'))
        for checked in (factor,hotel):
            c=checked['candidate'];contract=c['operations'][c['entry_point']]
            self.assertNotIn(c['usage_guide']['training_example']['mapping'],contract['purpose'])
            self.assertTrue(checked['diagnostic_execution_allowed'])
            self.assertEqual(checked['admission_status'],'NOT_EVALUATED')
        self.assertFalse(factor['source_execution_allowed'])
        self.assertEqual(factor['checks']['source_arguments']['message'],'ARGUMENT_RANGE')
        self.assertTrue(hotel['source_execution_allowed'])
        checks.check_arguments({'n':12,'bound':10},factor['candidate']['operations']['factorize'],['n','bound'])

    def test_parse_root_and_all_dependent_checks(self):
        for attempt,offset,msg in ((0,8528,'Expecting value'),(1,9321,'Expecting property name enclosed in double quotes')):
            report=checks.parse_delivery(raw('job_3',attempt))
            self.assertEqual(report['parse']['error_type'],'JSONDecodeError')
            self.assertEqual(report['parse']['char_offset'],offset)
            self.assertEqual(report['parse']['message'],msg)
            self.assertIsNone(report['candidate'])
            self.assertTrue(all(v['status']=='NOT_EVALUATED' for v in report['checks'].values()))
        malformed=copy.deepcopy(raw('job_3'));malformed['choices'][0]['message']['content']='{"x":1,"x":2}'
        self.assertIn('DUPLICATE_JSON_KEY',checks.parse_delivery(malformed)['parse']['message'])

    def test_independent_issues_and_real_safety_binding_guards(self):
        c=checks.parse_delivery(raw('job_2'))['candidate']
        c['source_arguments']={'n':'8'};c['source_adapter_code']='def recover_source(:\n pass'
        r=checks.inspect_candidate(c)
        self.assertTrue(r['diagnostic_execution_allowed'])
        self.assertEqual(r['checks']['source_arguments']['status'],'REJECTED')
        self.assertEqual(r['checks']['source_adapter']['status'],'REJECTED')
        c=checks.parse_delivery(raw('job_2'))['candidate'];c['entry_point']='missing'
        self.assertFalse(checks.inspect_candidate(c)['diagnostic_execution_allowed'])
        c=checks.parse_delivery(raw('job_2'))['candidate']
        c['code']='def count_perfect_matchings_2xn(n):\n    return open("/tmp/unapproved").read()\n'
        self.assertEqual(checks.inspect_candidate(c)['checks']['module_safety']['status'],'REJECTED')

    def test_lossless_wrapper_helpers_and_idempotence(self):
        c=checks.parse_delivery(raw('job_2'))['candidate'];entry=c['entry_point']
        c['operations']=c['operations'][entry]
        # Use a syntactically valid internal helper without changing the real archive.
        c['code']=checks.parse_delivery(raw('job_2'))['candidate']['code']+'\ndef internal_helper(x):\n    return x\n'
        r=checks.inspect_candidate(c);s=checks.inspect_candidate(r['candidate'])
        self.assertTrue(r['diagnostic_execution_allowed'])
        self.assertEqual(r['candidate'],s['candidate'])
        self.assertEqual(r['candidate']['code'].encode(),c['code'].encode())

    def test_actual_teacher_transport_wire_contains_both_roots(self):
        captured=[]
        def intercepted(wire,key,**kwargs):
            self.assertEqual(key,'OFFLINE_TEST_NO_SECRET')
            captured.append(wire)
            return dict(model='OFFLINE_INTERFACE_FIXTURE',choices=[dict(finish_reason='stop',
                message=dict(content='{"decision":"decline","reason":"offline fixture"}'))],
                usage=dict(prompt_tokens=1,completion_tokens=1,total_tokens=2))
        plan=dict(teacher_model='deepseek-v4-pro',deadline='2026-11-26T15:59:59+00:00',network_policy=p.read(p.parent.RUN/'Freeze.json')['network_policy'])
        with tempfile.TemporaryDirectory(prefix='acq-wire-test-') as temp:
            folder=Path(temp)
            budget=PersistentBudget(folder/'budget.jsonl',run_id='OFFLINE_WIRE_TEST',protocol_hash='fixture',
                max_calls=1,max_tokens=150000,max_tools=0,max_cost_microusd=1000000,
                token_rate_microusd_per_million=3960000,tool_cost_upper_microusd=0,
                max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=60)
            transport=PilotTransport(rev.transport_config(plan),folder/'channel',budget,authorized=True)
            with patch.object(p,'LIVE',folder),patch('failure_evo.model_api.configured_api_key',return_value='OFFLINE_TEST_NO_SECRET'),patch('failure_evo.pilot_runtime.post_deepseek',side_effect=intercepted):
                rev.request_delivery(transport,'job_3',0)
            self.assertEqual(len(captured),1)
            wire=captured[0];self.assertEqual(wire,rev.wire_for(rev.messages_for('job_3')))
            body=json.loads(wire['messages'][1]['content'])
            errors=body['archive_feedback']['archival_checks']
            self.assertEqual([x['parse']['char_offset'] for x in errors],[8528,9321])
            self.assertTrue(all(x['checks']['usage_guide']['status']=='NOT_EVALUATED' for x in errors))
            for i,delivery in enumerate(body['archived_deliveries']):
                self.assertEqual(delivery['complete_original_content'],raw('job_3',i)['choices'][0]['message']['content'])
            self.assertNotIn('MODEL_GENERATED_USAGE_GUIDE_REQUIRED',canonical(body))
            self.assertNotIn('executed_code',body)

    def test_maximum_public_continuation_record_and_new_parse_feedback(self):
        previous=copy.deepcopy(raw('job_3'))
        previous['choices'][0]['message']['content']='"\\\n中'*50000
        projected=rev.previous_projection(previous)
        self.assertLessEqual(embedded_bytes(projected),rev.PREVIOUS_CAP)
        self.assertIn('bounded_original_content',projected)
        checked=checks.parse_delivery(previous)
        feedback=dict(checks=rev.compact_checks(checked),public_detail='x'*12000)
        for job in p.SOURCES:
            wire=rev.wire_for(rev.messages_for(job,previous,feedback))
            self.assertLessEqual(len(canonical(wire).encode())+256,rev.INPUT_CAP)
            body=json.loads(wire['messages'][1]['content'])
            self.assertEqual(body['revision']['actual_feedback']['checks']['parse'],checked['parse'])
        with self.assertRaises(ValueError):rev.messages_for('job_3',previous,None)

    def test_real_archive_receipts_and_no_hidden_reconstruction(self):
        d=p.read(p.RUN/'Archive_Diagnostics.json')
        self.assertEqual(d['worker_calls'],12);self.assertEqual(d['distinct_candidates_executed'],2)
        self.assertTrue(d['bigint_transport_verified'])
        self.assertEqual(d['jobs']['job_2']['source']['source_answer'],'55')
        self.assertEqual(d['jobs']['job_2']['source']['math_verdict'],'FAIL')
        self.assertEqual(d['jobs']['job_1']['source']['status'],'NOT_EXECUTED')
        for job in d['jobs'].values():
            self.assertEqual(len(job['all_origin_refs']),2)
            self.assertTrue(all(x['executed'] and x['execution']['identity'] for x in job['parameters']))

    def test_run_scoped_limits_and_parse_rejection_reaches_revision(self):
        rev.job_argument_guard('job_1',{'n':p.N,'bound':300000})
        with self.assertRaises(ValueError):rev.job_argument_guard('job_2',{'n':p.N})
        with self.assertRaises(ValueError):rev.job_argument_guard('job_1',{'n':12,'bound':1000001})
        with tempfile.TemporaryDirectory(prefix='acq-reject-test-') as temp:
            with patch.object(p,'LIVE',Path(temp)):
                checked=checks.parse_delivery(raw('job_3'))
                result=rev.validate_new('job_3',0,checked,None,None)
            self.assertFalse(result['passed'])
            self.assertEqual(result['public_feedback']['checks']['parse']['char_offset'],8528)
            wire=rev.wire_for(rev.messages_for('job_3',raw('job_3'),result['public_feedback']))
            body=json.loads(wire['messages'][1]['content'])
            self.assertEqual(body['revision']['actual_feedback']['checks']['parse']['message'],'Expecting value')


if __name__=='__main__':
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(FeedbackAcceptance))
    output=stream.getvalue();print(output)
    write_json(p.RUN/'Acceptance.json',dict(passed=result.wasSuccessful(),tests_run=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),output=output,
        real_new_api_requests=0,extra_worker_calls=0,transport_test='Actual serialization path, outbound function intercepted; no network or key read.',
        test_source_sha256=p.sha(Path(__file__))))
    raise SystemExit(0 if result.wasSuccessful() else 1)
