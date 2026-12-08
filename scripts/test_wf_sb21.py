"""Targeted W0 tests, no API. All new artifacts stay in the new run."""
import copy
import hashlib
import json
import pathlib
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch
import prepare_wf_sb21 as prep
from prepare_wf_sb21 import ROOT,OUT,OLD,W0,read,save,IMAGE
from failure_evo import wf_sb21_runtime as rt
from failure_evo.spreadsheet_domain import DockerPool,canonical,digest,score_output

ZERO=OUT/'zero_api'
DISPATCHES=[]

def counted(label, fn):
    previous=sum(len(read(p)) for p in (OUT/'zero_api').rglob('Dispatches.json') if p!=ZERO/'Dispatches.json')
    if previous+len(DISPATCHES)>=40:raise RuntimeError('W0_WORKER_CAP')
    row={'index':len(DISPATCHES)+1,'label':label,'status':'RESERVED'};DISPATCHES.append(row)
    save(ZERO/'Dispatches.json',DISPATCHES)
    started=time.monotonic()
    try:
        result=fn();row['status']='RETURNED';return result
    finally:
        row['seconds']=time.monotonic()-started;save(ZERO/'Dispatches.json',DISPATCHES)

def scenario(label, script, sources=None):
    folder=ZERO/label;folder.mkdir(parents=True,exist_ok=False)
    source=folder/'public';source.mkdir()
    if sources:
        for name,path in sources.items():
            shutil.copyfile(path,source/name)
    (source/'check.py').write_text(script)
    pool=DockerPool(IMAGE,ZERO/'slots',1)
    with rt.LibraryEpisode(pool,source,folder/'container',skill_package=OUT/'deployment',
                          run_id=OUT.name,episode_id=label,arm='R_W0') as session:
        result=counted(label,lambda:session.bash('cp /input/* /workspace/; cd /workspace; python /input/check.py'))
    save(folder/'Feedback.json',result)
    return result,folder


PRELUDE='''import json,pathlib,hashlib,os,shutil
from openpyxl import Workbook,load_workbook
from openpyxl.worksheet.formula import ArrayFormula
import skills_lib as s
def h(p):return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()
def wb(p='/workspace/input.xlsx'):
 w=Workbook(); a=w.active;a.title='Data';a['A1']='label';a['A2']=4;a['A3']=7;a['D2']='=SUM(A2:A3)';a['F2']='KEEP';w.save(p);return p
def vals(p):
 w=load_workbook(p,data_only=False);v=[(x.title,[(c.coordinate,c.data_type,getattr(c.value,'text',c.value)) for row in x for c in row if c.value is not None]) for x in w];w.close();return v
'''


