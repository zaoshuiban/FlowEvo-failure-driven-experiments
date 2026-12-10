import contextlib,fcntl,hashlib,json,os,subprocess,time,uuid,tarfile
from pathlib import Path

def digest(p): return hashlib.sha256(Path(p).read_bytes()).hexdigest()

def canonical(x): return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))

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
  name=os.environ.get('AHE_SCORER_CONTAINER_NAME') or ('wf-sb-'+uuid.uuid4().hex);started=time.monotonic();receipt={'name':name,'image':self.image,'network':'none','seconds_limit':seconds,'memory_bytes':402653184,'cpu_limit':1,'pids_limit':128,'workspace_bytes':268435456,'private_scoring_feedback_to_actor':False}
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
       for member in t.getmembers():
        if member.isfile() and member.name.lstrip('./') in ('Score.json','resource.txt','recalc/candidate.xlsx'):
         if member.size>33554432:raise ValueError('SCORER_MEMBER_LIMIT')
         target=out/member.name;target.parent.mkdir(parents=True,exist_ok=True)
         with t.extractfile(member) as source, target.open('wb') as dest:dest.write(source.read(33554433))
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
