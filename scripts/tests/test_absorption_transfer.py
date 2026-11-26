"""Targeted new registration, isolation and timing checks; no API or Worker."""
import copy
import json
from pathlib import Path
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import prepare_absorption_transfer as p
import absorption_transfer_runtime as runtime
import absorption_transfer_run as driver
import frozen_754_runtime as common
import request_time_guard as guard
from code_math.no_gold import PublicMathTask
from failure_evo.contracts import canonical
from failure_evo.math_bounded_protocol import actor_messages

class Checks(unittest.TestCase):
    def test_identity_and_completed_pair_preserved(self):
        p.verify_initial()
        self.assertEqual(len(p.base()),5)
        self.assertEqual(p.catalog('B'),p.pair.catalog('B'))
        self.assertEqual(p.sha(p.added()[0]['code_path']),p.CODE_SHA)
        self.assertEqual(p.read(p.RUN/'Frozen_Delivery.json')['code'].encode(),Path(p.added()[0]['code_path']).read_bytes())
        self.assertEqual(p.read(p.pair.RUN/'postrun/Closure.json')['episodes'],30)
        self.assertFalse((p.LIVE/'budget.jsonl').exists())

    def test_actual_projection_same_knowledge_not_extra_source(self):
        task=PublicMathTask.parse(p.read(p.acquisition.RUN/'Actor_Public_Tasks.json')[0])
        bodies=[]
        with runtime.scope():
            for g in ('B','D','R'):
                wire=common.project(actor_messages(task,p.catalog(g),[],remaining_requests=4),g)
                common.validate_projection(wire,p.POLICY,g)
                bodies.append(json.loads(wire[1]['content']))
            self.assertEqual([len(b['catalog']) for b in bodies],[5,5,6])
            self.assertNotIn('frozen_skill_knowledge',bodies[0])
            self.assertEqual(bodies[1]['frozen_skill_knowledge'],bodies[2]['frozen_skill_knowledge'])
            knowledge=bodies[1]['frozen_skill_knowledge']
            self.assertIn('20/31',canonical(knowledge))
            self.assertNotIn('code',knowledge);self.assertNotIn('source_adapter',knowledge)
            op=p.added()[0]['primitive_id']
            self.assertNotIn(op,[x['operation_id'] for x in bodies[1]['catalog']])
            self.assertIn(op,[x['operation_id'] for x in bodies[2]['catalog']])
            for field in ('private_parameters','gold_answer','source_adapter'):
                bad=copy.deepcopy(wire);body=json.loads(bad[1]['content']);body[field]='LEAK';bad[1]['content']=canonical(body)
                with self.assertRaises(ValueError):common.validate_projection(bad,p.POLICY,'R')

    def test_review_cap_and_references_are_host_only(self):
        panel=p.read(p.RUN/'Panel.private.json');public=p.read(p.RUN/'Panel_Public_Tasks.json')
        review=p.read(p.RUN/'selection/Host_Review.json')
        self.assertEqual(review['full_public_reviews'],100);self.assertTrue(review['search_closed'])
        self.assertEqual(panel['counts'],dict(total=10,related=6,control=4,natural=0,controlled_structure=5,pure_parameter_variants=1,controlled_boundary=4))
        self.assertTrue(all(set(t)=={'task_id','problem'} for t in public))
        self.assertTrue(p.read(p.RUN/'private/Independent_Reference_Checks.json')['passed'])
        self.assertEqual({t['source_family'] for t in panel['tasks']},{'derived:omni-row-2363'})
        self.assertNotIn('stop_on_dime_probability',canonical(public))

    def test_complete_input_capacity_and_unchanged_policy(self):
        self.assertEqual(p.POLICY,p.pair.POLICY)
        for t in p.read(p.RUN/'Panel_Public_Tasks.json'):
            for g in ('B','D','R'):
                cap=runtime.capacity(PublicMathTask.parse(t),g)
                self.assertLessEqual(cap['full_schedule_input_proxy_upper'],32768)
                self.assertEqual(cap['output_limit'],4096)

    def test_presend_shortage_has_no_network_or_retry(self):
        class Budget:
            def __init__(self):self.denied=[]
            def request_state(self,rid):return dict(network_send_started=False)
            def mark_not_sent(self,rid,reason,retry_allowed):self.denied.append((rid,reason,retry_allowed))
        with tempfile.TemporaryDirectory() as tmp:
            budget=Budget();clock=SimpleNamespace(budget=budget,remaining=lambda:639.9)
            with patch.object(guard,'existing_post',side_effect=AssertionError('MUST_NOT_SEND')):
                with self.assertRaises(guard.NotSentTimeBudget):
                    guard.guarded_post({},'LOCAL',clock=clock,postprocess_seconds=30,budget=budget,request_id='fixture',policy={},folder=tmp)
            self.assertEqual(budget.denied,[('fixture','NOT_SENT_TIME_BUDGET',False)])

    def test_no_authorization_inherited_and_metadata_actual_count(self):
        with self.assertRaises(PermissionError):driver.check_authorization({},None)
        fake=dict(real_worker_calls=3)
        with patch.object(p,'read',return_value=fake),patch.object(driver,'immutable') as save:
            with driver.execution_scope():
                driver.existing.immutable(p.LIVE/'Completion.json',dict(status='LOCAL_TEST',preparation_workers=4))
            self.assertEqual(save.call_args.args[1]['preparation_workers'],3)
            self.assertFalse(save.call_args.args[1]['paired_panel_rerun'])

if __name__=='__main__':unittest.main(verbosity=2)
