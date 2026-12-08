"""No API, Docker, official scoring or Future data. Synthetic driver tests."""
import contextlib
import copy
import hashlib
import json
import tempfile
import time
import types
import unittest
from pathlib import Path
from unittest.mock import patch
import prepare_harness_future196 as p
import run_harness_future196 as r
from harness_future196_stats import compare,mcnemar,exact_interval


class Tests(unittest.TestCase):
    def test_metadata_only_seal_and_full_schedule(self):
        original=Path.open
        def guarded(path,*a,**kw):
            if path.resolve()==p.MANIFEST.resolve():raise AssertionError('FUTURE_MANIFEST_READ')
            return original(path,*a,**kw)
        with patch.object(Path,'open',guarded):
            rows,seal,sha=p.metadata()
        s=p.schedule(rows)
        self.assertEqual(len(s),392);self.assertEqual(len({x['episode_id'] for x in s}),392)
        self.assertEqual([x['arm'] for x in s[:4]],['D','C','C','D'])
        self.assertEqual([s[i]['task_id'] for i in range(0,392,2)],[x['id'] for x in rows])
        self.assertEqual(sha,'43f7994706f122bc2b9c08fcbaab647fd0eb8007c70bafe0086f7c2e9c15dcd1')

    def test_authorization_requires_new_exact_scope(self):
        proto=p.read(p.OUT/'Protocol.json');sha='a'*64
        a={**proto,'approved':True,'future_authorized':True,'protocol_sha256':sha,'user_approval_reference':'mock'}
        r.authorize(a,proto,sha)
        for key,val in [('approved',False),('future_authorized',False),('usd_cap',8),('protocol_sha256','old'),('variant','beta')]:
            with self.assertRaises(PermissionError):r.authorize({**a,key:val},proto,sha)
        with patch.object(r.time,'time',return_value=r.datetime.fromisoformat(proto['deadline']).timestamp()+1):
            with self.assertRaises(PermissionError):r.authorize(a,proto,sha)

    def test_one_shot_claim_and_no_preauth_read(self):
        with tempfile.TemporaryDirectory() as d:
            target=Path(d)/'claim.json';r.claim_once(target,{'identity':1});before=target.read_bytes()
            with self.assertRaises(FileExistsError):r.claim_once(target,{'identity':2})
            self.assertEqual(target.read_bytes(),before)
            with self.assertRaises(AssertionError):r.load_authorized_records(types.SimpleNamespace(authorized=False))

    def test_original_wire_and_no_skill_or_memory_injection(self):
        public=dict(id='mock',instruction='Write 7 in Sheet!A1.',instruction_type='Cell-Level Manipulation',
                    answer_position='A1',group_id='mock',input_sha256='0'*64)
        c,b=p.v3.build_compiled_request(public,[],0,0,0,200000,32000,[])
        d,db=p.v3.v2.old.DirectActor(False).build_request(public,[],{'files':[]},used_requests=0,remaining_input=200000,remaining_output=32000)
        for w,bound in [(c,b),(d,db)]:
            self.assertGreaterEqual(bound['input_token_upper'],len(p.canonical(w).encode()))
            self.assertEqual(w['thinking'],{'type':'disabled'});self.assertFalse(w['stream'])
            self.assertEqual(w['max_tokens'],8192)
            for banned in ['F_ARRAY','F_ANCHOR','F_BOUNDARY','recalc_and_read','profile_workbook','guarded_write']:
                self.assertNotIn(banned,p.canonical(w))
        old=p.read(p.base.OUT/'Freeze.json')['files']
        for n in ['FlowEvo/src/failure_evo/compiled_v31.py','FlowEvo/src/failure_evo/compiled_v31_provenance.py',
                  'FlowEvo/src/failure_evo/wf_sb21_runtime.py']:
            self.assertEqual(p.digest(p.ROOT/n),old[n])

    def test_budget_and_time_guard_no_send(self):
        proto=p.read(p.OUT/'Protocol.json')
        self.assertAlmostEqual(392*(200000*.3+32000*1.2)/1e6,38.5728)
        self.assertEqual(proto['actor_max'],10192);self.assertEqual(proto['local_total_max'],50568)
        with tempfile.TemporaryDirectory() as d:
            fake=types.SimpleNamespace(deadline=time.time()+600,budget=types.SimpleNamespace(remaining_seconds=600),live=Path(d))
            with patch.object(r.transport,'post_with_deadline',side_effect=AssertionError('NETWORK_FORBIDDEN')):
                with self.assertRaises(r.transport.BudgetExhausted):
                    r.transport.Runtime.send(fake,{'max_tokens':8192},'actor','mock',Path(d)/'http/0',100,600)
            self.assertEqual(p.read(Path(d)/'http/Not_Sent.json')['status'],'NOT_SENT_TIME_BUDGET')

    def test_no_retry_on_unknown(self):
        with tempfile.TemporaryDirectory() as d:
            class Budget:
                remaining_seconds=10000
                def reserve_network(self,*a,**kw):self.reserved=True
            budget=Budget();fake=types.SimpleNamespace(deadline=time.time()+10000,budget=budget,live=Path(d))
            with patch.object(r.transport,'configured_api_key',return_value='LOCAL_MOCK'),patch.object(r.transport,'post_with_deadline',side_effect=ConnectionError('mock SEND_UNKNOWN')) as send:
                with self.assertRaises(ConnectionError):r.transport.Runtime.send(fake,{'max_tokens':8192},'actor','mock',Path(d)/'http/0',100,1000)
            self.assertEqual(send.call_count,1);self.assertTrue(budget.reserved)
            self.assertTrue(p.read(Path(d)/'Interruption.json')['no_automatic_retry'])

    def test_exact_statistics_missing_and_rescue(self):
        self.assertEqual(mcnemar(0,0),1);self.assertAlmostEqual(mcnemar(10,0),.001953125)
        self.assertAlmostEqual(exact_interval(0,10)[1],1-.025**.1)
        rows=[dict(task_id=str(i),group_id=str(i),D='PASS' if i<100 else 'FAIL_NO_FINISH',C='PASS' if i<120 else 'FAIL_NO_SUBMIT') for i in range(196)]
        got=compare(rows,{'D':10,'C':3},{'D':10,'C':5},'positive_count_descriptive',True)
        self.assertEqual(got['decision'],'PASSED');self.assertEqual(got['rescue']['success'],20)
        rows[-1]['C']='INCOMPLETE';got=compare(rows,{'D':10,'C':3},{'D':10,'C':5},'positive_count_descriptive',True)
        self.assertEqual(got['decision'],'NOT_PASSED');self.assertIsNone(got['mcnemar_two_sided']);self.assertIsNone(got['group_bootstrap_95'])
        self.assertEqual(got['missing_outcome_difference_bounds'],[20,21])
        allpass=[dict(task_id='1',group_id='g',D='PASS',C='PASS')]
        self.assertFalse(compare(allpass,{'D':1,'C':.1},{'D':1,'C':.1},'positive_count_descriptive',True)['rescue']['estimable'])

    def test_both_dispatch_paths_mock_and_scoring_after_lock(self):
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);inp=root/'input.xlsx';inp.write_bytes(b'synthetic not real workbook')
            golden=root/'golden.xlsx';golden.write_bytes(b'host only')
            record=dict(id='synthetic',group_id='synthetic',instruction='Write 7',instruction_type='Cell-Level Manipulation',answer_position='A1',
                        input_path=str(inp),input_sha256=p.digest(inp),golden_path=str(golden),golden_sha256=p.digest(golden))
            class Budget:
                n=0
                def tool(self,*a,**kw):self.n+=1;return str(self.n)
                def settle(self,*a,**kw):pass
            rt=types.SimpleNamespace(live=root/'live',pool=None,budget=Budget(),executions=0,scores=0)
            def router(public,source,pool,request,archive,meter):
                out=Path(archive)/'output.xlsx';out.parent.mkdir(parents=True);out.write_bytes(b'new workbook')
                guard=Path(archive)/'check';p.save(guard/'Result.json',dict(status='PASS',candidate_sha256=p.digest(out)))
                return dict(status='LOCKED_UNSCORED',output_path=str(out),output_sha256=p.digest(out),guard_evidence=str(guard),requests=0)
            class Session:
                def __init__(self,*a,**kw):self.archive=Path(a[2]);assert kw['skill_package'] is None
                def __enter__(self):return self
                def __exit__(self,*a):pass
                def workspace_state(self):return {'files':[]}
                calls=0
                def artifact(self,path):
                    out=self.archive/'output.xlsx';out.parent.mkdir(parents=True);out.write_bytes(b'D output');return out
            def send(w,rid,folder,bound,remaining):
                # True Direct controller parses this mock native finish.
                return dict(usage=dict(prompt_tokens=10,completion_tokens=10,total_tokens=20),choices=[dict(finish_reason='tool_calls',message=dict(role='assistant',content=None,tool_calls=[dict(id='mock',type='function',function=dict(name='finish',arguments=json.dumps({'output_path':'/workspace/output.xlsx'})))]))])
            rt.send=send
            with patch.object(p.v3,'run_router',side_effect=router),patch.object(p.v3.v2.old,'LibraryEpisode',Session),patch.object(r,'score_output',return_value={'verdict':'PASS'}) as score:
                for a in ['D','C']:
                    got=r.execute_episode(rt,dict(task_id='synthetic',group_id='synthetic',arm=a,episode_id='mock_'+a),record)
                    self.assertEqual(got['score']['verdict'],'PASS')
                self.assertEqual(score.call_count,2);self.assertEqual(rt.scores,2)


if __name__=='__main__':
    # All subprocesses and credential access forbidden, including accidental imports.
    with patch('subprocess.run',side_effect=AssertionError('NO_WORKER')),patch('subprocess.check_output',side_effect=AssertionError('NO_WORKER')),patch.object(r.transport,'configured_api_key',side_effect=AssertionError('NO_API')):
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    p.save(p.OUT/'zero_api/Acceptance.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,
        failures=len(result.failures),errors=len(result.errors),model_requests=0,worker_calls=0,official_scoring=0,
        future_task_body_reads=0,future_workbook_reads=0,future_answer_reads=0,
        scope='Synthetic wrapper/ledger/statistics mocks; inherited controller identity checks. No new algorithm or numerical validation.'))
    raise SystemExit(not result.wasSuccessful())
