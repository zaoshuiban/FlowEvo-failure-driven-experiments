"""Zero API checks for the new fixed workload; no candidate algorithms or Worker reruns."""
import copy
import io
import json
from pathlib import Path
import sys
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

sys.path[:0]=[str(Path(__file__).resolve().parents[1]),str(Path(__file__).resolve().parents[2]/'FlowEvo/src')]
import prepare_training_demand_transfer as p
import training_demand_learning as learning
import training_demand_run as run
import training_demand_runtime as runtime
import training_demand_references as refs
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo import math_bounded_protocol as bp
from failure_evo.pilot_runtime import PilotStop
from code_math.no_gold import PublicMathTask
from request_time_guard import RunClock,NotSentTimeBudget

def budget_plan():
    return dict(budget=dict(actor_requests=640,max_tokens=25000000,formal_worker_cap=320,
        max_cost_microusd=33000000,wall_seconds=43200))

def full_size_catalog():
    catalog=copy.deepcopy(p.catalog(p.base()))
    for i in range(3):
        entry=dict(operation_id='offline_capacity_only_'+str(i),source_sha256='0'*64,
            contract_sha256='0'*64,contract=copy.deepcopy(catalog[-1]['contract']))
        entry['contract']['purpose']='Capacity fixture, never a registered or executed operation.'
        while bp.embedded_bytes(entry)<2048:
            entry['contract']['purpose']+='x'*(2048-bp.embedded_bytes(entry))
        entry['contract_sha256']=fingerprint(entry['contract'])
        assert bp.embedded_bytes(entry)==2048
        catalog.append(entry)
    return catalog

