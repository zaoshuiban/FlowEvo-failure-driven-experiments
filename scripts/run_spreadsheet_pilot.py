"""A-only Pilot entry; explicit matched authorization, native budget/transport.
No Teacher/Gate/Dev/Future command exists here. Import never sends requests.
"""
import argparse,json,sys,time,math,fcntl
from datetime import datetime
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain import *
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.deadline_transport import post_with_deadline,receipt_at,LIMITS
from failure_evo.network_transport import DEFAULT_POLICY,SendUnknown
from failure_evo.model_api import configured_api_key
from failure_evo.runtime import BudgetExhausted
from failure_evo.contracts import fingerprint
from freeze_spreadsheet_workflow import verify
PREP=ROOT/'runs/spreadsheet_workflow_w0_20261201'
RUN_ID='spreadsheet_workflow_pilot_20261201'
LIVE=ROOT/'runs'/RUN_ID

def validate_authorization(a,sha,now=None):
 now=time.time() if now is None else now
 required={'run_id':RUN_ID,'protocol_sha256':sha,'stage':'A','approved':True,'allow_real_requests':True,'provider':'https://api.deepseek.com','model':'deepseek-flash','max_actor_requests':832,'max_episodes':26,'max_tools':3328,'max_cost_usd':3,'wall_seconds':43200}
 if any(a.get(k)!=v for k,v in required.items()):raise PermissionError('AUTHORIZATION_SCOPE_MISMATCH')
 if not a.get('user_approval_reference'):raise PermissionError('USER_APPROVAL_REFERENCE_REQUIRED')
 deadline=datetime.fromisoformat(a['absolute_deadline']).timestamp()
 if deadline>datetime.fromisoformat('2026-12-05T23:59:59+08:00').timestamp() or deadline<=now:raise PermissionError('AUTHORIZATION_DEADLINE_INVALID')
 return deadline

