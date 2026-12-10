"""Local subprocess ledger, distinct from all model budgets."""
import subprocess,time,json,hashlib,fcntl,os
from pathlib import Path
LOG=None
def configure(path):
 global LOG
 LOG=Path(path);LOG.parent.mkdir(parents=True,exist_ok=True)

def run(argv,*,timeout,kind='local',**kwargs):
 if LOG is None:raise RuntimeError('DISPATCH_AUDIT_NOT_CONFIGURED')
 start=time.monotonic();result=None;error=None
 try:
  result=subprocess.run(argv,timeout=timeout,**kwargs);return result
 except BaseException as e:error=type(e).__name__;raise
 finally:
  rec={'kind':kind,'dispatch_count':1,'argv_sha256':hashlib.sha256(json.dumps(argv).encode()).hexdigest(),'elapsed_seconds':time.monotonic()-start,'exit_code':None if result is None else result.returncode,'error_type':error,'model_requests':0}
  with LOG.open('a') as f:
   fcntl.flock(f,fcntl.LOCK_EX);f.write(json.dumps(rec)+'\n');f.flush();os.fsync(f.fileno());fcntl.flock(f,fcntl.LOCK_UN)
