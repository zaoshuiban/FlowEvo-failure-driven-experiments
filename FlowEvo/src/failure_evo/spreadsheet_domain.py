"""Thin SpreadsheetBench domain boundary; no model calls on import or W0 paths.
Official scoring is executed only in private scoring containers. Agent containers
receive a task-specific public directory, never a repository/root dataset mount.
"""
import contextlib, fcntl, hashlib, json, os, subprocess, time, uuid, tarfile
from pathlib import Path

VERSION='wf-sb-domain-v1'
class EpisodeLimit(RuntimeError): pass
SYSTEM='''Solve the spreadsheet task using the available Bash/Python execution tool.
Ordinary reasoning, file reading/writing, Python, openpyxl, pandas, NumPy and
LibreOffice are available. Network access is disabled. No domain skills are
loaded in the baseline. Work in /workspace; the original public files are in
/input and must be copied to /workspace before modification. You may inspect,
write, execute and revise your code within the shared budget. Before using a
helper check its assumptions; after obtaining its result finish all remaining
parts of the task. There is no private scoring feedback during solving.
Return exactly one JSON object: {"action":"bash","command":"..."}, or
{"action":"finish","output_path":"/workspace/output.xlsx"}.
The output must be an actual completed workbook, not code or a promise.
Tool errors and format corrections consume the same budget. Max 32 requests,
128 tool calls, 32000 cumulative output tokens and 1200 seconds per task.'''
CONFIG=dict(protocol='WF-SB-1.1',experiment_type='failure_learning_component',success_learning=False,
 common_library='empty',future_repeats=1,actor_max_output_per_request=8192,
 actor_max_output_per_episode=32000,actor_max_input_per_episode=200000,
 teacher_max_output_per_request=12000,worker_network='none',max_workers=1,
 teacher_calls_max=16,gate_revision_calls_max=2,actor_episodes_max=856,
 allow_real_requests=False,actor_requests_per_episode=32,tools_per_episode=128,
 episode_seconds=1200,tool_seconds=120,stage_A_authorized=False,stage_B_authorized=False)

