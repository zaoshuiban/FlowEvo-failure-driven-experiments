"""Focused v2 checks on old/development fixtures; no future task or model calls."""
import copy
import itertools
import json
import sys
import tempfile
import unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[2]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import artifact_transfer_v2_support as v
import summarize_artifact_transfer_v2 as summary
from failure_evo.math_scalar_protocol import scalar,parse_action,grade_locked,actor_messages
from failure_evo.math_actor_tools import validate_json_value
from failure_evo.math_transport import validate_solver_messages
from failure_evo.math_stream import DurableSolver
from failure_evo.contracts import canonical,fingerprint
from failure_evo.artifact_import import validate_artifact,validation_projection
from code_math.no_gold import NoGoldMathController,PublicMathTask

class TransferV2Tests(unittest.TestCase):
    def setUp(self):self.tmp=tempfile.TemporaryDirectory();self.p=Path(self.tmp.name)
    def tearDown(self):self.tmp.cleanup()
    def client(self,outputs):
        sent=[];it=iter(outputs)
        def send(wire):
            sent.append(wire);text=next(it)
            return dict(id='MOCK',model='deepseek-flash',choices=[dict(message=dict(content=text),finish_reason='stop')],usage=dict(prompt_tokens=40,completion_tokens=10,total_tokens=50))
        b=v.account(self.p/'budget.jsonl','engineering:v2-test','fixed',calls=4,tools=0,cost=200000)
        c=DurableSolver(self.p,b,engineering=True,sender=send,mode='actor_tools_v2')
        return c,b,sent

    def test_01_scalar_contract(self):
        for a,b in [('2/4','1/2'),('0.5','1/2'),('-2/4','-0.5'),('+1','1')]:self.assertEqual(scalar(a),scalar(b))
        for x in [True,1,None,'1/0','NaN','Infinity','.5',' 2','2 ','01','1e2','2 or 3','**2**','m+n=3']:
            with self.assertRaises(ValueError):scalar(x)
        a=parse_action(canonical(dict(action='final',answer='2/4',explanation='private-like prose never scored: 100')))
        self.assertEqual(a['answer'],'2/4')
        self.assertEqual(grade_locked(dict(delivery_status='VALID_FINAL',final_answer=a['answer'],explanation='100'),'1/2'),'PASS')
        self.assertEqual(grade_locked(dict(delivery_status='INVALID_FINAL_FORMAT',final_answer='100'),'100'),'UNVERIFIED')
        with self.assertRaises(ValueError):parse_action('{"action":"final","answer":"1","answer":"2"}')

    def test_02_correction_budget_and_lock(self):
        bad=canonical(dict(action='final',answer='The answer is 2'))
        good=canonical(dict(action='final',answer='2'))
        c,b,sent=self.client([bad,good]);task=PublicMathTask('fixture','Compute one plus one.')
        ctl=NoGoldMathController(c,self.p/'ctl.jsonl',policy=v.POLICY)
        lock=ctl.solve(task,episode_id='test',sequence=0,resume=True)
        self.assertEqual(lock['model_calls'],2);self.assertEqual(lock['delivery_status'],'VALID_FINAL');self.assertEqual(b.calls,2)
        self.assertEqual(ctl.solve(task,episode_id='test',sequence=0,resume=True),lock);self.assertEqual(len(sent),2)
        feedback=json.loads(sent[1]['messages'][1]['content'])['transcript'][0]['feedback']
        self.assertEqual(feedback['status'],'FORMAT_ERROR');self.assertNotIn('correct',feedback)
        with tempfile.TemporaryDirectory() as folder:
            old=self.p;self.p=Path(folder);c,b,sent=self.client([bad]*4)
            x=NoGoldMathController(c,self.p/'ctl.jsonl',policy=v.POLICY).solve(task,episode_id='cap',sequence=0,resume=True)
            self.assertEqual(len(sent),4);self.assertEqual(x['delivery_status'],'INVALID_FINAL_FORMAT');self.assertEqual(x['execution_status'],'BUDGET_STOP');self.p=old

    def test_03_real_B_and_continuation(self):
        prep=v.read(v.RUN/'prepared.json');self.assertTrue(prep['entry_checks_passed']);self.assertEqual(prep['real_worker_jobs'],6)
        rows=summary.records(v.RUN/'preparation/continuation/requests.jsonl')
        requests=[r['payload'] for r in rows if r['kind']=='NO_GOLD_REQUEST']
        body=json.loads(requests[1]['wire']['messages'][1]['content'])
        self.assertEqual(body['transcript'][0]['feedback']['value'],'3')
        locks=[r['payload'] for r in summary.records(v.RUN/'preparation/continuation/controller.jsonl') if r['kind']=='MATH_ANSWER_LOCKED']
        self.assertEqual(locks[0]['final_answer'],'3');self.assertEqual(locks[0]['selection'],'actor_final')

    def test_04_boundary_and_return_quantity(self):
        schema=v.B_CONTRACT['input_schema'];base=v.FIXTURES[1]
        validate_json_value({'parameters':base},schema)
        for delta in [dict(target_x=0,target_y=0),dict(max_steps=21),dict(max_steps=True),dict(step_set=[[1,0],[1,0]]),dict(step_set=[[2,0]])]:
            with self.assertRaises(ValueError):validate_json_value({'parameters':dict(base,**delta)},schema)
        self.assertIn('NOT the probability',v.B_CONTRACT['output']);self.assertEqual(v.enumerate_hit(v.FIXTURES[0]),'1')

    def test_05_three_states_missing_idempotent(self):
        self.assertEqual(len({summary.pair(a,b) for a,b in itertools.product(summary.STATES,repeat=2)}),9)
        first=summary.legacy_regression(v.prior.RUN);second=summary.legacy_regression(v.prior.RUN)
        self.assertEqual(canonical(first),canonical(second));self.assertEqual(first['pair_matrix']['FAIL/PASS'],2)
        t=dict(task_id='missing',family_id='family',panel='auxiliary',mechanism_stratum='count',direct_or_compositional='direct')
        v.save(self.p/'Freeze.json',dict(run_id='fixture',analysis=dict(bootstrap_seed=1,bootstrap_samples=20)))
        v.save(self.p/'Task_Metadata.json',[t])
        a=summary.summarize(self.p);self.assertEqual(a,summary.summarize(self.p));self.assertEqual(len(a['episodes']),4)
        self.assertTrue(all(e['score_receipt_missing'] for e in a['episodes']));self.assertEqual(a['summary']['groups']['G']['completion_rate'],0)
        # Exercise the real orchestration's four-lock barrier on an old-domain fixture.
        import prepare_artifact_transfer_v2 as driver
        task=PublicMathTask('missing','Compute one plus one.');locks={}
        for arm,rep in itertools.product(('G','R'),(1,2)):
            folder=self.p/'real_01/episodes/missing'/f'r{rep}'/arm
            lock=dict(episode_id=f'missing/r{rep}/{arm}',task_id='missing',final_answer='2',delivery_status='VALID_FINAL',execution_status='COMPLETE')
            lock['locked_sha256']=fingerprint(lock);locks[arm,rep]=lock
            from failure_evo.evidence import EvidenceStore
            EvidenceStore(folder/'controller.jsonl').append('MATH_ANSWER_LOCKED',lock,1)
        gold=dict(gold_answer='2',problem_sha256=fingerprint(task.problem))
        with self.assertRaisesRegex(ValueError,'ALL_FOUR_LOCKS'):driver.score_task(self.p,task,{('G',1):locks['G',1]},gold)
        scored=driver.score_task(self.p/'real_01/episodes/missing',task,locks,gold)
        self.assertEqual(scored,driver.score_task(self.p/'real_01/episodes/missing',task,locks,gold))
        done=summary.summarize(self.p);self.assertEqual(done['status'],'COMPLETE');self.assertEqual(done['summary']['groups']['R']['verified_complete'],2)

    def test_06_frozen_identity_and_no_learning(self):
        baseline=v.read(v.RUN/'Baseline_Manifest.json');ms=v.read(v.RUN/'Artifact_Manifests.json')
        before=v.digest(v.RUN/'development_library/primitives.json')
        for m in ms:validate_artifact(m,baseline)
        self.assertEqual(v.digest(v.RUN/'development_library/primitives.json'),before)
        self.assertTrue(all(x['status']=='draft' for x in v.read(v.RUN/'prepared.json')['artifacts']))
        m=ms[1];r=v.read(v.RUN/'B_Entry_Validation_Ref.json');r['executed_code']='PRIVATE_SENTINEL'
        self.assertNotIn('PRIVATE_SENTINEL',canonical(validation_projection(r,m)))
        v.preserve_old()

    def test_07_public_projection(self):
        with self.assertRaises(ValueError):PublicMathTask.parse(dict(task_id='x',problem='1+1',gold='PRIVATE_SENTINEL'))
        task=PublicMathTask('SECRET_LABEL','Compute 1+1.')
        for cat in [[],v.catalog()]:
            wire=actor_messages(task,cat,[],remaining_requests=4);validate_solver_messages(wire,v.POLICY)
            self.assertNotIn('SECRET_LABEL',canonical(wire));self.assertNotIn('source_evidence_ids',canonical(wire))
            poison=copy.deepcopy(wire);body=json.loads(poison[1]['content']);body['private_gold']='2';poison[1]['content']=canonical(body)
            with self.assertRaises(ValueError):validate_solver_messages(poison,v.POLICY)

    def test_08_unknown_no_resend_and_accounting(self):
        sent=[]
        def sender(_):sent.append(1);raise RuntimeError('UNKNOWN_DELIVERY')
        b=v.account(self.p/'budget.jsonl','engineering:v2-unknown','x',calls=4,tools=0,cost=200000)
        c=DurableSolver(self.p,b,engineering=True,sender=sender,mode='actor_tools_v2')
        kw=dict(messages=actor_messages(PublicMathTask('x','Compute 2+2.'),[],[],remaining_requests=4),policy=v.POLICY,request_id='unknown/s0')
        with self.assertRaises(RuntimeError):c.generate_no_gold(**kw)
        with self.assertRaises(RuntimeError):c.generate_no_gold(**kw)
        self.assertEqual(len(sent),1);self.assertEqual(b.calls,1);self.assertTrue(b.snapshot()['unknown_or_pending_requests'])
        prep=v.read(v.RUN/'prepared.json');self.assertEqual(prep['ledger']['tool_calls'],1);self.assertFalse(prep['ledger']['unknown_or_pending_requests'])

if __name__=='__main__':unittest.main()
