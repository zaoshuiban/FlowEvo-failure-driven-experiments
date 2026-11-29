"""Six focused zero-network/zero-Worker acceptance checks for staged delivery."""
import copy
import hashlib
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import prepare_nonattacking_delivery as p
import run_nonattacking_delivery as r
from failure_evo.contracts import canonical,fingerprint
from failure_evo.deadline_transport import durable_json
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.network_transport import DEFAULT_POLICY,SendUnknown
from failure_evo.pilot_runtime import PilotStop,write_json
from failure_evo.runtime import BudgetExhausted
from request_time_guard import NotSentTimeBudget


def raw(content='{}',finish='stop',reasoning='ARCHIVED_REASONING_NOT_LEARNING_INPUT'):
    return dict(id='LOCAL_FAKE_PROVIDER_ID',model='deepseek-v4-pro',system_fingerprint='LOCAL_FIXTURE',
        choices=[dict(finish_reason=finish,message=dict(content=content,reasoning_content=reasoning))],
        usage=dict(prompt_tokens=10,completion_tokens=7,total_tokens=17,
            completion_tokens_details={'reasoning_tokens':3}))


def plan_content():
    cases=p.read(p.RUN/'Effective_Validation_Policy.json')['cases']['board_job_1']
    return dict(responsibility='LOCAL_FORMAT_FIXTURE_ONLY',raw_parameters={'height':'raw integer'},
        preconditions='Local fixture, not a proposed algorithm.',relation_construction='From original raw conditions.',
        counting_algorithm='Not executed in this test.',case_mappings=[dict(label=x['label'],raw_arguments=x['raw_conditions'],mapping='raw inputs') for x in cases],
        complexity_and_resources='No computation in fixture.',source_remaining_work='Format the returned quantity.')


def budget(root):
    return PersistentBudget(root/'budget.jsonl',run_id='LOCAL_ZERO_API',protocol_hash='fixture',
        max_calls=3,max_tokens=3*(131072+16384),max_tools=18,max_cost_microusd=2000000,
        token_rate_microusd_per_million=3960000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=18*15000,
        tool_milliseconds_upper=15000,wall_seconds=7200)


class DurableSender:
    """Inject the same persisted receipt boundary without sockets or credentials."""
    def __init__(self,*,unknown=False,crash_after_save=False,missing_usage=False):
        self.calls=[];self.unknown=unknown;self.crash_after_save=crash_after_save;self.missing_usage=missing_usage
    def __call__(self,wire,key,*,budget,request_id,policy,folder,**kwargs):
        assert key=='LOCAL_NO_SECRET'
        self.calls.append(dict(request_id=request_id,wire=copy.deepcopy(wire)))
        budget.start_connection_attempt(request_id);budget.mark_network_send(request_id)
        if self.unknown:
            budget.settle(request_id)
            raise SendUnknown('LOCAL_SENT_DISCONNECT')
        folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
        identity=dict(request_id=request_id,wire_sha256=fingerprint(wire))
        response=raw(canonical(plan_content()))
        if self.missing_usage:response.pop('usage')
        body=canonical(response).encode()
        receipt=dict(request_id=request_id,wire_sha256=fingerprint(wire),identity_sha256=fingerprint(identity),
            body_complete=True,body_sha256=hashlib.sha256(body).hexdigest(),body_bytes=len(body),http_status=200)
        durable_json(folder/'Request_Identity.json',identity)
        (folder/'response.complete.bin').write_bytes(body)
        durable_json(folder/'Response_Complete.json',receipt)
        if self.crash_after_save:
            self.crash_after_save=False
            raise RuntimeError('LOCAL_CRASH_AFTER_DURABLE_BODY')
        return receipt,body


def transport(root,b,sender):
    return r.StageTransport(root=root/'channel',budget=b,clock=SimpleNamespace(remaining=lambda:7200,budget=b),
        network_policy=DEFAULT_POLICY,authorized=True,verify=lambda:None,sender=sender,
        key_provider=lambda:'LOCAL_NO_SECRET')


