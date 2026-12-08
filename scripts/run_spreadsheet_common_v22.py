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
def prepare():
 if (O/'Freeze.json').exists():raise RuntimeError('ALREADY_FROZEN')
 assert read(O/'zero_api/Acceptance.json')['status']=='PASS'
 pilot=read(P/'Pilot24.json');private=read(P/'.private/pilot_private.json')
 folder=O/'.private';folder.mkdir(mode=0o700,exist_ok=True)
 (folder/'pilot_gold.json').write_text(canonical(private))
 for x in pilot:
  dest=O/'public'/x['id'];dest.mkdir(parents=True,exist_ok=True)
  src=P/'pilot_public'/x['id']/'input.xlsx';assert digest(src)==x['input_sha256'];shutil.copyfile(src,dest/'input.xlsx')
 tasks=[{k:x[k] for k in ['id','instruction','instruction_type','answer_position','group_id','input_sha256']} for x in pilot]
 (O/'pilot.json').write_text(canonical(tasks))
 wire,b=build_request(tasks[0],[],{'files':[]});(O/'Request_Preview.json').write_text(canonical(wire))
 plan={'version':VERSION,'pilot_recheck':24,'remaining_learn':0,'gate':0,'future':0,'teacher':0,'pilot_usd_cap':1.00,'wall_seconds_per_stage':43200,'deadline':'2026-12-05T23:59:59+08:00','max_requests_per_episode':32,'max_external_tools_per_episode':128,'input_tokens_per_episode':200000,'output_tokens_per_episode':32000,'output_per_request':8192,'image':read(P/'Freeze.json')['image'],'history_command_rounds':20,'history_output_rounds':4,'wire_bytes_cap':95744,'loop_notice':'after second identical executed command/result/cell-semantic workspace warn; before third block without execution if current semantic workspace still matches; blocked calls consume logical slots; different command/workspace resets','step_anchor_start':8,'semantic_policy':'sheet names and nonempty coordinate/value/data_type/formula only; excludes formatting/names/charts/cache/ZIP/docProps; parse or size failure never blocks','no_model_switch':True,'success_learning':False,'common_library':'empty','old_scores_preserved':True,'formal_pass_requires_finish':True,'automatic_learn_gate':'DISABLED: this Run is only the 24-task development recheck','authorization_reference':'Current user requests the v2.2 loop-only fix and full same24 recheck. Retain same-scale independent USD1.00 cap, not previous balance. No Learn96 or Teacher.','cost_policy':'actual usage at frozen all-miss peak .3/1.2 USD per million; UNKNOWN full reservation','total_actor_requests_max':768,'total_actor_tools_max':3072,'formal_score_jobs_max':24,'unknown':'stop, preserve, never retry','model':'deepseek-flash','thinking':'disabled','temperature':0,'causal_claim':'development diagnostic, not an unbiased independent baseline','artifact_policy':'preserve every attempted workspace; no finish never counts as formal pass'}
 (O/'Protocol.json').write_text(json.dumps(plan,ensure_ascii=False,indent=2))
 files=[Path(__file__),ROOT/'scripts/test_spreadsheet_common_v22.py',ROOT/'scripts/audit_spreadsheet_v21_artifacts.py',ROOT/'scripts/probe_spreadsheet_zip_variation.py',O/'Protocol.json',O/'pilot.json',folder/'pilot_gold.json',O/'Request_Preview.json',O/'zero_api/Acceptance.json',O/'offline/Artifact_Scores.json',O/'offline/zip_probe_v2/Result.json',P/'upstream/evaluation.py',P/'Freeze.json']
 files+=list((ROOT/'FlowEvo/src/failure_evo').glob('*.py'))
 files+=list((O/'public').glob('*/input.xlsx'))
 files+=list(Path(private[x['id']]['golden_path']) for x in pilot)
 hashes={str(p.relative_to(ROOT)):digest(p) for p in files};(O/'Freeze.json').write_text(json.dumps({'sha256':fingerprint(hashes),'files':hashes},indent=2));print(fingerprint(hashes))
def verify():
 f=read(O/'Freeze.json');assert fingerprint(f['files'])==f['sha256']
 for name,sha in f['files'].items():assert digest(ROOT/name)==sha,name
 return f

def run(stage):
 freeze=verify();plan=read(O/'Protocol.json');tasks=read(O/f'{stage}.json');priv=read(O/'.private/pilot_gold.json')
 if stage!='pilot':raise RuntimeError('ONLY_PILOT_AUTHORIZED')
 live=O/(stage+'_result');live.mkdir(exist_ok=True);lock=(live/'runner.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 n=len(tasks);budget=UsageUpperBudget(live/'budget.jsonl',run_id=O.name+'/'+stage,protocol_hash=freeze['sha256'],max_calls=n*32,max_tokens=n*232000,max_tools=n*129,max_cost_microusd=round(plan[stage+'_usd_cap']*1000000),token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},tool_cost_upper_microusd=0,max_tool_milliseconds=n*129*120000,tool_milliseconds_upper=120000,wall_seconds=43200)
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
   print(canonical({'stage':stage,'completed':len(results),'total':n,'id':task['id'],'verdict':score['verdict']}),flush=True)
  except BaseException as e:
   (live/'Interruption.json').write_text(json.dumps({'task_id':task['id'],'type':type(e).__name__,'no_retry':True}));raise
 invalid=0
 for path in live.glob('*/episode/response_*.json'):
  try:parse_calls(read(path))
  except (ValueError,KeyError,TypeError):invalid+=1
 exhausted=sum(x['status']=='FAIL' for x in results);infra=sum(x['score']['verdict']=='UNVERIFIED' for x in results)
 health={'planned':n,'complete':len(results),'pass':sum(x['score']['verdict']=='PASS' for x in results),'fail':sum(x['score']['verdict']=='FAIL' for x in results),'invalid_native_deliveries':invalid,'exhausted_without_finish':exhausted,'scoring_unverified':infra,'allow_remaining_learn':False,'pilot_flow_health':len(results)==n and invalid==0 and exhausted==0 and infra==0,'budget':budget.snapshot(),'teacher':0,'future':0}
 (live/'Health.json').write_text(json.dumps(health,indent=2));print(canonical(health))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','verify','pilot']);a=p.parse_args()
 if a.command in ['prepare','verify']:globals()[a.command]()
 else:run(a.command)
