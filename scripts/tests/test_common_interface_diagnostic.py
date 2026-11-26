"""Only checks needed for the matched four-slot interface; no real model."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import prepare_common_interface_diagnostic as d
from code_math.no_gold import NoGoldMathController,PublicMathTask
from failure_evo.math_stream import DurableSolver
from failure_evo.math_diagnostic_protocol import actor_messages,parse_action,VERSION
from failure_evo.math_transport import validate_solver_messages
from failure_evo.math_scalar_protocol import grade_locked
from failure_evo.contracts import canonical,fingerprint
from failure_evo.evidence import EvidenceStore

class InterfaceTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def client(self,outputs,sender=None):
        self.sent=[]
        def send(wire):
            self.sent.append(wire)
            text=outputs[len(self.sent)-1]
            return dict(model='deepseek-flash',choices=[dict(message=dict(content=text),finish_reason='stop')],
                        usage=dict(prompt_tokens=20,completion_tokens=10,total_tokens=30))
        b=d.old.account(self.root/'budget.jsonl','engineering:interface-test','fixed',calls=4,tools=0,cost=200000)
        return DurableSolver(self.root,b,engineering=True,sender=sender or send,mode=VERSION),b
    def sequence(self,final='2'):
        return [canonical(dict(action='work',explanation='Compute directly.')),
                canonical(dict(action='draft',explanation='One plus one.',answer='1')),
                canonical(dict(action='draft',explanation='One plus one is two.',answer='1')),
                canonical(dict(action='final',explanation='Checked one plus one is two.',answer=final))]

    def test_fixed_four_and_actor_correction(self):
        c,b=self.client(self.sequence());ctl=NoGoldMathController(c,self.root/'ctl.jsonl',policy=d.POLICY)
        task=PublicMathTask('fixture','Compute one plus one.')
        lock=ctl.solve(task,episode_id='fixture',sequence=0,resume=True)
        self.assertEqual(lock['draft_answer'],'1');self.assertEqual(lock['final_answer'],'2')
        self.assertEqual(lock['model_calls'],4);self.assertEqual(b.calls,4)
        self.assertEqual(ctl.solve(task,episode_id='fixture',sequence=0,resume=True),lock)
        self.assertEqual(len(self.sent),4)
        self.assertIn('always allowed',self.sent[0]['messages'][0]['content'])
        self.assertEqual([json.loads(w['messages'][1]['content'])['remaining_requests'] for w in self.sent],[4,3,2,1])

    def test_host_never_substitutes_explanation(self):
        c,b=self.client(self.sequence(final='1'))
        lock=NoGoldMathController(c,self.root/'ctl.jsonl',policy=d.POLICY).solve(PublicMathTask('x','Compute one plus one.'),episode_id='x',sequence=0)
        self.assertEqual(lock['final_answer'],'1');self.assertEqual(grade_locked(lock,'2'),'FAIL')
        self.assertEqual(b.calls,4)

    def test_fixed_stage_errors_no_free_fifth(self):
        values=[canonical(dict(action='final',answer='2'))]*2
        values.append(canonical(dict(action='call',operation_id='missing',arguments={})))
        values.append(canonical(dict(action='final',answer='answer is 2',explanation='2')))
        c,b=self.client(values)
        lock=NoGoldMathController(c,self.root/'ctl.jsonl',policy=d.POLICY).solve(PublicMathTask('x','1+1?'),episode_id='x',sequence=0)
        self.assertIsNone(lock['final_answer']);self.assertEqual(lock['delivery_status'],'INVALID_FINAL_FORMAT')
        self.assertEqual(b.calls,4);self.assertEqual(len(self.sent),4)
        with self.assertRaises(ValueError):parse_action(canonical(dict(action='call',operation_id='x',arguments={})),remaining_requests=2)

    def test_public_projection_and_frozen_channel(self):
        messages=actor_messages(PublicMathTask('PRIVATE_LABEL','Compute 1+1.'),[],[],remaining_requests=4)
        validate_solver_messages(messages,d.POLICY)
        self.assertNotIn('PRIVATE_LABEL',canonical(messages))
        poisoned=copy.deepcopy(messages);body=json.loads(poisoned[1]['content']);body['gold']='PRIVATE';poisoned[1]['content']=canonical(body)
        with self.assertRaises(ValueError):validate_solver_messages(poisoned,d.POLICY)
        with self.assertRaises(ValueError):parse_action('{"action":"final","answer":"1","answer":"2"}',remaining_requests=1)

    def test_unknown_response_never_resent(self):
        sent=[]
        def sender(wire):sent.append(1);raise RuntimeError('UNKNOWN_DELIVERY')
        c,b=self.client([],sender=sender)
        kw=dict(messages=actor_messages(PublicMathTask('x','1+1?'),[],[],remaining_requests=4),policy=d.POLICY,request_id='x/s0')
        with self.assertRaises(RuntimeError):c.generate_no_gold(**kw)
        with self.assertRaises(RuntimeError):c.generate_no_gold(**kw)
        self.assertEqual(len(sent),1);self.assertEqual(b.calls,1)
        self.assertTrue(b.snapshot()['unknown_or_pending_requests'])

    def test_postlock_draft_scoring_and_idempotence(self):
        task=PublicMathTask('x','1+1?');locks={}
        for arm in ('G','R'):
            lock=dict(task_id='x',episode_id=arm,delivery_status='VALID_FINAL',final_answer='2',
                      draft_delivery_status='VALID_DRAFT',draft_answer='1',execution_status='COMPLETE')
            lock['locked_sha256']=fingerprint(lock);locks[arm]=lock
        reference=dict(problem_sha256=fingerprint(task.problem),gold_answer='2')
        with self.assertRaisesRegex(ValueError,'BOTH_FINAL_LOCKS'):
            d.score_task(self.root,task,{'G':locks['G']},reference)
        first=d.score_task(self.root,task,locks,reference)
        self.assertTrue(all(x['math_verdict']=='PASS' and x['draft_math_verdict']=='FAIL' for x in first))
        self.assertEqual(first,d.score_task(self.root,task,locks,reference))
        self.assertTrue(all(x['private_feedback_to_actor'] is False for x in first))

if __name__=='__main__':unittest.main()
