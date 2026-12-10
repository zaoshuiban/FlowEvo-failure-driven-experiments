import json,tempfile
from pathlib import Path
from operator_schema import validate_guard_source
from guard_sandbox import run_guard,GuardCache
from local_dispatch import run
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208';image=json.loads((OUT/'Guard_Runtime_Freeze.json').read_text())['image'];records=[]
for source in ['import os\ndef check_artifact(a,b,c): return os.system("id")','def check_artifact(a,b,c): return eval("1")','def check_artifact(a,b,c): return ().__class__','def check_artifact(a,b,c): return open("/private")']:
 try:validate_guard_source(source)
 except ValueError:pass
 else:raise AssertionError('AST escape accepted')
records.append({'test':'AST_import_reflection_file_access','status':'PASS'})
with tempfile.TemporaryDirectory(dir=OUT,prefix='adversarial_') as tmp:
 for name,source,seconds,expected in [('timeout','import time;time.sleep(60)',5.3,'TIMEOUT'),('oom','a=bytearray(700*1024*1024)',30,'ERROR'),('invalid','print("not json")',30,'INVALID'),('overflow','print("x"*100000)',30,'INVALID'),('crash','raise RuntimeError("synthetic")',30,'ERROR')]:
  p=Path(tmp)/(name+'.py');p.write_text(source)
  r=run_guard(image,p,OUT/'synthetic/input.xlsx',OUT/'synthetic/output.xlsx',OUT/'synthetic/empty_meta.json',seconds)
  assert r['execution_status']==expected and 'business_status' not in r,(name,r['execution_status']);records.append({'test':name,'status':'PASS','receipt':r})
 cache=GuardCache();runtime={k:'frozen' for k in ('image','lo_version','launcher_sha','macro_policy','external_policy','locale','timezone','profile_sha')};key=cache.key('g','i','c','m',runtime,True);cache.put(key,{'execution_status':'RETURNED','business_status':'PASS'});assert cache.get(key);assert cache.get(cache.key('g','i','different','m',runtime,True)) is None;assert cache.key('g','i','c','m',runtime,False) is None
 records.append({'test':'cache_binding_and_nondeterministic_disabled','status':'PASS'})
 # Controlled active-content package cannot enter LO; synthetic content only.
 script=Path(tmp)/'active.py';script.write_text((Path(__file__).parent/'recalc_runtime.py').read_text()+'''\nimport json,zipfile
p=Path('/tmp/active.xlsx')
with zipfile.ZipFile(p,'w') as z:z.writestr('xl/externalLinks/externalLink1.xml','<x/>')
r=recalc_copy(p,time.monotonic()+20)
assert r['status']=='UNSUPPORTED'
print(json.dumps({'status':'PASS','code':'SYNTHETIC_UNSUPPORTED_NOT_REJECT','feedback':'','evidence':[],'coverage':{}}))
''');r=run_guard(image,script,OUT/'synthetic/input.xlsx',OUT/'synthetic/output.xlsx',OUT/'synthetic/empty_meta.json');assert r.get('business_status')=='PASS';records.append({'test':'external_active_content_unsupported_not_reject','status':'PASS','receipt':r})
(OUT/'Adversarial_Tests.json').write_text(json.dumps(records,indent=2));print(json.dumps({'status':'PASS','tests':len(records),'evidence':str(OUT/'Adversarial_Tests.json')}))
