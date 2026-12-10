import json,hashlib,time
from pathlib import Path
from .projection import decode,project,ProjectionError
from .execution_errors import DeliveryFormatError
from .operator_schema import validate_topology,project_handoff,default_handoff
from .execution_session import Session
from .state import atomic,digest
TOOLS=[{'type':'function','function':{'name':name,'description':desc,'parameters':{'type':'object','additionalProperties':False,'required':[field],'properties':{field:{'type':'string'}}}}} for name,desc,field in [('bash','Run a shell command in the isolated workspace.','command'),('finish','Submit /workspace/output.xlsx once.','output_path')]]
class Actor:
 def __init__(self,transport,episode,public):self.transport=transport;self.episode=episode;self.public=public;self.messages=[];self.index=0
 def call(self,mode,feedback=None,max_bash_calls=None):
  a=self.transport.accounts;t=a.totals(self.episode);output=min(8192,32000-t['outputs'])
  if output<=0:raise ValueError('OUTPUT_BUDGET')
  if not self.messages:self.messages=[{'role':'system','content':'Solve the public workbook task using Bash/Python. The input is /public/input.xlsx. Submit /workspace/output.xlsx. No official grading feedback is available.'},{'role':'user','content':json.dumps(self.public,ensure_ascii=False)}]
  if feedback is not None:self.messages.append({'role':'user','content':json.dumps(feedback,ensure_ascii=False)})
  context=list(self.messages)
  if mode in ('compiled','probe'):context+=[{'role':'user','content':'Call the provided bash tool exactly once, with a command string containing the complete shell command. Prose or Markdown is not a tool submission. '+('This is a read-only probe; do not create workspace outputs.' if mode=='probe' else 'Generate the declared output workbook anew.')}]
  body={'model':'deepseek-flash','thinking':{'type':'disabled'},'temperature':0,'max_tokens':output,'stream':False,'messages':context,'tools':TOOLS if mode=='direct' else TOOLS[:1],'tool_choice':'auto'}
  q=self.episode+'_request_'+str(self.index);self.index+=1
  # ModelTransport must have a complete accepted response and reconcile usage first.
  # Its errors remain outside the delivery parser and cannot be locally downgraded.
  message=self.transport.request('actor',self.episode,q,body)
  try:
   if not isinstance(message,dict):raise DeliveryFormatError()
   calls=message.get('tool_calls');out=[];normalized=[]
   if not isinstance(calls,list) or not 1<=len(calls)<=(8 if mode=='direct' else 1):raise DeliveryFormatError()
   ids=set()
   for c in calls:
    if not isinstance(c,dict) or c.get('type')!='function' or not isinstance(c.get('id'),str) or not c['id'] or c['id'] in ids:raise DeliveryFormatError()
    ids.add(c['id']);f=c.get('function')
    if not isinstance(f,dict) or not isinstance(f.get('arguments'),str):raise DeliveryFormatError()
    args=decode(f['arguments']);name=f.get('name')
    if not isinstance(name,str):raise DeliveryFormatError()
    key={'bash':'command','finish':'output_path'}.get(name)
    if mode!='direct' and name!='bash':raise DeliveryFormatError()
    if not key or not isinstance(args,dict) or set(args)!={key} or not isinstance(args[key],str):raise DeliveryFormatError()
    if name=='finish' and args[key]!='/workspace/output.xlsx':raise DeliveryFormatError()
    out.append({'id':c['id'],'name':name,'value':args[key]})
    normalized.append({'id':c['id'],'type':'function','function':{'name':name,'arguments':f['arguments']}})
   if sum(c['name']=='finish' for c in out)>1:raise DeliveryFormatError()
   if max_bash_calls is not None and sum(c['name']=='bash' for c in out)>max_bash_calls:raise DeliveryFormatError()
  except ProjectionError:raise DeliveryFormatError('INVALID_JSON') from None
  # Malformed assistant messages never enter subsequent request history.
  self.messages.append({'role':'assistant','content':None,'tool_calls':normalized})
  if mode in ('compiled','probe'):return {'script':out[0]['value'],'call_id':out[0]['id']}
  return {'calls':out}
 def tool_feedback(self,call_id,receipt):
  self.messages.append({'role':'tool','tool_call_id':call_id,'content':json.dumps({k:receipt[k] for k in ('exit_code','terminal','stdout','stderr','status') if k in receipt},ensure_ascii=False)})
