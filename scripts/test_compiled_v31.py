"""Pure offline pre-lock tests and immutable previous-worker receipt replay."""
import copy,json,sys,unittest,hashlib,os
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo import compiled_v31 as v
from failure_evo import compiled_v31_provenance as p
import prepare_compiled_v3 as old
OUT=ROOT/'runs/compiled_v31_router_dev_20261207'
TEST_DIR=OUT/os.environ.get('V31_TEST_DIR','zero_api')
Q='T15 should automatically update to 32'
C={'id':'example','sheet':'Sheet','cell':'T15','expected':32,'atol':0,'source':{'kind':'task_quote','quote':Q}}
SNAP={'Sheet':{'T8':{'verified_literal':True,'value':8}}}

def response(name,args):
    return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[
        {'id':'mock','type':'function','function':{'name':name,'arguments':json.dumps(args)}}]}}],
        'usage':{'prompt_tokens':10,'completion_tokens':10}}

class Tests(unittest.TestCase):
    def test_A_quote_wrong_then_correct(self):
        l=p.VerifiedCheckLock(Q,SNAP);self.assertEqual(l.accept([{**C,'expected':18}]),[])
        self.assertEqual(l.soft[0]['code'],'UNVERIFIED_CHECK_PROVENANCE')
        self.assertEqual(l.accept([C]),[C]);self.assertEqual(l.soft,[])
    def test_B_actual_input_wrong_then_correct(self):
        path=old.previous.OUT/'live/stage3/B_COMPILED_V2/57262/public/input.xlsx'
        s=p.input_snapshot(path);sheet=next(iter(s));c={**C,'sheet':sheet,'cell':'T8','expected':99,
            'source':{'kind':'input_cell','sheet':sheet,'cell':'T8'}}
        l=p.VerifiedCheckLock(Q,s);self.assertEqual(l.accept([c]),[])
        self.assertEqual(l.soft[0]['observed_public_input']['value'],8)
        self.assertEqual(l.accept([{**c,'expected':8.0}])[0]['expected'],8)
    def test_C_soft_never_blocks_clean_direct(self):
        class Session:
            def __init__(self,*a,**kw):self.calls=0
            def __enter__(self):return self
            def __exit__(self,*a):pass
            def workspace_state(self):return {'status':'COMPLETE','files':[],'fingerprint':'empty'}
            def execute_workflow(self,*a):
                return {'status':'EXECUTION_ERROR','exit_code':1},{'fresh':True,'cleared_before_execution':True,'script_exit_code':1}
            def artifact(self,*a):return old.OUT/'zero_api_retry01/fixtures/correct.xlsx'
        class Guard:
            def __init__(self,*a):pass
            def check(self,candidate,cs):
                assert cs==[],cs
                return {'status':'PASS','evidence_path':'mock_only','candidate_sha256':old.digest(candidate)}
        source=old.OUT/'zero_api_retry01/fixtures';public={'id':'mock','instruction':Q,'instruction_type':'Cell-Level Manipulation','answer_position':'T15','group_id':'mock','input_sha256':'mock'}
        calls=[]
        def req(w,b,i,stage):
            calls.append(stage)
            if stage=='compiled':return response('deliver_workflow',{'kind':'workflow','plan':{'output_file':'/workspace/output.xlsx'},'script':'pass','public_checks':[{**C,'expected':18}]})
            return response('finish',{'output_path':'/workspace/output.xlsx'})
        class Pool:image=old.IMAGE
        with patch.object(v.v2,'CompiledEpisode',Session),patch.object(v,'GuardService',Guard):
            r=v.run_router(public,source,Pool(),req,TEST_DIR/'cross_route')
        self.assertEqual(calls,['compiled']*3+['fallback']);self.assertEqual(r['route'],'fallback')
        self.assertEqual(r['verified_locked_checks'],[]);self.assertEqual(r['status'],'LOCKED_UNSCORED')
        self.assertEqual(r['requests'],4);self.assertEqual(r['input'],40)
    def test_D_true_number_wrong_target(self):
        l=p.VerifiedCheckLock(Q,SNAP);self.assertEqual(l.accept([{**C,'cell':'T12'}]),[])
        self.assertEqual(l.soft[0]['code'],'TARGET_QUOTE_COORD_MISMATCH')
    def test_lock_only_verified_and_append(self):
        l=p.VerifiedCheckLock(Q+'; A1 equals 7',SNAP);l.accept([C])
        for cs in [[],[{**C,'expected':18}],[{**C,'atol':1}]]:
            with self.assertRaises(v.checks.CheckContractError):l.accept(cs)
        extra={**C,'id':'extra','cell':'A1','expected':7,'source':{'kind':'task_quote','quote':'A1 equals 7'}}
        self.assertEqual(len(l.accept([C,extra])),2)
    def test_ambiguous_derived_soft(self):
        cases=[('T15 and T12 should be 32 and 18',C),('The answer is 32',C),('T15 should be 32 if A1 is 4',C)]
        for q,c in cases:
            l=p.VerifiedCheckLock(q,SNAP);self.assertEqual(l.accept([{**c,'source':{'kind':'task_quote','quote':q}}]),[])
        l=p.VerifiedCheckLock(Q,SNAP)
        self.assertEqual(l.accept([{**C,'source':{'kind':'derived','explanation':'my calculation'}}]),[])
    def test_literals_and_coordinates(self):
        for q,val in [('T15 should be 1,000',1000),('T15 should be 12.5%',.125),('T15 should be -3.5',-3.5),('T15 should be "Done"','Done')]:
            l=p.VerifiedCheckLock(q,SNAP);self.assertTrue(l.accept([{**C,'expected':val,'source':{'kind':'task_quote','quote':q}}]))
        l=p.VerifiedCheckLock(Q,SNAP);self.assertEqual(l.accept([{**C,'expected':15}]),[])
        l=p.VerifiedCheckLock('C2:C6 should be 8',SNAP);c={**C,'cell':'C4','expected':8,'source':{'kind':'task_quote','quote':'C2:C6 should be 8'}}
        self.assertTrue(l.accept([c]))
    def test_finish_error_then_continue(self):
        source=old.OUT/'zero_api_retry01/fixtures/correct.xlsx'
        class Session:
            calls=0
            def artifact(self,*a):return source
            def workspace_state(self):return {'files':[]}
        class Guard:
            n=0
            def check(self,*a):
                self.n+=1
                return {'status':'UNIVERSAL_CHECK_FAIL','issues':[{'code':'NEW_EXCEL_ERROR','actual':'#VALUE!'}]} if self.n==1 else {'status':'PASS','evidence_path':'mock'}
        public={'id':'mock','instruction':Q,'instruction_type':'Cell-Level Manipulation','answer_position':'T15','group_id':'mock','input_sha256':'mock'}
        state={'requests':3,'input':30,'output':30};seen=[]
        def req(w,b,*a):seen.append(w);return response('finish',{'output_path':'/workspace/output.xlsx'})
        r=v.run_direct(public,Session(),req,TEST_DIR/'finish_continue',Guard(),state,p.VerifiedCheckLock(Q,SNAP),{})
        self.assertEqual(r['status'],'LOCKED_UNSCORED');self.assertEqual(len(seen),2);self.assertIn('#VALUE!',json.dumps(seen[1]))
    def test_actual_wire_schema(self):
        public={'id':'mock','instruction':Q,'instruction_type':'Cell-Level Manipulation','answer_position':'T15','group_id':'mock','input_sha256':'mock'}
        wire,bound=v.build_compiled_request(public,[],0,0,0,200000,32000,[])
        schema=wire['tools'][0]['function']['parameters']['properties']['public_checks']['items']['properties']
        self.assertEqual(schema['atol']['enum'],[0])
        self.assertEqual(len(schema['source']['oneOf']),2)
        self.assertIn('NEVER block Direct finish',wire['messages'][0]['content'])
        self.assertGreater(bound['input_token_upper'],0)
    def test_seven_prior_acceptance_replay(self):
        old.verify();rows=[]
        for name,expected,code in [('archive_39190','PASS',None),('archive_45896','UNIVERSAL_CHECK_FAIL','NO_SUBSTANTIVE_CHANGE'),
            ('archive_50683','UNIVERSAL_CHECK_FAIL','NEW_EXCEL_ERROR'),('archive_32438','PASS',None),('new_blank','PASS',None)]:
            f=old.OUT/'zero_api_final'/name/'check_000/Result.json';r=old.read(f)
            self.assertEqual(r['status'],expected)
            if code:self.assertIn(code,{x['code'] for x in r['issues']})
            rows.append({'path':str(f.relative_to(ROOT)),'sha256':old.digest(f),'reused_not_reexecuted':True})
        for name in ['noop_route_result.json','tamper_route_result.json']:
            f=old.OUT/'zero_api_retry01'/name;r=old.read(f);self.assertEqual(r['result']['status'],'LOCKED_UNSCORED')
            rows.append({'path':str(f.relative_to(ROOT)),'sha256':old.digest(f),'reused_not_reexecuted':True})
        self.assertEqual(old.digest(Path(v.checks.__file__)),old.read(old.OUT/'Freeze.json')['files'][str(Path(v.checks.__file__).relative_to(ROOT))])
        old.save(TEST_DIR/'Prior_Seven_Replay.json',rows)

if __name__=='__main__':
    TEST_DIR.mkdir(parents=True,exist_ok=False)
    with patch('failure_evo.model_api.configured_api_key',side_effect=AssertionError('NO_API')),patch('subprocess.run',side_effect=AssertionError('NO_WORKER')):
        r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    old.save(TEST_DIR/'Acceptance.json',{'passed':r.wasSuccessful(),'test_methods':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'model_requests':0,'worker_calls':0,'prior_seven':'receipt/hash replay, not fresh execution'})
    raise SystemExit(not r.wasSuccessful())