class Acceptance(unittest.TestCase):
    capacity=[]

    def test_training_projection_and_source_identity(self):
        future=p.read(p.RUN/'Future_Public_Tasks.json')
        for job,tid in p.SOURCES.items():
            body=learning.base_payload(job);text=canonical(body)
            self.assertEqual(len(body['actual_actor_record']['full_public_responses']),4)
            self.assertEqual(len(body['actual_actor_record']['source_catalog']),2)
            self.assertEqual(len(body['current_five_tool_catalog']),5)
            self.assertEqual(len(body['fixed_necessary_raw_cases']),6)
            self.assertTrue(all('expected' not in c for c in body['fixed_necessary_raw_cases']))
            for other in p.SOURCES.values():
                if other!=tid:self.assertNotIn(other,text)
            for task in future:
                self.assertNotIn(task['task_id'],text)
                self.assertNotIn(task['problem'],text)
            for forbidden in ('executed_code','def modular_expectation','def grid_count','def polynomial_count','Host_Reviews.json'):
                self.assertNotIn(forbidden,text)
        self.assertEqual(list(p.SOURCES),['modular_sum','integer_grid','polynomial_permutations'])
        self.assertTrue(p.verify_initial()['new_model_requests']==0)

    def test_actual_teacher_wire_root_feedback_and_replay(self):
        seen=[]
        def intercept(wire,key,*,budget,request_id,policy):
            self.assertEqual(key,'LOCAL_FAKE_NO_SECRET')
            self.assertEqual(wire['model'],'deepseek-v4-pro')
            self.assertEqual(wire['thinking'],{'type':'enabled'})
            self.assertEqual(wire['reasoning_effort'],'high')
            self.assertEqual(wire['max_tokens'],32768)
            self.assertNotIn('temperature',wire)
            self.assertFalse(wire['stream'])
            seen.append(wire)
            return dict(model='deepseek-v4-pro',id='FAKE_'+request_id,system_fingerprint='LOCAL_FAKE',
                choices=[dict(finish_reason='stop',message=dict(content='{"decision":"propose",',
                    reasoning_content='DO_NOT_PARSE_OR_REPLAY_REASONING'))],
                usage=dict(prompt_tokens=10,completion_tokens=7,total_tokens=17,
                    completion_tokens_details={'reasoning_tokens':3}))
        with tempfile.TemporaryDirectory(prefix='training-demand-wire-') as tmp:
            root=Path(tmp)
            with patch.object(p,'LIVE',root):
                budget=run.account(budget_plan());clock=RunClock(budget,p.DEADLINE)
                cfg=dict(absolute_deadline_utc=p.DEADLINE,network=p.read(p.closed.RUN/'Freeze.json')['network_policy'])
                transport=learning.TeacherTransport(cfg,root/'channel',budget,authorized=True,clock=clock)
                with patch.object(transport,'deadline_sender',side_effect=intercept),patch(
                        'failure_evo.model_api.configured_api_key',return_value='LOCAL_FAKE_NO_SECRET'):
                    raw,checked=learning.request_delivery(transport,'modular_sum',0)
                    self.assertEqual(checked['parse']['error_type'],'JSONDecodeError')
                    feedback=learning.validate_delivery('modular_sum',0,checked,None,None)['public_feedback']
                    second,_=learning.request_delivery(transport,'modular_sum',1,raw,feedback)
                    replay,_=learning.request_delivery(transport,'modular_sum',1,raw,feedback)
                    self.assertEqual(second,replay)
                self.assertEqual(len(seen),2)
                actual=json.loads(seen[1]['messages'][1]['content'])['revision']['actual_feedback']
                self.assertEqual(actual['checks']['parse']['error_type'],'JSONDecodeError')
                self.assertTrue(all(v['status']=='NOT_EVALUATED' for v in actual['checks']['checks'].values()))
                self.assertFalse(actual['source']['executed'])
                self.assertNotIn('DO_NOT_PARSE_OR_REPLAY_REASONING',canonical(seen[1]))
                receipt=p.read(root/'channel/requests/acquire/modular_sum/teacher/1/receipt.json')
                self.assertEqual(receipt['usage']['output_tokens'],7)
                self.assertEqual(receipt['reasoning_tokens'],3)
                self.assertEqual(budget.tool_calls,0)
                self.assertTrue((root/'jobs/modular_sum/attempt_0/Full_Provider_Response.json').exists())
        immutable(p.RUN/'preparation/Teacher_Wire_Interception.json',dict(wires=seen,synthetic_requests=2,
            real_model_requests=0,worker_calls=0,credential_read=False,parse_root_delivered=True,
            full_response_retained=True,reasoning_not_candidate_or_feedback=True,replay_without_new_send=True))

    def test_full_catalog_capacity_and_shared_four_slots(self):
        catalog=full_size_catalog();self.assertEqual(len(catalog),8)
        original=(bp.SYSTEM,bp.VERSION)
        rows=[]
        with runtime.scope():
            self.assertTrue(bp.SYSTEM.endswith(runtime.REMINDER))
            for t in p.read(p.RUN/'Future_Public_Tasks.json'):
                task=PublicMathTask.parse(t)
                cap=bp.capacity_check(task,catalog)
                self.assertLessEqual(cap['full_schedule_input_proxy_upper'],32768)
                rows.append(dict(task_id=t['task_id'],**cap))
                systems=[]
                for current in (p.catalog(p.base()),catalog):
                    wire=bp.actor_messages(task,current,[],remaining_requests=4)
                    systems.append(wire[0]['content'])
                    self.assertEqual(json.loads(wire[1]['content'])['catalog'],current)
                    self.assertTrue(json.loads(wire[1]['content'])['calls_allowed'])
                self.assertEqual(*systems)
            record=bp.public_record('{"action":"answer","answer":"1"}',{'status':'ANSWER_RECEIVED'})
            for n in (4,3,2,1):
                body=json.loads(bp.actor_messages(task,catalog,[record]*(4-n),remaining_requests=n)[1]['content'])
                self.assertEqual(body['calls_allowed'],n>=3)
                self.assertEqual(body['remaining_requests'],n)
            with self.assertRaisesRegex(ValueError,'CATALOG_BOUND'):
                bp.validate_actor_messages(bp._messages(bp._body(task,catalog+[catalog[-1]],[],4)))
        self.assertEqual((bp.SYSTEM,bp.VERSION),original)
        self.__class__.capacity=rows

    def test_fixed_raw_references_and_panel_without_applicability_selection(self):
        saved=p.read(p.RUN/'private/Independent_Reference_Facts.json')['jobs']
        functions={'modular_sum':refs.modular_expectation,'integer_grid':refs.grid_count,
                   'polynomial_permutations':refs.polynomial_count}
        self.assertEqual([saved[j]['source_answer'] for j in p.SOURCES],['63/2','216','714'])
        for job,fn in functions.items():
            self.assertEqual(fn(**saved[job]['source_conditions']),saved[job]['source_answer'])
            self.assertEqual(len(saved[job]['cases']),6)
            for case in saved[job]['cases']:self.assertEqual(fn(**case['raw_conditions']),case['expected'])
        tasks=p.read(p.RUN/'Future_Public_Tasks.json');schedule=p.read(p.RUN/'Schedule.json')
        self.assertEqual(len(tasks),80);self.assertEqual(len(schedule),160)
        self.assertEqual(len({t['task_id'] for t in tasks}),80)
        self.assertFalse(set(p.SOURCES.values()) & {t['task_id'] for t in tasks})
        self.assertTrue(all({r['group'] for r in schedule if r['task_id']==t['task_id']}=={'B','R'} for t in tasks))
        review=p.read(p.RUN/'selection/private/Host_Reviews.json')
        self.assertEqual(len(review),83)
        for g in ('B','R'):
            self.assertEqual(sum(r['group']==g for r in schedule),80)

    def test_limits_before_send_and_no_unapproved_or_unknown_retry(self):
        with self.assertRaisesRegex(PermissionError,'NEW_AUTHORIZATION_REQUIRED'):
            run.check_authorization({},None)
        with tempfile.TemporaryDirectory(prefix='training-demand-time-') as tmp:
            root=Path(tmp)
            with patch.object(p,'LIVE',root):
                budget=run.account(budget_plan())
                cfg=dict(network=p.read(p.closed.RUN/'Freeze.json')['network_policy'])
                transport=learning.TeacherTransport(cfg,root/'channel',budget,authorized=True,
                    clock=SimpleNamespace(remaining=lambda:789))
                transport.context('acquire','modular_sum','teacher')
                with patch.object(transport,'deadline_sender',side_effect=AssertionError('MUST_NOT_SEND')):
                    with self.assertRaises(NotSentTimeBudget):transport.request(learning.messages_for('modular_sum'),json_output=True)
                    self.assertEqual(budget.snapshot()['calls'],0)
                    with patch.object(budget,'blocking_requests',return_value=['UNKNOWN']):
                        with self.assertRaisesRegex(PilotStop,'UNKNOWN_STOP_NO_RESEND'):
                            transport.request(learning.messages_for('modular_sum'),json_output=True)
        raw=dict(choices=[dict(finish_reason='length',message=dict(content='{"decision":"decline","reason":"x"}',reasoning_content='valid-looking source'))])
        checked=learning.archived.parse_delivery(raw)
        self.assertIsNone(checked['candidate']);self.assertFalse(checked['diagnostic_execution_allowed'])

    def test_phase_worker_budgets_do_not_transfer(self):
        with tempfile.TemporaryDirectory(prefix='training-demand-limits-') as tmp:
            root=Path(tmp)
            with patch.object(p,'LIVE',root):
                shared=run.account(budget_plan());validation=learning.ValidationBudget(shared)
                for i in range(18):
                    key=f'validate/modular_sum/{i}'
                    validation.tool(request_id=key);shared.settle(key,tool_milliseconds=0)
                with self.assertRaisesRegex(PilotStop,'VALIDATION_WORKER_CAP'):
                    validation.tool(request_id='validate/modular_sum/extra')
                evaluation=run.EvaluationBudget(shared,2)
                for i in range(2):
                    key=f'evaluation/{i}'
                    evaluation.tool(request_id=key,capability='frozen-math-entry');shared.settle(key,tool_milliseconds=0)
                with self.assertRaisesRegex(PilotStop,'FORMAL_WORKER_CAP_NO_PHASE_TRANSFER'):
                    evaluation.tool(request_id='evaluation/extra',capability='frozen-math-entry')
        self.assertTrue(p.read(p.RUN/'Acceptance.json')['group_isolation_verified'])
        self.assertEqual(p.read(p.RUN/'Acceptance.json')['real_worker_calls'],3)

if __name__=='__main__':
    stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    print(stream.getvalue())
    if result.wasSuccessful():
        immutable(p.RUN/'Offline_Checks.json',dict(passed=True,tests=result.testsRun,output=stream.getvalue(),
            real_model_requests=0,new_worker_calls=0,capacity=Acceptance.capacity,
            test_source_sha256=p.sha(__file__),
            scope='Actual Teacher wire, failure-root feedback, deterministic replay, training/future separation, full8entry worst-replay capacity, common4slots, fixed references, phase budgets and presend/no-unknown-retry guards.'))
    raise SystemExit(0 if result.wasSuccessful() else 1)
