import json,hashlib
from pathlib import Path
from .state import atomic,digest
from .neutral_executor import execute
from .guard_sandbox import GuardChain
from .scorer_bridge import ScorerBridge
from .execution_errors import DeliveryFormatError,isolation_failure
class PilotRunner:
 def __init__(self,transport,queue,task_loader,image,run_dir,*,mock=False,scorer_config=None,live_permit=False):
  self.transport=transport;self.queue=queue;self.loader=task_loader;self.image=image;self.root=Path(run_dir);self.mock=mock;self.scorer_config=scorer_config;self.live=live_permit
  if len(queue)!=48:raise ValueError('PILOT48_REQUIRED')
  grouped={}
  for q in queue:grouped.setdefault(q['task_id'],[]).append(q['arm'])
  if len(grouped)!=24 or any(set(v)!={'champion','candidate'} or len(v)!=2 for v in grouped.values()):raise ValueError('PAIRED_QUEUE')
  for i in range(0,48,2):
   if queue[i]['task_id']!=queue[i+1]['task_id']:raise ValueError('INTERLEAVED_PAIRS_REQUIRED')
 def run(self,round_id,champion,candidate):
  a=self.transport.accounts;a.batch_admit('round_'+str(round_id));results=[]
  for idx,item in enumerate(self.queue):
   e=f'r{round_id}_episode_{idx:02d}';folder=self.root/e;h=champion if item['arm']=='champion' else candidate
   task=self.loader(item['task_id']);p=Path(task['input_path'])
   if hashlib.sha256(p.read_bytes()).hexdigest()!=task['input_sha']:raise RuntimeError('PUBLIC_INPUT_DRIFT')
   a.open_episode(e)
   result=None;failure_type=None;preserve=False
   try:
    guard=GuardChain(self.image,[g['source'] for g in h.get('guards',[])],p,task['public_meta'],folder/'guards') if h.get('guards') else None
    scorer=ScorerBridge(folder/'scoring',mock=self.mock,mock_label=task.get('mock_label','PASS'),trusted_config=self.scorer_config,task_id=item['task_id'],image=self.image,live_permit=self.live)
    result=execute(h['topology'],self.transport,e,task['public_meta'],p,self.image,folder,guard,scorer,h.get('handoff'))
   except DeliveryFormatError as exc:
    # Defensive boundary: this type can only originate after settled Actor delivery.
    result={'state':'EXECUTION_FAILURE','official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED','delivery_error':exc.code}
   except BaseException as exc:
    failure_type=type(exc).__name__;preserve=isolation_failure(exc) or failure_type=='SendUnknown' or not isinstance(exc,Exception)
    if not a.stage.reload()['stopped']:a.stage.stop('ISOLATION_FAILURE' if isolation_failure(exc) else failure_type)
    atomic(folder/'Failure.json',{'type':failure_type,'isolation_failure':isolation_failure(exc)});raise
   finally:
    closure=a.finalize_episode(e,result['state'] if result is not None else (failure_type or 'INTERRUPTED'),preserve_for_safety=preserve)
    atomic(folder/'Envelope_Closure.json',closure)
    if result is not None:
     if not closure['closed']:
      if not a.stage.reload()['stopped']:a.stage.stop('TERMINAL_EPISODE_UNRESOLVED')
      raise RuntimeError('TERMINAL_EPISODE_UNRESOLVED')
     result['envelope_closure']=closure;atomic(folder/'Episode_Result.json',result)
   row={'task_id':item['task_id'],'arm':item['arm'],'result':result,'cost':a.totals(e)['cost']};results.append(row);atomic(self.root/f'Pilot_Round_{round_id}.json',results)
   if result['official_outcome']=='UNVERIFIED' or result['state']=='INCOMPLETE':
    a.stage.stop('PILOT_INCOMPLETE');return {'complete':False,'planned_episodes':48,'completed_episodes':len(results),'results':results}
  a.batch_close();p0=sum(x['arm']=='champion' and x['result']['official_outcome']=='PASS' for x in results);p1=sum(x['arm']=='candidate' and x['result']['official_outcome']=='PASS' for x in results);both=0
  for i in range(0,48,2):both+=all(x['result']['official_outcome']=='PASS' for x in results[i:i+2])
  return {'complete':True,'planned_episodes':48,'completed_episodes':len(results),'p0':p0,'p1':p1,'r':both,'c0':sum(x['cost'] for x in results if x['arm']=='champion'),'c1':sum(x['cost'] for x in results if x['arm']=='candidate'),'results':results}
