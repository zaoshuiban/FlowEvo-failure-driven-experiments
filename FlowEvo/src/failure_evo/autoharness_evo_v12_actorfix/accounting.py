from pathlib import Path
from .state import lock,atomic
from .safety_runtime.spreadsheet_budget_v2 import UsageUpperBudget
CAP=98400
TEACHER_CAP=2034228
TEACHER_CALLS=5
ACTOR_CAP=9837251
class Accounts:
 def __init__(self,folder,stage):
  self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True);self.stage=stage;self.outer=self.folder/'phase.lock';d=stage.reload();self.books={}
  for role,cap,calls,rates in [('teacher',TEACHER_CAP,TEACHER_CALLS,[1320000,3960000]),('actor',ACTOR_CAP,4608,[300000,1200000])]:
   # Both legacy journals open at the single already-persisted stage epoch.
   b=UsageUpperBudget(self.folder/('phase1_'+role+'_ledger.jsonl'),run_id='phase1_'+role,protocol_hash=d['freeze_sha'],max_calls=calls,max_tokens=33408000,max_tools=4608,max_cost_microusd=cap,token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,max_tool_milliseconds=158400000,tool_milliseconds_upper=110000,wall_seconds=d['deadline']-d['start'],clock=lambda:d['start'],model_rates={role:rates})
   b.clock=stage.clock;self.books[role]=b
 def requests(self,role):
  b=self.books[role]
  with b._locked() as rows:return b._state(rows)[0]
 @staticmethod
 def cost(r):return 0 if r['status']=='not_sent' else r.get('usage_upper',{}).get('cost_upper_microusd',r['cost_upper_microusd'])
 def used(self,e):return sum(self.cost(r) for r in self.requests('actor').values() if r['job_id']==e)
 def occupied(self):
  d=self.stage.reload();total=sum(self.cost(r) for r in self.requests('actor').values())
  for e,v in d['episodes'].items():
   used=self.used(e)
   if used>CAP:raise RuntimeError('ENVELOPE_OVERFLOW')
   if v['state']=='ACTIVE':total+=CAP-used
  return total
 def check_batch_admission(self):
  d=self.stage.reload()
  if d['stopped'] or d['batch'] is not None:raise ValueError('STAGE_BUSY_OR_STOPPED')
  if ACTOR_CAP-self.occupied()<48*CAP:raise ValueError('BATCH_BALANCE')
  if self.stage.remaining()<48*640:raise ValueError('BATCH_WINDOW')
 def batch_admit(self,batch):
  with lock(self.outer):
   self.check_batch_admission()
   d=self.stage.reload();d['batch']=batch;atomic(self.stage.path,d)
 def batch_close(self):
  with lock(self.outer):
   d=self.stage.reload()
   if any(e['state']=='ACTIVE' for e in d['episodes'].values()):raise ValueError('ACTIVE_EPISODE')
   d['batch']=None;atomic(self.stage.path,d)
 def open_episode(self,e):
  with lock(self.outer):
   d=self.stage.reload()
   if e in d['episodes'] or not d['batch'] or d['stopped'] or ACTOR_CAP-self.occupied()<CAP or self.stage.remaining()<640:raise ValueError('EPISODE_ADMISSION')
   d=self.stage.reload();d['episodes'][e]={'state':'ACTIVE','start':self.stage.clock(),'deadline':min(self.stage.clock()+1800,d['deadline'])};atomic(self.stage.path,d)
 def finalize_episode(self,e,terminal_reason='TERMINAL',preserve_for_safety=False):
  with lock(self.outer):
   requests=self.requests('actor');pending=[r for r in requests.values() if r['job_id']==e and r['status'] not in ('settled','not_sent')]
   d=self.stage.reload();episode=d['episodes'][e]
   if episode['state']=='CLOSED':return dict(episode.get('closure',{}),closed=True,already_closed=True)
   used=sum(self.cost(r) for r in requests.values() if r['job_id']==e)
   if used>CAP:raise RuntimeError('ENVELOPE_OVERFLOW')
   if preserve_for_safety or pending:
    reason='SAFETY_HOLD' if preserve_for_safety else 'UNRESOLVED_REQUEST'
    episode['closure_hold_reason']=reason;atomic(self.stage.path,d)
    return {'closed':False,'hold_reason':reason,'pending_requests':len(pending),'unused_envelope_microusd':CAP-used}
   receipt={'closed':True,'terminal_reason':terminal_reason,'settled_request_cost_microusd':used,'released_unused_envelope_microusd':CAP-used,'closed_at':self.stage.clock()}
   episode['state']='CLOSED';episode['closure']=receipt;atomic(self.stage.path,d);return receipt
 def close_episode(self,e):
  receipt=self.finalize_episode(e)
  if not receipt['closed']:raise ValueError('UNRESOLVED_REQUEST')
  return receipt
 def budget_snapshot(self):
  with lock(self.outer):
   return summarize_budget({role:self.requests(role) for role in ('teacher','actor')},self.stage.reload()['episodes'],{'teacher':TEACHER_CAP,'actor':ACTOR_CAP})
 def totals(self,e):
  rows=[r for r in self.requests('actor').values() if r['job_id']==e and r['status']!='not_sent']
  return {'requests':len(rows),'inputs':sum(r.get('usage_upper',{}).get('input_tokens',r['input_upper']) for r in rows),'outputs':sum(r.get('usage_upper',{}).get('output_tokens',r['output_upper']) for r in rows),'cost':sum(self.cost(r) for r in rows)}
 def reserve(self,role,e,q,inp,out,wire_sha,policy):
  with lock(self.outer):
   d=self.stage.reload()
   if d['stopped'] or self.stage.remaining(e if role=='actor' else None)<640:raise ValueError('SEND_WINDOW_OR_STOP')
   if any(r['status']=='unknown' for role_ in self.books for r in self.requests(role_).values()):raise ValueError('SEND_UNKNOWN_STOP')
   if q in self.requests(role):raise ValueError('REQUEST_ALREADY_EXISTS_NO_RESEND')
   if role=='actor':
    t=self.totals(e);cost=(inp*300000+out*1200000+999999)//1000000
    if d['episodes'][e]['state']!='ACTIVE' or t['requests']>=32 or t['inputs']+inp>200000 or t['outputs']+out>32000 or out>8192 or self.used(e)+cost>CAP:raise ValueError('EPISODE_RESERVATION_LIMIT')
   elif inp>100000 or out>32768:raise ValueError('TEACHER_TOKENS')
   self.books[role].reserve_network(inp,out,job_id=e,capability=role,request_id=q,request_hash=wire_sha,policy=policy,wire_hash=wire_sha)
 def reconcile(self,role,q,usage,response_sha):
  with lock(self.outer):self.books[role].reconcile_usage(q,usage,response_sha256=response_sha)
