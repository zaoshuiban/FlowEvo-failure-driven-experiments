"""Neutral current-task Docker workspace; immutable host submission snapshots."""
import hashlib,json,time,uuid,subprocess,shlex
from pathlib import Path
from .local_dispatch import run
CLEANUP="import json,os,signal,time\nreport={'killed':[],'vanished':[],'errors':[],'remaining':[]}\ndef live_workloads():\n found=[]\n for name in os.listdir('/proc'):\n  if not name.isdigit() or int(name)<=1 or int(name)==os.getpid():continue\n  try:\n   if os.stat('/proc/'+name).st_uid!=65534:continue\n   with open('/proc/'+name+'/stat') as f:state=f.read().rsplit(')',1)[1].split()[0]\n   if state!='Z':found.append(int(name))\n  except (FileNotFoundError,ProcessLookupError):report['vanished'].append(int(name))\n  except OSError as e:report['errors'].append({'pid':int(name),'error':repr(e)})\n return found\nfor pid in live_workloads():\n try:os.kill(pid,signal.SIGKILL);report['killed'].append(pid)\n except ProcessLookupError:report['vanished'].append(pid)\n except OSError as e:report['errors'].append({'pid':pid,'error':repr(e)})\nfor _ in range(10):\n report['remaining']=live_workloads()\n if not report['remaining']:break\n time.sleep(.05)\nprint(json.dumps(report,sort_keys=True))\nraise SystemExit(1 if report['remaining'] or report['errors'] else 0)\n"
QUIESCENT="""import os,json
live=[]
for x in os.listdir('/proc'):
 if not x.isdigit() or int(x) in (1,os.getpid()):continue
 try:
  s=open('/proc/'+x+'/stat').read().rsplit(')',1)[1].split()[0]
  if s!='Z' and os.stat('/proc/'+x).st_uid==65534:live.append(int(x))
 except (FileNotFoundError,ProcessLookupError):pass
print(json.dumps({'quiescent':not live}))
"""
class Session:
 def __init__(self,image,input_path,out,script_seconds=110):
  self.image=image;self.input=Path(input_path).resolve();self.out=Path(out);self.out.mkdir(parents=True,exist_ok=True);self.name='ahe12-'+uuid.uuid4().hex;self.calls=0;self.script_seconds=min(110,script_seconds);self.deadline=time.monotonic()+1800;self.recovered=False
 def __enter__(self):
  cmd=['docker','run','-d','--name',self.name,'--pull','never','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','384m','--memory-swap','384m','--cpus','1','--pids-limit','128','--user','65534:65534','--tmpfs','/workspace:rw,nosuid,nodev,size=128m,mode=1777','--tmpfs','/tmp:rw,nosuid,nodev,size=128m,mode=1777','-v',str(self.input)+':/public/input.xlsx:ro',self.image,'sleep','infinity']
  p=run(cmd,capture_output=True,timeout=20,kind='actor_sandbox_local_fixture')
  if p.returncode:raise RuntimeError('CONTAINER_START')
  return self
 def exec(self,argv,timeout=10):return run(['docker','exec',self.name]+argv,capture_output=True,timeout=min(timeout,max(.01,self.deadline-time.monotonic())),kind='workload_control')
 def bash(self,command):
  if self.calls>=32 or time.monotonic()>=self.deadline:raise ValueError('BASH_BUDGET')
  self.calls+=1
  try:
   p=self.exec(['timeout','--signal=TERM','--kill-after=1',str(self.script_seconds),'bash','-lc',"ulimit -f 16384; bash -lc "+shlex.quote(command)+" >/tmp/ahe_stdout 2>/tmp/ahe_stderr; rc=$?; head -c 6144 /tmp/ahe_stdout; head -c 6144 /tmp/ahe_stderr >&2; exit $rc"],self.script_seconds+2)
   return {'exit_code':p.returncode,'terminal':p.returncode in (124,137),'stdout':p.stdout[:2048].decode(errors='replace'),'stderr':p.stderr[:2048].decode(errors='replace')}
  except subprocess.TimeoutExpired:return {'exit_code':124,'terminal':True}
 def probe(self,command):
  if self.calls>=32:raise ValueError('BASH_BUDGET')
  self.calls+=1
  name=self.name+'-probe'
  cmd=['docker','run','--rm','--name',name,'--pull','never','--network','none','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534','--memory','384m','--pids-limit','64','--tmpfs','/tmp:rw,size=64m','-v',str(self.input)+':/public/input.xlsx:ro',self.image,'bash','-lc',command]
  try:
   p=run(cmd,capture_output=True,timeout=min(self.script_seconds,max(.01,self.deadline-time.monotonic())),kind='readonly_probe')
   return {'exit_code':p.returncode,'stdout':p.stdout[:2048].decode(errors='replace'),'terminal':False}
  except subprocess.TimeoutExpired:return {'exit_code':124,'terminal':True}
  finally:run(['docker','rm','-f',name],capture_output=True,timeout=3,kind='probe_cleanup')
 def quiescent(self):
  p=self.exec(['python','-c',QUIESCENT]);return p.returncode==0 and json.loads(p.stdout).get('quiescent') is True
 def clear_output(self):
  # Archive inside isolated workspace; hidden from prompt. Declared output only.
  code="import pathlib,hashlib;p=pathlib.Path('/workspace/output.xlsx');assert not p.is_symlink();a=pathlib.Path('/tmp/old_outputs');a.mkdir(exist_ok=True);\nif p.exists():\n b=p.read_bytes();(a/hashlib.sha256(b).hexdigest()).write_bytes(b);p.unlink()"
  if self.exec(['python','-c',code]).returncode:raise RuntimeError('OUTPUT_CLEANUP')
 def snapshot(self):
  if not self.quiescent():raise RuntimeError('WORKLOAD_NOT_QUIESCENT')
  code="import os,stat,sys;f=os.open('/workspace/output.xlsx',os.O_RDONLY|os.O_NOFOLLOW);s=os.fstat(f);assert stat.S_ISREG(s.st_mode) and s.st_nlink==1 and s.st_size<=33554432;sys.stdout.buffer.write(os.read(f,33554433));os.close(f)"
  p=self.exec(['python','-c',code])
  if p.returncode:raise FileNotFoundError('NO_OUTPUT')
  if not self.quiescent():raise RuntimeError('SNAPSHOT_RACE')
  sha=hashlib.sha256(p.stdout).hexdigest();path=self.out/(sha+'.xlsx')
  if not path.exists():path.write_bytes(p.stdout);path.chmod(0o444)
  elif hashlib.sha256(path.read_bytes()).hexdigest()!=sha:raise RuntimeError('SNAPSHOT_CHANGED')
  return {'candidate_sha':sha,'path':str(path)}
 def recovery(self):
  if self.recovered:raise RuntimeError('RECOVERY_LIMIT')
  self.recovered=True
  try:run(['docker','exec',self.name,'python','-c',CLEANUP],capture_output=True,timeout=5,kind='proc_cleanup')
  except subprocess.TimeoutExpired:pass
  run(['docker','rm','-f',self.name],capture_output=True,timeout=10,kind='isolation_cleanup')
  p=run(['docker','run','--rm','--pull','never','--network','none','--read-only','--cap-drop','ALL','--memory','32m',self.image,'echo','HEALTHY'],capture_output=True,timeout=10,kind='recovery_plus_one')
  absent=run(['docker','container','ls','-a','--filter','name=^/'+self.name+'$','--format','{{.ID}}'],capture_output=True,timeout=5,kind='recovery_isolation_confirmation')
  if p.returncode or p.stdout.strip()!=b'HEALTHY' or absent.returncode or absent.stdout.strip():raise RuntimeError('ISOLATION_UNCONFIRMED')
 def __exit__(self,*args):
  p=run(['docker','rm','-f',self.name],capture_output=True,timeout=10,kind='episode_cleanup')
  if p.returncode and not self.recovered:raise RuntimeError('ISOLATION_CLEANUP_FAILURE')
