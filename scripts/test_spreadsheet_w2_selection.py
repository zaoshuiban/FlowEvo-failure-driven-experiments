"""Necessary zero-API checks for selection/evidence preparation, not skill tests."""
import ast
import copy
import json
from pathlib import Path
import unittest
import prepare_spreadsheet_w2_selection as m


class SelectionTests(unittest.TestCase):
    def test_score_projection_cannot_forward_private_feedback(self):
        raw = {'status': 'LOCKED_UNSCORED', 'score': {'verdict': 'FAIL',
               'golden_path': 'SECRET_GOLD', 'executed_code': 'SECRET_EXECUTED_CODE',
               'differences': [{'expected': 'SECRET_VALUE'}]}}
        projected = m.public_verdict(raw)
        self.assertEqual(projected['binary_training_verdict'], 'FAIL')
        self.assertNotIn('SECRET', m.canonical(projected))
        self.assertTrue(m.check_boundary(projected))

    def test_feedback_projection_not_recursive_copy(self):
        raw = {'stdout': 'Actor-visible value', 'status': 'COMPLETED',
               'executed_code': 'PRIVATE', 'private_score': {'golden_path': 'PRIVATE'}}
        self.assertEqual(m.public_feedback(raw), {'stdout': 'Actor-visible value', 'status': 'COMPLETED'})
        with self.assertRaises(ValueError):
            m.check_boundary({'feedback': {'executed_code': 'unexpected scorer code'}})

    def test_response_formal_content_preserved_reasoning_excluded(self):
        raw = {'id': 'r', 'model': 'm', 'choices': [{'index': 0, 'finish_reason': 'tool_calls',
               'message': {'role': 'assistant', 'content': 'actual text\n',
                           'reasoning_content': 'NOT_SELECTED', 'tool_calls': []}}]}
        projected = m.public_response(raw)
        self.assertEqual(projected['choices'][0]['message']['content'], 'actual text\n')
        self.assertNotIn('NOT_SELECTED', m.canonical(projected))

    def test_independent_failure_sources_and_success_roles(self):
        tasks = {x['id']: x for x in m.read(m.LEARN / 'Tasks.json')}
        for s in m.SKILLS:
            self.assertTrue(3 <= len(s['sources']) <= 5)
            self.assertGreaterEqual(len({tasks[i]['group_id'] for i in s['credible_failures']}), 2)
            self.assertFalse(set(s['credible_failures']) & set(s['success_references']))
            for tid in s['success_references']:
                r = m.read(m.LEARN / 'learn_result' / tid / 'Result.json')
                self.assertEqual(m.public_verdict(r)['binary_training_verdict'], 'PASS')
            for tid in s['credible_failures']:
                r = m.read(m.LEARN / 'learn_result' / tid / 'Result.json')
                self.assertEqual(m.public_verdict(r)['binary_training_verdict'], 'FAIL')

    def test_no_live_or_worker_entry(self):
        tree = ast.parse(Path(m.__file__).read_text())
        imported = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                imported.extend(x.name for x in node.names)
            if isinstance(node, ast.ImportFrom):
                imported.append(node.module or '')
        for forbidden in ('requests', 'urllib', 'subprocess', 'socket', 'model_api', 'deadline_transport'):
            self.assertFalse(any(forbidden in x for x in imported))
        self.assertFalse(hasattr(m, 'run'))
        self.assertFalse(hasattr(m, 'acquire'))

    def test_counterfactual_specs_do_not_claim_execution(self):
        plans = m.matrix()
        self.assertEqual(len(plans), 2)
        self.assertTrue(all(len(x['tests']) == 8 for x in plans))
        for s in plans:
            self.assertEqual(s['status'], 'NOT_EXECUTED')
            self.assertTrue(all(x['status'] == 'NOT_EXECUTED' for x in s['tests']))
            text = m.canonical(s)
            for required in ('guard-on/off', 'mutation', 'independent'):
                self.assertIn(required, text)

    def test_real_preview_and_raw_evidence_identity(self):
        if not m.OUT.exists():
            self.skipTest('Run prepare before validating persisted previews.')
        for s in m.SKILLS:
            wire = m.read(m.OUT / 'teacher_previews' / (s['skill_id'] + '.json'))
            self.assertTrue(m.check_boundary(wire))
            self.assertEqual(wire['model'], 'deepseek-v4-pro')
            self.assertEqual(wire['thinking'], {'type': 'enabled'})
            self.assertEqual(wire['reasoning_effort'], 'high')
            self.assertNotIn('temperature', wire)
            self.assertLessEqual(len(m.canonical(wire).encode()) + 256, 524288)
            payload = json.loads(wire['messages'][1]['content'])
            self.assertEqual([x['task']['id'] for x in payload['source_materials']], s['sources'])
            for material in payload['source_materials']:
                tid = material['task']['id']
                self.assertEqual(m.digest(m.OUT / 'learn_public' / tid / 'input.xlsx'),
                                 m.digest(m.LEARN / 'public' / tid / 'input.xlsx'))
                self.assertEqual(material, m.read(m.OUT / 'learn_public' / tid / 'Evidence.json'))
                for event in material['responses'] + material['tool_records']:
                    obj = material['objects'][event['object_sha256']]
                    self.assertEqual(m.obj_sha(obj), event['object_sha256'])
                    source = m.ROOT / event['reference']
                    self.assertEqual(m.digest(source), event['sha256'])
                    expected = (m.public_response(m.read(source)) if event['object_kind'] == 'public_response'
                                else m.public_feedback(m.read(source)))
                    self.assertEqual(obj, expected)


if __name__ == '__main__':
    unittest.main(verbosity=2)
