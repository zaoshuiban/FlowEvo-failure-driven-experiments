"""Shared v2: native tools, bounded intact history, objective state, exit artifacts.
No model call occurs here. No legacy frozen source or score is changed.
"""
import json,subprocess,time,tarfile,os,hashlib,copy
from pathlib import Path
from .spreadsheet_domain import DockerEpisode,canonical,digest,EpisodeLimit
from .runtime import BudgetExhausted
VERSION='wf-sb-common-v2.2'
SYSTEM='''Solve the public spreadsheet task using the registered tools. Ordinary reasoning,
Bash/Python, openpyxl, pandas, NumPy and LibreOffice are available. Network is
disabled. Copy public /input files into /workspace to edit them. Use bash for
complete multiline scripts or any necessary inspection, execution and repair.
Check helper assumptions and finish all remaining task requirements after its
return. No private scoring feedback is available. Use the finish tool only after
a valid completed workbook has been saved in /workspace. Text alone does not
submit a workbook. Use native tool_calls, not textual JSON, DSML or XML tags.
Tool errors and format corrections consume the same budget: 32 requests,
128 tool calls, 200000 input tokens, 32000 output tokens, 1200 seconds.
The host state lists only files and budget progress; it does not judge correctness.'''
TOOLS=[{'type':'function','function':{'name':name,'description':description,'parameters':{'type':'object','properties':{field:{'type':'string'}},'required':[field],'additionalProperties':False}}} for name,field,description in [('bash','command','Execute a complete Bash command, multiline Python script or installed general tool in /workspace.'),('finish','output_path','Submit an existing completed .xlsx workbook inside /workspace for final scoring.')]]
def strict_json(text):
 def pairs(items):
  d={}
  for k,v in items:
   if k in d:raise ValueError('DUPLICATE_KEY')
   d[k]=v
  return d
 return json.loads(text,object_pairs_hook=pairs)
def parse_calls(raw):
 choice=raw['choices'][0]
 if choice.get('finish_reason') not in ('tool_calls','stop'):raise ValueError('INCOMPLETE_DELIVERY')
 m=choice['message'];calls=m.get('tool_calls')
 if not isinstance(calls,list) or not calls or len(calls)>8:raise ValueError('NATIVE_TOOL_CALL_REQUIRED')
 result=[];seen=set()
 for c in calls:
  if c.get('type')!='function' or not isinstance(c.get('id'),str) or not c['id'] or c['id'] in seen:raise ValueError('CALL_ID_INVALID')
  seen.add(c['id']);f=c['function'];name=f['name'];args=strict_json(f['arguments']);field={'bash':'command','finish':'output_path'}.get(name)
  if not field or not isinstance(args,dict) or set(args)!={field} or not isinstance(args[field],str) or not args[field].strip():raise ValueError('TOOL_ARGUMENT_INVALID')
  if name=='finish':
   p=Path(args[field])
   if not p.is_absolute() or not p.is_relative_to('/workspace') or '..' in p.parts or p.suffix!='.xlsx':raise ValueError('OUTPUT_PATH_INVALID')
  result.append((c['id'],name,args[field]))
 if any(c[1]=='finish' for c in result) and len(result)!=1:raise ValueError('FINISH_MUST_BE_ONLY_CALL')
 return {'role':'assistant','content':m.get('content'),'tool_calls':calls},result

def fold_result(content):
 data=json.loads(content)
 # Never infer saved files, mathematical correctness or a successful submission.
 keys=('status','exit_code','stdout_bytes','stderr_bytes','stdout_lines','stderr_lines','terminal','system_notice')
 summary={k:data[k] for k in keys if k in data}
 summary['old_output_omitted']=True
 return canonical(summary)

def build_request(public,blocks,state,*,used_requests=0,remaining_input=200000,remaining_output=32000,correction=None):
 if set(public)-{'id','instruction','instruction_type','answer_position','group_id','input_sha256'}:raise ValueError('PRIVATE_FIELDS')
 task={k:public[k] for k in ('instruction','instruction_type','answer_position')};task['input_path']='/input/input.xlsx'
 selected=copy.deepcopy(blocks[-20:])
 for block in selected[:-4]:
  for m in block:
   if m['role']=='tool':m['content']=fold_result(m['content'])
 fixed=[{'role':'system','content':SYSTEM},{'role':'user','content':canonical(task)}]
 progress={'requests_used':used_requests,'requests_limit':32,'workspace':state}
 if used_requests>=8:progress['reminder']=f'{used_requests}/32 requests used. Check progress; call finish once the output workbook is verified.'
 tail=[{'role':'user','content':'[Workspace State] '+canonical(progress)}]
 if correction:tail.append({'role':'user','content':correction})
 while True:
  wire=dict(model='deepseek-flash',thinking={'type':'disabled'},temperature=0,max_tokens=min(8192,remaining_output),stream=False,tools=TOOLS,tool_choice='auto',messages=fixed+[m for block in selected for m in block]+tail)
  upper=len(canonical(wire).encode())+256
  if upper<=min(remaining_input,96000):break
  if not selected:raise EpisodeLimit('INPUT_BUDGET')
  selected.pop(0)
 if wire['max_tokens']<=0:raise EpisodeLimit('OUTPUT_BUDGET')
 return wire,{'input_token_upper':upper,'history_blocks':len(selected),'history_messages':sum(map(len,selected)),'estimator':'UTF8_BYTES_PLUS_256_UPPER','wire_input_cap':95744,'full_recent_output_blocks':min(4,len(selected))}

