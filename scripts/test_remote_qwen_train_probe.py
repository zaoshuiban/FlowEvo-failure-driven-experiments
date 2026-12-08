"""Small offline acceptance for this adapter, never starts SSH or model inference."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import run_remote_qwen_train_probe as r
from failure_evo.math_scalar_protocol import grade_locked

class Checks(unittest.TestCase):
    def test_actual_body_and_capacity(self):
        p=r.prepare_local([dict(role='system',content='s'),dict(role='user',content='u')])
        self.assertEqual({k:v for k,v in p.body.items() if k!='messages'},r.GENERATION)
        self.assertFalse(p.body['do_sample']);self.assertFalse(p.body['enable_thinking'])
        with self.assertRaises(r.PreflightRejected):r.prepare_local([dict(role='user',content='x'*33000)])
    def test_strict_parser_not_repaired(self):
        for text in ['```json\n{"action":"answer","answer":"17"}\n```','{"action":"compute","answer":"391"}']:
            with self.assertRaises(ValueError):r.old.refinement.parse_action(text,remaining_requests=1)
    def test_typed_fixture_and_actual_return(self):
        f=r.read(r.old.RUN/'Format_Fixtures.json')['fixtures'][0]
        raw=r.canonical(dict(action='call',operation_id=f['call_spec']['operation_id'],arguments=f['expected_call_arguments']))
        ok,fb,_=r.old._format_call_check(raw,f);self.assertTrue(ok)
        messages=r.old.format_messages(f,1,first_response=raw,feedback=fb)
        record=json.loads(messages[1]['content'])['public_record']
        self.assertEqual(record['feedback']['value'],f['stub_return'])
        bad=raw.replace('false','0');self.assertFalse(r.old._format_call_check(bad,f)[0])
    def test_four_slot_controller_and_final_lock(self):
        calls=[]
        class Fake:
            durable_replay=True
            def generate_no_gold(self,*,messages,policy,request_id):
                calls.append((messages,request_id));n=json.loads(messages[1]['content'])['remaining_requests']
                text=r.canonical(dict(action='answer',answer='391' if n==1 else '392'))
                return dict(text=text,usage=dict(prompt_tokens=1,completion_tokens=1,total_tokens=2),reasoning_tokens=0)
        with tempfile.TemporaryDirectory() as tmp,r.scope():
            result=r.NoGoldMathController(Fake(),Path(tmp)/'controller.jsonl',policy=r.old.POLICY,tools=None,library=None).solve(r.PublicMathTask('fixture','Compute 17 times 23.'),episode_id='engineering/f',sequence=0,resume=True)
            self.assertEqual(len(calls),4);self.assertEqual(result['final_answer'],'391')
            self.assertEqual(grade_locked(result,'391'),'PASS');self.assertEqual(result['operator_events'],[])
    def test_reservation_replay_and_no_duplicate_send(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp);r.immutable(p/'Model_Identity.json',{'identity':'fixture'})
            budget=r.PersistentBudget(p/'ledger.jsonl',run_id='fixture',protocol_hash='fixture',max_calls=1,max_tokens=36864,max_tools=0,max_cost_microusd=0,token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=1,wall_seconds=7200)
            class Clock:
                def remaining(self):return 7000
            class Channel:
                sent=0
                def send(self,packet):self.packet=packet;self.sent+=1
                def receive(self,*args):return dict(kind='RESULT',payload=dict(request_id='fixture/s0',request_sha256=self.packet['request_sha256'],text='{"action":"answer","answer":"1"}',model='local/Qwen3-1.7B',model_identity_sha256=r.fingerprint({'identity':'fixture'}),do_sample=False,enable_thinking=False,usage=dict(prompt_tokens=1,completion_tokens=1,total_tokens=2),finish_reason='stop',generation_seconds=0.1))
            channel=Channel();s=r.Solver(p/'episode',budget,channel,Clock(),['fixture/s0'],lambda *_:None)
            with patch.object(r,'RUN',p):
                for _ in range(2):s.generate_no_gold(messages=[dict(role='system',content='s'),dict(role='user',content='u')],policy=r.old.POLICY,request_id='fixture/s0')
            self.assertEqual(channel.sent,1);self.assertEqual(budget.calls,1)
            self.assertEqual(budget.blocking_requests(),[])
    def test_pre_send_time_budget(self):
        class Clock:
            def remaining(self):return 639
        class Budget:
            def request_state(self,*a):return None
            def blocking_requests(self):return []
            def reserve(self,*a,**kw):raise AssertionError('Must not reserve/send')
        with tempfile.TemporaryDirectory() as tmp:
            s=r.Solver(tmp,Budget(),None,Clock(),['e/s0'],lambda *_:None)
            with self.assertRaises(r.NotSentTimeBudget):s.generate_no_gold(messages=[dict(role='system',content='s'),dict(role='user',content='u')],policy=r.old.POLICY,request_id='e/s0')

if __name__=='__main__':unittest.main(verbosity=2)