def _execute(config,transport,episode,public,input_path,image,folder,guards,scorer,handoff=None,session_options=None):
 validate_topology(config)
 if set(public)-{'public_instruction','public_input_roles','public_output_contract'}:raise ValueError('PUBLIC_META_SCHEMA')
 a=transport.accounts;actor=Actor(transport,episode,public);events=[];mode=config['mode'];limit=config['max_script_turns'];repairs=0;calls=0;fallback=False;guard_calls=0;score_called=False;feedback=None
 last_failure=None;last_public_feedback='';last_guard_feedback=None;last_script='';last_artifacts=[]
 folder=Path(folder);folder.mkdir(parents=True,exist_ok=True)
 result={'state':'INCOMPLETE','official_outcome':'UNVERIFIED'}
 with Session(image,input_path,folder/'snapshots',**(session_options or {})) as session:
  session.deadline=time.monotonic()+max(0,a.stage.remaining(episode))
  if config['max_probe_turns'] and mode=='compiled':
   try:action=actor.call('probe',max_bash_calls=1)
   except DeliveryFormatError as exc:
    # The single probe opportunity is consumed; no extra probe is dispatched.
    feedback=exc.feedback();events.append({'event':'DELIVERY_FORMAT_ERROR','phase':'probe','action':'PROBE_OPPORTUNITY_CONSUMED','code':exc.code})
   except ValueError as exc:
    if str(exc) in ('EPISODE_RESERVATION_LIMIT','OUTPUT_BUDGET','SEND_WINDOW_640','SEND_WINDOW_OR_STOP'):
     return {'state':'EXECUTION_FAILURE','official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED','events':events}
    raise
   else:
    receipt=session.probe(action['script']);actor.tool_feedback(action['call_id'],receipt);events.append({'event':'PROBE','exit_code':receipt['exit_code']})
    if receipt.get('terminal'):
     session.recovery();return {'state':'INCOMPLETE','official_outcome':'UNVERIFIED','events':events,'recovery_dispatches':1}
    feedback=receipt
  while a.stage.remaining(episode)>=640:
   failure=None;snapshot=None;stage_exhausted=calls>=limit or (mode=='compiled' and calls>0 and repairs>config['max_repairs'])
   if stage_exhausted:failure='STAGE_EXHAUSTED'
   else:
    try:action=actor.call(mode,feedback,max_bash_calls=min(limit-calls,32-session.calls))
    except DeliveryFormatError as exc:
     calls+=1;failure='DELIVERY_FORMAT_ERROR';feedback=exc.feedback();last_public_feedback='Actor tool submission did not satisfy the declared format.'
     events.append({'event':failure,'action':'COUNTED_STAGE_ATTEMPT','code':exc.code})
    except ValueError as exc:
     if str(exc) in ('EPISODE_RESERVATION_LIMIT','OUTPUT_BUDGET','SEND_WINDOW_640','SEND_WINDOW_OR_STOP'):
      result={'state':'EXECUTION_FAILURE','official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED'};break
     raise
    if failure is None:
     feedback=None
     if mode=='compiled':
      last_script=action['script'];session.clear_output();calls+=1;receipt=session.bash(last_script);actor.tool_feedback(action['call_id'],receipt)
      if receipt.get('terminal'):
       session.recovery();result={'state':'INCOMPLETE','official_outcome':'UNVERIFIED','recovery_dispatches':1};break
      if receipt['exit_code']!=0:failure='WORKLOAD_ERROR';feedback=receipt;last_public_feedback=receipt.get('stderr','') or receipt.get('stdout','') or 'Workload exited unsuccessfully.'
      else:
       try:snapshot=session.snapshot()
       except FileNotFoundError:failure='NO_OUTPUT'
     else:
      tools=action['calls'];bash_calls=[c for c in tools if c['name']=='bash']
      if bash_calls:last_script='\n'.join(c['value'] for c in bash_calls)
      if len(bash_calls)>min(limit-calls,32-session.calls):raise ValueError('STAGE_BASH_LIMIT')
      failed=False
      for c in bash_calls:
       calls+=1;receipt=session.bash(c['value']);actor.tool_feedback(c['id'],receipt)
       if receipt.get('terminal'):
        session.recovery();return {'state':'INCOMPLETE','official_outcome':'UNVERIFIED','recovery_dispatches':1,'events':events}
       if receipt['exit_code']!=0:failed=True;last_public_feedback=receipt.get('stderr','') or receipt.get('stdout','') or 'Workload exited unsuccessfully.'
      for c in tools:
       if c['name']=='finish':
        if failed:actor.tool_feedback(c['id'],{'status':'CANCELLED_BASH_FAILED'})
        else:
         try:snapshot=session.snapshot();actor.tool_feedback(c['id'],{'status':'SNAPSHOT_READY'})
         except FileNotFoundError:failure='NO_OUTPUT';actor.tool_feedback(c['id'],{'status':'NO_OUTPUT'})
      if failed:failure='WORKLOAD_ERROR'
      if not snapshot and not failure:continue
   if snapshot:
    last_artifacts=[{'role':'candidate','filename':'output.xlsx','sha256':snapshot['candidate_sha']}]
    if guards:
     verdict=guards.run_with_budget(snapshot,12-guard_calls,remaining_seconds=a.stage.remaining(episode));guard_calls+=verdict['new_guard_calls']
    else:verdict={'status':'PASS'}
    if verdict['status'] not in ('PASS','REJECT'):
     result={'state':'GUARD_EXECUTION_FAILURE','official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED'};break
    if verdict['status']=='PASS':
     if score_called:raise RuntimeError('SCORE_ONCE')
     if a.stage.remaining(episode)<10:
      result={'state':'BUDGET_EXHAUSTED','official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED'};break
     score_called=True;approved={**snapshot,'guard_passed':True,'episode':episode};label=scorer.score(approved,remaining_seconds=a.stage.remaining(episode))
     result={'state':'COMPLETED','official_outcome':label['label'],'candidate_sha':snapshot['candidate_sha'],'scorer_receipt':label};break
    failure='GUARD_REJECT'
    last_guard_feedback=verdict.get('public_feedback','Guard rejected the public candidate.');last_public_feedback=last_guard_feedback
   if failure=='NO_OUTPUT':last_public_feedback='Declared output.xlsx is missing.'
   if failure!='STAGE_EXHAUSTED':last_failure=failure
   trigger=last_failure or failure
   global_ok=a.stage.remaining(episode)>=640 and a.totals(episode)['requests']<32
   repair=global_ok and calls<limit and (mode=='direct' or repairs<config['max_repairs'])
   if failure!='STAGE_EXHAUSTED' and repair:
    repairs+=1;feedback=feedback or default_handoff(trigger,last_public_feedback);events.append({'event':failure,'action':'REPAIR'});continue
   if global_ok and config['enable_fallback'] and not fallback and (trigger in config['fallback_on'] or 'STAGE_EXHAUSTED'in config['fallback_on']):
    events.append({'event':trigger,'stage_event':'STAGE_EXHAUSTED','action':'FALLBACK'});fallback=True;mode=config['fallback_mode'];limit=config['max_fallback_turns'];calls=0;repairs=0
    if config['reset_workspace_on_fallback']:
     if session.exec(['bash','-lc','find /workspace -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +']).returncode:raise RuntimeError('WORKSPACE_RESET')
    feedback=project_handoff(handoff,trigger,last_public_feedback,script=last_script,guard_feedback=last_guard_feedback,artifacts=last_artifacts,reset=config['reset_workspace_on_fallback']) if handoff else default_handoff(trigger,last_public_feedback)
    # Default does not proactively attach prior scripts/history to new stage.
    actor.messages=[];continue
   result={'state':'EXECUTION_FAILURE' if trigger=='DELIVERY_FORMAT_ERROR' else ('GUARD_BLOCKED' if failure=='GUARD_REJECT' else 'FAILED'),'official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED'};break
  else:result={'state':'BUDGET_EXHAUSTED','official_outcome':'NOT_SCORED','scoring_status':'NOT_SCORED'}
 result.update(events=events,usage=a.totals(episode),guard_calls=guard_calls,workload_tool_dispatches=session.calls)
 atomic(folder/'Episode_Result.json',result);return result


def execute(config,transport,episode,public,input_path,image,folder,guards,scorer,handoff=None,session_options=None):
 # Return only after Session.__exit__ has confirmed its cleanup; early terminal paths
 # also receive a durable receipt. Exceptions, especially isolation failures, escape.
 result=_execute(config,transport,episode,public,input_path,image,folder,guards,scorer,handoff,session_options)
 result.setdefault('usage',transport.accounts.totals(episode));result['isolation_confirmed']=True
 atomic(Path(folder)/'Episode_Result.json',result)
 return result
