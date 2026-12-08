"""Opt-in timeout observability and episode isolation; no model/scorer client."""
import hashlib
import json
import shlex
import subprocess
import time
import uuid
from pathlib import Path
from . import compiled_v2
from .spreadsheet_domain import canonical

VERSION = 'compiled-v3.2-executor-1'

# Only workload UID inside THIS container's PID namespace. Disappearing /proc
# entries are normal. Permission errors and surviving live children are failures.
CLEANUP = r'''import json,os,signal,time
report={'killed':[],'vanished':[],'errors':[],'remaining':[]}
def live_workloads():
 found=[]
 for name in os.listdir('/proc'):
  if not name.isdigit() or int(name)<=1:continue
  try:
   if os.stat('/proc/'+name).st_uid!=65534:continue
   with open('/proc/'+name+'/stat') as f:state=f.read().rsplit(')',1)[1].split()[0]
   if state!='Z':found.append(int(name))
  except (FileNotFoundError,ProcessLookupError):report['vanished'].append(int(name))
  except OSError as e:report['errors'].append({'pid':int(name),'error':repr(e)})
 return found
for pid in live_workloads():
 try:os.kill(pid,signal.SIGKILL);report['killed'].append(pid)
 except ProcessLookupError:report['vanished'].append(pid)
 except OSError as e:report['errors'].append({'pid':pid,'error':repr(e)})
for _ in range(10):
 report['remaining']=live_workloads()
 if not report['remaining']:break
 time.sleep(.05)
print(json.dumps(report,sort_keys=True))
raise SystemExit(1 if report['remaining'] or report['errors'] else 0)
'''


def logged_process(argv, folder, *, timeout, runner=None):
    """Complete raw stdout/stderr, return code and bounded failure evidence."""
    runner = runner or subprocess.run
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    started=time.monotonic();out=err=b'';code=None;fault=None
    try:
        p=runner(argv,capture_output=True,timeout=timeout)
        code=p.returncode;out=p.stdout or b'';err=p.stderr or b''
    except subprocess.TimeoutExpired as e:
        out=e.stdout or b'';err=e.stderr or b'';fault={'type':'TimeoutExpired','message':str(e)}
    except OSError as e:
        fault={'type':type(e).__name__,'message':str(e)}
    if isinstance(out,str):out=out.encode()
    if isinstance(err,str):err=err.encode()
    (folder/'stdout').write_bytes(out);(folder/'stderr').write_bytes(err)
    receipt={'argv':argv,'exit_code':code,'exception':fault,'timeout_seconds':timeout,
        'elapsed_seconds':time.monotonic()-started,'stdout':out.decode(errors='replace'),
        'stderr':err.decode(errors='replace'),'stdout_bytes':len(out),'stderr_bytes':len(err),
        'stdout_sha256':hashlib.sha256(out).hexdigest(),'stderr_sha256':hashlib.sha256(err).hexdigest(),
        'stdout_path':str(folder/'stdout'),'stderr_path':str(folder/'stderr'),'truncated':False,
        'output_complete':fault is None,'capture_state':'RETURNED' if fault is None else 'PARTIAL_OR_NOT_STARTED'}
    (folder/'Receipt.json').write_text(canonical(receipt))
    return receipt


class CompiledEpisode(compiled_v2.CompiledEpisode):
    """Same execution wrapper and 110s script limit; new bounded cleanup only."""
    cleanup_code=CLEANUP

    def bash(self,command):
        limit=min(self.script_seconds,max(1,self.remaining-10))
        wrapped=f'timeout --signal=TERM --kill-after=2 {limit} bash -lc '+shlex.quote(command)
        # Deliberately bypass only legacy CompiledEpisode.bash (which discards
        # cleanup stderr). Preserve the original public-feedback and loop layers.
        result=compiled_v2.old.LibraryEpisode.bash(self,wrapped)
        if result.get('exit_code') in (124,137):
            folder=self.archive/f'tool_{self.calls:03}'
            receipt=logged_process(['docker','exec','--user','0',self.name,'python','-c',self.cleanup_code],
                                   folder/'Timeout_Cleanup',timeout=5)
            ok=receipt['exit_code']==0 and receipt['exception'] is None
            result.update(status='TIMEOUT',terminal=not ok,cleanup_completed=ok,
                          cleanup_evidence=str(folder/'Timeout_Cleanup/Receipt.json'))
            if not ok:
                self.timeout_cleanup_failure={'container':self.name,'cleanup_evidence':result['cleanup_evidence'],
                                              'script_exit_code':result['exit_code']}
            (folder/'Compiled_Timeout_v32.json').write_text(canonical(result))
            self.collect()
        return result


