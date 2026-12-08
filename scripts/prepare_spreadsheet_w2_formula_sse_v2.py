"""Repackage frozen formula experiment: only Teacher transport changes to v2."""
import argparse,hashlib,json,shutil,sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import prepare_spreadsheet_w2_formula_sse as previous
from failure_evo import teacher_sse_transport_v2 as transport
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_fixtures import read,save
OUT=ROOT/'runs/spreadsheet_w2_formula_sse_v2_20261203'
REPORT=ROOT/'reports/spreadsheet_w2_formula_sse_v2_20261203'
OLD=previous.OUT
capacity=previous.capacity;revision_wire=previous.revision_wire;check_boundary=previous.check_boundary
TRANSPORT_ACCEPTANCE=ROOT/'runs/spreadsheet_sse_dual_limits_20261203/attempt_01/Acceptance.json'


def prepare():
    previous.verify();OUT.mkdir(exist_ok=False);REPORT.mkdir(exist_ok=False)
    old=read(OLD/'Freeze.json');prefix=str(OLD.relative_to(ROOT))+'/'
    copied={}
    for name,sha in old['files'].items():
        if not name.startswith(prefix):continue
        suffix=name[len(prefix):]
        if suffix.startswith('zero_api/'):continue
        target=OUT/suffix;target.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(ROOT/name,target);assert digest(target)==sha;copied[suffix]=sha
    acceptance=read(TRANSPORT_ACCEPTANCE)
    assert acceptance['status']=='PASS' and acceptance['transport_sha256']==digest(ROOT/'FlowEvo/src/failure_evo/teacher_sse_transport_v2.py')
    assert acceptance['test_file_sha256']==digest(ROOT/'scripts/test_teacher_sse_dual_limits.py')
    p=read(OUT/'Protocol.json');p.update(run_id=OUT.name,
        predecessor_protocol_sha256=old['sha256'],teacher_transport=transport.VERSION,
        teacher_transport_limits=dict(transport.LIMITS),
        stage='Same formula acquisition and conditional Gate; Teacher dual raw/decoded SSE limits only',
        historical_unknown_reserves_usd=[.557364,.575151,.514704],
        old_unknown_reserve='All three old unknown requests remain in their own ledgers; no credit/offset/retry.',
        authorization='USER_DIRECTED_FREEZE_AND_START; matching signed file created after hash is known')
    save(OUT/'Protocol.json',p)
    history=read(OUT/'Historical_Cost_Disclosure.json');history.update(prior_unknown_teacher_sends=3,
        unknown_reserves_usd=[.557364,.575151,.514704],
        immediate_predecessor=OLD.name,immediate_predecessor_teacher_sends=1,
        immediate_predecessor_reason='LOCAL_FROZEN_RAW_SSE_CAP_REACHED; no complete candidate or usage',
        no_partial_content_added_to_teacher=True)
    save(OUT/'Historical_Cost_Disclosure.json',history)
    unchanged={name:sha for name,sha in copied.items() if name not in ('Protocol.json','Historical_Cost_Disclosure.json')}
    save(OUT/'Repackage_Identity.json',{'old_run':OLD.name,'old_protocol_sha256':old['sha256'],
        'unchanged_copied_assets':unchanged,'old_ledger_sha256':digest(OLD/'live/budget.jsonl'),
        'old_completion_sha256':digest(OLD/'postrun/Completion.json'),
        'old_request_state':'SEND_UNKNOWN','old_unknown_reserve_usd':.514704,
        'transport_acceptance_reference':str(TRANSPORT_ACCEPTANCE.relative_to(ROOT)),
        'transport_acceptance_sha256':digest(TRANSPORT_ACCEPTANCE),
        'teacher_wire_changed':False,'algorithm_prompt_cases_Gate_and_price_limits_changed':False,
        'Gate_bodies_read_during_preparation':False,'new_model_requests':0,'new_worker_calls':0})
    print(canonical({'prepared':True,'run_id':OUT.name,'transport':transport.VERSION,'limits':transport.LIMITS}))


def freeze():
    previous.verify();assert not (OUT/'Freeze.json').exists()
    a=read(OUT/'zero_api/Acceptance.json');assert a['status']=='PASS' and a['model_requests']==a['worker_calls']==0
    files=dict(read(OLD/'Freeze.json')['files']);files[str((OLD/'Freeze.json').relative_to(ROOT))]=digest(OLD/'Freeze.json')
    paths=[p for p in OUT.rglob('*') if p.is_file()]
    paths += [Path(__file__),ROOT/'scripts/run_spreadsheet_w2_formula_sse_v2.py',ROOT/'scripts/test_spreadsheet_w2_formula_sse_v2.py',
        ROOT/'FlowEvo/src/failure_evo/teacher_sse_transport_v2.py',ROOT/'scripts/test_teacher_sse_dual_limits.py',TRANSPORT_ACCEPTANCE,
        OLD/'live/budget.jsonl',OLD/'postrun/Completion.json',OLD/'postrun/Interruption_Audit.json']
    files.update({str(p.relative_to(ROOT)):digest(p) for p in paths})
    sha=hashlib.sha256(canonical(files).encode()).hexdigest();save(OUT/'Freeze.json',{'sha256':sha,'files':files})
    a=read(OLD/'Authorization_Template.json');a.update(approved=False,run_id=OUT.name,protocol_sha256=sha,user_approval_reference='')
    save(OUT/'Authorization_Template.json',a);print(sha)


def verify():
    previous.verify();f=read(OUT/'Freeze.json');assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name,sha in f['files'].items():assert digest(ROOT/name)==sha,name
    identity=read(OUT/'Repackage_Identity.json')
    for name,sha in identity['unchanged_copied_assets'].items():assert digest(OUT/name)==sha,name
    # Verify binding at the actual Runtime send function, not only config text.
    import run_spreadsheet_w2_formula_sse_v2 as run
    assert run.teacher_sse_transport.post_with_deadline is transport.post_with_deadline
    assert run.Runtime._send.__globals__['LIMITS']==transport.LIMITS
    assert run.Runtime._send.__globals__['post_with_deadline'] is run.routed_post
    try:transport.validated_limits({'max_response_bytes':4194304})
    except ValueError:pass
    else:raise AssertionError('LEGACY_LIMIT_NOT_REJECTED')
    return f['sha256']
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','freeze','verify']);result=globals()[p.parse_args().command]()
    if result:print(canonical({'status':'PASS','sha256':result,'teacher_transport':transport.VERSION,'legacy_limit_rejected':True}))
