"""Zero API checks for the three v2.1 mechanisms, using old public fixtures."""
import sys,json,copy,subprocess
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain_v21 import *
from failure_evo.spreadsheet_domain import DockerPool
O=ROOT/'runs/spreadsheet_common_v21_20261202/zero_api';P=ROOT/'runs/spreadsheet_workflow_w0_20261201'
def main():
 O.mkdir(exist_ok=False)
 public={'id':'fixture','instruction':'Save output.xlsx.','instruction_type':'Cell-Level Manipulation','answer_position':'Sheet!B1'}
 blocks=[]
 for i in range(25):
  blocks.append([{'role':'assistant','content':None,'tool_calls':[{'id':str(i),'type':'function','function':{'name':'bash','arguments':canonical({'command':f'echo {i}'})}}]}, {'role':'tool','tool_call_id':str(i),'content':canonical({'status':'COMPLETED','exit_code':0,'stdout':'x'*12000,'stderr':'','stdout_bytes':12000,'stdout_lines':1,'stderr_bytes':0,'stderr_lines':0})}])
 before=copy.deepcopy(blocks)
 wire,bound=build_request(public,blocks,{'files':[]})
 assert blocks==before and bound['history_blocks']==20
 msgs=wire['messages'][2:-1];assert len(msgs)==40
 for i in range(20):
  assert msgs[2*i]==blocks[i+5][0]
  out=json.loads(msgs[2*i+1]['content']);assert ('old_output_omitted' in out)==(i<16)
  assert msgs[2*i]['tool_calls'][0]['id']==msgs[2*i+1]['tool_call_id']
 assert not any('saved' in x['content'] for x in msgs if x['role']=='tool')
 small,b=build_request(public,blocks,{'files':[]},remaining_input=10000)
 assert b['input_token_upper']<=10000
 for j,m in enumerate(small['messages']):
  if m['role']=='tool':assert small['messages'][j-1]['role']=='assistant'
 monitor=LoopMonitor();r={'status':'COMPLETED','exit_code':0,'stdout_sha256':'s','stderr_sha256':'e'};st={'status':'COMPLETE','fingerprint':'a'}
 assert monitor.observe('x',r,st) is None and monitor.observe('x',r,st) is None
 assert 'repeated 3' in monitor.observe('x',r,st)
 assert monitor.observe('x ',r,st) is None
 assert monitor.observe('x ',r,{**st,'fingerprint':'b'}) is None
 assert monitor.observe('x ',{**r,'stdout_sha256':'new'},st) is None
 assert monitor.observe('x',r,{'status':'TRUNCATED'}) is None
 image=json.loads((P/'Freeze.json').read_text())['image'];pool=DockerPool(image,O/'slots',1)
 with PreservingEpisode(pool,P/'zero_api/actor_input',O/'container') as s:
  s.bash('cp /input/input.xlsx /workspace/output.xlsx; mkdir -p /workspace/.hidden; echo secret > /workspace/.host; echo secret > /workspace/.hidden/x')
  for i in range(3):out=s.bash('echo done')
  assert 'repeated 3' in out['system_notice']
  state=s.workspace_state();assert state['status']=='COMPLETE'
  assert all(not part.startswith('.') for f in state['files'] for part in Path(f['path']).parts)
  assert len(state['files'])==1 and state['files'][0]['path']=='/workspace/output.xlsx'
  assert s.artifact('/workspace/output.xlsx')
 assert read_status(O/'container/Artifact_Preservation.json')=='PRESERVED'
 assert not subprocess.check_output(['docker','ps','-aq','--filter','name='+s.name],text=True).strip()
 # Archived replay projection comparisons are estimates, not re-execution.
 savings=[]
 for tid in ('15380','55708','36097'):
  d=ROOT/'runs/spreadsheet_common_v2_20261202/pilot_result'/tid;blocks=[]
  for q in sorted((d/'episode').glob('request_*.json'),key=lambda x:int(x.stem.split('_')[-1])):
   n=int(q.stem.split('_')[-1]);rp=d/f'episode/response_{n}.json'
   if not rp.exists():continue
   old=json.loads(q.read_text());p=json.loads(old['messages'][1]['content']);pub={'id':tid,**{k:p[k] for k in ('instruction','instruction_type','answer_position')}}
   new,bo=build_request(pub,blocks,{'files':[]},used_requests=n)
   savings.append({'id':tid,'step':n+1,'old_wire_bytes':len(canonical(old).encode()),'v21_projection_without_workspace_bytes':len(canonical(new).encode()),'not_an_actual_usage_estimate':True})
   m,calls=parse_calls(json.loads(rp.read_text()));fb=d/f'container/tool_{n+1:03}/Receipt.json'
   if fb.exists():
    result=json.loads(fb.read_text());folder=fb.parent
    for k in ('stdout','stderr'):
     data=(folder/k).read_bytes();result[k]=data[-12000:].decode(errors='replace');result[k+'_bytes']=len(data);result[k+'_lines']=len(data.splitlines())
    blocks.append([m,{'role':'tool','tool_call_id':calls[0][0],'content':canonical(result)}])
 (O/'Projection_Checks.json').write_text(json.dumps(savings,indent=2))
 (O/'Acceptance.json').write_text(json.dumps({'status':'PASS','model_requests':0,'containers':1,'bash_calls':4,'checks':['20 complete command rounds unchanged','4 recent output rounds','objective old-output folding','paired call/result IDs','global input cap remains enforced','byte-identical loop threshold 3','changed command/result/workspace reset','incomplete workspace disables notice','hidden/internal files excluded','real Worker notice and finish binding','artifact preserved','old frozen traces used read-only']},indent=2))
 print('PASS: zero API, one old-fixture container')
def read_status(p):return json.loads(p.read_text())['status']
if __name__=='__main__':main()
