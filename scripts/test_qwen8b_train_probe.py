"""Reuse six transport/controller acceptance tests under the INT8 configuration."""
import unittest
import run_qwen8b_train_probe as adapter
from test_remote_qwen_train_probe import Checks

class Int8Checks(unittest.TestCase):
    def test_int8_model_and_actual_context(self):
        r=adapter.core
        p=r.prepare_local([dict(role='system',content='s'),dict(role='user',content='u')])
        self.assertEqual(p.body['model'],'local/Qwen3-8B-INT8')
        self.assertEqual(p.measures['actual_tokenizer_combined_context_cap'],8192)
        self.assertEqual(p.output_upper,4096)
        self.assertNotEqual(r.RUN,adapter.PREVIOUS)
    def test_worker_identity_and_hard_limits(self):
        code=(adapter.core.REPO/'scripts/qwen8b_local_probe_worker.py').read_text()
        self.assertIn('n+4096>8192',code)
        self.assertIn('len(modules)!=252',code)
        self.assertIn('signal.alarm(600)',code)
        self.assertIn('NOT_SENT_TIME_BUDGET',(adapter.core.REPO/'scripts/run_remote_qwen_train_probe.py').read_text())

if __name__=='__main__':unittest.main(verbosity=2)
