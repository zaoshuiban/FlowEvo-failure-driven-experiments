import json,hashlib,time,os,fcntl,sys
from pathlib import Path
from .state import digest,atomic,Stage
from .binding import harnesses,resource_metadata
from .phase2_accounts import Accounts
from .actor_transport import ActorTransport
from .data_access import DevLoader
from .paired_runner import PairedRunner
from .statistics import summarize
from .local_dispatch import configure,run
def verify_freeze(path):
    f=json.loads(Path(path).read_text());payload={k:v for k,v in f.items() if k!='freeze_sha'}
    if digest(payload)!=f['freeze_sha']:raise ValueError('FREEZE_MANIFEST_DIGEST')
    for x in f['files']:
        p=Path(x['path'])
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=x['sha256']:raise ValueError('FROZEN_FILE_DRIFT')
    for x in f['core_byte_mirrors']:
        if Path(x['source']).read_bytes()!=Path(x['mirror']).read_bytes():raise ValueError('CORE_BYTE_DRIFT')
    return f
def check_authorization(auth,sha,now=None):
    now=time.time() if now is None else now
    if auth.get('confirmed_sha')!=sha:raise PermissionError('AUTHORIZATION_SHA_MISMATCH')
    if auth.get('ignition')!='正式点火启动' or auth.get('phase')!=2:raise PermissionError('PHASE2_IGNITION_REQUIRED')
    wanted={'actor_cap_microusd':8000000,'teacher_cap_microusd':0,'max_teacher_requests':0,'max_episodes':80,'independent_phase2':True,'future196_authorized':False}
    if any(auth.get(k)!=v for k,v in wanted.items()):raise PermissionError('AUTHORIZATION_SCOPE')
    end=auth.get('absolute_deadline')
    if type(end) not in (int,float) or min(end-now,43200)<36000:raise PermissionError('PHASE2_WINDOW_36000')
def preflight(freeze_path,config_path,out,authorization=None,dry_run=True):
    f=verify_freeze(freeze_path);c=json.loads(Path(config_path).read_text())
    if digest(c)!=f['config_sha']:raise ValueError('CONFIG_FREEZE_MISMATCH')
    h=harnesses(c);q,r=resource_metadata(c)
    if authorization is not None:check_authorization(authorization,f['freeze_sha'])
    elif not dry_run:raise PermissionError('PHASE2_IGNITION_AUTHORIZATION_REQUIRED')
    if not dry_run and (Path(out).resolve()!=Path(c['run_root']).resolve() or authorization.get('synthetic_fixture')):raise PermissionError('LIVE_RUN_BINDING')
    out=Path(out);out.mkdir(parents=True,exist_ok=True);configure(out/'Local_Dispatch.jsonl')
    key=os.environ.get('DEEPSEEK_API_KEY','');credential=bool(key.strip()) and not any(x.isspace() for x in key)
    health=run(['docker','run','--rm','--pull','never','--network','none','--memory','384m','--memory-swap','384m','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534','--tmpfs','/tmp:rw,size=128m',c['image'],'sh','-c','python -c "import openpyxl" && soffice --headless --version'],capture_output=True,timeout=30,kind='phase2_launcher_health')
    if health.returncode:raise RuntimeError('DOCKER_LO_HEALTH')
    result={'status':'DRY_RUN_PASS' if dry_run else 'PREFLIGHT_PASS','freeze_sha':f['freeze_sha'],'credential_present_and_well_formed':credential,'dev_resources_metadata':40,'Dev_body_reads':0,'private_reference_reads':0,'Future_reads':0,'teacher_cap_microusd':0,'teacher_calls':0,'actor_cap_microusd':8000000,'initial_window_required_seconds':36000,'per_send_remaining_seconds':640,'clock_created':False,'model_api':0,'official_scoring':0}
    atomic(out/'Preflight.json',result)
    if not dry_run and not credential:raise PermissionError('CREDENTIAL_REQUIRED_FOR_LIVE')
    return c,f,h,q,result
