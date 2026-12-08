"""Frozen remaining96 Learn collection; explicit new authorization mandatory."""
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
P=ROOT/'runs/spreadsheet_workflow_w0_20261201';O=ROOT/'runs/spreadsheet_learn96_v22_20261202';SOURCE=ROOT/'runs/spreadsheet_common_v2_20261202';BASELINE=ROOT/'runs/spreadsheet_common_v22_20261202/continuation_9/Common_Baseline_Freeze.json'
def read(p):return json.loads(Path(p).read_text())
def verify_baseline():
 baseline=read(BASELINE);identity=dict(baseline);sha=identity.pop('sha256')
 assert fingerprint(identity)==sha and baseline['status']=='FROZEN_FOR_B_R_COMMON_EXECUTION'
 for path,expected in baseline['files'].items():assert digest(ROOT/path)==expected,path
 return baseline
def prepare():
 from run_spreadsheet_common_v2 import verify as source_verify
 source_verify();baseline=verify_baseline()
 O.mkdir(exist_ok=False);tasks=read(SOURCE/'learn.json');pilot=read(SOURCE/'pilot.json');priv=read(SOURCE/'.private/learn_gold.json')
 ids={x['id'] for x in tasks};assert len(tasks)==len(ids)==96 and ids.isdisjoint({x['id'] for x in pilot}) and ids|{x['id'] for x in pilot}==set(priv)
 for i in ids:assert digest(Path(priv[i]['golden_path']))==priv[i]['golden_sha256'],i
 (O/'Tasks.json').write_text(canonical(tasks));folder=O/'.private';folder.mkdir(mode=0o700);(folder/'learn_gold.json').write_text(canonical({i:priv[i] for i in ids}))
 for t in tasks:
  dest=O/'public'/t['id'];dest.mkdir(parents=True);src=SOURCE/'public'/t['id']/'input.xlsx';assert digest(src)==t['input_sha256'];shutil.copyfile(src,dest/'input.xlsx')
 p=read(ROOT/'runs/spreadsheet_common_v22_20261202/Protocol.json')
 for key,value in baseline['actor'].items():assert p[key]==value,key
 p.update(version='wf-sb-learn96-v2.2',run_id=O.name,common_baseline_sha256=baseline['sha256'],tasks=96,pilot_recheck=0,remaining_learn=96,learn_usd_cap=3.0,pilot_usd_cap=0,wall_seconds_per_stage=43200,deadline='2026-12-06T23:59:59+08:00',total_actor_requests_max=3072,total_actor_tools_max=12288,formal_score_jobs_max=96,authorization_reference='PENDING: user requested a concrete USD2.5–3 application; no paid Learn authorization yet',teacher=0,gate=0,dev=0,future=0,automatic_learn_gate='Requires matching explicit authorization. Stop on new SEND_UNKNOWN; no automatic retransmission.',data_role='original Learn only; no reselection by difficulty or outcome',learn120_join='24 Pilot records include51289 INCOMPLETE; append96 new records; do not misstate120 complete results',next_stage='node-mechanism clustering after collection; Teacher/Gate need separate plans and budgets',price_basis='preserve frozen upper prices, input .30 output1.20 USD/million; not invoice',theoretical_full_token_ceiling_usd=9.4464,budget_note='USD3 hard cap, not guarantee of completion. Stop if remaining balance cannot cover next full reservation. No old balance reuse.')
 (O/'Protocol.json').write_text(json.dumps(p,indent=2))
 previews=O/'request_previews';previews.mkdir();bounds=[]
 for t in tasks:
  wire,b=build_request(t,[],{'files':[]})
  assert wire['model']==baseline['actor']['model'] and wire['max_tokens']==baseline['actor']['output_per_request']
  assert b['input_token_upper']<=96000
  projected=json.loads(wire['messages'][1]['content'])
  assert set(projected)=={'instruction','instruction_type','answer_position','input_path'}
  assert projected['instruction']==t['instruction'] and projected['input_path']=='/input/input.xlsx'
  (previews/(t['id']+'.json')).write_text(canonical(wire));bounds.append({'id':t['id'],**b})
 (O/'Acceptance.json').write_text(json.dumps({'status':'PASS','model_requests':0,'worker_dispatches':0,'tasks':96,'pilot_disjoint':True,'source_split_preserved':True,'baseline_identity':baseline['sha256'],'max_initial_input_upper':max(x['input_token_upper'] for x in bounds),'input_checks':bounds,'existing_tests_reused':'v22 zero_api/Acceptance.json and continuation actual runtime; no repeated mathematical tests','private_scoring_not_in_wire':True},indent=2))
 assets=[Path(__file__),O/'Protocol.json',O/'Tasks.json',folder/'learn_gold.json',O/'Acceptance.json',BASELINE]+list(previews.glob('*.json'))+list((O/'public').glob('*/input.xlsx'))
 assets+=list((ROOT/'FlowEvo/src/failure_evo').glob('*.py'))+[P/'upstream/evaluation.py']
 assets+=[Path(priv[i]['golden_path']) for i in ids]
 files={str(x.relative_to(ROOT)):digest(x) for x in assets};sha=fingerprint(files);(O/'Freeze.json').write_text(json.dumps({'sha256':sha,'files':files},indent=2))
 (O/'Authorization_Template.json').write_text(json.dumps({'approved':False,'run_id':O.name,'protocol_sha256':sha,'usd_cap':3.0,'actor_requests_max':3072,'teacher':0,'endpoint':'https://api.deepseek.com/chat/completions','model':'deepseek-flash','deadline':p['deadline'],'user_approval_reference':''},indent=2));print(sha)

def check_authorization(path):
 a=read(Path(path));f=read(O/'Freeze.json');p=read(O/'Protocol.json')
 assert a.get('approved') is True,'LEARN_NOT_AUTHORIZED'
 for k,v in {'run_id':O.name,'protocol_sha256':f['sha256'],'usd_cap':3.0,'actor_requests_max':3072,'teacher':0,'endpoint':'https://api.deepseek.com/chat/completions','model':'deepseek-flash','deadline':p['deadline']}.items():assert a.get(k)==v,'AUTHORIZATION_MISMATCH_'+k
 assert isinstance(a.get('user_approval_reference'),str) and a['user_approval_reference'].strip()
 assert datetime.fromisoformat(a['deadline']).timestamp()>time.time(),'AUTHORIZATION_EXPIRED'
def verify():
 verify_baseline()
 f=read(O/'Freeze.json');assert fingerprint(f['files'])==f['sha256']
 for name,sha in f['files'].items():assert digest(ROOT/name)==sha,name
 return f

def run(stage,authorization):
 freeze=verify();check_authorization(authorization);plan=read(O/'Protocol.json');tasks=read(O/'Tasks.json');priv=read(O/'.private/learn_gold.json')
 if stage!='learn':raise RuntimeError('ONLY_LEARN96_AUTHORIZED')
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
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','verify','learn']);p.add_argument('--authorization');a=p.parse_args()
 if a.command in ['prepare','verify']:globals()[a.command]()
 else:
  if not a.authorization:p.error('--authorization required for Learn96')
  run(a.command,a.authorization)
