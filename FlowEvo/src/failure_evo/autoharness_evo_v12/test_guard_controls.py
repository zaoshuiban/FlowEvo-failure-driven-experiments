"""Explicit synthetic-only Guard, excluded from H0 and Teacher packets."""
import json,tempfile
from pathlib import Path
from guard_sandbox import run_candidate
from local_dispatch import run
from offline_gate import guard_gate
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208';image=json.loads((OUT/'Guard_Runtime_Freeze.json').read_text())['image']
source="""import openpyxl
def check_artifact(input_xlsx_path,output_xlsx_path,public_task_meta):
 w=openpyxl.load_workbook(output_xlsx_path,read_only=True)
 value=w.active['A1'].value
 w.close()
 return {'status':'PASS' if value==1 else 'REJECT','code':'SYNTHETIC_A1_CONTRACT','feedback':'synthetic only','evidence':[],'coverage':{}}
"""
with tempfile.TemporaryDirectory(dir=OUT,prefix='guard_controls_') as tmp:
 p=Path(tmp);code="import openpyxl;w=openpyxl.Workbook();w.active['A1']=1;w.save('/fixtures/good.xlsx');w.active['A1']=2;w.save('/fixtures/bad.xlsx')"
 proc=run(['docker','run','--rm','--network','none','--read-only','--memory','384m','--tmpfs','/tmp:rw,size=64m','-v',str(p)+':/fixtures',image,'python','-c',code],capture_output=True,timeout=15,kind='synthetic_workbook_generation');assert proc.returncode==0
 pass_rows=[];fail_rows=[]
 for kind,count in [('good',4),('bad',3)]:
  for i in range(count):
   receipt=run_candidate(image,source,p/'good.xlsx',p/(kind+'.xlsx'),{'public_instruction':'Synthetic fixture: A1 must equal 1'},p/(kind+str(i)))
   assert receipt['execution_status']=='RETURNED'
   (pass_rows if kind=='good' else fail_rows).append({'source_group_id':kind+str(i),'status':receipt['business_status']})
 result=guard_gate(pass_rows,fail_rows,4);assert result['status']=='PASS';result.update(scope='SYNTHETIC_ONLY; never included in H0 or Teacher',container_dispatches=7)
 (OUT/'Synthetic_Guard_Control_Test.json').write_text(json.dumps(result,indent=2));print('PASS synthetic Guard interface controls on seven container fixtures')
