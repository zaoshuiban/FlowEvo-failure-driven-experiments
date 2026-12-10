import json,hashlib,os,time,fcntl,sys
from pathlib import Path
from .state import digest,atomic,Stage
from .accounting import Accounts,TEACHER_CAP,TEACHER_CALLS,ACTOR_CAP
from .transport_adapter import ModelTransport
from .offline_gate import OfflineGate
from .paired_runner import PilotRunner
from .data_access import PilotLoader
from .evolution import Evolution
from .local_dispatch import configure,run
from .baseline import h0_config

def verify_freeze(path):
 p=Path(path);manifest=json.loads(p.read_text());payload={k:v for k,v in manifest.items() if k!='freeze_sha'}
 if digest(payload)!=manifest['freeze_sha']:raise ValueError('FREEZE_MANIFEST_DIGEST')
 for item in manifest['files']:
  file=Path(item['path'])
  if not file.is_file() or hashlib.sha256(file.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('FROZEN_FILE_DRIFT')
 return manifest

def check_authorization(auth,sha):
 if auth.get('confirmed_sha')!=sha:raise PermissionError('AUTHORIZATION_SHA_MISMATCH')
 if auth.get('ignition')!='正式点火启动':raise PermissionError('EXPLICIT_IGNITION_REQUIRED')
 if not isinstance(auth.get('absolute_deadline'),(int,float)) or auth['absolute_deadline']-time.time()<640:raise PermissionError('ABSOLUTE_DEADLINE_REQUIRED')
 if auth.get('teacher_cap_microusd')!=TEACHER_CAP or auth.get('actor_cap_microusd')!=ACTOR_CAP or auth.get('max_rounds')!=3 or auth.get('max_teacher_requests')!=TEACHER_CALLS or auth.get('new_independent_phase1') is not True or auth.get('reuse_round1_response') is not False:raise PermissionError('AUTHORIZATION_SCOPE')

def preflight(manifest_path,config_path,out,authorization=None,dry_run=True):
 freeze=verify_freeze(manifest_path);config=json.loads(Path(config_path).read_text())
 if digest(config)!=freeze['config_sha']:raise ValueError('CONFIG_FREEZE_MISMATCH')
 if config.get('receipt_import_manifest') is not None:raise PermissionError('NEW_CONTRACT_RUN_REQUIRES_FRESH_PROPOSALS')
 if not dry_run and Path(out).resolve()!=Path(config['phase1_run_root']).resolve():raise PermissionError('FROZEN_LIVE_RUN_ROOT_REQUIRED')
 if not dry_run and authorization and authorization.get('synthetic_fixture'):raise PermissionError('SYNTHETIC_AUTHORIZATION_CANNOT_IGNITE')
 if authorization is not None:check_authorization(authorization,freeze['freeze_sha'])
 elif not dry_run:raise PermissionError('IGNITION_AUTHORIZATION_REQUIRED')
 out=Path(out);out.mkdir(parents=True,exist_ok=True);configure(out/'Local_Dispatch.jsonl')
 queue=json.loads(Path(config['pilot_queue']).read_text())['queue'];ids={x['task_id'] for x in queue}
 if len(queue)!=48 or len(ids)!=24:raise ValueError('PILOT_QUEUE')
 if not all((Path(config['pilot_input_root'])/i/'input.xlsx').is_file() for i in ids):raise ValueError('PILOT_INPUT_IDENTITY_MISSING')
 # No public task bodies, golden metadata or private directories are opened here.
 key=os.environ.get('DEEPSEEK_API_KEY','');credential=bool(key.strip()) and not any(c.isspace() for c in key)
 health=run(['docker','run','--rm','--pull','never','--network','none','--memory','384m','--memory-swap','384m','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534','--tmpfs','/tmp:rw,size=128m',config['image'],'sh','-c','python -c "import openpyxl" && soffice --headless --version'],capture_output=True,timeout=30,kind='launcher_health')
 if health.returncode:raise RuntimeError('DOCKER_LO_HEALTH')
 result={'status':'DRY_RUN_PASS' if dry_run else 'PREFLIGHT_PASS','freeze_sha':freeze['freeze_sha'],'credential_present_and_well_formed':credential,'private_content_read':False,'model_api':0,'deadline_created':False,'live_send_requires_credential':True}
 atomic(out/'Preflight.json',result)
 if not dry_run and not credential:raise PermissionError('CREDENTIAL_REQUIRED_FOR_LIVE')
 if not dry_run:
  probe=run([sys.executable,'-m',__package__+'.scorer_worker','--probe',config['trusted_scorer_config']],stdout=-3,stderr=-3,timeout=30,kind='trusted_scorer_configuration_probe')
  if probe.returncode:raise RuntimeError('TRUSTED_SCORER_CONFIGURATION_UNAVAILABLE')
 return config,freeze,result

def _launch(manifest_path,config_path,out,authorization=None,dry_run=True):
 config,freeze,result=preflight(manifest_path,config_path,out,authorization,dry_run)
 if dry_run:return result
 out=Path(out)
 # This fresh continuation directory has its own user-authorized clock; the archived run is immutable.
 stage=Stage(out/'Phase1_Deadline.json',freeze['freeze_sha'],authorization,ignite=True,mock=False);accounts=Accounts(out/'ledgers',stage);transport=ModelTransport(accounts,out,live_permit=True)
 queue=json.loads(Path(config['pilot_queue']).read_text())['queue'];ids={x['task_id'] for x in queue};loader=PilotLoader(config['pilot_public_catalog'],config['pilot_input_root'],ids,live_permit=True)
 manifest=json.loads(Path(config['learn_manifest']).read_text());public={x['task_id']:x['public'] for x in json.loads(Path(config['public_learn_tasks']).read_text())}
 gate=OfflineGate(manifest,config['corpus_root'],public,config['image'],out/'offline',config['synthetic_input']);pilot=PilotRunner(transport,queue,loader,config['image'],out/'pilot',scorer_config=config['trusted_scorer_config'],live_permit=True)
 packets=json.loads(Path(config['teacher_packets']).read_text())['packets']
 h0=h0_config(config['image'])
 imported=None
 return Evolution(transport,gate,pilot,packets,h0,out/'evolution',imported=imported).run()

def launch(manifest_path,config_path,out,authorization=None,dry_run=True):
 if dry_run:return _launch(manifest_path,config_path,out,authorization,True)
 folder=Path(out);folder.mkdir(parents=True,exist_ok=True)
 with (folder/'Live_Run_Lease.lock').open('a+b') as lease:
  try:fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
  except BlockingIOError:raise RuntimeError('PHASE1_ALREADY_RUNNING') from None
  try:return _launch(manifest_path,config_path,out,authorization,False)
  finally:fcntl.flock(lease,fcntl.LOCK_UN)
