#!/usr/bin/env python3
"""Zero-API acceptance: real offline Docker/LibreOffice, no benchmark answers."""
import concurrent.futures, hashlib, json, os, shutil, subprocess, sys, time, zipfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain import DockerPool,build_request,parse_action,summarize,stage_request,CONFIG,canonical
RUN=ROOT/'runs/spreadsheet_workflow_w0_20261201';OUT=RUN/'zero_api'

def main():
 if OUT.exists():raise RuntimeError('ACCEPTANCE_ALREADY_EXISTS')
 OUT.mkdir();fixture=OUT/'fixture';fixture.mkdir()
 # This fixture is public synthetic data, not any evaluation task.
 import openpyxl, xml.etree.ElementTree as ET
 w=openpyxl.Workbook()
 for i in range(1,6):w.active.cell(i,1,i)
 w.active['B1']='=SUM(A1:A5)';w.save(fixture/'input.xlsx')
 ns={'s':'http://schemas.openxmlformats.org/spreadsheetml/2006/main'}
 with zipfile.ZipFile(fixture/'input.xlsx') as z:
  c=ET.fromstring(z.read('xl/worksheets/sheet1.xml')).find('.//s:c[@r="B1"]',ns)
  assert c.find('s:f',ns) is not None and (c.find('s:v',ns) is None or c.find('s:v',ns).text is None)
 assert openpyxl.load_workbook(fixture/'input.xlsx',data_only=True).active['B1'].value is None
 w.active['B1']=15;w.save(fixture/'golden.xlsx');w.active['B1']=16;w.save(fixture/'wrong.xlsx');w.active['B1']=None;w.save(fixture/'missing_cell.xlsx')
 (fixture/'bad.xlsx').write_bytes(b'not a zip')
 shutil.copyfile(RUN/'upstream/evaluation.py',fixture/'evaluation.py')
 (fixture/'check.py').write_text('''import contextlib,io,json,openpyxl,sys,os
sys.path.insert(0,"/input")
from evaluation import compare_workbooks
checks={}
for name,path,expected in [("correct","/workspace/recalc/input.xlsx",True),("wrong","/input/wrong.xlsx",False),("missing_cell","/input/missing_cell.xlsx",False),("missing_file","/workspace/absent.xlsx",False),("bad_zip","/input/bad.xlsx",False),("original_input","/input/input.xlsx",False)]:
 with contextlib.redirect_stdout(io.StringIO()): result,_=compare_workbooks("/input/golden.xlsx",path,"Cell-Level Manipulation","Sheet!B1")
 checks[name]={"actual":result,"expected":expected,"candidate":path}
 assert result==expected,(name,result)
assert openpyxl.load_workbook("/workspace/recalc/input.xlsx",data_only=True).active["B1"].value==15
checks["cache_value"]=15
checks["versions"]={"openpyxl":openpyxl.__version__}
json.dump(checks,open("/workspace/checks.json","w"),indent=2)
''')
 image=subprocess.check_output(['docker','image','inspect','flowevo-spreadsheet-w0:20261201','--format','{{.Id}}'],text=True).strip()
 command='mkdir -p /workspace/recalc; libreoffice -env:UserInstallation=file:///tmp/lo --headless --convert-to xlsx --outdir /workspace/recalc /input/input.xlsx && python /input/check.py; libreoffice --version > /workspace/lo_version.txt; python -m pip freeze > /workspace/python_lock.txt'
 batches=[]
 for n in (1,2,4):
  pool=DockerPool(image,OUT/'slots',n);start=time.monotonic()
  with concurrent.futures.ThreadPoolExecutor(max_workers=n) as ex:
   rs=list(ex.map(lambda i:pool.run(fixture,command,OUT/f'concurrency-{n}-{i}'),range(n)))
  passed=all(r['status']=='COMPLETED' and (OUT/f'concurrency-{n}-{i}'/'checks.json').exists() for i,r in enumerate(rs))
  batches.append({'concurrency':n,'passed':passed,'seconds':time.monotonic()-start,'jobs':[str(OUT/f'concurrency-{n}-{i}'/'Receipt.json') for i in range(n)]})
  print(json.dumps(batches[-1]),flush=True)
 # Actor isolation uses a DIFFERENT public-only mount, never fixture gold/scorer.
 public=OUT/'actor_input';public.mkdir();shutil.copyfile(fixture/'input.xlsx',public/'input.xlsx')
 (public/'probe.py').write_text('''import os,socket,json
from pathlib import Path
assert not Path("/input/golden.xlsx").exists()
assert not Path("/input/evaluation.py").exists()
assert not Path("/var/run/docker.sock").exists()
assert not Path("/skills").exists()
assert not any(k.endswith("API_KEY") or "TOKEN" in k for k in os.environ)
try:
 socket.create_connection(("1.1.1.1",443),timeout=1)
 raise AssertionError("NETWORK_LEAK")
except OSError:pass
Path("/workspace/isolation.json").write_text(json.dumps({"passed":True,"common_library":"empty"}))
''')
 pool=DockerPool(image,OUT/'slots',1)
 isolation=pool.run(public,'python /input/probe.py',OUT/'actor_isolation')
 assert isolation['status']=='COMPLETED'
 assert all(x['Destination']=='/input' for x in isolation['mounts'] if x['Type']=='bind')
 mock=OUT/'mock_skill';mock.mkdir();(mock/'SKILL.md').write_text('TEST_FIXTURE_NOT_A_LEARNED_SKILL')
 r=pool.run(public,'test -f /skills/SKILL.md && ! touch /skills/modified && echo read_only_ok',OUT/'r_mount',skill_package=mock)
 assert r['status']=='COMPLETED';assert not (mock/'modified').exists()
 timeout=pool.run(public,'sleep 30',OUT/'timeout',seconds=1)
 assert timeout['status']=='TIMEOUT'
 assert not subprocess.check_output(['docker','ps','-aq','--filter','name='+timeout['name']],text=True).strip()
 public_task=json.loads((RUN/'Pilot24.json').read_text())[0]
 wire,bound=build_request(public_task);assert 'Bash/Python' in wire['messages'][0]['content'] and wire['max_tokens']==8192
 assert parse_action('{"action":"bash","command":"ls /input"}')['action']=='bash'
 for bad in ['{"action":"finish","output_path":"/input/golden.xlsx"}','{"action":"finish","output_path":"/workspace/../secret.xlsx"}','{"action":"bash","action":"finish"}','{"action":']:
  try:parse_action(bad)
  except (ValueError,KeyError,TypeError):pass
  else:raise AssertionError('invalid action accepted')
 assert summarize(['PASS','FAIL',None,'UNVERIFIED'])==dict(PASS=1,FAIL=1,UNVERIFIED=1,INCOMPLETE=0)
 for stage,auth in [('Pilot',None),('Teacher',{'stage':'A','run_id':'x','protocol_sha256':'p'}),('Future',{'stage':'B','run_id':'x','protocol_sha256':'p','gap_pass':True,'gate_pass':True})]:
  try:stage_request(stage,auth,run_id='x',protocol_hash='p',evidence={'passed':True})
  except PermissionError:pass
  else:raise AssertionError('stage bypass')
 # The actual existing budget retains unknown reservations and stops on dollars.
 from failure_evo.persistent_budget import PersistentBudget
 from failure_evo.runtime import BudgetExhausted
 b=PersistentBudget(OUT/'test_budget.jsonl',run_id='zero-api-fixture',protocol_hash='fixture',max_calls=2,max_tokens=100,max_tools=1,max_cost_microusd=10,token_rate_microusd_per_million=1000000,tool_cost_upper_microusd=0,max_tool_milliseconds=1000,tool_milliseconds_upper=1000,wall_seconds=60)
 key=b.reserve(5,5,request_id='fixture-not-network',request_hash='x');b.settle(key)
 assert b.request_state(key)['status']=='unknown'
 try:b.reserve(1,1,request_id='over-budget',request_hash='y')
 except BudgetExhausted:pass
 else:raise AssertionError('budget did not stop')
 (OUT/'INCOMPLETE.json').write_text(json.dumps({'status':'INCOMPLETE','not_executed':['fixture-over-budget'],'real_requests':0}))
 report={'all_passed':all(x['passed'] for x in batches),'concurrency':batches,'selected_max_workers':1,'selection_reason':'host VM has 2 CPU and about 2 GiB RAM; reserve headroom for Actor workloads, shared Worker/scorer cap 1','real_model_requests':0,'docker_jobs':10,'formula_cache_before':None,'formula_cache_after':15,'isolation':'PASS','timeout_cleanup':'PASS','request_and_phase_checks':'PASS','unknown_reservation_and_budget_stop':'PASS','image':image,'upstream_scorer_sha256':hashlib.sha256((RUN/'upstream/evaluation.py').read_bytes()).hexdigest()}
 (OUT/'Acceptance.json').write_text(json.dumps(report,indent=2));print(json.dumps(report),flush=True)
if __name__=='__main__':main()