def recover_episode(containers,image,folder,*,runner=None):
    """Exactly one fresh echo probe; no task data, mounts, pulls or model retry.

    Called AFTER normal context exit/artifact preservation. Full-container
    removal is a final isolation step, never a reason to re-execute the episode.
    """
    assert image.startswith('sha256:') and 1<=len(containers)<=2
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    commands=[]
    def invoke(label,args,timeout=5):
        receipt=logged_process(args,folder/label,timeout=timeout,runner=runner)
        commands.append({'label':label,'receipt':str(folder/label/'Receipt.json')})
        return receipt
    def absent(name,label):
        r=invoke(label,['docker','container','ls','-a','--filter',f'name=^/{name}$','--format','{{.ID}} {{.State}}'])
        return r['exit_code']==0 and r['exception'] is None and not r['stdout'].strip()
    isolated={}
    for i,name in enumerate(dict.fromkeys(containers)):
        if not absent(name,f'old_{i}_before'):
            invoke(f'old_{i}_remove',['docker','rm','-f',name],timeout=10)
            isolated[name]=absent(name,f'old_{i}_after')
        else:isolated[name]=True
    name='wf-v32-health-'+uuid.uuid4().hex
    token='WF_V32_HEALTH_'+uuid.uuid4().hex
    health=invoke('echo',['docker','run','--name',name,'--pull','never','--network','none',
        '--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--memory','32m',
        '--memory-swap','32m','--cpus','0.25','--pids-limit','16','--entrypoint','/bin/sh',
        image,'-c','printf '+shlex.quote(token)],timeout=10)
    invoke('echo_remove',['docker','rm','-f',name])
    health_removed=absent(name,'echo_absent')
    echo_ok=health['exit_code']==0 and health['exception'] is None and health['stdout']==token
    server=None
    if not echo_ok:
        server=invoke('server_identity',['docker','version','--format','{{.Server.Version}}'])
    daemon_available=echo_ok or bool(server and server['exit_code']==0 and server['stdout'].strip())
    if echo_ok and health_removed and all(isolated.values()):action='CONTINUE'
    elif not daemon_available:action='STOP_DOCKER_UNAVAILABLE'
    else:action='PAUSE_ISOLATION_OR_HEALTH_UNCONFIRMED'
    result={'version':VERSION,'status':'ISOLATED' if action=='CONTINUE' else 'RECOVERY_UNCONFIRMED','batch_action':action,'echo_ok':echo_ok,
        'daemon_available':daemon_available,'daemon_crash_claim':False,
        'old_container_absent':isolated,'health_container_removed':health_removed,
        'health_probe_container_attempts':1,'model_requests':0,'episode_retry':False,
        'commands':commands,'evidence_path':str(folder/'Result.json')}
    (folder/'Result.json').write_text(canonical(result));return result


def batch_action(result):
    """Unknown sends/global budgets/other unresolved conditions stay stopping."""
    verdict=result.get('score',{}).get('verdict')
    if verdict=='UNVERIFIED' or (verdict=='INCOMPLETE' and result.get('status')!='INCOMPLETE'):return 'STOP_UNRESOLVED'
    if result.get('status')!='INCOMPLETE':
        return 'CONTINUE' if result.get('status') in ('FAIL','PASS','LOCKED_UNSCORED','FAIL_NO_FINISH','FAIL_NO_SUBMIT') else 'STOP_UNRESOLVED'
    recovery=result.get('executor_recovery') or {}
    if (recovery.get('batch_action')=='CONTINUE' and recovery.get('echo_ok') is True
        and recovery.get('health_container_removed') is True and recovery.get('old_container_absent')
        and all(recovery['old_container_absent'].values())):return 'CONTINUE'
    return recovery.get('batch_action','STOP_UNRESOLVED')


def run_batch(items,execute,record):
    """Small explicit integration point for NEW runners; old runners unchanged.

    No retries, no swallowed unknown-send exceptions; record before deciding
    whether to dispatch the next original item. No score-dependent selection.
    """
    for item in items:
        result=execute(item);record(item,result)
        action=batch_action(result)
        if action!='CONTINUE':return {'batch_action':action,'stopped_item':item}
    return {'batch_action':'COMPLETED'}