def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def canonical(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def build_request(public, history=(), *, remaining_output=32000, remaining_input=200000):
 allowed={'id','instruction','instruction_type','answer_position','group_id','input_sha256'}
 if set(public)-allowed:raise ValueError('NONPUBLIC_REQUEST_FIELDS')
 task={k:public[k] for k in ('instruction','instruction_type','answer_position')}
 task['input_path']='/input/input.xlsx'
 wire=dict(model='deepseek-flash',thinking={'type':'disabled'},temperature=0,
  max_tokens=min(8192,remaining_output),stream=False,
  messages=[{'role':'system','content':SYSTEM},{'role':'user','content':canonical(task)},*history],
  response_format={'type':'json_object'})
 # Serialized UTF8 bytes +256 is deliberately conservative, including all docs.
 size=len(canonical(wire).encode())+256
 if wire['max_tokens']<=0 or size>min(remaining_input,48000):raise ValueError('INPUT_OR_OUTPUT_BUDGET_EXHAUSTED')
 return wire,{'input_token_upper':size,'max_wire_bytes':47744,'estimator':'UTF8_BYTES_PLUS_256_UPPER'}

def parse_action(content):
 def pairs(items):
  d={}
  for k,v in items:
   if k in d:raise ValueError('DUPLICATE_JSON_KEY')
   d[k]=v
  return d
 d=json.loads(content,object_pairs_hook=pairs)
 if not isinstance(d,dict):raise ValueError('ACTION_OBJECT_REQUIRED')
 if d.get('action')=='bash' and set(d)=={'action','command'} and isinstance(d['command'],str) and d['command'].strip():return d
 if d.get('action')=='finish' and set(d)=={'action','output_path'}:
  p=Path(d['output_path'])
  if p.is_absolute() and p.is_relative_to('/workspace') and '..' not in p.parts and p.suffix=='.xlsx':return d
 raise ValueError('INVALID_ACTION')

def summarize(verdicts):
 return {v:sum(x==v for x in verdicts) for v in ('PASS','FAIL','UNVERIFIED','INCOMPLETE')}

class DockerPool:
 """Global interprocess slot locks shared by Worker AND scorer. Immutable image ID."""
 def __init__(self,image,root,limit=1):
  if limit not in (1,2,4) or not image.startswith('sha256:'):raise ValueError('FROZEN_IMAGE_AND_CONCURRENCY_REQUIRED')
  self.image=image;self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True);self.limit=limit
 @contextlib.contextmanager
 def slot(self):
  acquired=None
  while acquired is None:
   for i in range(self.limit):
    f=(self.root/f'slot-{i}.lock').open('a+')
    try:fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB);acquired=f;break
    except BlockingIOError:f.close()
   if acquired is None:time.sleep(.05)
  try:yield
  finally:fcntl.flock(acquired,fcntl.LOCK_UN);acquired.close()
 def run(self,source,command,out,*,seconds=120,skill_package=None):
  source=Path(source).resolve();out=Path(out).resolve();out.mkdir(parents=True,exist_ok=False)
  name='wf-sb-'+uuid.uuid4().hex;started=time.monotonic();receipt={'name':name,'image':self.image,'network':'none','seconds_limit':seconds,'memory_bytes':402653184,'cpu_limit':1,'pids_limit':128,'workspace_bytes':268435456,'private_scoring_feedback_to_actor':False}
  args=['docker','run','-d','--name',name,'--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','384m','--memory-swap','384m','--cpus','1','--pids-limit','128','--tmpfs','/workspace:rw,nosuid,nodev,size=256m,mode=1777','--tmpfs','/tmp:rw,nosuid,nodev,size=128m,mode=1777','--mount',f'type=bind,src={source},dst=/input,readonly']
  if skill_package:
   args+=['--mount',f'type=bind,src={Path(skill_package).resolve()},dst=/skills,readonly']
  args += [self.image,'sleep','infinity']
  with self.slot():
   try:
    subprocess.run(args,check=True,capture_output=True,timeout=30)
    inspect=json.loads(subprocess.check_output(['docker','inspect',name]))[0]
    receipt['mounts']=inspect['Mounts'];receipt['container_env']=inspect['Config']['Env']
    # Macro execution disabled in each independent LO profile. A task cannot
    # affect another profile; command execution already has no host/network rights.
    script='set -e; mkdir -p /tmp/home /tmp/lo/user; printf \'%s\' \'<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>\' > /tmp/lo/user/registrymodifications.xcu; '+command
    p=subprocess.run(['docker','exec',name,'/usr/bin/time','-v','-o','/workspace/resource.txt','bash','-lc',script],capture_output=True,timeout=seconds)
    receipt.update(exit_code=p.returncode,stdout=p.stdout.decode(errors='replace')[-16000:],stderr=p.stderr.decode(errors='replace')[-16000:],status='COMPLETED' if p.returncode==0 else 'EXECUTION_ERROR')
   except subprocess.TimeoutExpired:
    receipt.update(status='TIMEOUT',exit_code=None)
    subprocess.run(['docker','kill',name],capture_output=True,timeout=10)
   except Exception as e:receipt.update(status='INFRASTRUCTURE_ERROR',error_type=type(e).__name__)
   finally:
    try:
     state=json.loads(subprocess.check_output(['docker','inspect',name],stderr=subprocess.DEVNULL))[0]
     receipt['state']=state['State']
     # Copy actual output before removing tmpfs. Timeout containers cannot yield
     # successful artifacts; never interpret that absence as a valid output.
     if receipt.get('status')!='TIMEOUT':
      archive=out/'workspace.tar'
      with archive.open('wb') as f:
       subprocess.run(['docker','exec',name,'tar','-C','/workspace','-cf','-','.'],stdout=f,stderr=subprocess.PIPE,check=True,timeout=20)
      with tarfile.open(archive) as t:
       for member in t.getmembers():
        if member.issym() or member.islnk() or not (out/member.name).resolve().is_relative_to(out):raise ValueError('UNSAFE_OUTPUT_ARCHIVE')
       t.extractall(out)
    except Exception as e:receipt['artifact_collection_error']=type(e).__name__
    subprocess.run(['docker','rm','-f',name],capture_output=True,timeout=10)
  receipt['elapsed_seconds']=time.monotonic()-started
  resource=out/'resource.txt'
  receipt['resource_measurement']=resource.read_text() if resource.exists() else None
  (out/'Receipt.json').write_text(json.dumps(receipt,indent=2));return receipt

