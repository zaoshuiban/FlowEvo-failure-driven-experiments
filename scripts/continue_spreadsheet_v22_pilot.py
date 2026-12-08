"""Bounded v2.2 development Pilot only. Learn96/Gate/Dev/Future unavailable."""
import argparse,json,sys,time,math,fcntl,shutil
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain_v22 import *
from failure_evo.spreadsheet_domain import DockerPool,score_output
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.deadline_transport import post_with_deadline,LIMITS
from failure_evo.network_transport import DEFAULT_POLICY
from failure_evo.model_api import configured_api_key
from failure_evo.contracts import fingerprint
P=ROOT/'runs/spreadsheet_workflow_w0_20261201';O=ROOT/'runs/spreadsheet_common_v22_20261202'
def read(p):return json.loads(Path(p).read_text())
C=O/'continuation_9'
def prepare():
 from run_spreadsheet_common_v22 import verify as parent_verify
 parent_verify();C.mkdir(exist_ok=False)
 tasks=read(O/'pilot.json');live=O/'pilot_result'
 done=[t['id'] for t in tasks if (live/t['id']/'Result.json').exists()]
 partial=[t['id'] for t in tasks if (live/t['id']).exists() and t['id'] not in done]
 todo=[t for t in tasks if not (live/t['id']).exists()]
 assert len(done)==14 and partial==['51289'] and [t['id'] for t in todo]==['51556','39046','38462','333-29','343-20','510-3','382-10','469-9','408-5']
 raw=(live/'budget.jsonl').read_bytes();rows=[json.loads(x) for x in raw.splitlines()]
 cfg=dict(rows[0]['payload']['config']);cfg.pop('currency');cfg.pop('cost_unit');budget=UsageUpperBudget(live/'budget.jsonl',**cfg)
 assert budget.snapshot()['unknown_or_pending_requests']==['pilot/51289/10']
 assert budget.request_state('pilot/51289/10')['cost_upper_microusd']==13826
 assert read(live/'51289/http/10/Executor_Cleanup.json')['stopped']
 assert min(budget.remaining_seconds,datetime.fromisoformat(read(O/'Protocol.json')['deadline']).timestamp()-time.time())>640
 (C/'Tasks.json').write_text(canonical(todo))
 protocol={'parent_run':O.name,'parent_protocol':read(O/'Freeze.json')['sha256'],'approval':'Current user explicitly approves only remaining9; leave51289 INCOMPLETE','task_ids':[t['id'] for t in todo],'skip_completed':done,'incomplete_preserved':['51289'],'unknown_request':'pilot/51289/10','unknown_reserve_microusd':13826,'ledger':'append same original ledger; original prefix immutable; no reset or settlement of unknown','ledger_prefix_bytes':len(raw),'ledger_prefix_sha256':__import__('hashlib').sha256(raw).hexdigest(),'original_deadline_epoch':rows[0]['payload']['deadline'],'new_clock':False,'combined_usd_cap':1.0,'additional_actor_max':288,'cumulative_actor_max':480,'additional_logical_bash_max':1152,'additional_scores_max':9,'teacher':0,'gate':0,'future':0,'new_unknown':'stop again, no resend','health_gate':'All9 end; no new unknown/model identity or scoring infra failure; no ledger discrepancy; format rejections <5% and fewer than3 in each episode; blocked commands truly not executed. Known task failures/loops alone do not veto common baseline.'}
 (C/'Protocol.json').write_text(json.dumps(protocol,indent=2))
 # No API: frozen identity, subset/order, original clock/cap and unknown reserve are checked above.
 (C/'Acceptance.json').write_text(json.dumps({'status':'PASS','model_requests':0,'worker_dispatches':0,'checks':['original identity','exact9 original-order unstarted IDs','14 complete and51289 excluded','unknown reserve retained','same ledger limits and clock','executor stopped','new unknown still stops']},indent=2))
 assets=[Path(__file__),C/'Protocol.json',C/'Tasks.json',C/'Acceptance.json',O/'Freeze.json']
 f={str(p.relative_to(ROOT)):digest(p) for p in assets};(C/'Freeze.json').write_text(json.dumps({'files':f,'sha256':fingerprint(f)},indent=2));print(fingerprint(f))
def verify():
 from run_spreadsheet_common_v22 import verify as parent_verify
 parent_verify();f=read(C/'Freeze.json');assert fingerprint(f['files'])==f['sha256']
 for p,h in f['files'].items():assert digest(ROOT/p)==h,p
 protocol=read(C/'Protocol.json');raw=(O/'pilot_result/budget.jsonl').read_bytes()
 assert __import__('hashlib').sha256(raw[:protocol['ledger_prefix_bytes']]).hexdigest()==protocol['ledger_prefix_sha256']
 assert '51289' not in protocol['task_ids']
 return f
