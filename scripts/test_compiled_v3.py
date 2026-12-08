"""Zero API historical replay, isolated checks and fixed-response routing tests."""
import copy
import json
from pathlib import Path
import shutil
import sys
import unittest
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo import compiled_v3 as v3
from failure_evo import compiled_v3_checks as checks
from failure_evo.spreadsheet_domain import DockerPool,canonical,digest

OUT=ROOT/'runs/compiled_v3_router_dev_20261207'
EVIDENCE_NAME=sys.argv[1] if len(sys.argv)==2 else 'zero_api'
assert EVIDENCE_NAME.startswith('zero_api') and '/' not in EVIDENCE_NAME and '..' not in EVIDENCE_NAME
ZERO=OUT/EVIDENCE_NAME
OLD=ROOT/'runs/compiled_v2_reliability_20261207'
IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'
PUBLIC={'id':'fixture','instruction':'Write 7 to A1.','instruction_type':'Cell-Level Manipulation',
        'answer_position':'A1','group_id':'fixture','input_sha256':'fixture'}
CHECK={'id':'example','sheet':'Sheet','cell':'A1','expected':7,'atol':0,
       'source':{'kind':'task_quote','quote':'Write 7 to A1.'}}
WRITE="from openpyxl import load_workbook\nw=load_workbook('/input/input.xlsx');w.active['A1']=7;w.save('/workspace/output.xlsx')\n"


def save(p,value):p.parent.mkdir(parents=True,exist_ok=True);p.write_text(canonical(value))


def meter(kind,identity,execute):
    p=ZERO/'Dispatches.jsonl';rows=p.read_text().splitlines() if p.exists() else []
    total=sum(len(f.read_text().splitlines()) for f in OUT.glob('zero_api*/Dispatches.jsonl'))
    if total>=80:raise RuntimeError('PREPARATION_80_DISPATCH_LIMIT')
    p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('a') as f:f.write(canonical({'kind':kind,'identity':identity,'index':len(rows)})+'\n')
    return execute()


def response(name,arguments):
    return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,
        'tool_calls':[{'id':'mock','type':'function','function':{'name':name,'arguments':canonical(arguments)}}]}}],
        'usage':{'prompt_tokens':10,'completion_tokens':10}}


def delivery(script,cs=None):
    return response('deliver_workflow',{'kind':'workflow','plan':{'output_file':'/workspace/output.xlsx'},
        'script':script,'public_checks':[CHECK] if cs is None else cs})