SCORE_SCRIPT='''import contextlib,io,json,sys
sys.path.insert(0,"/input")
from evaluation import compare_workbooks
from pathlib import Path
p=json.load(open("/input/score.json"))
try:
 with contextlib.redirect_stdout(io.StringIO()):
  result,_=compare_workbooks(p["golden"],p["candidate"],p["instruction_type"],p["answer_position"])
 verdict="PASS" if result else "FAIL"
except Exception:
 verdict="UNVERIFIED"
json.dump({"verdict":verdict,"candidate_path":p["candidate"],"golden_path":p["golden"]},open("/workspace/Score.json","w"))
'''

def stage_request(stage, authorization, *, run_id, protocol_hash, evidence=None):
 """W0 preflight only. No live API callable is reachable from this module.
 Later-stage evidence must be verified by its own runtime, not boolean flags.
 """
 if not authorization or authorization.get('run_id')!=run_id or authorization.get('protocol_sha256')!=protocol_hash:
  raise PermissionError('MATCHING_STAGE_AUTHORIZATION_REQUIRED')
 if authorization.get('stage')=='A' and stage!='Pilot':raise PermissionError('A_PILOT_ONLY')
 if stage!='Pilot':raise PermissionError('LATER_STAGE_EVIDENCE_RUNTIME_NOT_ENABLED_IN_W0')
 if authorization.get('stage')!='A':raise PermissionError('A_AUTHORIZATION_REQUIRED')
 return 'PREFLIGHT_ONLY_NO_SEND'

