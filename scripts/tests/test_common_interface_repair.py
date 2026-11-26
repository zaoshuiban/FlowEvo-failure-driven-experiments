"""Six bounded offline checks for record capacity and controller-owned stages."""
import copy
import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
REPO=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(REPO/'scripts'),str(REPO/'FlowEvo/src')]
import check_common_interface_repair as check
import artifact_transfer_v2_support as accounts
from code_math.no_gold import PublicMathTask,NoGoldMathController,NoGoldPolicy
from failure_evo.contracts import canonical
from failure_evo.evidence import EvidenceStore
from failure_evo.math_bounded_protocol import (VERSION,public_record,parse_action,embedded_bytes,
    RECORD_WIRE_BYTES,actor_messages,validate_actor_messages,capacity_check)
from failure_evo.math_stream import DurableSolver
from failure_evo.workflow_protocol_v2 import PreflightRejected

class ReplayTools:
    """Existing public return fixture; deliberately no Worker or algorithm call."""
    def __init__(self,folder):
        self.catalog=check.catalog();self.permission={'fixture':'offline-public-replay'}
        self.backend=SimpleNamespace(manifest=lambda:{'execution':'OFFLINE_REPLAY'})
        self.events=EvidenceStore(folder/'public_return_replay.jsonl')
        rows=check.records(check.PRIOR/'preparation/four_slot_continuation/tools.jsonl')
        self.returns=[r['payload']['public_result'] for r in rows if r['kind']=='FROZEN_CALL_FINISHED']
        self.calls=[]
    def invoke(self,action,*,call_id):
        self.calls.append(call_id)
        return copy.deepcopy(self.returns[len(self.calls)-1])

class RepairTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def client(self,folder,outputs):
        sent=[]
        def sender(wire):
            index=len(sent);sent.append(wire)
            return dict(model='deepseek-flash',choices=[dict(message=dict(content=outputs[index]),finish_reason='stop')],
                        usage=dict(prompt_tokens=40,completion_tokens=4096,total_tokens=4136))
        budget=accounts.account(folder/'budget.jsonl','engineering:bounded-repair','fixed',
            calls=4,tools=0,cost=200000)
        return DurableSolver(folder,budget,engineering=True,sender=sender,mode=VERSION),budget,sent

    def test_01_uniform_answer_and_historical_aliases(self):
        for label in ('answer','draft','final'):
            for remaining in (4,3,2,1):
                a=parse_action(canonical(dict(action=label,explanation='2+3=5',answer='7')),remaining_requests=remaining)
                self.assertEqual(a['action'],'answer');self.assertEqual(a['answer'],'7')
        history=check.historical_replay()
        self.assertEqual(len(history['third_slot_final_aliases_accepted']),18)
        self.assertEqual(history['actual_sent_wires_replayed'],103)

    def test_02_equal_four_requests_archive_raw_and_keep_actor_answer(self):
        text='x'*12000
        catalog=check.catalog()
        for group in ('G','R'):
            folder=self.root/group
            first=[canonical(dict(action='answer',explanation=text,answer='9')),
                   canonical(dict(action='answer',explanation='Continue calculating.',answer='8'))]
            runtime=None
            if group=='R':
                first=[canonical(dict(action='call',operation_id=catalog[0]['operation_id'],arguments=dict(nums=[1,2,3],ops=['+','*']))),
                       canonical(dict(action='call',operation_id=catalog[1]['operation_id'],arguments=dict(parameters=dict(target_x=1,target_y=0,max_steps=1,step_set=[[1,0],[-1,0]]))))]
                runtime=ReplayTools(folder)
            outputs=first+[canonical(dict(action='final',explanation='2+3=5',answer='5')),
                           canonical(dict(action='answer',explanation='2+3=5',answer='7'))]
            client,budget,sent=self.client(folder,outputs)
            ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=check.POLICY,tools=runtime)
            task=PublicMathTask('offline-fixture','Compute 2+3.')
            lock=ctl.solve(task,episode_id='fixture',sequence=0,resume=True)
            self.assertEqual(lock['draft_answer'],'5');self.assertEqual(lock['final_answer'],'7')
            self.assertEqual(lock['model_calls'],4);self.assertEqual(budget.calls,4)
            self.assertEqual(ctl.solve(task,episode_id='fixture',sequence=0,resume=True),lock)
            self.assertEqual(len(sent),4)
            raw=[r['payload']['response']['text'] for r in check.records(folder/'response_cache.jsonl')]
            self.assertEqual(raw,outputs)
            body=json.loads(sent[-1]['messages'][1]['content'])
            self.assertEqual(body['transcript'][-1]['answer'],'5')
            if group=='G':
                self.assertEqual(body['transcript'][0]['raw_sha256'],hashlib.sha256(outputs[0].encode()).hexdigest())
                self.assertTrue(body['transcript'][0]['excerpt_truncated'])
                self.assertNotIn(text,canonical(sent))
            else:
                self.assertEqual([x['feedback']['value'] for x in body['transcript'][:2]],[2,'3'])
                self.assertEqual(len(runtime.calls),2)

    def test_03_malformed_response_never_supplies_an_answer_or_fifth_request(self):
        giant='{"action":"answer","explanation":"'+('x'*65536)
        outputs=[giant,giant,canonical(dict(action='answer',answer='2')),
                 canonical(dict(action='answer',answer='The answer is 2',explanation='2'))]
        client,budget,sent=self.client(self.root,outputs)
        lock=NoGoldMathController(client,self.root/'controller.jsonl',policy=check.POLICY).solve(
            PublicMathTask('x','1+1?'),episode_id='x',sequence=0)
        self.assertIsNone(lock['final_answer'])
        self.assertEqual(lock['delivery_status'],'INVALID_FINAL_FORMAT')
        self.assertEqual(lock['model_calls'],4);self.assertEqual(budget.calls,4)
        self.assertTrue(all(row['answer'] is None for row in lock['public_transcript'][:2]))
        self.assertEqual([r['payload']['response']['text'] for r in check.records(self.root/'response_cache.jsonl')],outputs)

    def test_04_record_bound_public_allowlist_and_explicit_whole_omission(self):
        for _,raw,feedback in check.synthetic_cases():
            row=public_record(raw,feedback)
            self.assertLessEqual(embedded_bytes(row),RECORD_WIRE_BYTES)
            self.assertEqual(row['raw_sha256'],hashlib.sha256(raw.encode()).hexdigest())
        row=public_record(canonical(dict(action='answer',answer='1',explanation='x'*24000)),
                          dict(status='OK',value='v'*8192))
        self.assertTrue(row['feedback']['omitted']);self.assertNotIn('value',row['feedback'])
        self.assertEqual(row['answer'],'1')
        with self.assertRaises(ValueError):
            public_record('not JSON',dict(status='FAIL',executed_code='PRIVATE_SENTINEL'))
        messages=actor_messages(PublicMathTask('PRIVATE_TASK_LABEL','1+1?'),[],[],remaining_requests=4)
        self.assertNotIn('PRIVATE_TASK_LABEL',canonical(messages))
        body=json.loads(messages[1]['content']);body['private_gold']='PRIVATE_SENTINEL'
        messages[1]['content']=canonical(body)
        with self.assertRaises(ValueError):validate_actor_messages(messages)

    def test_05_capacity_rejected_before_any_request_and_limits_cannot_drift(self):
        client,budget,sent=self.client(self.root,[])
        ctl=NoGoldMathController(client,self.root/'controller.jsonl',policy=check.POLICY)
        with self.assertRaises(PreflightRejected):
            ctl.solve(PublicMathTask('too-large','x'*24000),episode_id='too-large',sequence=0)
        self.assertEqual(budget.calls,0);self.assertEqual(sent,[])
        with self.assertRaises(ValueError):
            NoGoldPolicy(mode=VERSION,actor_requests=4,tool_calls=2,reflection_calls=0,input_upper=16384)

    def test_06_real_interruption_and_maximum_output_offline_checks(self):
        evidence=check.interrupted_fixture()
        self.assertEqual(evidence['old_proxy_upper'],33013)
        self.assertLess(evidence['repaired_proxy_upper'],32768)
        task=PublicMathTask('limit-fixture','Compute a number.')
        for catalog in ([],check.catalog()):
            ceiling=capacity_check(task,catalog)['full_schedule_input_proxy_upper']
            for _,raw,feedback in check.synthetic_cases():
                row=public_record(raw,feedback)
                for n in (4,3,2,1):
                    wire=check.prepared(actor_messages(task,catalog,[row]*(4-n),remaining_requests=n))
                    self.assertLessEqual(wire.input_upper,ceiling)
        self.assertEqual(check.preserve()['algorithms'],2)

if __name__=='__main__':unittest.main()
