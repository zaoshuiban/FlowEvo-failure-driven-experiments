import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import prepare_frozen_package_transfer as p
from code_math.no_gold import PublicMathTask
from failure_evo.math_bounded_protocol import actor_messages,validate_actor_messages,capacity_check
from report_frozen_package_transfer import summarize

class FrozenPackageTests(unittest.TestCase):
    def test_actual_baseline_and_unchanged_increment(self):
        p.verify_initial()
        self.assertEqual(p.prior.catalog(p.base()),p.prior.catalog(p.prior.l0()))
        original=p.read(p.ACQ/'Qualified_Draft_Manifest.json')['artifacts']
        self.assertEqual({c['source_sha256'] for c in p.enhanced()[3:]},
            {x['identity']['source_sha256'] for x in original})
        self.assertEqual(len(p.enhanced()),5)
    def test_exact_prior_actor_and_complete_public_projection(self):
        from dataclasses import asdict
        old=p.read(p.REPO/'runs/natural_hamilton_future_eval_20261123/Freeze.json')
        self.assertEqual(asdict(p.POLICY),old['policy'])
        for r in p.read(p.RUN/'Evaluation_Public_Tasks.json'):
            for cards in (p.base(),p.enhanced()):
                messages=actor_messages(PublicMathTask.parse(r),p.prior.catalog(cards),[],remaining_requests=4)
                body=validate_actor_messages(messages)
                self.assertEqual(set(body),{'version','problem','catalog','transcript','remaining_requests','reply_instruction','calls_allowed'})
                self.assertEqual(body['problem'],r['problem'])
                self.assertEqual(body['catalog'],p.prior.catalog(cards))
                self.assertLessEqual(capacity_check(PublicMathTask.parse(r),body['catalog'])['full_schedule_input_proxy_upper'],32768)
    def test_private_injection_rejected(self):
        task=PublicMathTask('old-fixture','Return two.')
        messages=actor_messages(task,p.prior.catalog(p.base()),[],remaining_requests=4)
        body=json.loads(messages[1]['content']);body['gold_answer']='2'
        messages[1]['content']=json.dumps(body)
        with self.assertRaises(ValueError):validate_actor_messages(messages)
    def test_repeats_are_task_means_and_unknowns_not_removed(self):
        common=dict(family_id='a',task_id='a',dataset='math',domain='algebra',source_collection=None)
        values=[dict(common,repeat=0,B='PASS',R='FAIL'),dict(common,repeat=1,B='FAIL',R='PASS')]
        result=summarize(values)
        self.assertEqual(result['task_means'][0]['B'],.5)
        self.assertEqual(result['task_means'][0]['R'],.5)
        self.assertEqual(result['independent_tasks'],1)
        values[1]['R']='UNVERIFIED'
        result=summarize(values)
        self.assertEqual(result['denominator_per_group'],2)
        self.assertEqual(result['unverified_effect_bounds'],[-.5,0.0])
    def test_authorization_is_new_run_specific(self):
        with self.assertRaises(PermissionError):p.check_authorization({},None)
        plan=dict(endpoint='https://api.deepseek.com/chat/completions',actor_model='deepseek-flash',budget=p.budget_preview(37))
        expected=p.authorization_expected(plan)
        self.assertEqual(expected['max_actor_requests'],592)
        self.assertEqual(expected['max_cost_microusd'],27000000)
        self.assertEqual(expected['teacher_requests'],0)
        wrong=copy.deepcopy(expected);wrong['run_id']='closed_prior_run'
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'auth.json';path.write_text(json.dumps(wrong))
            with self.assertRaises(PermissionError):p.check_authorization(plan,path)

if __name__=='__main__':unittest.main()