class LoopMonitor:
 def __init__(self):self.last=None;self.count=0;self.blocked=0
 def before(self,command,workspace):
  if workspace.get('status')!='COMPLETE':self.last=None;self.count=0;self.blocked=0;return None
  if self.last and (command.encode('utf-8')!=self.last[0] or workspace['fingerprint']!=self.last[2]):
   self.last=None;self.count=0;self.blocked=0
  if self.last and self.count>=2:
   self.blocked+=1
   return f'[Loop Blocked: Identical command repeated {2+self.blocked} times with no semantic progress. You MUST inspect a different aspect, rewrite your script, or call finish.]'
  return None
 def observe(self,command,result,workspace):
  if workspace.get('status')!='COMPLETE':self.last=None;self.count=0;self.blocked=0;return None
  result_hash=hashlib.sha256(canonical({k:result.get(k) for k in ('status','exit_code','stdout_sha256','stderr_sha256')}).encode()).hexdigest()
  signature=(command.encode('utf-8'),result_hash,workspace['fingerprint'])
  self.count=self.count+1 if signature==self.last else 1;self.last=signature;self.blocked=0
  if self.count==2:return '[Loop Warning: Identical command produced identical result twice. Change logic/method or call finish; a 3rd identical repeat will be blocked.]'
  return None

class PreservingEpisode(DockerEpisode):
 def workspace_state(self):
  source=Path(__file__).with_name('spreadsheet_semantic_v22.py').read_text()
  try:
   p=subprocess.run(['docker','exec',self.name,'python','-c',source],capture_output=True,timeout=5)
   return json.loads(p.stdout) if p.returncode==0 else {'status':'UNAVAILABLE'}
  except Exception:return {'status':'UNAVAILABLE'}
 def preserve(self):
  if getattr(self,'preserved',False):return
  self.preserved=True;receipt={'purpose':'DIAGNOSTIC_ONLY_NOT_FINISH','status':'UNAVAILABLE'}
  try:
   # Stop all unprivileged workload processes, retaining tmpfs for a privileged
   # host-controlled read-only exporter. No extra privileges given to Actor.
   stop="import os,signal; [(os.kill(int(p),signal.SIGSTOP)) for p in os.listdir('/proc') if p.isdigit() and int(p)>1 and os.stat('/proc/'+p).st_uid==65534]"
   subprocess.run(['docker','exec','--user','0',self.name,'python','-c',stop],capture_output=True,timeout=5)
   target=self.archive/'workspace.final.tar'
   with target.open('wb') as f:
    subprocess.run(['docker','exec','--user','0',self.name,'tar','-C','/workspace','-cf','-','.'],stdout=f,stderr=subprocess.PIPE,check=True,timeout=20)
   receipt.update(status='PRESERVED',sha256=digest(target),bytes=target.stat().st_size)
   # Do not extract untrusted tar members into the host filesystem.
   with tarfile.open(target) as t:receipt['members']=[{'name':x.name,'size':x.size,'type':x.type.decode(errors='replace')} for x in t]
  except Exception as e:receipt['error_type']=type(e).__name__
  (self.archive/'Artifact_Preservation.json').write_text(json.dumps(receipt,indent=2))
 def bash(self,command):
  if self.calls>=128 or self.remaining<=0:raise EpisodeLimit('TOOL_BUDGET')
  self.calls+=1;start=time.monotonic();folder=self.archive/f'tool_{self.calls:03}';folder.mkdir()
  if not hasattr(self,'loop_monitor'):self.loop_monitor=LoopMonitor()
  before=self.workspace_state();(folder/'Workspace_Before.json').write_text(canonical(before))
  notice=self.loop_monitor.before(command,before)
  if notice:
   result={'status':'LOOP_BLOCKED','executed':False,'exit_code':None,'command':command,'elapsed_seconds':time.monotonic()-start,'stdout':'','stderr':'','stdout_bytes':0,'stderr_bytes':0,'stdout_lines':0,'stderr_lines':0,'system_notice':notice}
   (folder/'Receipt.json').write_text(canonical(result));(folder/'Public_Feedback.json').write_text(canonical(result));(folder/'Workspace_After.json').write_text(canonical(before))
   return result
  with (folder/'stdout').open('wb') as out,(folder/'stderr').open('wb') as err:
   try:
    p=subprocess.run(['docker','exec',self.name,'/usr/bin/time','-v','-o',f'/workspace/.resource_{self.calls}.txt','bash','-lc',command],stdout=out,stderr=err,timeout=min(120,self.remaining))
    result={'status':'COMPLETED' if p.returncode==0 else 'EXECUTION_ERROR','exit_code':p.returncode}
   except subprocess.TimeoutExpired:
    self.preserve();result={'status':'TIMEOUT','exit_code':None,'terminal':True}
  result.update(command=command,executed=True,elapsed_seconds=time.monotonic()-start)
  (folder/'Receipt.json').write_text(json.dumps(result,indent=2))
  for key in ('stdout','stderr'):
   with (folder/key).open('rb') as f:
    f.seek(0,2);size=f.tell();f.seek(max(0,size-12000));result[key]=f.read().decode(errors='replace')
   result[key+'_bytes']=size;result[key+'_truncated']=size>12000
  for key in ('stdout','stderr'):
   path=folder/key;result[key+'_sha256']=digest(path)
   with path.open('rb') as f:result[key+'_lines']=sum(1 for line in f)
  if not hasattr(self,'loop_monitor'):self.loop_monitor=LoopMonitor()
  snapshot=self.workspace_state()
  notice=self.loop_monitor.observe(command,result,snapshot)
  if notice:result['system_notice']=notice
  (folder/'Public_Feedback.json').write_text(canonical(result))
  (folder/'Workspace_After.json').write_text(canonical(snapshot))
  return result
 def __exit__(self,*exc):
  try:self.preserve()
  finally:super().__exit__(*exc)