def run(auth_path):
 verify();freeze=json.loads((PREP/'Freeze.json').read_text());a=json.loads(Path(auth_path).read_text());deadline=validate_authorization(a,freeze['protocol_sha256'])
 stage_request('Pilot',a,run_id=RUN_ID,protocol_hash=freeze['protocol_sha256'])
 LIVE.mkdir(exist_ok=True);lock=(LIVE/'runner.lock').open('a+');fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
 budget=PersistentBudget(LIVE/'budget.jsonl',run_id=RUN_ID,protocol_hash=freeze['protocol_sha256'],max_calls=832,max_tokens=6032000,max_tools=3354,max_cost_microusd=3000000,token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},tool_cost_upper_microusd=0,max_tool_milliseconds=3354*120000,tool_milliseconds_upper=120000,wall_seconds=43200)
 # Never resume a partial episode as a fresh sample. Only complete tasks skip.
 public=json.loads((PREP/'Pilot24.json').read_text());private=json.loads((PREP/'.private/pilot_private.json').read_text());scores=[]
 pool=DockerPool(freeze['image'],PREP/'global_slots',1)
 for task in public:
  folder=LIVE/task['id'];result_path=folder/'Result.json'
  if result_path.exists():scores.append(json.loads(result_path.read_text()));continue
  if folder.exists():raise RuntimeError('PARTIAL_EPISODE_REQUIRES_EXPLICIT_RECOVERY_NO_AUTOMATIC_RESEND')
  if min(budget.remaining_seconds,deadline-time.time())<640:
   (LIVE/'INCOMPLETE.json').write_text(json.dumps({'status':'NOT_SENT_TIME_BUDGET','next_task':task['id']}));break
  folder.mkdir()
  def request(wire,bound,index):
   if session.remaining<640:raise EpisodeLimit('NOT_SENT_EPISODE_TIME_BUDGET')
   if min(budget.remaining_seconds,deadline-time.time())<640:raise BudgetExhausted('NOT_SENT_TIME_BUDGET')
   rid=f'{RUN_ID}/{task["id"]}/B/s{index}';wh=fingerprint(wire);http=folder/'http'/str(index)
   if budget.request_state(rid) is not None:raise RuntimeError('EXISTING_REQUEST_DO_NOT_RESEND')
   budget.reserve_network(bound['input_token_upper'],wire['max_tokens'],job_id=task['id'],capability='actor',request_id=rid,request_hash=wh,wire_hash=wh,policy=DEFAULT_POLICY)
   def emit(kind,payload):
    with (folder/'network_events.jsonl').open('a') as f:f.write(canonical({'kind':kind,**payload})+'\n')
    if kind in ('REQUEST_PROGRESS','EXECUTOR_CLEANED','SEND_UNKNOWN'):print(canonical({'task_id':task['id'],'kind':kind,**payload}),flush=True)
   receipt,raw=post_with_deadline(wire,configured_api_key(),budget=budget,request_id=rid,policy=DEFAULT_POLICY,folder=http,emit=emit,limits=LIMITS)
   if receipt['http_status']!=200:budget.settle(rid);raise RuntimeError('HTTP_ERROR_STOP')
   raw=json.loads(raw);usage=raw.get('usage',{})
   if raw.get('model') not in {'deepseek-flash','DeepSeek-V4.1-Flash-1017'}:budget.settle(rid);raise RuntimeError('MODEL_IDENTITY_CHANGED')
   if any(type(usage.get(k)) is not int for k in ('prompt_tokens','completion_tokens','total_tokens')):budget.settle(rid);raise RuntimeError('USAGE_UNKNOWN_STOP')
   assert usage['total_tokens']==usage['prompt_tokens']+usage['completion_tokens']
   budget.settle(rid,usage['total_tokens']) # Full dollar reserve retained; quotes are not invoices.
   return raw
  class MeteredSession(DockerEpisode):
   def bash(self,command):
    key=budget.tool(job_id=task['id'],capability='actor_tool',request_id=f'{RUN_ID}/{task["id"]}/tool{self.calls}',request_hash=fingerprint(command))
    result=super().bash(command)
    budget.settle(key,tool_milliseconds=min(120000,math.ceil(result['elapsed_seconds']*1000)),cost_microusd=0);return result
  try:
   with MeteredSession(pool,PREP/'pilot_public'/task['id'],folder/'container') as session:
    locked=run_episode(task,session,request,folder/'episode')
   if locked['status']=='INCOMPLETE':
    (LIVE/'INCOMPLETE.json').write_text(json.dumps(locked));break
   if locked['status']=='LOCKED_UNSCORED':
    key=budget.tool(job_id=task['id'],capability='private_scoring',request_id=f'{RUN_ID}/{task["id"]}/score',request_hash=locked['output_sha256'])
    start=time.monotonic();score=score_output(pool,private[task['id']]['golden_path'],locked['output_path'],task,folder/'private_score',PREP/'upstream/evaluation.py')
    budget.settle(key,tool_milliseconds=min(120000,math.ceil((time.monotonic()-start)*1000)),cost_microusd=0)
   else:score={'verdict':'FAIL','reason':locked['reason']}
   result={'id':task['id'],'group_id':task['group_id'],**locked,'score':score}
   result_path.write_text(json.dumps(result,indent=2));scores.append(result)
   print(canonical({'event':'PILOT_TASK_LOCKED','id':task['id'],'completed':len(scores),'total':24}),flush=True)
  except BaseException as e:
   (LIVE/'Interruption.json').write_text(json.dumps({'status':'STOPPED','task_id':task['id'],'exception_type':type(e).__name__,'no_retry':True,'reserved_cost_retained':True}));raise
 (LIVE/'Pilot_State.json').write_text(json.dumps({'planned':24,'completed':len(scores),'not_completed':24-len(scores),'unstarted':sum(not (LIVE/t['id']).exists() for t in public),'model_budget':budget.snapshot(),'teacher_requests':0,'future_episodes':0},indent=2))
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('--authorization',required=True);a=p.parse_args();run(a.authorization)