class Acceptance(unittest.TestCase):
    def test_01_train_whitelist_identity_and_projection(self):
        self.assertTrue(p.verify_input_whitelist()['passed'])
        manifest=p.read(p.RUN/'Input_Whitelist.json')
        self.assertEqual(manifest['job_id'],'board_job_1')
        self.assertEqual(manifest['source_task'],'omni-row-453')
        allowed={p.PARENT/x for x in [
            'Selected_Learning_Jobs.json','sources/board_job_1.json','Effective_Validation_Policy.json',
            'Allowed_Training_References.json','Binding_Example.json','Baseline/Cards.json','Train_Records.json',
            'real_01/train/omni-row-453/score.json','real_01/train/omni-row-1683/score.json','real_01/train/omni-row-2312/score.json']}
        self.assertEqual({Path(x['path']) for x in manifest['inputs']},allowed)
        payload=p.base_payload()
        self.assertEqual({x['task_id'] for x in payload['training_support']},{'omni-row-1683','omni-row-2312'})
        self.assertEqual(len(payload['fixed_necessary_raw_cases']),6)
        self.assertTrue(all('expected' not in x for x in payload['fixed_necessary_raw_cases']))
        original_sha=p.sha
        victim=manifest['inputs'][0]['path']
        with patch.object(p,'sha',side_effect=lambda x:'0'*64 if str(x)==victim else original_sha(x)):
            with self.assertRaisesRegex(ValueError,'TRAIN_INPUT_IDENTITY_CHANGED'):p.verify_input_whitelist()
        self.assertNotIn('delivery_schema',payload)
        self.assertNotIn('instructions',payload)

    def test_02_actual_stage_parameters_and_preview_identity(self):
        formal=r.parse_plan(raw(canonical(plan_content())))
        self.assertTrue(formal['valid'])
        with tempfile.TemporaryDirectory(prefix='nonattack-wire-') as tmp:
            root=Path(tmp);b=budget(root);sender=DurableSender();t=transport(root,b,sender)
            for stage in ('PLAN','IMPLEMENT','REVISE'):
                kwargs={} if stage=='PLAN' else dict(formal_plan=formal)
                if stage=='REVISE':kwargs.update(previous=raw('{"decision":"propose",'),feedback={'parse':'invalid JSON','source':'NOT_EXECUTED'})
                messages=r.stage_messages(stage,**kwargs);expected=r.wire_for(stage,messages)
                delivered=t.request_stage(stage,messages)
                self.assertEqual(expected,sender.calls[-1]['wire'])
                self.assertEqual(expected['max_tokens'],16384);self.assertFalse(expected['stream'])
                self.assertEqual(expected['model'],'deepseek-v4-pro')
                self.assertEqual(expected['thinking'],{'type':'enabled' if stage=='PLAN' else 'disabled'})
                self.assertEqual(expected['reasoning_effort'],'high' if stage=='PLAN' else 'none')
                if stage!='PLAN':self.assertEqual(expected['temperature'],0)
                else:self.assertNotIn('temperature',expected)
                self.assertEqual(sender.calls[-1]['request_id'],r.physical_id(stage))
                self.assertNotIn('ARCHIVED_REASONING_NOT_LEARNING_INPUT',canonical(expected))
                self.assertEqual(t.request_stage(stage,messages),delivered)
            self.assertEqual(len(sender.calls),3)
            with self.assertRaises((ValueError,PilotStop)):t.request_stage('EXTRA',[])
            self.assertEqual(len(sender.calls),3)
        with tempfile.TemporaryDirectory(prefix='nonattack-candidate-wire-') as tmp:
            root=Path(tmp);b=budget(root);sender=DurableSender();t=transport(root,b,sender)
            with patch.object(p,'LIVE',root):
                r.request_candidate(t,0,formal)
            preview=p.read(root/'jobs/board_job_1/attempt_0/Teacher_Wire_Preview.json')
            self.assertEqual(preview,sender.calls[0]['wire'])
            self.assertEqual(sender.calls[0]['request_id'],r.physical_id('IMPLEMENT'))
            binding=p.read(root/'channel/requests/acquire/board_job_1/teacher/1/Physical_Request_Binding.json')
            self.assertTrue(binding['archive_alias_only'])
            self.assertEqual(binding['request_id'],r.physical_id('IMPLEMENT'))

    def test_03_formal_delivery_is_never_rebuilt_from_reasoning(self):
        correct=canonical(plan_content())
        failures=[raw(correct,finish='length'),raw(None),raw(''),raw('{"responsibility":'),
            raw('{"responsibility":"x","responsibility":"y"}'),
            raw(json.dumps(dict(plan_content(),raw_parameters={'x':float('nan')}))),
            raw(json.dumps(dict(plan_content(),raw_parameters={'x':float('inf')}))),
            raw(canonical(dict(plan_content(),responsibility='汉'*8192)))]
        for response in failures:
            with self.subTest(finish=response['choices'][0]['finish_reason']):
                result=r.parse_plan(response)
                self.assertFalse(result['valid']);self.assertEqual(result['status'],'PLAN_DELIVERY_FAILED')
        for response in [raw('{}',finish='length'),raw(None),raw(''),raw('{"decision":')]:
            result=r.learning.archived.parse_delivery(response)
            self.assertFalse(result['diagnostic_execution_allowed']);self.assertIsNone(result['candidate'])
        self.assertTrue(r.parse_plan(raw(correct))['valid'])

    def test_04_durable_replay_unknown_stop_and_time_bound(self):
        with tempfile.TemporaryDirectory(prefix='nonattack-replay-') as tmp:
            root=Path(tmp);b=budget(root);sender=DurableSender(crash_after_save=True);t=transport(root,b,sender)
            messages=r.stage_messages('PLAN')
            with self.assertRaises(RuntimeError):t.request_stage('PLAN',messages)
            status,evidence=r.interrupted_state(b,t.root)
            self.assertEqual(status,'COMPLETE_RESPONSE_DELIVERY_FAILED')
            self.assertTrue(evidence[0]['http_response_complete'])
            restored=t.request_stage('PLAN',messages)
            self.assertEqual(restored['model'],'deepseek-v4-pro');self.assertEqual(len(sender.calls),1)
            changed=copy.deepcopy(messages);changed[-1]['content']+=' '
            with self.assertRaises((ValueError,PilotStop)):t.request_stage('PLAN',changed)
        with tempfile.TemporaryDirectory(prefix='nonattack-unknown-') as tmp:
            root=Path(tmp);b=budget(root);sender=DurableSender(unknown=True);t=transport(root,b,sender)
            with self.assertRaises((SendUnknown,PilotStop)):t.request_stage('PLAN',r.stage_messages('PLAN'))
            self.assertEqual(b.request_state(r.physical_id('PLAN'))['status'],'unknown')
            self.assertGreater(b.snapshot()['charged_or_reserved_cost_microusd'],0)
            status,evidence=r.interrupted_state(b,t.root)
            self.assertEqual(status,'SEND_UNKNOWN')
            self.assertFalse(evidence[0]['http_response_complete'])
            with self.assertRaises((SendUnknown,PilotStop)):t.request_stage('IMPLEMENT',r.stage_messages('PLAN'))
            self.assertEqual(len(sender.calls),1)
        with tempfile.TemporaryDirectory(prefix='nonattack-time-') as tmp:
            root=Path(tmp);b=budget(root);sender=DurableSender();t=transport(root,b,sender)
            t.clock=SimpleNamespace(remaining=lambda:789,budget=b)
            with self.assertRaises(NotSentTimeBudget):t.request_stage('PLAN',r.stage_messages('PLAN'))
            self.assertEqual(len(sender.calls),0);self.assertEqual(b.snapshot()['calls'],0)
        with tempfile.TemporaryDirectory(prefix='nonattack-no-usage-') as tmp:
            root=Path(tmp);b=budget(root);sender=DurableSender(missing_usage=True);t=transport(root,b,sender)
            with self.assertRaises(PilotStop):t.request_stage('PLAN',r.stage_messages('PLAN'))
            status,evidence=r.interrupted_state(b,t.root)
            self.assertEqual(status,'COMPLETE_RESPONSE_DELIVERY_FAILED')
            self.assertTrue(evidence[0]['http_response_complete'])
            self.assertGreater(b.snapshot()['charged_or_reserved_cost_microusd'],0)
            with self.assertRaises(PilotStop):t.request_stage('IMPLEMENT',r.stage_messages('PLAN'))
            self.assertEqual(len(sender.calls),1)

    def test_05_frozen_cases_workers_and_unexecuted_semantics(self):
        policy=p.read(p.RUN/'Effective_Validation_Policy.json')
        original=p.read(p.PARENT/'Effective_Validation_Policy.json')
        self.assertEqual(policy['cases'],{'board_job_1':original['cases']['board_job_1']})
        self.assertEqual(policy['per_candidate_workers'],9);self.assertEqual(policy['total_workers'],18)
        config=p.read(p.RUN/'Execution_Config.json')
        self.assertEqual(config['sandbox_timeout_seconds'],5);self.assertEqual(config['tool_time_reservation_seconds'],15)
        with tempfile.TemporaryDirectory(prefix='nonattack-no-candidate-') as tmp:
            checked=r.learning.archived.parse_delivery(raw('{"decision":'))
            with patch.object(p,'LIVE',Path(tmp)),patch.object(r.learning,'p',p):
                result=r.learning.validate_delivery('board_job_1',0,checked,None,None)
            self.assertFalse(result['qualified'])
            self.assertEqual(result['source']['status'],'NOT_EXECUTED')
            self.assertEqual(len(result['frozen_case_disposition']),6)
            self.assertTrue(all(x['status']=='NOT_EXECUTED' for x in result['frozen_case_disposition']))
            self.assertEqual(result['parameter_checks'],[])
            self.assertIsNone(result['compiled']);self.assertIsNone(result['return_ablation'])
            self.assertFalse(result['public_feedback']['source']['executed'])
            self.assertEqual(result['public_feedback']['checks']['parse']['error_type'],'JSONDecodeError')
        with tempfile.TemporaryDirectory(prefix='nonattack-worker-budget-') as tmp:
            b=budget(Path(tmp));guard=r.ValidationBudget(b)
            for attempt in (0,1):
                for i in range(9):
                    guard.tool(request_id=f'acquire_validation/board_job_1/attempt_{attempt}/probe{i}',job_id='board_job_1',capability='tool')
                with self.assertRaises((PilotStop,BudgetExhausted)):
                    guard.tool(request_id=f'acquire_validation/board_job_1/attempt_{attempt}/extra',job_id='board_job_1',capability='tool')
            self.assertEqual(b.snapshot()['tool_calls'],18)
        # These fixture reservations never instantiate a sandbox or execute code.

    def test_06_no_authorized_run_or_actor_evaluation_in_preparation(self):
        with self.assertRaisesRegex(PermissionError,'NEW_RUN_AUTHORIZATION_REQUIRED'):
            p.check_authorization({},None)
        source=Path(r.__file__).read_text()
        self.assertNotIn('run_evaluation(',source)
        self.assertNotIn('NoGoldMathController(',source)
        self.assertNotIn('old.run(',source)
        self.assertNotIn('CombinedBudget',source)
        self.assertNotIn('count_shapes',source)
        self.assertEqual(p.read(p.RUN/'Execution_Config.json')['max_actor'],0)
        with tempfile.TemporaryDirectory(prefix='nonattack-plan-stop-') as tmp:
            cfg=p.read(p.RUN/'Execution_Config.json')
            plan=dict(network_policy=cfg['network_policy'],worker=cfg['worker'],absolute_deadline_utc=p.DEADLINE)
            with patch.object(p,'LIVE',Path(tmp)),patch.object(p,'verify',return_value=plan),\
                patch.object(p,'check_authorization'),\
                patch.object(r.StageTransport,'request_stage',return_value=raw('{}',finish='length')) as send,\
                patch.object(r,'IsolatedCodeSandbox',side_effect=AssertionError('PLAN_MUST_NOT_ENTER_WORKER')),\
                patch.object(r,'request_candidate',side_effect=AssertionError('NO_IMPLEMENT_AFTER_FAILED_PLAN')):
                stopped=r.run('LOCAL_AUTH_FIXTURE_NOT_A_REAL_AUTHORIZATION')
                self.assertEqual(stopped['status'],'PLAN_DELIVERY_FAILED')
                self.assertEqual(send.call_count,1)
                self.assertEqual(stopped['actor_requests'],0)
        for path,sha in p.read(p.RUN/'Old_Protected_Identities.json').items():
            self.assertEqual(p.sha(path),sha)


if __name__=='__main__':
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    print(stream.getvalue())
    write_json(p.RUN/'Zero_API_Acceptance.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,
        output=stream.getvalue(),real_model_requests=0,new_worker_calls=0,network_sockets=0,
        test_source_sha256=p.sha(__file__),mock_only=True))
    raise SystemExit(0 if result.wasSuccessful() else 1)