class DockerEpisode:
 """One private, offline, persistent workspace per task/arm, with bounded life.
 Holds the SAME global pool slot as scoring. API credentials stay on the host.
 """
 def __init__(self,pool,public_dir,archive,skill_package=None):
  self.pool=pool;self.source=Path(public_dir).resolve();self.archive=Path(archive);self.skills=skill_package
  self.name='wf-sb-episode-'+uuid.uuid4().hex;self.started=None;self.calls=0
 def __enter__(self):
  self.archive.mkdir(parents=True,exist_ok=False);self.lease=self.pool.slot();self.lease.__enter__();self.started=time.monotonic()
  args=['docker','run','-d','--name',self.name,'--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','384m','--memory-swap','384m','--cpus','1','--pids-limit','128','--tmpfs','/workspace:rw,nosuid,nodev,size=256m,mode=1777','--tmpfs','/tmp:rw,nosuid,nodev,size=128m,mode=1777','--mount',f'type=bind,src={self.source},dst=/input,readonly']
  if self.skills:args+=['--mount',f'type=bind,src={Path(self.skills).resolve()},dst=/skills,readonly']
  try:
   subprocess.run(args+[self.pool.image,'sleep','infinity'],check=True,capture_output=True,timeout=30)
   info=json.loads(subprocess.check_output(['docker','inspect',self.name]))[0]
   (self.archive/'Container.json').write_text(json.dumps({'image':info['Image'],'mounts':info['Mounts'],'host_config':info['HostConfig'],'env':info['Config']['Env']},indent=2))
   return self
  except BaseException:
   subprocess.run(['docker','rm','-f',self.name],capture_output=True,timeout=10);self.lease.__exit__(None,None,None);raise
 @property
 def remaining(self):return max(0,1200-(time.monotonic()-self.started))
 def bash(self,command):
  if self.calls>=128 or self.remaining<=0:raise RuntimeError('EPISODE_TOOL_BUDGET')
  self.calls+=1;start=time.monotonic();timeout=min(120,self.remaining)
  folder=self.archive/f'tool_{self.calls:03}';folder.mkdir()
  # Container logs remain private-to-episode public execution feedback, NOT scorer.
  with (folder/'stdout').open('wb') as out,(folder/'stderr').open('wb') as err:
   try:
    p=subprocess.run(['docker','exec',self.name,'/usr/bin/time','-v','-o',f'/workspace/.resource_{self.calls}.txt','bash','-lc',command],stdout=out,stderr=err,timeout=timeout)
    result={'status':'COMPLETED' if p.returncode==0 else 'EXECUTION_ERROR','exit_code':p.returncode}
   except subprocess.TimeoutExpired:
    # Do not leave executing children behind; a timed-out container is terminal.
    subprocess.run(['docker','kill',self.name],capture_output=True,timeout=10)
    result={'status':'TIMEOUT','exit_code':None,'terminal':True}
  result.update(elapsed_seconds=time.monotonic()-start,command=command)
  (folder/'Receipt.json').write_text(json.dumps(result,indent=2))
  for key in ('stdout','stderr'):
   with (folder/key).open('rb') as f:
    f.seek(0,2);size=f.tell();f.seek(max(0,size-12000));result[key]=f.read().decode(errors='replace')
   result[key+'_bytes']=size;result[key+'_truncated']=size>12000
  return result
 def artifact(self,path):
  p=Path(path)
  if not p.is_relative_to('/workspace') or '..' in p.parts:raise ValueError('OUTPUT_PATH')
  # Reject symlink escape and validate a real OOXML workbook in-container.
  check='import pathlib,openpyxl,sys; p=pathlib.Path(sys.argv[1]); assert p.resolve().is_relative_to("/workspace"); openpyxl.load_workbook(p).close()'
  test=subprocess.run(['docker','exec',self.name,'python','-c',check,path],capture_output=True,timeout=min(30,self.remaining))
  if test.returncode:return None
  out=self.archive/'output.xlsx'
  with out.open('wb') as f:
   subprocess.run(['docker','exec',self.name,'cat',path],stdout=f,stderr=subprocess.PIPE,check=True,timeout=20)
  return out
 def __exit__(self,*exc):
  try:subprocess.run(['docker','rm','-f',self.name],capture_output=True,timeout=10)
  finally:self.lease.__exit__(*exc)