class TransportBudget:
 def __init__(self,accounts,role,episode):self.a=accounts;self.role=role;self.episode=episode;self.book=accounts.books[role]
 @property
 def remaining_seconds(self):return max(0,self.a.stage.remaining(self.episode if self.role=='actor' else None))
 def mark_network_send(self,key):
  if self.a.stage.reload()['stopped'] or self.remaining_seconds<640:
   self.book.mark_not_sent(key,'SEND_BOUNDARY_WINDOW',retry_allowed=False)
   raise ValueError('SEND_BOUNDARY_WINDOW')
  self.book.mark_network_send(key)
 def __getattr__(self,key):return getattr(self.book,key)


def summarize_budget(books,episodes,caps):
 settled={role:sum(r.get('usage_upper',{}).get('cost_upper_microusd',0) for r in books[role].values()) for role in books}
 request_holds={role:sum(r['cost_upper_microusd'] for r in books[role].values() if r['status'] not in ('settled','not_sent')) for role in books}
 active=[]
 for e,state in sorted(episodes.items()):
  if state['state']!='ACTIVE':continue
  used=sum(Accounts.cost(r) for r in books['actor'].values() if r['job_id']==e)
  if used>CAP:raise RuntimeError('ENVELOPE_OVERFLOW')
  active.append({'episode':e,'full_envelope_microusd':CAP,'request_occupied_microusd':used,'additional_unused_envelope_microusd':CAP-used,'hold_reason':state.get('closure_hold_reason','ACTIVE')})
 unused=sum(x['additional_unused_envelope_microusd'] for x in active)
 occupied={role:sum(Accounts.cost(r) for r in books[role].values()) for role in books};occupied['actor']+=unused
 return {'settled_microusd':settled,'request_unresolved_reserved_microusd':request_holds,'active_episode_count':len(active),'active_episode_full_envelopes_microusd':len(active)*CAP,'active_episode_additional_unused_microusd':unused,'active_episodes':active,'occupied_microusd':occupied,'available_microusd':{role:caps[role]-occupied[role] for role in books},'no_double_count_rule':'occupied = all request occupied cost + active additional unused; never add full envelopes to request cost again'}