class Checks(unittest.TestCase):
    def test_01_compatibility_original(self):
        script=PRELUDE+'''
wb(); rows=[]
def norm(v):
 if isinstance(v,dict):return {k:norm(x) for k,x in v.items() if k not in ('elapsed','output_path')}
 if isinstance(v,list):return [norm(x) for x in v]
 return v
for name,wrapper in [('formula',s.compat_formula),('binding',s.compat_binding)]:
 original=s._load(name)
 requests=[{'operation':'unknown'}, {'operation':'verify_formulas' if name=='formula' else 'guarded_write'},
  {'operation':'verify_formulas','targets':[{'sheet':'Data','range':'D2'}]} if name=='formula' else {'operation':'profile_workbook'}]
 for i,req in enumerate(requests):
  pathlib.Path('/workspace/compat.xlsx').unlink(missing_ok=True)
  req.update(workbook_path='/workspace/input.xlsx',output_path='/workspace/compat.xlsx')
  before=h('/workspace/input.xlsx');a=original.run(req,True);v1=vals('/workspace/compat.xlsx') if pathlib.Path('/workspace/compat.xlsx').exists() else None
  pathlib.Path('/workspace/compat.xlsx').unlink(missing_ok=True)
  b=wrapper(req);v2=vals('/workspace/compat.xlsx') if pathlib.Path('/workspace/compat.xlsx').exists() else None
  assert norm(a)==norm(b),(name,i,a,b)
  assert v1==v2 and h('/workspace/input.xlsx')==before
  rows.append({'package':name,'case':i,'status':a['status']})
print(json.dumps(rows))
'''
        result,folder=scenario('01_compatibility',script)
        self.assertEqual(result['exit_code'],0,result)

    def test_02_recalc_diagnostics_preservation(self):
        script=PRELUDE+'''
p=wb(); before=h(p);assert load_workbook(p,data_only=True)['Data']['D2'].value is None
r=s.recalc_and_read(p,[{'sheet':'Data','ref':'D2'}],output_path='/workspace/recalc.xlsx')
assert r['status']=='ok' and r['observations'][0]['value']==11 and r['artifact_sha256']==h(r['artifact_path']),r
assert r['preservation_check']['status']=='not_checked' and r['preservation_check']['reason']=='not_requested'
assert h(p)==before and r['task_verdict']=='not_assessed'
shutil.copyfile(p,'/workspace/reference.xlsx'); w=load_workbook(p);w['Data']['F2']='CHANGED';w.create_sheet('Other')['D2']=999;w.save(p)
r2=s.recalc_and_read(p,[{'sheet':'Data','ref':'D2'}],output_path='/workspace/recalc2.xlsx',preserved_ranges=[{'sheet':'Data','ref':'F2'},{'sheet':'Other','ref':'D2'}])
assert r2['status']=='ok' and r2['preservation_check']['status']=='not_checked',r2
r3=s.recalc_and_read(p,[{'sheet':'Data','ref':'D2'}],output_path='/workspace/recalc3.xlsx',preserved_ranges=[{'sheet':'Data','ref':'F2'}],reference_path='/workspace/reference.xlsx')
assert r3['status']=='ok' and r3['preservation_check']['status']=='fail',r3
w=load_workbook(p);w['Data']['G2']=ArrayFormula(ref='G2',text='=SUM(A2:A3)');w['Data']['H2']='=SUM(A{r}:A3)';w['Data']['I2']='=1/0';w['Data']['J2']='=NOTAREALFUNCTION(1)';w.save(p)
r4=s.recalc_and_read(p,[{'sheet':'Data','ref':'G2:J2'}],output_path='/workspace/recalc4.xlsx')
assert r4['status']=='ok' and r4['array_formula_metadata'] and r4['template_findings'],r4
assert any(x['cell']=='I2' for x in r4['formula_errors']),r4
assert any(x['cell']=='J2' for x in r4['formula_errors']),r4
assert r4['task_verdict']=='not_assessed'
print(json.dumps([r,r2,r3,r4]))
'''
        result,folder=scenario('02_recalc',script)
        self.assertEqual(result['exit_code'],0,result)
        audit=read(folder/'container/Audit_Summary.json');self.assertTrue(audit['audit_complete']);self.assertEqual(audit['top_level_enter_observed'],4)

    def test_03_guarded_write_preserve_conflict_retry(self):
        source=OLD/'fixtures/explicit_binding_layout_guard/keyed_write_positive/base'
        script=PRELUDE+'''
req=json.loads(pathlib.Path('/workspace/Request.json').read_text());spec={k:v for k,v in req.items() if k not in ('operation','workbook_path','output_path')}
before=h('/workspace/input.xlsx');r=s.guarded_write('/workspace/input.xlsx',write_spec=spec,output_path='/workspace/out.xlsx')
assert r['status']=='ok' and r['committed'],r
w=load_workbook('/workspace/out.xlsx');assert w['Target']['B2'].value==20 and w['Target']['B3'].value==10 and w['Target']['F2'].value=='KEEP'
spec['anchor']['expected']='WRONG';keep=h('/workspace/out.xlsx')
r2=s.guarded_write('/workspace/input.xlsx',write_spec=spec,output_path='/workspace/out.xlsx')
r3=s.guarded_write('/workspace/input.xlsx',write_spec=spec,output_path='/workspace/out.xlsx')
r4=s.guarded_write('/workspace/input.xlsx',write_spec=spec,output_path='/workspace/out.xlsx')
assert all(r['status']=='invalid_argument' for r in (r2,r3,r4)) and r4['executed_core'] is False
assert h('/workspace/out.xlsx')==keep and h('/workspace/input.xlsx')==before
spec['anchor']['expected']='ANCHOR';r5=s.guarded_write('/workspace/input.xlsx',write_spec=spec,output_path='/workspace/out.xlsx');assert r5['status']=='ok'
spec['preserve_regions']=[{'sheet':'Target','range':'B2'}];r6=s.guarded_write('/workspace/input.xlsx',write_spec=spec,output_path='/workspace/out.xlsx');assert r6['status']=='invalid_argument' and r6['binding_diagnostics']['preserve_conflicts']
w=load_workbook('/workspace/input.xlsx');w['Source']['A3']=w['Source']['A2'].value;w.save('/workspace/input.xlsx');spec['preserve_regions']=[]
r7=s.guarded_write('/workspace/input.xlsx',write_spec=spec,output_path='/workspace/out.xlsx');assert r7['status']=='invalid_argument' and r7['binding_diagnostics']['collisions']
print(json.dumps([r,r2,r3,r4,r5,r6,r7]))
'''
        result,folder=scenario('03_write',script,{'input.xlsx':source/'input.xlsx','Request.json':source/'Request.json'})
        self.assertEqual(result['exit_code'],0,result)

    def test_04_profile_bound_scope(self):
        script=PRELUDE+'''
p=wb();w=load_workbook(p)
for i in range(12):
 ws=w.create_sheet('Sheet_'+str(i));ws['A1']='header'*900
 for n in range(2,100):ws.cell(n,1,n);ws.cell(n,2,str(n))
w.save(p);before=h(p)
r=s.profile_workbook(p,header_rows={n:1 for n in w.sheetnames},max_bytes=1200)
r2=s.profile_workbook(p,header_rows={n:1 for n in w.sheetnames},max_bytes=1200)
assert r==r2 and len(s.enc(r).encode())<=1200 and r['coverage']['truncated'] and r['coverage']['scanned_sheets']==13,r
assert h(p)==before and r['task_verdict']=='not_assessed'
print(json.dumps(r))
'''
        result,_=scenario('04_profile',script);self.assertEqual(result['exit_code'],0,result)

    def test_05_audit_paths_nested_concurrent_errors(self):
        script=PRELUDE+'''
assert list(pathlib.Path('/tmp/wf_sb_audit').glob('*.json'))==[], 'import must have no events'
assert not pathlib.Path('/input/../.private').exists()
try:pathlib.Path('/opt/flowevo_skills/skills_lib.py').write_text('bad');raise AssertionError('writable source')
except OSError:pass
@s.audited
def outer():return s.profile_workbook('/workspace/input.xlsx')
@s.audited
def boom():raise ValueError('fixture exception')
wb();outer()
try:boom()
except ValueError:pass
else:raise AssertionError('exception swallowed')
import subprocess
children=[subprocess.Popen(['python','-c',"from skills_lib import profile_workbook; profile_workbook('/workspace/input.xlsx')"]) for _ in range(3)]
assert all(p.wait()==0 for p in children)
assert not pathlib.Path('/workspace/check_diagnostics.json').exists()
print('audit paths passed')
'''
        result,folder=scenario('05_audit',script);self.assertEqual(result['exit_code'],0,result)
        rows=[json.loads(x) for x in (folder/'container/skill_calls.jsonl').read_text().splitlines()]
        self.assertEqual(len([r for r in rows if r['event']=='call_enter']),6)
        self.assertEqual(len([r for r in rows if r['parent_call_id'] is not None and r['event']=='call_enter']),1)
        self.assertEqual(len([r for r in rows if r['event']=='call_error']),1)
        self.assertTrue(read(folder/'container/Audit_Summary.json')['audit_complete'])

    def test_06_kill_and_missing_audit(self):
        script=PRELUDE+'''
import subprocess,sys,time
code="import skills_lib as s,os,signal; f=s.audited(lambda: os.kill(os.getpid(),signal.SIGKILL)); f()"
p=subprocess.run([sys.executable,'-c',code]);assert p.returncode!=0
print('expected child killed')
'''
        result,folder=scenario('06_kill',script);self.assertEqual(result['exit_code'],0,result)
        audit=read(folder/'container/Audit_Summary.json');self.assertFalse(audit['audit_complete']);self.assertEqual(audit['actual_usage'],'unknown');self.assertEqual(len(audit['incomplete_call_ids']),1)
        with tempfile.TemporaryDirectory() as d:
            c=rt.AuditCollector(pathlib.Path(d)/'calls.jsonl',{});c.ingest({'sink_exists':False},'one')
            self.assertFalse(c.summary()['audit_complete']);self.assertEqual(c.summary()['actual_usage'],'unknown')

    def test_07_repair_state_machine(self):
        rows=[]
        for arm in ('B_COMPILED','R_COMPILED'):
            cases=[({'exit_code':0,'readable':True},'SUBMIT'),({'exit_code':1,'readable':True},'REPAIR'),
                   ({'exit_code':0,'readable':False},'REPAIR'),({'exit_code':None,'readable':False,'timeout':True},'REPAIR'),
                   ({'exit_code':1,'readable':False,'repairs':2},'REPAIR_EXHAUSTED'),
                   ({'exit_code':1,'readable':False,'budget_ok':False},'STOP_BUDGET'),
                   ({'exit_code':0,'readable':True,'global_unknown':True},'STOP_GLOBAL')]
            for kwargs,expected in cases:
                self.assertEqual(rt.repair_decision(**kwargs),expected);rows.append({'arm':arm,'input':kwargs,'decision':expected})
        save(ZERO/'Repair_State_Machine.json',rows)
        class DummySession:
            remaining=1000
            calls=0
            def workspace_state(self):return {'files':[]}
            def bash(self,c):
                self.calls+=1
                return {'status':'EXECUTION_ERROR','exit_code':1,'stdout':'','stderr':'fixture fault'}
            def artifact(self,p):return None
        public={'id':'fixture','instruction':'mock only','instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'fixture','input_sha256':'fixture'}
        for probe in (0,1):
            def mock(w,b,i):
                kind='probe' if probe and i==0 else 'workflow'
                return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':str(i),'type':'function','function':{'name':'deliver_workflow','arguments':canonical({'kind':kind,'plan':{'output_file':'/workspace/out.xlsx'},'script':'print(1)'})}}]}}],'usage':{'prompt_tokens':10,'completion_tokens':10}}
            r=rt.run_compiled(public,DummySession(),mock,ZERO/f'repair_cap_{probe}')
            self.assertEqual(r['requests'],3+probe);self.assertEqual(r['repairs'],2)

    def test_08_controller_real_mock_end_to_end(self):
        pool=DockerPool(IMAGE,ZERO/'slots',1)
        for enhanced in (False,True):
            label='08_compiled_'+str(enhanced);folder=ZERO/label;source=folder/'public';source.mkdir(parents=True)
            shutil.copyfile(ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/fixtures/legal_example/input.xlsx',source/'input.xlsx')
            public={'id':'fixture','instruction':'Deliver an unchanged copy; fixture, not a benchmark task.','instruction_type':'Cell-Level Manipulation','answer_position':'D2','group_id':'fixture','input_sha256':digest(source/'input.xlsx')}
            deliveries=[('workflow',"import sys; print('required self-check failed'); sys.exit(1)"),
                        ('workflow',"import shutil; shutil.copyfile('/input/input.xlsx','/workspace/out.xlsx'); print('warning #NAME?')")]
            def mock(w,b,i):
                kind,script=deliveries[i]
                return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':str(i),'type':'function','function':{'name':'deliver_workflow','arguments':canonical({'kind':kind,'plan':{'output_file':'/workspace/out.xlsx','verification':['fixture input copied']},'script':script})}}]}}], 'usage':{'prompt_tokens':100,'completion_tokens':100}}
            with rt.CompiledEpisode(pool,source,folder/'container',skill_package=OUT/'deployment' if enhanced else None,run_id=OUT.name,episode_id=label,arm='R_W0' if enhanced else 'B_W0') as session:
                original=session.bash
                session.bash=lambda cmd:counted(label,lambda:original(cmd))
                result=rt.run_compiled(public,session,mock,folder/'episode',enhanced)
            self.assertEqual(result['requests'],2);self.assertEqual(result['repairs'],1);self.assertEqual(result['status'],'LOCKED_UNSCORED')

    def test_09_compiled_timeout_cleanup_continues(self):
        label='09_timeout';folder=ZERO/label;source=folder/'public';source.mkdir(parents=True)
        pool=DockerPool(IMAGE,ZERO/'slots',1)
        with rt.CompiledEpisode(pool,source,folder/'container',run_id=OUT.name,episode_id=label,arm='B_W0') as session:
            session.script_seconds=1
            result=counted(label,lambda:session.bash("python -c 'import time;time.sleep(10)'"))
            self.assertEqual(result['status'],'TIMEOUT');self.assertTrue(result['cleanup_completed']);self.assertFalse(result['terminal'])
            result=counted(label+'_after',lambda:session.bash("python -c 'print(123)'"))
            self.assertEqual(result['exit_code'],0)

    def test_10_wire_parity_and_data_boundary(self):
        p=read(OUT/'Development_Panels.private.json');e=read(OUT/'Teacher_Exposure_Exclusions.private.json')
        self.assertFalse(e['unresolved']);self.assertEqual(len(p['D20']),20)
        self.assertFalse({r['group_id'] for r in p['D20']}&set(e['teacher_exposed_source_groups']))
        self.assertFalse({r['group_id'] for r in p['D20']}&{r['group_id'] for r in p['A4']})
        self.assertEqual(read(OUT/'Future_Seal.json')['count'],196)
        for mode in ('direct','compiled'):
            b=read(OUT/'request_previews'/f'B_{mode}.json');r=read(OUT/'request_previews'/f'R_{mode}.json')
            for k in ('model','tools','thinking','temperature','max_tokens'):self.assertEqual(b[k],r[k])
            self.assertEqual(b['messages'][1:],r['messages'][1:]);self.assertIn(rt.SHORT_L2,r['messages'][0]['content']);self.assertNotIn('skills_lib',b['messages'][0]['content'])
        self.assertLessEqual(read(OUT/'Budget_Preview.json')['new_static_increment_tokens'],400)
        self.assertEqual(read(OUT/'Protocol.json')['authorized_usd'],0)
        import run_wf_sb21
        with tempfile.TemporaryDirectory() as d:
            p=pathlib.Path(d)/'auth.json';p.write_text(canonical({'approved':True,'user_approval_reference':'old','run_id':'old_run'}))
            with patch.object(prep,'verify',return_value='MOCK_SHA'):
                with self.assertRaisesRegex(PermissionError,'run_id'):run_wf_sb21.check_authorization(p,'integration')
        self.assertFalse((OUT/'live').exists())

    def test_11_official_scorer_known_artifacts(self):
        from openpyxl import Workbook
        folder=ZERO/'11_score';folder.mkdir()
        for name,value in [('golden',11),('correct',11),('incorrect',12)]:
            w=Workbook();w.active.title='Data';w['Data']['D2']=value;w.save(folder/(name+'.xlsx'))
        pool=DockerPool(IMAGE,ZERO/'slots',1)
        for name,expected in [('correct','PASS'),('incorrect','FAIL')]:
            score=counted('score_'+name,lambda:score_output(pool,folder/'golden.xlsx',folder/(name+'.xlsx'),{'instruction_type':'Cell-Level Manipulation','answer_position':"'Data'!D2"},folder/name,W0/'upstream/evaluation.py'))
            self.assertEqual(score['verdict'],expected,score)

    def test_12_old_records_unchanged(self):
        for p,h in read(OUT/'Old_Record_Pins.json').items():self.assertEqual(digest(ROOT/p),h,p)
        self.assertEqual(read(OUT/'Protocol.json')['teacher_max'],0)

    def test_13_archived_formula_shape_and_rollback(self):
        script=PRELUDE+'''
# Shape-only fixture from R/44389 tool_008 and tool_018, public text only.
# No repair rule is added to the deployed Guide/L2.
p=wb();w=load_workbook(p);ws=w['Data'];ws['B1']='first';ws['C1']='second';ws['B2']=2;ws['C2']=2;ws['O2']=2
ws['P2']=ArrayFormula(ref='P2',text='=TEXTJOIN(",",TRUE,IF($B2:$C2=$O2,$B$1:$C$1,""))');w.save(p)
a=s.recalc_and_read(p,[{'sheet':'Data','ref':'P2'}],output_path='/workspace/shape.xlsx')
assert a['status']=='ok' and a['formula_errors'],a
w=load_workbook(p);w['Data']['P2']='=IFERROR(SUBSTITUTE(TRIM(IF($B2=$O2,$B$1&" ","")&IF($C2=$O2,$C$1&" ",""))," ",","),"")';w.save(p)
b=s.recalc_and_read(p,[{'sheet':'Data','ref':'P2'}],output_path='/workspace/shape2.xlsx')
assert b['observations'][0]['value']=='first,second' and not b['formula_errors'],b
before=h(p);out_before=h('/workspace/shape2.xlsx')
# Inject I/O failure into the adapter load hook, not learned source bytes.
original=s._load
def failed_load(name):
 mod=original(name)
 if name=='formula':mod._find_lo=lambda:'/nonexistent/soffice'
 return mod
s._load=failed_load
c=s.recalc_and_read(p,[{'sheet':'Data','ref':'P2'}],output_path='/workspace/shape2.xlsx')
assert c['status']=='execution_error' and h(p)==before and h('/workspace/shape2.xlsx')==out_before,c
s._load=original
assert not list(pathlib.Path('/workspace').glob('wfrecalc_*'))
print(json.dumps({'archived_shape':a,'archived_recovery_shape':b,'injected_exception':c}))
'''
        result,folder=scenario('13_shape_rollback',script);self.assertEqual(result['exit_code'],0,result)
        source=ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/live/gate/R/44389/container'
        save(folder/'Provenance.json',{'source_receipts':{str(p.relative_to(ROOT)):digest(p) for p in [source/'tool_008/Receipt.json',source/'tool_018/Receipt.json']},'scope':'Minimal public shape; no whole-task rescore; not added to deployment knowledge'})

    def test_14_direct_mock_import_and_actual_calls(self):
        folder=ZERO/'14_direct';source=folder/'public';source.mkdir(parents=True)
        shutil.copyfile(ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/fixtures/legal_example/input.xlsx',source/'input.xlsx')
        public={'id':'fixture','instruction':'Preserve this fixture workbook.','instruction_type':'Cell-Level Manipulation','answer_position':'D2','group_id':'fixture','input_sha256':digest(source/'input.xlsx')}
        calls=[('bash',{'command':"python -c 'import skills_lib'"}),
               ('bash',{'command':"python -c \"from skills_lib import profile_workbook; import json; print(json.dumps(profile_workbook('/input/input.xlsx')))\""}),
               ('bash',{'command':"cp /input/input.xlsx /workspace/out.xlsx"}),('finish',{'output_path':'/workspace/out.xlsx'})]
        seen=[]
        def mock(w,b,i):
            seen.append(w);name,args=calls[i]
            return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':str(i),'type':'function','function':{'name':name,'arguments':canonical(args)}}]}}],'usage':{'prompt_tokens':100,'completion_tokens':50}}
        with rt.LibraryEpisode(DockerPool(IMAGE,ZERO/'slots',1),source,folder/'container',skill_package=OUT/'deployment',run_id=OUT.name,episode_id='direct_mock',arm='R_W0') as session:
            original=session.bash;session.bash=lambda c:counted('direct_mock',lambda:original(c))
            result=rt.DirectActor(True).run(public,session,mock,folder/'episode')
        self.assertEqual(result['status'],'LOCKED_UNSCORED');self.assertEqual(result['requests'],4)
        self.assertEqual(read(folder/'container/audit_recovery_001.json')['events'],[])
        audit=read(folder/'container/Audit_Summary.json');self.assertTrue(audit['audit_complete']);self.assertEqual(audit['top_level_enter_observed'],1)
        self.assertIn('scanned_sheets',canonical(seen[2]))


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('--attempt');parser.add_argument('--tests',nargs='*')
    args=parser.parse_args()
    if args.attempt:ZERO=ZERO/args.attempt
    ZERO.mkdir(exist_ok=True)
    if (ZERO/'Dispatches.json').exists():raise RuntimeError('NO_OVERWRITE_W0_DISPATCHES')
    suite=(unittest.TestSuite(Checks(n) for n in args.tests) if args.tests else unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    save(ZERO/'Acceptance.json',{'status':'PASS' if result.wasSuccessful() else 'FAIL','tests':result.testsRun,
        'failures':[str(t) for t,e in result.failures],'errors':[str(t) for t,e in result.errors],
        'model_requests':0,'worker_dispatches':len(DISPATCHES),'old_records_unchanged':all(digest(ROOT/p)==h for p,h in read(OUT/'Old_Record_Pins.json').items())})
    sys.exit(0 if result.wasSuccessful() else 1)