def run(stage):
 verify();freeze=read(O/'Freeze.json');plan=read(O/'Protocol.json');tasks=read(C/'Tasks.json');priv=read(O/'.private/pilot_gold.json')
 if stage!='pilot':raise RuntimeError('ONLY_PILOT_AUTHORIZED')
 live=O/(stage+'_result');live.mkdir(exist_ok=True);lock=(live/'runner.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 n=24;budget=UsageUpperBudget(live/'budget.jsonl',run_id=O.name+'/'+stage,protocol_hash=freeze['sha256'],max_calls=n*32,max_tokens=n*232000,max_tools=n*129,max_cost_microusd=round(plan[stage+'_usd_cap']*1000000),token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},tool_cost_upper_microusd=0,max_tool_milliseconds=n*129*120000,tool_milliseconds_upper=120000,wall_seconds=43200)
 pool=DockerPool(plan['image'],O/'global_slots',1);deadline=datetime.fromisoformat(plan['deadline']).timestamp();results=[]
 for task in tasks:
  folder=live/task['id']
  if (folder/'Result.json').exists():results.append(read(folder/'Result.json'));continue
  if folder.exists():raise RuntimeError('PARTIAL_STATE_NO_AUTOMATIC_RESTART')
  if min(budget.remaining_seconds,deadline-time.time())<640:break
  folder.mkdir()
  def request(wire,bound,index):
   if sess.remaining<640:raise EpisodeLimit('EPISODE_TIME')
   if min(budget.remaining_seconds,deadline-time.time())<640:raise BudgetExhausted('RUN_TIME')
   rid=f'{stage}/{task["id"]}/{index}';wh=fingerprint(wire)
   budget.reserve_network(bound['input_token_upper'],wire['max_tokens'],job_id=task['id'],capability='actor',request_id=rid,request_hash=wh,wire_hash=wh,policy=DEFAULT_POLICY)
   def emit(kind,payload):
    with (folder/'Network.jsonl').open('a') as out:out.write(canonical({'kind':kind,**payload})+'\n')
    if kind=='REQUEST_PROGRESS':print(canonical({'kind':kind,**payload}),flush=True)
   receipt,body=post_with_deadline(wire,configured_api_key(),budget=budget,request_id=rid,policy=DEFAULT_POLICY,folder=folder/'http'/str(index),emit=emit,limits=LIMITS)
   raw=json.loads(body)
   if receipt['http_status']!=200 or raw.get('model') not in ['deepseek-flash','DeepSeek-V4.1-Flash-1017']:
    budget.settle(rid);raise RuntimeError('HTTP_OR_MODEL_IDENTITY_STOP')
   budget.reconcile_usage(rid,raw['usage'],response_sha256=__import__('hashlib').sha256(body).hexdigest());return raw
  class Metered(PreservingEpisode):
   def bash(self,command):
    key=budget.tool(job_id=task['id'],capability='actor_tool',request_id=f'{task["id"]}/tool/{self.calls}',request_hash=fingerprint(command));r=super().bash(command)
    budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(r['elapsed_seconds']*1000)));return r
  try:
   with Metered(pool,O/'public'/task['id'],folder/'container') as sess:locked=run_episode(task,sess,request,folder/'episode')
   if locked['status']=='INCOMPLETE':break
   score={'verdict':'FAIL','reason':locked.get('reason')}
   if locked['status']=='LOCKED_UNSCORED':
    key=budget.tool(job_id=task['id'],capability='scoring',request_id=f'{task["id"]}/score',request_hash=locked['output_sha256']);start=time.monotonic()
    score=score_output(pool,priv[task['id']]['golden_path'],locked['output_path'],task,folder/'private_score',P/'upstream/evaluation.py')
    budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-start)*1000)))
   result={'id':task['id'],**locked,'score':score};(folder/'Result.json').write_text(json.dumps(result,indent=2));results.append(result)
   print(canonical({'stage':stage,'completed':len(results),'total':len(tasks),'id':task['id'],'verdict':score['verdict']}),flush=True)
  except BaseException as e:
   (C/'Interruption.json').write_text(json.dumps({'task_id':task['id'],'type':type(e).__name__,'no_retry':True}));raise
 invalid=0
 for path in [p for t in tasks for p in (live/t['id']).glob('episode/response_*.json')]:
  try:parse_calls(read(path))
  except (ValueError,KeyError,TypeError):invalid+=1
 exhausted=sum(x['status']=='FAIL' for x in results);infra=sum(x['score']['verdict']=='UNVERIFIED' for x in results)
 health={'planned':len(tasks),'complete':len(results),'pass':sum(x['score']['verdict']=='PASS' for x in results),'fail':sum(x['score']['verdict']=='FAIL' for x in results),'invalid_native_deliveries':invalid,'exhausted_without_finish':exhausted,'scoring_unverified':infra,'allow_remaining_learn':False,'pilot_flow_health':len(results)==len(tasks) and invalid==0 and exhausted==0 and infra==0,'budget':budget.snapshot(),'teacher':0,'future':0}
 (C/'Health.json').write_text(json.dumps(health,indent=2));print(canonical(health))

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','verify','pilot']);a=p.parse_args()
 if a.command in ('prepare','verify'):globals()[a.command]()
 else:run(a.command)
