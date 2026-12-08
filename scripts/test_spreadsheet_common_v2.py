import json,sys,subprocess,tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain_v2 import *
from failure_evo.spreadsheet_domain import DockerPool
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
O=ROOT/'runs/spreadsheet_common_v2_20261202/zero_api';P=ROOT/'runs/spreadsheet_workflow_w0_20261201'
def main():
 O.mkdir(exist_ok=False)
 config=dict(run_id='mock',protocol_hash='mock',max_calls=100,max_tokens=100000,max_tools=10,max_cost_microusd=1000000,token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},tool_cost_upper_microusd=0,max_tool_milliseconds=10000,tool_milliseconds_upper=1000,wall_seconds=3600)
 b=UsageUpperBudget(O/'budget.jsonl',**config);b.reserve(1000,8192,request_id='one',request_hash='x',capability='actor');before=b.snapshot()['charged_or_reserved_cost_microusd']
 u={'prompt_tokens':100,'completion_tokens':100,'total_tokens':200};b.reconcile_usage('one',u,response_sha256='abc');assert b.snapshot()['charged_or_reserved_cost_microusd']==150
 b.reconcile_usage('one',u,response_sha256='abc');assert len([x for x in (O/'budget.jsonl').read_text().splitlines() if 'USAGE_UPPER_RECONCILED' in x])==1
 b=UsageUpperBudget(O/'budget.jsonl',**config);assert b.snapshot()['charged_or_reserved_cost_microusd']==150
 b.reserve(1000,8192,request_id='unknown',request_hash='y',capability='actor');b.settle('unknown');assert b.snapshot()['charged_or_reserved_cost_microusd']==before+150
 try:b.reconcile_usage('unknown',u,response_sha256='xyz')
 except ValueError:pass
 else:raise AssertionError('unknown released')
 for bad in [{**u,'total_tokens':201},{**u,'prompt_tokens':-1}]:
  try:b.reconcile_usage('one',bad,response_sha256='abc')
  except ValueError:pass
  else:raise AssertionError('bad usage accepted')
 archived=json.loads((ROOT/'runs/spreadsheet_pilot_posthoc_audit_20261202/Full_Timeline.json').read_text());dsml=[s for v in archived.values() for s in v if 'DSML' in s.get('raw_content','')]
 assert len(dsml)==46
 for s in dsml:
  try:parse_calls({'choices':[{'message':{'content':s['raw_content']},'finish_reason':'stop'}]})
  except ValueError:pass
  else:raise AssertionError('text DSML executed')
 public={'id':'fixture','instruction':'Save output.xlsx.','instruction_type':'Cell-Level Manipulation','answer_position':'Sheet!B1'}
 def response(name,value,i=0):
  field='command' if name=='bash' else 'output_path'
  return {'choices':[{'finish_reason':'tool_calls','message':{'content':None,'tool_calls':[{'type':'function','id':f'call_{i}','function':{'name':name,'arguments':canonical({field:value})}}]}}],'usage':{'prompt_tokens':100,'completion_tokens':100}}
 message,calls=parse_calls(response('bash','python - <<\'X\'\nprint("a\\nb")\nX'));assert '\n' in calls[0][2]
 blocks=[[{'role':'assistant','tool_calls':[{'id':str(i)}]},{'role':'tool','tool_call_id':str(i),'content':'done'}] for i in range(20)]
 wire,bound=build_request(public,blocks,{'files':[]},used_requests=24,correction='one correction');assert bound['history_messages']==24 and 'tools' in wire and 'response_format' not in wire
 assert '24' in wire['messages'][-2]['content'];assert sum(m.get('role')=='tool' for m in wire['messages'])==12
 image=json.loads((P/'Freeze.json').read_text())['image'];pool=DockerPool(image,O/'slots',1)
 for mode in ['finish','no_finish','timeout']:
  folder=O/mode
  with PreservingEpisode(pool,P/'zero_api/actor_input',folder/'container') as session:
   if mode=='timeout':
    # Same timeout path with a shortened allowance, no real 120-second wait.
    session.started-=1199
    r=session.bash('cp /input/input.xlsx /workspace/output.xlsx; sleep 20');assert r['status']=='TIMEOUT'
   else:
    def mock(w,bo,i):
     if i==0:return response('bash','cp /input/input.xlsx /workspace/output.xlsx',i)
     if mode=='finish':return response('finish','/workspace/output.xlsx',i)
     return {'choices':[{'finish_reason':'stop','message':{'content':'bad DSML'}}],'usage':{'prompt_tokens':100,'completion_tokens':100}}
    r=run_episode(public,session,mock,folder/'episode')
    assert r['status']==('LOCKED_UNSCORED' if mode=='finish' else 'FAIL')
    if mode=='no_finish':
     req=json.loads((folder/'episode/request_31.json').read_text());assert any(m['role']=='tool' for m in req['messages']);assert sum('Previous response' in (m.get('content') or '') for m in req['messages'])==1
  preservation=json.loads((folder/'container/Artifact_Preservation.json').read_text());assert preservation['status']=='PRESERVED'
  with tarfile.open(folder/'container/workspace.final.tar') as t:assert './output.xlsx' in t.getnames()
  assert not subprocess.check_output(['docker','ps','-aq','--filter','name='+session.name],text=True).strip()
 report={'status':'PASS','model_requests':0,'docker_containers':3,'archived_DSML_rejected_without_execution':46,'native_multiline_arguments':'PASS','whole_history_blocks':'PASS','invalid_messages_do_not_flush_history':'PASS','finish_and_no_finish_and_timeout_artifacts':'PASS','usage_cost_release_and_restart_idempotency':'PASS','unknown_retains_reserve':'PASS','cost_is_upper_not_invoice':True}
 (O/'Acceptance.json').write_text(json.dumps(report,indent=2));print(json.dumps(report))
if __name__=='__main__':main()
