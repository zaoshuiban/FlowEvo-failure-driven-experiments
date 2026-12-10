"""Only immutable guarded candidates cross into the trusted scorer process."""
import hashlib,json,sys,os,uuid,subprocess
from pathlib import Path
from .state import atomic,lock,digest
from .local_dispatch import run
class ScorerBridge:
 def __init__(self,folder,*,mock=False,mock_label='PASS',trusted_config=None,task_id=None,image=None,live_permit=False):
  self.folder=Path(folder);self.folder.mkdir(parents=True,exist_ok=True);self.mock=mock;self.mock_label=mock_label;self.config=trusted_config;self.task=task_id;self.image=image;self.live=live_permit
 def score(self,snapshot,remaining_seconds=300):
  if remaining_seconds<10:raise ValueError('SCORER_WINDOW')
  p=Path(snapshot['path']);before=hashlib.sha256(p.read_bytes()).hexdigest()
  if not snapshot.get('guard_passed') or before!=snapshot['candidate_sha']:raise PermissionError('GUARD_SNAPSHOT_BINDING_REQUIRED')
  marker=self.folder/'Score_Intent.json'
  with lock(self.folder/'score.lock'):
   if marker.exists():raise RuntimeError('OFFICIAL_SCORE_ALREADY_CONSUMED')
   if not self.mock and not self.live:raise PermissionError('LIVE_SCORER_IGNITION_REQUIRED')
   atomic(marker,{'candidate_sha':before,'episode':snapshot['episode'],'mock':self.mock})
  if self.mock:label=self.mock_label
  else:
   request=self.folder/'Scorer_Request.json';receipt=self.folder/'Public_Score.json'
   atomic(request,{'candidate_path':str(p.resolve()),'candidate_sha':before,'task_id':self.task,'image':self.image})
   # No stdout/stderr from a private evaluator is forwarded or stored in ordinary logs.
   name='ahe-score-'+uuid.uuid4().hex
   try:proc=run([sys.executable,'-m',__package__+'.scorer_worker',str(request),str(self.config),str(receipt)],stdout=-3,stderr=-3,timeout=min(300,remaining_seconds-5),kind='official_scoring',env=dict(os.environ,AHE_SCORER_CONTAINER_NAME=name))
   except subprocess.TimeoutExpired:proc=None
   finally:
    run(['docker','rm','-f',name],capture_output=True,timeout=3,kind='scorer_container_cleanup')
    absent=run(['docker','container','ls','-a','--filter','name=^/'+name+'$','--format','{{.ID}}'],capture_output=True,timeout=2,kind='scorer_isolation_confirmation')
    if absent.returncode or absent.stdout.strip():raise RuntimeError('SCORER_ISOLATION_UNCONFIRMED')
   if proc is None or proc.returncode or not receipt.is_file():label='UNVERIFIED'
   else:
    obj=json.loads(receipt.read_text())
    if set(obj)!={'label','candidate_sha'} or obj['candidate_sha']!=before:raise RuntimeError('SCORER_RECEIPT_BINDING')
    label=obj['label']
  if label not in ('PASS','FAIL','UNVERIFIED'):raise RuntimeError('SCORER_LABEL')
  if hashlib.sha256(p.read_bytes()).hexdigest()!=before:raise RuntimeError('SCORER_MUTATED_ORIGINAL')
  result={'label':label,'candidate_sha':before,'mock':self.mock,'receipt_sha':digest({'label':label,'candidate_sha':before})};atomic(self.folder/'Score_Receipt.json',result);return result
