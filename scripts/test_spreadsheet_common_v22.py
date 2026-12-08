import sys,json,zipfile,shutil
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain_v22 import *
from failure_evo.spreadsheet_semantic_v22 import workbook_hash
from failure_evo.spreadsheet_domain import DockerPool
O=ROOT/'runs/spreadsheet_common_v22_20261202/zero_api';P=ROOT/'runs/spreadsheet_workflow_w0_20261201'
def main():
 O.mkdir(exist_ok=False)
 source=P/'zero_api/actor_input/input.xlsx';shutil.copyfile(source,O/'original.xlsx')
 with zipfile.ZipFile(source) as z,zipfile.ZipFile(O/'metadata_only.xlsx','w') as out:
  for info in z.infolist():
   new=zipfile.ZipInfo(info.filename,(2024,1,2,3,4,6));new.compress_type=zipfile.ZIP_DEFLATED;out.writestr(new,z.read(info.filename))
 assert digest(source)!=digest(O/'metadata_only.xlsx');assert workbook_hash(source)==workbook_hash(O/'metadata_only.xlsx')
 import openpyxl
 for change in ('value','formula','sheet_name','data_type'):
  wb=openpyxl.load_workbook(source);ws=wb.active
  if change=='value':ws['Z99']=12345
  elif change=='formula':ws['Z99']='=1+2'
  elif change=='sheet_name':ws.title='DifferentName'
  else:ws['Z99']='12345'
  fp=O/f'{change}.xlsx';wb.save(fp);assert workbook_hash(source)!=workbook_hash(fp)
 monitor=LoopMonitor();st={'status':'COMPLETE','fingerprint':'a'};r={'status':'COMPLETED','exit_code':0,'stdout_sha256':'s','stderr_sha256':'e'}
 assert monitor.before('x',st) is None and monitor.observe('x',r,st) is None
 assert monitor.before('x',st) is None and 'Warning' in monitor.observe('x',r,st)
 assert 'repeated 3' in monitor.before('x',st) and 'repeated 4' in monitor.before('x',st)
 assert monitor.before('x ',st) is None
 monitor.observe('x ',r,st);assert monitor.before('x ',{'status':'UNAVAILABLE'}) is None
 assert monitor.before('x ',{**st,'fingerprint':'b'}) is None
 image=json.loads((P/'Freeze.json').read_text())['image'];pool=DockerPool(image,O/'slots',1)
 with PreservingEpisode(pool,P/'zero_api/actor_input',O/'container') as s:
  s.bash('cp /input/input.xlsx /workspace/output.xlsx')
  cmd="python -c \"import openpyxl; w=openpyxl.load_workbook('/workspace/output.xlsx'); w.save('/workspace/output.xlsx'); print('saved')\""
  a=s.bash(cmd);b=s.bash(cmd);c=s.bash(cmd)
  assert a['executed'] and b['executed'] and 'Loop Warning' in b['system_notice']
  assert not c['executed'] and c['status']=='LOOP_BLOCKED'
  assert not (O/'container/tool_004/stdout').exists()
  assert s.calls==4
  d=s.bash('echo inspect-different-aspect');assert d['executed']
  assert s.artifact('/workspace/output.xlsx')
  public={'id':'fixture','instruction':'Save output.xlsx.','instruction_type':'Cell-Level Manipulation','answer_position':'Sheet!B1'}
  wire,bound=build_request(public,[],s.workspace_state(),used_requests=8)
  assert '8/32 requests used' in wire['messages'][-1]['content']
 assert json.loads((O/'container/Artifact_Preservation.json').read_text())['status']=='PRESERVED'
 (O/'Acceptance.json').write_text(json.dumps({'status':'PASS','model_requests':0,'containers':1,'tool_attempts':5,'bash_executions':4,'blocked_without_execution':1,'checks':['ZIP timestamp invariance','values/formulas/types/sheet names alter hash','second identical execution warns','third blocks before execution','changed command or workspace resets','unavailable hashing never blocks','blocked calls consume slots','8-request anchor','old fixture finish/artifact preservation'],'semantic_scope_limit':'cell content and sheet names only, not formatting/names/charts/full workbook equivalence'},indent=2));print('PASS zero API')
if __name__=='__main__':main()
