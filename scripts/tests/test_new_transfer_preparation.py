"""Targeted zero-API checks; no candidate/Worker execution."""
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import prepare_zero_free_transfer as main
import prepare_absorption_supplement as supplement
import zero_free_transfer_runtime as runtime
import frozen_754_runtime as common
import request_time_guard as guard
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_bounded_protocol import actor_messages
from code_math.no_gold import PublicMathTask

class Budget:
    remaining_seconds=1000
    def __init__(self):self.denied=[]
    def request_state(self,rid):return dict(status='reserved',network_send_started=False)
    def mark_not_sent(self,rid,reason,retry_allowed):self.denied.append((rid,reason,retry_allowed))

class Checks(unittest.TestCase):
    def test_time_shortage_never_enters_transport(self):
        with tempfile.TemporaryDirectory() as tmp:
            for seconds,postprocess in [(639.9,30),(789.9,180)]:
                budget=Budget();clock=SimpleNamespace(budget=budget,remaining=lambda:seconds)
                with patch.object(guard,'existing_post',side_effect=AssertionError('MUST_NOT_SEND')):
                    with self.assertRaises(guard.NotSentTimeBudget):
                        guard.guarded_post({},'LOCAL',clock=clock,postprocess_seconds=postprocess,
                            budget=budget,request_id='test',policy={},folder=tmp)
                self.assertEqual(budget.denied,[('test','NOT_SENT_TIME_BUDGET',False)])
            self.assertIn('NOT_SENT_TIME_BUDGET',(Path(tmp)/'presend_time_checks.jsonl').read_text())

    def test_full_allowance_preserves_existing_deadline(self):
        with tempfile.TemporaryDirectory() as tmp:
            budget=Budget();clock=SimpleNamespace(budget=budget,remaining=lambda:790)
            with patch.object(guard,'existing_post',return_value='existing-executor') as send:
                self.assertEqual(guard.guarded_post({},'LOCAL',clock=clock,postprocess_seconds=180,
                    budget=budget,request_id='test',policy={},folder=tmp),'existing-executor')
                self.assertEqual(send.call_count,1)
                self.assertNotIn('limits',send.call_args.kwargs)
            self.assertEqual(budget.denied,[])

    def test_monotonic_anchor_cannot_extend_on_clock_rollback(self):
        budget=Budget()
        with patch.object(guard.time,'time',return_value=1000),patch.object(guard.time,'monotonic',return_value=10):
            clock=guard.RunClock(budget,'1970-01-01T00:33:20+00:00')
        budget.remaining_seconds=2000
        with patch.object(guard.time,'time',return_value=500),patch.object(guard.time,'monotonic',return_value=210):
            self.assertEqual(clock.remaining(),800)

    def test_identical_knowledge_and_d_unregistered(self):
        task=PublicMathTask('old-source-fixture','Count positive zero-free ordered integer pairs with sum1000.')
        bodies=[]
        with runtime.scope():
            for group in ('B','D','R'):
                ordinary=actor_messages(task,main.catalog(group),[],remaining_requests=4)
                messages=common.project(ordinary,group);common.validate_projection(messages,main.POLICY,group)
                bodies.append(json.loads(messages[1]['content']))
            self.assertNotIn('frozen_skill_knowledge',bodies[0])
            self.assertEqual(bodies[1]['frozen_skill_knowledge'],bodies[2]['frozen_skill_knowledge'])
            self.assertEqual(len(bodies[0]['catalog']),5);self.assertEqual(len(bodies[1]['catalog']),5);self.assertEqual(len(bodies[2]['catalog']),6)
            bad=common.project(actor_messages(task,main.catalog('D'),[],remaining_requests=4),'D')
            body=json.loads(bad[1]['content']);body['private_parameters']={'total':1000};bad[1]['content']=canonical(body)
            with self.assertRaises(ValueError):common.validate_projection(bad,main.POLICY,'D')

    def test_fixed_panel_and_reference_boundary(self):
        panel=main.read(main.RUN/'Panel.private.json');public=main.read(main.RUN/'Panel_Public_Tasks.json')
        self.assertEqual(len(panel['tasks']),10);self.assertEqual(panel['counts']['controlled_structure'],5)
        self.assertEqual(panel['natural_applicable'],0)
        self.assertTrue(all(set(t)=={'task_id','problem'} for t in public))
        self.assertEqual(main.sha(main.added()[0]['code_path']),main.CODE_SHA)
        self.assertTrue(main.read(main.RUN/'private/Independent_Reference_Checks.json')['passed'])
        for t in panel['tasks']:
            for group in ('B','D','R'):self.assertLessEqual(runtime.capacity(PublicMathTask(t['task_id'],t['problem']),group)['full_schedule_input_proxy_upper'],32768)

    def test_supplement_same_real_feedback_and_distinct_send(self):
        wire=supplement.read(supplement.RUN/'Teacher_Request_Preview.json')
        old=supplement.read(supplement.origin.LIVE/'channel/requests'/supplement.OLD_ID/'request.json')
        self.assertEqual(wire,old);self.assertNotEqual(supplement.OLD_ID,supplement.NEW_ID)
        body=json.loads(wire['messages'][1]['content'])
        feedback=supplement.read(supplement.origin.LIVE/'jobs/absorption/attempt_0/Validation.json')['public_feedback']
        self.assertEqual(body['revision']['actual_feedback'],feedback)
        self.assertEqual(wire['thinking'],{'type':'enabled'});self.assertEqual(wire['max_tokens'],32768)
        self.assertNotIn('temperature',wire)
        self.assertEqual(len(supplement.read(supplement.RUN/'Validation_Policy.json')['cases']['absorption']),8)
        self.assertTrue(supplement.read(supplement.RUN/'Replacement_Rules.json')['all_eight_existing_cases_must_produce_correct_values'])
        self.assertNotIn('pair-independent-345',canonical(wire))

    def test_no_formal_clock_or_old_ledger_change(self):
        self.assertFalse((main.LIVE/'budget.jsonl').exists())
        self.assertFalse((supplement.LIVE/'budget.jsonl').exists())
        main.verify_initial();supplement.verify_initial()
        self.assertEqual(supplement.read(supplement.origin.RUN/'postrun/Closure.json')['unknown_reserve_usd'],.345811)

if __name__=='__main__':unittest.main(verbosity=2)
