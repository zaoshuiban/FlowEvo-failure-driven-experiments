"""Narrow zero-API acceptance for the new source/feedback/qualification wiring."""
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import Mock,patch
import sys

sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[2]/'FlowEvo/src')]
import prepare_error_step_acquisition as p
import run_error_step_acquisition as r
from failure_evo.math_acquisition import immutable,HostValidationReviewRequired
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.contracts import canonical,fingerprint


class Acceptance(unittest.TestCase):
    def test_source_settings_and_independent_reference(self):
        manifest=p.read(p.RUN/'Source_Manifest.json')
        self.assertEqual([x['source_current_five_tool_failure_confirmed'] for x in manifest['sources']],[True,False])
        self.assertEqual(len(p.base()),5)
        facts=p.reference.reference_facts()
        self.assertEqual(facts['layout_754']['source_answer'],'7921')
        self.assertEqual([x['count'] for x in facts['layout_754']['structural_examples']],[2,4,7])
        self.assertEqual(facts['lcm_1216']['class_counts'],{'0':21,'1':12,'2':7,'4':2,'6':1})
        self.assertEqual(facts['lcm_1216']['source_answer'],'43')

    def test_actual_teacher_wire_preserves_full_source_and_parse_root(self):
        captured=[]
        def intercept(body,key,**kwargs):
            self.assertEqual(key,'LOCAL_INTERCEPT_NO_SECRET')
            captured.append(body)
            return dict(model='deepseek-v4-pro',choices=[dict(finish_reason='stop',message=dict(
                content='{"decision":"decline","reason":"local interface fixture only"}'))],
                usage=dict(prompt_tokens=1,completion_tokens=1,total_tokens=2))
        malformed=dict(choices=[dict(finish_reason='stop',message=dict(content='{"code":'))])
        bad=r.checks.parse_delivery(malformed)
        self.assertEqual(bad['parse']['status'],'REJECTED')
        self.assertTrue(all(v['status']=='NOT_EVALUATED' for v in bad['checks'].values()))
        feedback=dict(checks=r.old.compact_checks(bad),error_step_coverage=dict(status='NOT_EVALUATED'))
        with tempfile.TemporaryDirectory(prefix='error-step-wire-') as temp:
            root=Path(temp)
            budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:error-step-wire',protocol_hash='fixture',
                max_calls=2,max_tokens=2*(r.INPUT_CAP+r.OUTPUT_CAP),max_tools=0,max_cost_microusd=2000000,
                token_rate_microusd_per_million=3960000,tool_cost_upper_microusd=0,
                max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=60)
            cfg=r.teacher_config(dict(network_policy=p.read(p.p.RUN/'Freeze.json')['network_policy']))
            transport=r.TeacherTransport(cfg,root/'channel',budget,authorized=True)
            with patch.object(p,'LIVE',root),patch.object(transport,'deadline_sender',side_effect=intercept),patch(
                    'failure_evo.model_api.configured_api_key',return_value='LOCAL_INTERCEPT_NO_SECRET'):
                for job in p.SOURCES:r.request_delivery(transport,job,1,malformed,feedback)
        self.assertEqual(len(captured),2)
        for job,wire in zip(p.SOURCES,captured):
            self.assertEqual(wire,r.wire_for(r.messages_for(job,malformed,feedback)))
            body=json.loads(wire['messages'][1]['content'])
            self.assertEqual(body['revision']['actual_feedback']['checks']['parse'],bad['parse'])
            self.assertEqual(body['actual_actor_record'],p.read(p.RUN/'sources'/f'{job}_Full_Actor_Record.json'))
            self.assertEqual(body['allowed_training_reference']['source_answer'],'7921' if job=='layout_754' else '43')
            self.assertNotIn('executed_code',canonical(body))
        immutable(p.RUN/'preparation/Offline_Wire_Capture.json',dict(origin='LOCAL_INTERCEPT_ONLY',real_api_calls=0,wires=captured))

    def test_note_does_not_block_safe_source_before_host_review(self):
        raw=p.read(r.old.p.LIVE/'jobs/job_2/attempt_1/Full_Provider_Response.json')
        checked=r.checks.parse_delivery(raw)
        checked['candidate'].pop('research_note',None)
        self.assertTrue(checked['source_execution_allowed'])
        validator=Mock();validator.source.return_value=dict(status='OFFLINE_INTERCEPT_ONLY',math_verdict='NOT_EVALUATED',passed=False)
        with tempfile.TemporaryDirectory(prefix='error-step-source-') as temp,patch.object(p,'LIVE',Path(temp)):
            with self.assertRaises(HostValidationReviewRequired):
                r.validate_delivery('layout_754',0,checked,validator,None)
        validator.source.assert_called_once()
        validator.execute.assert_not_called()

    def test_expected_unsupported_guard_is_not_fake_worker_success(self):
        raw=p.read(r.old.p.LIVE/'jobs/job_2/attempt_1/Full_Provider_Response.json')
        checked=r.checks.parse_delivery(raw)
        case=dict(label='bad_type',arguments={'n':'2'},expected_guard_error='ARGUMENT_TYPE',unsupported=True)
        with tempfile.TemporaryDirectory(prefix='error-step-guard-') as temp:
            record=r.parameter_probe(None,checked['candidate'],checked['identity'],case,'layout_754',Path(temp))
        self.assertTrue(record['passed']);self.assertFalse(record['executed'])
        self.assertEqual(record['status'],'EXPECTED_GUARD_REJECTION')

    def test_no_qualified_direction_means_no_actor_and_no_authorization_borrow(self):
        cards=p.base();schedule=p.read(p.RUN/'Actor_Schedule_All.json');tasks=p.read(p.RUN/'Actor_Public_Tasks.json')
        with tempfile.TemporaryDirectory(prefix='error-step-handoff-') as temp:
            root=Path(temp)
            immutable(root/'Actor_Schedule_All.json',schedule);immutable(root/'Actor_Public_Tasks.json',tasks)
            with patch.object(p,'RUN',root),patch.object(p,'base',return_value=cards):
                handoff=r.prepare_actor_handoff([dict(job_id=j,qualified=False) for j in p.SOURCES])
        self.assertEqual(handoff['schedule'],[]);self.assertEqual(handoff['max_actor_requests'],0)
        with self.assertRaises(PermissionError):p.check_authorization({},None)

    def test_revision_maximum_projection_and_no_private_actor_hints(self):
        raw=dict(choices=[dict(finish_reason='length',message=dict(content='中"\\\n'*50000))])
        feedback=dict(checks=r.old.compact_checks(r.checks.parse_delivery(raw)))
        for job in p.SOURCES:
            wire=r.wire_for(r.messages_for(job,raw,feedback))
            self.assertLessEqual(len(canonical(wire).encode())+256,r.INPUT_CAP)
            with self.assertRaises(ValueError):r.messages_for(job,raw,None)
        for task in p.read(p.RUN/'Actor_Public_Tasks.json'):
            from failure_evo.math_bounded_protocol import actor_messages,validate_actor_messages
            from code_math.no_gold import PublicMathTask
            body=validate_actor_messages(actor_messages(PublicMathTask.parse(task),p.p.prior.catalog(p.base()),[],remaining_requests=4))
            self.assertEqual(body['problem'],task['problem'])
            self.assertEqual(set(body),{'version','problem','catalog','transcript','remaining_requests','reply_instruction','calls_allowed'})
            self.assertTrue(body['calls_allowed'])


if __name__=='__main__':
    p.initialize()
    stream=io.StringIO();result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    output=stream.getvalue();print(output)
    immutable(p.RUN/'Offline_Acceptance.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),output=output,new_api_calls=0,new_workers=0,
        fixture_teacher_requests=2,live_secret_read=False,real_actor_smoke=False,
        reused_worker_evidence=[str(p.p.RUN/'Acceptance.json'),str(p.prior.RUN/'postrun/Call_Interpretation_Review.json')],
        note='Only new source identity, actual Teacher wire projection, root preservation, source-before-note-review, unsupported guard semantics and conditional Actor handoff tested. Existing generic transport/algorithms untouched.',
        test_source_sha256=p.sha(__file__)))
    raise SystemExit(0 if result.wasSuccessful() else 1)