class Acceptance(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        OUT.mkdir(parents=True,exist_ok=True)
        cls.root=ZERO;cls.root.mkdir(exist_ok=False)
        cls.pool=DockerPool(IMAGE,cls.root/'slots',1)
        source=cls.root/'fixture_source';source.mkdir(exist_ok=False)
        code='''from openpyxl import Workbook,load_workbook
from openpyxl.styles import PatternFill,Font
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.formatting.rule import CellIsRule
from pathlib import Path
import datetime,shutil,zipfile
p=Path('/workspace');w=Workbook();s=w.active;s['A1']=0;s['B1']=datetime.datetime(2022,1,2);s['C1']='=1/0';w.save(p/'input.xlsx')
shutil.copyfile(p/'input.xlsx',p/'copy.xlsx')
for name in ['resave','zip_only','style','correct','wrong','new_error','new_blank','merge','cf','dv','old_error']:
 w=load_workbook(p/'input.xlsx');s=w.active
 if name=='style':s['A1'].fill=PatternFill('solid',fgColor='FFFF00')
 if name in ['correct','old_error']:s['A1']=7
 if name=='wrong':s['A1']=5
 if name=='new_error':s['A1']='=NOSUCHFUNCTION(1)'
 if name=='new_blank':s['A1']='=""'
 if name=='merge':s.merge_cells('D2:E2')
 if name=='cf':s.conditional_formatting.add('A1',CellIsRule(operator='greaterThan',formula=['1'],font=Font(bold=True)))
 if name=='dv':
  d=DataValidation(type='whole',operator='between',formula1='1',formula2='9');s.add_data_validation(d);d.add(s['A1'])
 w.save(p/(name+'.xlsx'))
# Repack without changing any XML; altered ZIP metadata must not count.
with zipfile.ZipFile(p/'input.xlsx') as src,zipfile.ZipFile(p/'zip_only.xlsx','w') as dst:
 for name in src.namelist():dst.writestr(name,src.read(name))
'''
        (source/'make.py').write_text(code)
        result=meter('fixture_build',digest(source/'make.py'),lambda:cls.pool.run(source,'python /input/make.py',cls.root/'fixtures'))
        if result['status']!='COMPLETED':raise RuntimeError(result)
        cls.fixtures=cls.root/'fixtures'

    def guard(self,name,original,candidate,cs=None,public=None):
        g=v3.GuardService(IMAGE,self.root/name,original,public or PUBLIC,meter)
        return g.check(candidate,[CHECK] if cs is None else cs)

    def test_01_lock_and_schema(self):
        lock=checks.PublicCheckLock(PUBLIC['instruction']);lock.accept([CHECK])
        for mutation in ['delete','value','tolerance','target','source']:
            x=copy.deepcopy([CHECK])
            if mutation=='delete':x=[]
            if mutation=='value':x[0]['expected']=5
            if mutation=='tolerance':x[0]['atol']=10
            if mutation=='target':x[0]['cell']='B1'
            if mutation=='source':x[0]['source']={'kind':'task_quote','quote':'7'}
            with self.assertRaises(checks.CheckContractError) as e:lock.accept(x)
            self.assertEqual(e.exception.detail['status'],'CHECK_TAMPERING')
        for bad in [dict(CHECK,number_format='x'),dict(CHECK,expected=float('nan')),dict(CHECK,atol=-1)]:
            with self.assertRaises(checks.CheckContractError):checks.normalize_checks([bad],PUBLIC['instruction'])
        self.assertFalse(checks.matches(None,7,0));self.assertFalse(checks.matches(True,1,0))

    def test_02_semantic_copy_resave_zip(self):
        for name in ['copy','resave','zip_only']:
            r=self.guard(name,self.fixtures/'input.xlsx',self.fixtures/(name+'.xlsx'),[])
            self.assertIn('NO_SUBSTANTIVE_CHANGE',{x['code'] for x in r['issues']})
            self.assertFalse(r['semantic_diff']['changed'])

    def test_03_style_structure_and_old_errors(self):
        for name in ['style','merge','cf','dv','old_error']:
            r=self.guard(name,self.fixtures/'input.xlsx',self.fixtures/(name+'.xlsx'),[])
            self.assertEqual(r['status'],'PASS',r)
        r=self.guard('new_error',self.fixtures/'input.xlsx',self.fixtures/'new_error.xlsx',[])
        self.assertIn('NEW_EXCEL_ERROR',{x['code'] for x in r['issues']})
        r=self.guard('new_blank',self.fixtures/'input.xlsx',self.fixtures/'new_blank.xlsx',[])
        self.assertEqual(r['status'],'PASS',r)
        self.assertGreater(r['explicit_empty_string_cache_count'],0)

    def test_04_real_archives(self):
        results=[]
        for tid in ['45896','50683','1925','57262','32438']:
            ep=OLD/'live/stage3/B_COMPILED_V2'/tid;raw=json.loads((ep/'episode/Locked.json').read_text())
            candidate=Path(raw.get('output_path') or raw['diagnostic_artifact_path']);public=json.loads((ep/'Public_Task.json').read_text())
            cs=[]
            if tid=='57262':
                # Exact public input preservation. Do NOT turn Actor-invented
                # T12=18 into a trusted task example.
                cs=[{'id':'preserve_T8','sheet':'Sheet1','cell':'T8','expected':8,'atol':0,
                     'source':{'kind':'input_cell','sheet':'Sheet1','cell':'T8'}}]
            # Determine actual sheet name using existing public probe stdout,
            # never golden. The workbook check will reject an incorrect source.
            if tid=='57262':
                import zipfile,xml.etree.ElementTree as E
                with zipfile.ZipFile(ep/'public/input.xlsx') as z:
                    sheet=E.fromstring(z.read('xl/workbook.xml')).find('{*}sheets/{*}sheet').get('name')
                cs[0]['sheet']=cs[0]['source']['sheet']=sheet
            r=self.guard('archive_'+tid,ep/'public/input.xlsx',candidate,cs,public)
            codes={x['code'] for x in r.get('issues',[])}
            if tid=='45896':self.assertIn('NO_SUBSTANTIVE_CHANGE',codes)
            if tid in ['50683','1925']:self.assertTrue(codes&{'NEW_EXCEL_ERROR','NEW_FORMULA_EMPTY_CACHE'},r)
            if tid=='57262':self.assertIn('PUBLIC_CHECK_FAIL',codes)
            if tid=='32438':self.assertEqual(r['status'],'PASS',r)
            results.append({'id':tid,'candidate_sha256':digest(candidate),'result':r,'new_official_score':False})
        ep=ROOT/'runs/wf_sb_2_1_preparation_20261207/live/compiled/B_COMPILED/39190'
        r=self.guard('archive_39190',ep/'public/input.xlsx',ep/'container/output.xlsx',[],json.loads((ep/'Public_Task.json').read_text()))
        self.assertEqual(r['status'],'PASS',r);self.assertGreater(r['semantic_diff']['counts']['styles'],0)
        results.append({'id':'39190','result':r,'new_official_score':False})
        save(self.root/'Archive_Replay.json',results)

    def scenario(self,name,responses):
        source=self.root/(name+'_input');source.mkdir();shutil.copyfile(self.fixtures/'input.xlsx',source/'input.xlsx')
        seen=[]
        def req(w,b,index,stage):
            self.assertEqual(index,len(seen));self.assertLessEqual(w['max_tokens'],8192)
            self.assertGreaterEqual(b['input_token_upper'],len(canonical(w).encode()))
            self.assertNotIn('skills_lib',canonical(w));seen.append({'stage':stage,'wire':w})
            return responses[index]
        r=v3.run_router(PUBLIC,source,self.pool,req,self.root/name,meter)
        save(self.root/(name+'_result.json'),{'result':r,'requests':seen})
        return r,seen

    def test_05_fast_path_actual_check(self):
        r,seen=self.scenario('fast',[delivery(WRITE)])
        self.assertEqual(r['status'],'LOCKED_UNSCORED');self.assertEqual(r['route'],'compiled')
        self.assertFalse(r['fallback_started']);self.assertEqual(r['requests'],1)

    def test_06_tampering_routes_clean(self):
        wrong=WRITE.replace("['A1']=7","['A1']=5")
        tampered=copy.deepcopy(CHECK);tampered['expected']=5
        direct="test ! -f /workspace/output.xlsx && test ! -f /workspace/wf_compiled_v2_000.py && test -f /input/handoff/solution_0.py && python -c "+__import__('shlex').quote(WRITE)
        r,seen=self.scenario('tamper_route',[delivery(wrong),delivery(wrong,[tampered]),
            response('bash',{'command':direct}),response('finish',{'output_path':'/workspace/output.xlsx'})])
        self.assertEqual(r['route'],'fallback');self.assertEqual(r['status'],'LOCKED_UNSCORED')
        self.assertEqual(r['input'],40);self.assertEqual(r['output'],40);self.assertEqual(r['requests'],4)
        self.assertEqual([s['stage'] for s in seen],['compiled','compiled','fallback','fallback'])
        self.assertIn('CHECK_TAMPERING',canonical(seen[2]['wire']))
        checks_file=self.root/'tamper_route/fallback_input/handoff/Handoff.json'
        self.assertEqual(json.loads(checks_file.read_text())['locked_public_checks'],[CHECK])

    def test_07_noop_cannot_finish_fallback(self):
        noop="import shutil;shutil.copyfile('/input/input.xlsx','/workspace/output.xlsx')"
        rsp=[delivery(noop,[])]*3+[response('bash',{'command':'python -c '+__import__('shlex').quote(noop)}),
            response('finish',{'output_path':'/workspace/output.xlsx'}),response('bash',{'command':'python -c '+__import__('shlex').quote(WRITE)}),
            response('finish',{'output_path':'/workspace/output.xlsx'})]
        r,seen=self.scenario('noop_route',rsp)
        self.assertEqual(r['status'],'LOCKED_UNSCORED');self.assertEqual(r['requests'],7)
        self.assertIn('NO_SUBSTANTIVE_CHANGE',canonical(seen[5]['wire']))

    def test_08_shared_capacity_and_wire(self):
        state={'requests':4,'input':10000,'output':31990,'local_dispatches':6}
        w,b=v3.build_direct_request(PUBLIC,[],{'files':[]},state,{'locked_public_checks':[CHECK]})
        self.assertEqual(w['max_tokens'],10)
        self.assertIn('20 total requests',canonical(w))
        with self.assertRaises(v3.EpisodeLimit):v3.build_direct_request(PUBLIC,[],{'files':[]},{**state,'input':199990},{})


if __name__=='__main__':
    with patch('failure_evo.model_api.configured_api_key',side_effect=AssertionError('ZERO_API')):
        result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Acceptance))
    rows=(ZERO/'Dispatches.jsonl').read_text().splitlines()
    save(ZERO/'Acceptance.json',{'passed':result.wasSuccessful(),'tests':result.testsRun,
        'errors':len(result.errors),'failures':len(result.failures),'model_requests':0,'local_dispatches':len(rows),'official_scores':0})
    raise SystemExit(not result.wasSuccessful())
