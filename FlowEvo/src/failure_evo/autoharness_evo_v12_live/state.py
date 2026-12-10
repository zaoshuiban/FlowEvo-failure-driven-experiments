import json,os,fcntl,time,hashlib
from pathlib import Path
from contextlib import contextmanager

def canonical(x):return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
def digest(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def atomic(path,obj):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True);tmp=p.with_name(p.name+'.tmp')
 with tmp.open('w') as f:f.write(canonical(obj)+'\n');f.flush();os.fsync(f.fileno())
 os.replace(tmp,p);fd=os.open(p.parent,os.O_RDONLY)
 try:os.fsync(fd)
 finally:os.close(fd)
@contextmanager
def lock(path):
 p=Path(path);p.parent.mkdir(parents=True,exist_ok=True)
 with p.open('a+b') as f:
  fcntl.flock(f,fcntl.LOCK_EX)
  try:yield
  finally:fcntl.flock(f,fcntl.LOCK_UN)
class Stage:
 def __init__(self,path,freeze_sha,authorization,*,ignite=False,mock=False,clock=time.time):
  self.path=Path(path);self.clock=clock
  with lock(self.path.with_suffix('.lock')):
   if self.path.exists():
    self.data=json.loads(self.path.read_text())
    if self.data['freeze_sha']!=freeze_sha or self.data['authorization_sha']!=digest(authorization) or self.data['mock']!=mock:raise ValueError('STAGE_IDENTITY_DRIFT')
   else:
    if not ignite:raise ValueError('DEADLINE_NOT_STARTED')
    if authorization.get('confirmed_sha')!=freeze_sha or authorization.get('ignition')!='正式点火启动':raise PermissionError('SHA_BOUND_IGNITION_REQUIRED')
    start=int(clock());absolute=int(authorization['absolute_deadline'])
    if absolute-start<640:raise ValueError('AUTH_WINDOW')
    self.data={'freeze_sha':freeze_sha,'authorization_sha':digest(authorization),'mock':mock,'start':start,'deadline':min(start+43200,absolute),'absolute_deadline':absolute,'episodes':{},'batch':None,'stopped':None}
    atomic(self.path,self.data)
 def reload(self):self.data=json.loads(self.path.read_text());return self.data
 def remaining(self,episode=None):
  d=self.reload();end=min(d['deadline'],d['absolute_deadline'])
  if episode is not None:end=min(end,d['episodes'][episode]['deadline'])
  return end-self.clock()
 def stop(self,reason):
  with lock(self.path.with_suffix('.lock')):
   d=self.reload();d['stopped']=reason;atomic(self.path,d)