def run_episode(public,session,request,archive):
 """Shared B/R controller. Inject an authorized host request callable or mock.
 No private scorer data enters this loop. Every raw response is archived before
 parsing; finish only locks an artifact. Scoring occurs after this function.
 """
 archive=Path(archive);archive.mkdir(parents=True,exist_ok=True)
 history=[];input_used=output_used=requests=0;result={'status':'FAIL','reason':'EPISODE_BUDGET_EXHAUSTED'}
 for index in range(32):
  if session.remaining<=0:break
  try:wire,bound=build_request(public,history,remaining_output=32000-output_used,remaining_input=200000-input_used)
  except ValueError:break
  (archive/f'request_{index}.json').write_text(canonical(wire))
  # A global ledger refusal must propagate as INCOMPLETE; never synthesize a
  # task failure or start a fresh episode with reset counters.
  from .runtime import BudgetExhausted
  try:raw=request(wire,bound,index)
  except BudgetExhausted:
   result={'status':'INCOMPLETE','reason':'GLOBAL_BUDGET_EXHAUSTED'};break
  except EpisodeLimit:
   result={'status':'FAIL','reason':'EPISODE_TIME_BUDGET_EXHAUSTED'};break
  requests+=1;(archive/f'response_{index}.json').write_text(canonical(raw))
  usage=raw.get('usage',{});inp=usage.get('prompt_tokens');out=usage.get('completion_tokens')
  if not isinstance(inp,int) or not isinstance(out,int):
   result={'status':'INCOMPLETE','reason':'USAGE_UNKNOWN'};break
  input_used+=inp;output_used+=out
  if inp>bound['input_token_upper'] or out>wire['max_tokens']:
   raise RuntimeError('USAGE_EXCEEDS_RESERVED_BOUND')
  choice=raw.get('choices',[{}])[0];content=choice.get('message',{}).get('content','')
  # Full original response above; public history uses predetermined bounded tail.
  history.append({'role':'assistant','content':content[-12000:]})
  if choice.get('finish_reason')!='stop':
   history.append({'role':'user','content':'Incomplete delivery. Submit a complete valid action within the remaining budget.'});continue
  try:action=parse_action(content)
  except (ValueError,TypeError,KeyError):
   history.append({'role':'user','content':'INVALID_ACTION. Submit exactly one valid bash or finish JSON object.'});continue
  if action['action']=='finish':
   artifact=session.artifact(action['output_path'])
   if artifact:
    result={'status':'LOCKED_UNSCORED','output_path':str(artifact),'output_sha256':digest(artifact)};break
   history.append({'role':'user','content':'OUTPUT_MISSING_OR_INVALID_WORKBOOK. Write a valid workbook and finish within the remaining budget.'});continue
  try:tool=session.bash(action['command'])
  except BudgetExhausted:
   result={'status':'INCOMPLETE','reason':'GLOBAL_TOOL_BUDGET_EXHAUSTED'};break
  history.append({'role':'user','content':canonical(tool)})
  if tool.get('terminal'):result={'status':'FAIL','reason':'TOOL_TIMEOUT'};break
  # Fixed recent-history projection; complete raw requests/outputs stay archived.
  history=history[-6:]
 result.update(requests=requests,input_tokens=input_used,output_tokens=output_used,tool_calls=session.calls)
 (archive/'Locked.json').write_text(json.dumps(result,indent=2));return result

def score_output(pool,golden,candidate,metadata,out,official_scorer):
 """Single-case official scorer: lock -> private recalc -> official compare.
 Missing/malformed submitted workbook is FAIL; recalc/infrastructure is UNVERIFIED.
 """
 import shutil,zipfile
 out=Path(out);out.mkdir(parents=True,exist_ok=False)
 if not Path(golden).is_file():return {'verdict':'UNVERIFIED','reason':'GOLDEN_UNAVAILABLE'}
 if not candidate or not Path(candidate).is_file():return {'verdict':'FAIL','reason':'MISSING_OUTPUT'}
 if not zipfile.is_zipfile(candidate):return {'verdict':'FAIL','reason':'INVALID_WORKBOOK_ZIP'}
 private=out/'private_input';private.mkdir(mode=0o700)
 shutil.copyfile(golden,private/'golden.xlsx');shutil.copyfile(candidate,private/'candidate.xlsx');shutil.copyfile(official_scorer,private/'evaluation.py')
 (private/'score.py').write_text(SCORE_SCRIPT)
 (private/'score.json').write_text(canonical(dict(golden='/input/golden.xlsx',candidate='/workspace/recalc/candidate.xlsx',instruction_type=metadata['instruction_type'],answer_position=metadata['answer_position'])))
 receipt=pool.run(private,'mkdir -p /workspace/recalc; libreoffice -env:UserInstallation=file:///tmp/lo --headless --convert-to xlsx --outdir /workspace/recalc /input/candidate.xlsx; test -f /workspace/recalc/candidate.xlsx; python /input/score.py',out/'worker')
 path=out/'worker/Score.json'
 result=json.loads(path.read_text()) if receipt['status']=='COMPLETED' and path.exists() else {'verdict':'UNVERIFIED','reason':'RECALC_OR_SCORING_INFRASTRUCTURE'}
 result.update(original_candidate_sha256=digest(candidate),golden_sha256=digest(golden),scorer_sha256=digest(official_scorer),receipt=str(out/'worker/Receipt.json'))
 derived=out/'worker/recalc/candidate.xlsx'
 if derived.exists():result['derived_candidate_sha256']=digest(derived)
 (out/'Private_Score.json').write_text(json.dumps(result,indent=2));return result
