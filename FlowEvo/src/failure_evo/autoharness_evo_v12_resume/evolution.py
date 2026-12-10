import json
from pathlib import Path
from .teacher_decode import decode_candidates,OUTPUT_INSTRUCTION
from .state import atomic
from .offline_gate import effective

def promote(p0,p1,r,c0,c1,complete=True):
 if not complete:return False
 if p0==0:return p1>=1
 delta=p1-p0
 return (delta>=2 and 5*r>=4*p0) or (delta==1 and 10*r>=9*p0) or (delta==0 and 10*r>=9*p0 and 100*c1<=85*c0)
class Evolution:
 def __init__(self,transport,gate,pilot,packets,h0,folder,imported=None):self.transport=transport;self.gate=gate;self.pilot=pilot;self.packets=packets;self.h0=h0;self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True);self.last_aggregate=None;self.imported=imported
 def propose(self,round_id,champion,revision=False,feedback=None):
  if round_id==1 and not revision and self.imported:
   atomic(self.folder/'Round1_Receipt_Import.json',self.imported.receipt)
   candidates=self.imported.proposals();atomic(self.folder/'teacher_r1_initial_decoded.json',{'candidates':candidates});atomic(self.folder/'teacher_r1_initial_decode_audit.json',self.imported.decode_audit);return candidates
  body=json.loads(json.dumps(self.packets[round_id-1]['body']));content=json.loads(body['messages'][1]['content']);content['parent_harness_sha']=effective(champion);content['current_harness']=champion
  content['evolution_round']=round_id
  content['return_contract']={'candidates':'array, at most one ranked candidate object' if revision else 'array, at most two ranked candidate objects','synthetic_tests':'each has python string runnable in an isolated synthetic container; tests never access real task data'}
  body['messages'][0]['content']+='\n'+OUTPUT_INSTRUCTION
  if feedback is not None:content['offline_feedback']=feedback
  if self.last_aggregate is not None:content['previous_pilot_aggregate']=self.last_aggregate
  body['messages'][1]['content']=json.dumps(content,ensure_ascii=False,sort_keys=True)
  from .state import canonical
  while len(canonical(body).encode())+4096>100000 and content.get('examples'):
   content['examples'].pop();body['messages'][1]['content']=json.dumps(content,ensure_ascii=False,sort_keys=True)
  from .state import digest
  q=f'teacher_r{round_id}_'+('revision' if revision else 'initial');atomic(self.folder/(q+'_wire.json'),{'body':body,'wire_sha':digest(body)})
  message=self.transport.request('teacher','teacher',q,body);candidates,audit=decode_candidates(message.get('content',''),revision=revision)
  atomic(self.folder/(q+'_decode_audit.json'),audit);atomic(self.folder/(q+'_decoded.json'),{'candidates':candidates});return candidates
 def evaluate_unique(self,champion,proposals,seen,imported=False):
  results=[]
  for candidate in sorted(proposals,key=lambda c:c.get('rank') if type(c.get('rank'))==int else 99):
   result=self.imported.evaluate(self.gate,champion,candidate) if imported else self.gate.evaluate(champion,candidate)
   if result['offline_pass']:
    sha=result['effective_config_sha']
    if sha in seen:result=dict(result,offline_pass=False,error_code='DUPLICATE_EFFECTIVE_CONFIG')
    else:seen.add(sha)
   results.append(result)
  return results
 def freeze_result(self,champion,log,stop,interrupted=False):
  accounts=self.transport.accounts
  costs={role:sum(r.get('usage_upper',{}).get('cost_upper_microusd',0) for r in accounts.requests(role).values()) for role in ('teacher','actor')}
  prior=self.imported.acquisition_cost if self.imported else 0
  held={role:sum(r['cost_upper_microusd'] for r in accounts.requests(role).values() if r['status'] not in ('settled','not_sent')) for role in ('teacher','actor')}
  atomic(self.folder/'Cost_Summary.json',{'historical_round1_acquisition_microusd':prior,'new_teacher_settled_microusd':costs['teacher'],'new_actor_settled_microusd':costs['actor'],'new_unresolved_reserved_microusd':held,'research_total_settled_microusd':prior+sum(costs.values()),'historical_cost_debited_to_new_ledger':False,'new_requests_are_mock':accounts.stage.data['mock']})
  frozen={'harness':champion,'effective_config_sha':effective(champion),'h0_sha':effective(self.h0),'no_effective_evolution':effective(champion)==effective(self.h0),'stop_reason':stop,'rounds_attempted':len(log),'rounds_completed':sum('promoted' in r for r in log),'interrupted':interrupted,'status':'NO_EFFECTIVE_EVOLUTION' if effective(champion)==effective(self.h0) else ('STOPPED_AWAIT_REVIEW' if interrupted else 'PHASE1_COMPLETE_AWAIT_PHASE2')};atomic(self.folder/'H_auto.json',frozen);return frozen
 def run(self):
  log=[];champion=self.h0;no_promotion=0;stop='MAX_THREE_ROUNDS';seen={effective(self.h0)}
  if (self.folder/'Evolution_Log.json').exists():raise RuntimeError('EXISTING_EVOLUTION_REQUIRES_RECEIPT_RECOVERY_NOT_RESTART')
  for round_id in range(1,4):
   try:self.transport.accounts.check_batch_admission()
   except ValueError as e:
    if str(e) in ('BATCH_BALANCE','BATCH_WINDOW'):stop=str(e);break
    raise
   imported=bool(round_id==1 and self.imported)
   record={'round':round_id,'champion_before':effective(champion),'revision_calls':0,'candidates':[],'initial_proposal_source':'IMPORTED_PAID_RECEIPT' if imported else 'NEW_TEACHER_REQUEST'}
   try:
    proposals=self.propose(round_id,champion)
    evaluated=self.evaluate_unique(champion,proposals,seen,imported=imported);record['candidates']+=evaluated
    eligible=[c for c in evaluated if c['offline_pass']]
    if not eligible:
     record['revision_calls']=1
     feedback={'candidate':sorted(proposals,key=lambda c:c.get('rank',99))[0],'machine_errors':[{'rank':c['rank'],'error_code':c.get('error_code')} for c in evaluated]}
     proposals=self.propose(round_id,champion,True,feedback)
     evaluated=self.evaluate_unique(champion,proposals,seen);record['candidates']+=evaluated;eligible=[c for c in evaluated if c['offline_pass']]
    promoted=False
    if eligible:
     selected=sorted(eligible,key=lambda c:(c['rank'],c['effective_config_sha']))[0];record['selected']=selected['effective_config_sha']
     try:aggregate=self.pilot.run(round_id,champion,selected['harness'])
     except ValueError as e:
      if str(e) in ('BATCH_BALANCE','BATCH_WINDOW'):stop=str(e);record['stop']=stop;log.append(record);atomic(self.folder/'Evolution_Log.json',log);break
      raise
     record['aggregate']={k:v for k,v in aggregate.items() if k!='results'};self.last_aggregate=record['aggregate']
     if not aggregate['complete']:stop='PILOT_INCOMPLETE';record['stop']=stop;log.append(record);atomic(self.folder/'Evolution_Log.json',log);break
     promoted=promote(**{k:aggregate[k] for k in ('p0','p1','r','c0','c1','complete')})
     if promoted:champion=selected['harness']
    no_promotion=0 if promoted else no_promotion+1;record.update(promoted=promoted,champion_after=effective(champion),no_promotion_streak=no_promotion);log.append(record);atomic(self.folder/'Evolution_Log.json',log)
    if no_promotion>=2:stop='TWO_ROUNDS_NO_PROMOTION';break
   except BaseException as e:
    self.transport.accounts.stage.stop(type(e).__name__);record['safety_stop']=type(e).__name__;log.append(record);atomic(self.folder/'Evolution_Log.json',log);self.freeze_result(champion,log,type(e).__name__,True);raise
  return self.freeze_result(champion,log,stop)