def freeze_result(out,c,f,h,q,accounts,rows,interrupted=False,reason=None):
    budget=accounts.budget_snapshot();requests=accounts.requests('actor');unknown=budget['request_unresolved_reserved_microusd']['actor']>0
    isolated=not interrupted and all(x['result'].get('isolation_confirmed') for x in rows)
    audit_path=Path(out)/'Dev_Read_Audit.jsonl';audit=[json.loads(x) for x in audit_path.read_text().splitlines()] if audit_path.exists() else []
    allowed={x['task_id'] for x in q}
    read_boundary=all(x.get('dataset_role')=='Dev' and x.get('task_id') in allowed for x in audit) and (accounts.stage.data['mock'] or bool(audit))
    result=summarize(q,rows,integrity={'no_leakage':read_boundary and not interrupted,'no_unresolved_cost':not unknown,'all_isolated':isolated})
    result['read_boundary_audit']={'registered_Dev_span_reads':len(audit),'all_identities_registered':read_boundary,'no_confirmed_boundary_violation':read_boundary and not interrupted,'mock_uses_synthetic_loader':accounts.stage.data['mock']}
    result.update(freeze_sha=f['freeze_sha'],mock=accounts.stage.data['mock'],status='BLOCKED' if interrupted or len(rows)!=80 else 'PHASE2_COMPLETE_AWAIT_REVIEW',stop_reason=reason or accounts.stage.data.get('stopped') or 'FULL_80_COMPLETE',budget_status=budget,teacher_api=0,official_scoring=0 if accounts.stage.data['mock'] else sum(x['result'].get('state')=='COMPLETED' for x in rows),actor_api=0 if accounts.stage.data['mock'] else sum(r.get('network_send_started') or r['status']=='settled' for r in requests.values()),mock_actor_requests=len(requests) if accounts.stage.data['mock'] else 0,h0_sha=f['h0_sha'],h_auto_sha=f['h_auto_sha'],harnesses_unchanged=True)
    result['model_api']=result['actor_api'];result['invoice_actual']=None
    result['cost_summary']={'new_actor_usage_settled_microusd':budget['settled_microusd']['actor'],'new_teacher_microusd':0,'prior_autoharness_series_settled_microusd':2974636,'prior_old_envelope_held_microusd':98196,'scope':'prior AutoHarness series, not all two-month project experiments','research_series_usage_estimate_microusd':None if result['mock'] else 2974636+budget['settled_microusd']['actor'],'unresolved_reservations':budget['request_unresolved_reserved_microusd'],'active_unused_envelopes':budget['active_episode_additional_unused_microusd'],'invoice_actual':None}
    atomic(Path(out)/'Phase2_Result.json',result);atomic(Path(out)/'H_auto_Unchanged.json',h['H_auto'])
    from .reports import write_report
    write_report(Path(out)/'Phase2_Result.md',result)
    atomic(Path(out)/'Run_Closed.json',{'status':result['status'],'freeze_sha':f['freeze_sha'],'no_more_task_access':True})
    return result
def launch(freeze_path,config_path,out,authorization=None,dry_run=True):
    if dry_run:return preflight(freeze_path,config_path,out,authorization,True)[-1]
    out=Path(out)
    if (out/'Phase2_Deadline.json').exists():raise RuntimeError('EXISTING_PHASE2_NO_AUTOMATIC_RESUME')
    out.mkdir(parents=True,exist_ok=True)
    with (out/'Live_Run_Lease.lock').open('a+b') as lease:
        try:fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:raise RuntimeError('PHASE2_ALREADY_RUNNING') from None
        c,f,h,q,_=preflight(freeze_path,config_path,out,authorization,False)
        if (out/'Phase2_Deadline.json').exists():raise RuntimeError('EXISTING_PHASE2_NO_AUTOMATIC_RESUME')
        # No Dev bodies or references are opened before credentials and metadata/resource checks.
        stage=Stage(out/'Phase2_Deadline.json',f['freeze_sha'],authorization,ignite=True,mock=False)
        atomic(out/'Run_Capability.json',{'config_sha':digest(c),'freeze_sha':f['freeze_sha']})
        accounts=Accounts(out/'ledgers',stage);transport=ActorTransport(accounts,out,live_permit=True)
        loader=DevLoader(config_path,{x['task_id'] for x in q},live_permit=True);runner=PairedRunner(transport,q,loader,c['image'],out/'paired',config_path=config_path,live_permit=True)
        try:rows=runner.run(h)
        except BaseException as exc:
            if not stage.reload()['stopped']:stage.stop(type(exc).__name__)
            rows=json.loads((out/'paired/Phase2_Results.json').read_text()) if (out/'paired/Phase2_Results.json').exists() else []
            freeze_result(out,c,f,h,q,accounts,rows,True,type(exc).__name__);raise
        return freeze_result(out,c,f,h,q,accounts,rows)
