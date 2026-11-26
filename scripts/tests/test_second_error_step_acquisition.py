"""Limited local acceptance for observed delivery faults and the targeted wire."""
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[2]/'FlowEvo/src')]
import prepare_second_error_step_acquisition as p
import run_second_error_step_acquisition as r
from failure_evo import math_bounded_protocol as bounded
from failure_evo import math_delivery_refinement as refined
from failure_evo.contracts import canonical, fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable
from failure_evo.math_transport import validate_solver_messages
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.workflow_protocol_v2 import prepare, Limits
from code_math.no_gold import NoGoldMathController,PublicMathTask


class Acceptance(unittest.TestCase):
    def test_archived_failures_remain_rejected_with_specific_public_feedback(self):
        records=[]
        for item in p.read(p.RUN/'Shared_Delivery_Archived_Evidence.json'):
            raw=item['response']['response'];text=raw['choices'][0]['message']['content']
            remaining=4 if item['kind']=='CALL_INTENT_INVALID_WHOLE_DELIVERY' else 1
            with self.assertRaises((ValueError,TypeError,KeyError)):
                refined.parse_action(text,remaining_requests=remaining)
            detail=refined.LAST_ERROR.get();feedback=dict(status='FORMAT_ERROR',error=refined.format_feedback(remaining))
            self.assertLessEqual(bounded.embedded_bytes(feedback),bounded.FEEDBACK_WIRE_BYTES)
            self.assertEqual(bounded.public_record(text,feedback)['feedback'],feedback)
            self.assertIn('No tool was executed',feedback['error'])
            if remaining==4:self.assertIn('TEXT_BEFORE_OBJECT',detail['findings'])
            else:self.assertIn('OBJECT_UNPARSEABLE_OR_INCOMPLETE',detail['findings'])
            if 'The tool returns total tilings = 1156' in text:
                self.assertIn('CALL_AND_ANSWER_OBJECTS_MIXED',detail['findings'])
            records.append(dict(request_id=item['response']['request_id'],details=detail,public_feedback=feedback,
                original_finish_reason=raw['choices'][0]['finish_reason'],worker_executions=0))
        immutable(p.RUN/'preparation/Archived_Delivery_Replay.json',records)

    def test_five_specific_shapes_and_original_defaults_restored(self):
        old=(bounded.VERSION,bounded.SYSTEM,dict(bounded.INSTRUCTIONS),bounded.parse_action)
        good=canonical(p.example())
        bad=[('prefix '+good,'TEXT_BEFORE_OBJECT'),(good+' '+canonical({'action':'answer','answer':'2'}),'CALL_AND_ANSWER_OBJECTS_MIXED'),
             ('{"action":"call","operation_id":','OBJECT_UNPARSEABLE_OR_INCOMPLETE'),
             (good+' The tool returns 2.','TEXT_AFTER_OBJECT')]
        with refined.delivery_scope(p.example()):
            self.assertEqual(bounded.parse_action(good,remaining_requests=4),p.example())
            for text,expected in bad:
                with self.assertRaises(ValueError):bounded.parse_action(text,remaining_requests=4)
                self.assertIn(expected,refined.LAST_ERROR.get()['findings'])
            self.assertEqual(bounded.parse_action('{"action":"answer","answer":"2"}',remaining_requests=1)['answer'],'2')
        self.assertEqual(old,(bounded.VERSION,bounded.SYSTEM,dict(bounded.INSTRUCTIONS),bounded.parse_action))

    def test_same_four_round_controller_and_no_dispatch_of_archived_text(self):
        captured={};calls={}
        archived=p.read(p.RUN/'Shared_Delivery_Archived_Evidence.json')[3]['response']['response']['choices'][0]['message']['content']
        catalog=p.p.prior.catalog(p.base());source=next(x['source_sha256'] for x in catalog if x['operation_id']==p.example()['operation_id'])
        class FixtureRuntime:
            def __init__(self,folder):
                self.catalog=catalog;self.permission={'origin':'LOCAL_FIXTURE_NO_PERMISSION_CLAIM'}
                self.events=EvidenceStore(folder/'tools.jsonl');self.backend=self;self.invocations=[]
            def manifest(self):return {'origin':'LOCAL_FAKE_NO_WORKER'}
            def invoke(self,action,*,call_id):
                self.invocations.append(action)
                return dict(status='OK',operation_id=action['operation_id'],source_sha256=source,value=2)
        class FixtureClient:
            def __init__(self):self.wires=[]
            def generate_no_gold(self,*,messages,policy,request_id):
                validate_solver_messages(messages,policy)
                wire=prepare(messages,limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=0).body
                self.wires.append(wire);slot=len(self.wires)-1
                texts=[archived,canonical(p.example()),'{"action":"answer","answer":"2"}','{"action":"answer","answer":"2"}']
                return dict(text=texts[slot],usage={'prompt_tokens':1,'completion_tokens':1,'total_tokens':2},
                    model='LOCAL_FAKE',finish_reason='stop',origin='LOCAL_FIXTURE_NO_API')
        with tempfile.TemporaryDirectory(prefix='second-error-delivery-') as temp:
            for group in ('B','R'):
                folder=Path(temp)/group;runtime=FixtureRuntime(folder);client=FixtureClient()
                with refined.delivery_scope(p.example()):
                    lock=NoGoldMathController(client,folder/'controller.jsonl',policy=p.p.POLICY,tools=runtime).solve(
                        PublicMathTask('old-development-fixture','For the old n=2 matching fixture, submit the computed count.'),
                        episode_id='local/'+group,sequence=0)
                self.assertEqual(len(client.wires),4);self.assertEqual(runtime.invocations,[p.example()]);self.assertEqual(lock['final_answer'],'2')
                bodies=[json.loads(w['messages'][1]['content']) for w in client.wires]
                self.assertEqual([b['calls_allowed'] for b in bodies],[True,True,False,False])
                self.assertEqual(bodies[1]['transcript'][0]['feedback']['status'],'FORMAT_ERROR')
                self.assertNotIn('value',bodies[1]['transcript'][0]['feedback'])
                self.assertEqual(bodies[2]['transcript'][1]['feedback']['value'],2)
                self.assertIn('only action="answer"',bodies[3]['reply_instruction'])
                captured[group]=client.wires;calls[group]=len(runtime.invocations)
        self.assertEqual(captured['B'],captured['R'])
        immutable(p.RUN/'preparation/Shared_Controller_Wire_Fixture.json',dict(wires=captured,
            fake_runtime_calls=calls,synthetic_actor_responses=8,real_api_calls=0,real_worker_calls=0,
            actual_backend_evidence_reused=p.read(p.RUN/'Shared_Call_Example.json')['old_development_reference']))

    def test_actual_teacher_request_projection_retains_targeted_feedback(self):
        seen=[]
        def intercept(wire,key,**kwargs):
            self.assertEqual(key,'LOCAL_INTERCEPT_NO_SECRET');seen.append(wire)
            return dict(model='deepseek-v4-pro',choices=[dict(finish_reason='stop',message=dict(content='{"decision":"decline","reason":"local wire fixture only"}'))],usage=dict(prompt_tokens=1,completion_tokens=1,total_tokens=2))
        with tempfile.TemporaryDirectory(prefix='second-error-teacher-wire-') as temp:
            root=Path(temp)
            budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:second-error-wire',protocol_hash='fixture',max_calls=1,
                max_tokens=r.INPUT_CAP+r.OUTPUT_CAP,max_tools=0,max_cost_microusd=1000000,token_rate_microusd_per_million=3960000,
                tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=60)
            cfg=r.teacher_config(dict(network_policy=p.read(p.origin.RUN/'Freeze.json')['network_policy']))
            transport=r.reused.TeacherTransport(cfg,root/'channel',budget,authorized=True)
            with patch.object(p,'LIVE',root),r.reuse_scope(),patch.object(transport,'deadline_sender',side_effect=intercept),patch(
                'failure_evo.model_api.configured_api_key',return_value='LOCAL_INTERCEPT_NO_SECRET'):
                r.reused.request_delivery(transport,'lcm_1216',0,None,p.read(p.RUN/'1216_Targeted_Revision_Feedback.json'))
        self.assertEqual(seen,[r.wire_for(r.messages_for())])
        body=json.loads(seen[0]['messages'][1]['content']);feedback=body['targeted_feedback']
        self.assertEqual(feedback,p.read(p.RUN/'1216_Targeted_Revision_Feedback.json'))
        self.assertEqual(body['allowed_training_reference']['source_answer'],'43')
        self.assertEqual(len(body['archived_deliveries']['identities']),3)
        self.assertIn('ERROR_STEP_STILL_EXTERNAL',canonical(feedback));self.assertIn('NOT_EXECUTED',canonical(feedback))
        self.assertIn('source_arguments',canonical(feedback));self.assertNotIn('executed_code',canonical(body))
        self.assertNotIn('constructed-754',canonical(body));self.assertNotIn('FutureEval',canonical(body))
        immutable(p.RUN/'preparation/Teacher_Wire_Capture.json',dict(wire=seen[0],origin='LOCAL_INTERCEPT',real_api_calls=0,credential_read=False))

    def test_no_artifact_means_no_actor_and_no_754_baseline(self):
        self.assertEqual(len(p.base()),5)
        self.assertNotIn(p.transfer.CODE_SHA,[x['source_sha256'] for x in p.base()])
        schedule=p.read(p.RUN/'Actor_Schedule_All.json');tasks=p.read(p.RUN/'Actor_Public_Tasks.json');cards=p.base()
        with tempfile.TemporaryDirectory(prefix='second-error-handoff-') as temp:
            root=Path(temp);immutable(root/'Actor_Schedule_All.json',schedule);immutable(root/'Actor_Public_Tasks.json',tasks)
            with patch.object(p,'RUN',root),patch.object(p,'base',return_value=cards),r.reuse_scope():
                handoff=r.reused.prepare_actor_handoff([dict(job_id='lcm_1216',qualified=False)])
        self.assertEqual(handoff['schedule'],[])
        self.assertEqual(handoff['max_actor_requests'],0)

    def test_known_repeated_delivery_does_not_consume_second_request(self):
        raw=p.read(p.RUN/'archive/attempt_2/Full_Provider_Response.json')
        with tempfile.TemporaryDirectory(prefix='second-error-repeat-') as temp:
            root=Path(temp);immutable(root/'jobs/lcm_1216/attempt_0/Validation.json',dict(source={'status':'NOT_EXECUTED'},parameter_checks=[]))
            with patch.object(p,'LIVE',root):
                self.assertTrue(r.repeated_without_new_evidence(raw,{'qualified':False},0))


if __name__=='__main__':
    p.initialize();stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    print(stream.getvalue())
    if result.wasSuccessful():
        immutable(p.RUN/'Offline_Acceptance.json',dict(passed=True,tests=result.testsRun,output=stream.getvalue(),
            real_api_calls=0,real_workers=0,synthetic_actor_responses=8,synthetic_teacher_responses=1,
            old_messages_executed_or_scored=False,test_source_sha256=p.sha(__file__),
            scope='Only observed delivery shapes, shared4-round wiring, targeted final Teacher wire, conditional Actor gate and repeated-delivery stop. No new algorithm tests.'))
    raise SystemExit(0 if result.wasSuccessful() else 1)