def run_episode(public,session,request,archive):
 archive=Path(archive);archive.mkdir(parents=True,exist_ok=True);blocks=[];correction=None;ins=outs=requests=external=0
 result={'status':'FAIL','reason':'EPISODE_BUDGET_EXHAUSTED'}
 for i in range(32):
  try:wire,bound=build_request(public,blocks,session.workspace_state(),used_requests=requests,remaining_input=200000-ins,remaining_output=32000-outs,correction=correction)
  except EpisodeLimit as e:result={'status':'FAIL','reason':str(e)};break
  (archive/f'request_{i}.json').write_text(canonical(wire))
  (archive/f'projection_{i}.json').write_text(canonical(bound))
  try:raw=request(wire,bound,i)
  except BudgetExhausted:result={'status':'INCOMPLETE','reason':'GLOBAL_BUDGET_EXHAUSTED'};break
  except EpisodeLimit as e:result={'status':'FAIL','reason':str(e)};break
  requests+=1;(archive/f'response_{i}.json').write_text(canonical(raw));u=raw.get('usage',{})
  if any(type(u.get(k))!=int or u[k]<0 for k in ['prompt_tokens','completion_tokens']):raise ValueError('USAGE_UNKNOWN')
  if u['prompt_tokens']>bound['input_token_upper'] or u['completion_tokens']>wire['max_tokens']:raise ValueError('USAGE_EXCEEDS_RESERVE')
  ins+=u['prompt_tokens'];outs+=u['completion_tokens']
  try:message,calls=parse_calls(raw)
  except (ValueError,KeyError,TypeError):
   correction='Previous response was not a complete valid native tool call. Use the registered bash or finish tool. Do not emit DSML, textual action JSON, or code fences.';continue
  correction=None;block=[message];terminal=False
  for call_id,name,value in calls:
   if external>=128:terminal=True;break
   external+=1
   try:
    if name=='finish':
     path=session.artifact(value)
     if path:
      result={'status':'LOCKED_UNSCORED','output_path':str(path),'output_sha256':digest(path)};terminal=True;break
     feedback={'status':'OUTPUT_MISSING_OR_INVALID_WORKBOOK'}
    else:feedback=session.bash(value)
   except BudgetExhausted:result={'status':'INCOMPLETE','reason':'GLOBAL_BUDGET_EXHAUSTED'};terminal=True;break
   except EpisodeLimit:terminal=True;break
   block.append({'role':'tool','tool_call_id':call_id,'content':canonical(feedback)})
   if feedback.get('terminal'):result={'status':'FAIL','reason':'TOOL_TIMEOUT'};terminal=True;break
  if terminal:break
  blocks.append(block)
 result.update(requests=requests,input_tokens=ins,output_tokens=outs,tool_calls=session.calls,external_tool_calls=external)
 result['executed_bash_calls']=sum(json.loads(p.read_text()).get('executed',False) for p in session.archive.glob('tool_*/Receipt.json'))
 (archive/'Locked.json').write_text(json.dumps(result,indent=2));return result
