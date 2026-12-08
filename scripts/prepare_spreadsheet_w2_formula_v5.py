"""Zero-provider v5 preparation and bounded archive diagnostics, then freeze.

No command in this file sends a model request. Gate trajectories are read only
for the two-task audit, never projected into the Teacher request.
"""
import argparse
import copy
import hashlib
import io
import json
import shutil
import sys
import tarfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import prepare_spreadsheet_w2_formula_sse_v2 as previous
import prepare_spreadsheet_w2_formula_sse as wire_base
from failure_evo.workflow_delivery_v5 import (VERSION,FORMULA,PREFIX,interface,skeleton,
    closed_schema_instruction,parse_delivery)
from failure_evo.spreadsheet_domain import canonical,digest,DockerPool
from failure_evo import teacher_sse_transport_v2 as transport
from spreadsheet_w2_fixtures import read,save
from spreadsheet_w2_validation_v5 import make_additional_fixtures,run_additional
OUT=ROOT/'runs/spreadsheet_w2_formula_v5_20261204'
REPORT=ROOT/'reports/spreadsheet_w2_formula_v5_20261204'
OLD=previous.OUT
CANDIDATE=OLD/'live/teacher'/FORMULA/'learn_0/validation/Candidate.json'
IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'
capacity=wire_base.capacity
check_boundary=wire_base.check_boundary


def revision_wire(initial,content,feedback):
    wire=copy.deepcopy(initial);p=json.loads(wire['messages'][1]['content'])
    p.pop('prior_archived_candidate',None);p.pop('prior_archive_public_diagnostic',None)
    p['revision']={'previous_formal_content':content,'public_validation_feedback':feedback,
        'instruction':'Submit complete replacement after addressing actual feedback; no synthetic execution claims.'}
    p.pop('zz_final_delivery_rule',None);p['zz_final_delivery_rule']=closed_schema_instruction(FORMULA)
    wire['messages'][1]['content']=canonical(p);check_boundary(wire);capacity(wire);return wire


def audit_two_tasks():
    import openpyxl
    rows=[];refs={}
    for tid in ('409-45','53167'):
        for group in ('B24','single_formula_recalc_public_checks'):
            d=OLD/'live/gate'/group/tid;commands=[]
            for p in sorted((d/'episode').glob('response_*.json'),key=lambda p:int(p.stem.split('_')[-1])):
                j=read(p);calls=j['choices'][0]['message'].get('tool_calls',[]) or []
                for c in calls:
                    fn=c['function'];commands.append({'request_index':int(p.stem.split('_')[-1]),
                        'response':str(p.relative_to(ROOT)),'tool':fn['name'],'arguments':json.loads(fn['arguments'])})
            receipts=[]
            for p in sorted((d/'container').glob('tool_*/Receipt.json')):
                j=read(p);stderr=p.parent/'stderr';stdout=p.parent/'stdout'
                receipts.append({'path':str(p.relative_to(ROOT)), 'status':j.get('status'),
                    'executed':j.get('executed'),
                    'stderr':stderr.read_text() if stderr.is_file() else j.get('stderr',''),
                    'stdout':stdout.read_text() if stdout.is_file() else j.get('stdout',''),
                    'stderr_reference':str(stderr.relative_to(ROOT)) if stderr.is_file() else None})
            audited_files=list((d/'episode').glob('*.json'))+list((d/'container').glob('tool_*/Receipt.json'))
            for pattern in ('tool_*/stderr','tool_*/stdout','tool_*/Public_Feedback.json'):
                audited_files+=list((d/'container').glob(pattern))
            audited_files += [d/'Public_Task.json',d/'container/workspace.final.tar',d/'.private/Result.json']
            refs.update({str(p.relative_to(ROOT)):digest(p) for p in audited_files})
            row={'task_id':tid,'group':group,'public_task':read(d/'Public_Task.json'),
                'locked':read(d/'episode/Locked.json'),'original_score':read(d/'.private/Result.json'),
                'commands':commands,'receipts':receipts,
                'invoker_command_count':sum('/skills/invoke.py' in x['arguments'].get('command','') for x in commands),
                'datetime_serialization_failures':sum('Object of type datetime is not JSON serializable' in r['stderr'] for r in receipts)}
            if tid=='409-45':
                # Compare only public example and preserved outputs, no golden workbook.
                tables={}
                with tarfile.open(d/'container/workspace.final.tar') as archive:
                    for filename,sheet in [('input.xlsx','desired result'),('output.xlsx','DATA')]:
                        member=next(m for m in archive.getmembers() if m.name.lstrip('./')==filename)
                        w=openpyxl.load_workbook(io.BytesIO(archive.extractfile(member).read()),data_only=False)
                        ws=w[sheet];tables[filename]=[[str(ws.cell(r,c).value) if ws.cell(r,c).value is not None else None for c in range(1,6)] for r in range(1,20)];w.close()
                row['public_example_and_output_rows']=tables
            rows.append(row)
    save(OUT/'audit/Two_Task_Trajectories.json',rows);save(OUT/'audit/Evidence_Hashes.json',refs)
    save(OUT/'audit/Findings.json',{'409-45':{'B':'PASS, 9 requests','R':'FAIL after finish, 11 requests, zero skill calls',
        'observed':'R removes every blank A:E row, including block separators visible in public desired result; B preserves separator rows 4 and 8. R headers move to rows 1/4/7 vs public 1/5/9.',
        'node':'TRANSFORM / WRITE layout; public-example VERIFY missed',
        'causality':'Single stochastic pair does not establish that catalog exposure caused this strategy. No code execution benefit/harm can be attributed for this task.'},
        '53167':{'B':'PASS, 5 requests; public CSV recalc then correct subtraction direction and finish',
        'R':'FAIL_NO_FINISH / INPUT_BUDGET, 29 requests; NOT zero invocation',
        'observed':'8 invoker attempts; 2 pre-entry policy rejects (operation missing, .json output_path); 6 candidate entries fail datetime serialization. No complete invocation record means no complete return, not no execution.',
        'node':'API argument discovery, return serialization and repeated recovery; formula correctness of the unfinished R workbook is not rescored here'},
        'teacher_projection':'None of these Gate trajectories, scores, workbook values or task-specific fixes enters Teacher. Only generic v5 interface requirements and synthetic public fixtures do.',
        'new_model_requests':0,'new_scores':0})


def prepare():
    previous.verify();OUT.mkdir(exist_ok=False);REPORT.mkdir(exist_ok=False)
    for name in ('fixtures','source_checks'):shutil.copytree(OLD/name,OUT/name)
    for name in ('Gate_Metadata_Freeze.json','Invocation_Interface.json'):shutil.copyfile(OLD/name,OUT/name)
    make_additional_fixtures(OUT/'fixtures')
    candidate=read(CANDIDATE);save(OUT/'archive/Original_Candidate.json',candidate)
    adapter=copy.deepcopy(candidate);adapter['l2_workflow']=skeleton(FORMULA)['l2_workflow']
    # Local test fixture only. No learned-code edits, no production qualification.
    save(OUT/'archive/Diagnostic_L2_Adapter.json',adapter)
    save(OUT/'archive/Adapter_Audit.json',{'role':'HOST_TEST_FIXTURE_NOT_MODEL_CANDIDATE',
        'changed_fields':['/l2_workflow'],'source_sha256':hashlib.sha256(candidate['code'].encode()).hexdigest(),
        'code_unchanged':candidate['code']==adapter['code'],'original_path':str(CANDIDATE.relative_to(ROOT)),
        'original_sha256':digest(CANDIDATE),'qualified':False,'admission':'NOT_ATTEMPTED'})
    audit_two_tasks()
    old_files={str(p.relative_to(ROOT)):digest(p) for p in OLD.rglob('*') if p.is_file()}
    save(OUT/'Old_Run_Hashes.json',old_files)
    print(canonical({'prepared':True,'model_requests':0,'worker_calls':0}))


def diagnose():
    out=OUT/'zero_api/archive_interface';out.mkdir(parents=True,exist_ok=False)
    ledger=[];pool=DockerPool(IMAGE,OUT/'zero_api/slots',1)
    def dispatch(label):
        if len(ledger)>=4:raise RuntimeError('FOUR_OFFLINE_WORKER_CAP')
        ledger.append({'label':label,'status':'RESERVED'});save(OUT/'zero_api/Worker_Dispatches.json',ledger)
    rows=run_additional(OUT/'archive/Diagnostic_L2_Adapter.json',OUT/'fixtures',out,pool,dispatch)
    for r,l in zip(rows,ledger):l.update(status=r['worker_status'],receipt=r['receipt'],receipt_sha256=digest(r['receipt']))
    save(OUT/'zero_api/Worker_Dispatches.json',ledger)
    print(canonical({'worker_calls':len(rows),'tests':[(r['test_id'],r['guard'],r['oracle']['passed']) for r in rows],
        'qualified':False,'original_code_unchanged':True}))


def build():
    """Prepare the concrete paid plan only after offline execution evidence exists."""
    rows=read(OUT/'zero_api/archive_interface/V5_Validation.json');assert len(rows)==4
    wire=read(OLD/'teacher_previews'/f'{FORMULA}.json');p=json.loads(wire['messages'][1]['content'])
    p['prior_archived_candidate']=read(OUT/'archive/Original_Candidate.json')
    feedback=[]
    for section,name in [('counterfactual','fixtures'),('source','source_checks')]:
        val=CANDIDATE.parent/section/'Validation.json';specs=read(OLD/name/'Matrix.json')['specifications']
        for row in read(val):
            spec=next(s for s in specs if s['test_id']==row['test_id'] and s['variant']==row['variant'])
            feedback.append({'test_id':row['test_id'],'guard':row['guard'],'execution':'EXECUTED',
                'request':read(OLD/name/spec['fixture']/'Request.json'), 'public_oracle':spec['oracle'],
                'actual_return':row['oracle'].get('candidate_result'),'passed':row['oracle']['passed'],
                'errors':row['oracle'].get('errors',[]),'receipt_sha256':digest(row['receipt'])})
    for row in rows:
        receipt=read(row['receipt'])
        feedback.append({'test_id':row['test_id'],'guard':row['guard'],'execution':'EXECUTED',
            'request':row['request'],'actual_return':row['oracle'].get('candidate_result'),
            'passed':row['oracle']['passed'],'errors':row['oracle']['errors'],
            'worker_status':row['worker_status'],'stderr':receipt.get('stderr',''),
            'receipt_sha256':digest(row['receipt']),
            'provenance':'Synthetic public fixture; unchanged archived code; L2 metadata replaced only in HOST_TEST_FIXTURE.'})
    p['prior_archive_public_diagnostic']={'records':feedback,'private_material_used':False,
        'interpretation':'Existing 14 local checks passed under v4; new interface tests are additional requirements. No whole-task recovery claim.'}
    p.pop('archive_mapping_provenance',None)
    p['delivery_schema']=skeleton(FORMULA)
    p['new_run_instruction']='Formula v5 revision from paid archived v2 learn_0 plus actual public feedback. Not from scratch; no binding package; no Gate task or answer in this request.'
    p['v5_interface']=interface();p.pop('zz_final_delivery_rule',None);p['zz_final_delivery_rule']=closed_schema_instruction(FORMULA)
    wire['messages'][0]['content']='Implement the bounded formula skill from public Learn evidence and executed public fixture feedback. No Gate or private answers. '+closed_schema_instruction(FORMULA)
    wire['messages'][1]['content']=canonical(p);check_boundary(wire)
    save(OUT/'teacher_previews'/f'{FORMULA}.json',wire)
    save(OUT/'Archive_Public_Feedback.json',p['prior_archive_public_diagnostic'])
    revision=revision_wire(wire,canonical(p['prior_archived_candidate']),{'public_case_feedback':feedback})
    save(OUT/'Revision_Request_Preview.json',revision)
    save(OUT/'Tokenizer_Audit.json',{'initial':capacity(wire),'revision_example':capacity(revision),
        'generation_reserve':32768,'real_tokenizer':'existing pinned DeepSeek v4 tokenizer',
        'every_real_request_rechecked':True,'preview_not_guarantee_for_unbounded_future_feedback':True})
    protocol=read(OLD/'Protocol.json');protocol.update(run_id=OUT.name,predecessor_protocol_sha256=read(OLD/'Freeze.json')['sha256'],
        stage='v5 formula interface correction and exposed Gate24 DEVELOPMENT recheck only',
        static_validation=VERSION,teacher_max=2,gate_episodes_max=48,gate_actor_requests_max=1536,
        gate_actor_tools_max=6144,gate_scores_max=48,local_probe_total_max=42,preparation_probe_cap=4,
        local_probe_derivation='4 offline archive probes + 2 versions*(10 original matrix variants + 2 unknown-kind guard variants + 1 datetime production invocation + 1 L2 example production invocation + 4 source checks + 1 compile binding)=42',
        gate_worst_upper_usd=48*.0984,usd_cap=7,authorization='PENDING_NEW_RUN_AND_SHA_AUTHORIZATION',
        acquisition_selection='Formula only; at most one complete correction and one actual-feedback revision; first passing version frozen.',
        price_rechecked_date='2026-12-04',new_paid_calls=0,
        Gate24_role='Previously exposed DEVELOPMENT recheck; not independent confirmation. No task material or score detail sent to Teacher.',
        Gate14_Dev_Future='Not scheduled by this Run',
        L2_policy='Two consecutive DECLINE results -> stop skill, return to native Python within same budget. Instruction only; compliance audited from actual trajectory, not claimed enforced.',
        validation_amendments=['Strict parse and real production invocation of embedded L2 public example',
            'All assertion enums and xlsx vs JSON path roles explicit',
            'Unsupported kind produces actionable structured issues in both guards',
            'Actual datetime cell returns serialize through unchanged production invoker'],
        prior_known_results='B24=12/24 R24=7/24 retained; not overwritten or pooled as same version')
    protocol['total_worst_upper_usd']=protocol['teacher_worst_upper_usd']+protocol['gate_worst_upper_usd']
    protocol['admission'].update(execution_order='B24 -> formula R24 -> offline review -> STOP',B_episodes=24,
        package_R_max=0,without_revisions_max=48,with_revisions_max=48,heldout14_not_opened_until_package_freeze=True)
    save(OUT/'Protocol.json',protocol)
    history=read(OLD/'Historical_Cost_Disclosure.json');history.update(immediate_predecessor=OLD.name,
        immediate_predecessor_teacher_sends=1,immediate_predecessor_full_cost_reference=str((OLD/'postrun/Full_Resource_Accounting.json').relative_to(ROOT)),
        new_start='Archived successful-v4 learn_0 + 14 existing local receipts + 4 new public interface probes; NOT first-shot acquisition.',
        old_reserves_preserved=True,no_old_budget_credit=True)
    save(OUT/'Historical_Cost_Disclosure.json',history)
    print(canonical({'teacher_max':2,'Actor_max':1536,'episodes':48,'usd_cap':7,'worst_upper_usd':protocol['total_worst_upper_usd'], 'capacity':capacity(wire)}))


def old_unchanged():
    return all(digest(ROOT/p)==sha for p,sha in read(OUT/'Old_Run_Hashes.json').items())


def freeze():
    previous.verify();assert old_unchanged();assert not (OUT/'Freeze.json').exists()
    a=read(OUT/'zero_api/Acceptance.json');assert a['status']=='PASS' and a['model_requests']==0 and a['worker_calls']==4
    files=dict(read(OLD/'Freeze.json')['files']);files[str((OLD/'Freeze.json').relative_to(ROOT))]=digest(OLD/'Freeze.json')
    paths=[p for p in OUT.rglob('*') if p.is_file() and p.suffix!='.lock']
    paths += [Path(__file__),ROOT/'FlowEvo/src/failure_evo/workflow_delivery_v5.py',
        ROOT/'scripts/spreadsheet_w2_validation_v5.py',ROOT/'scripts/run_spreadsheet_w2_formula_v5.py',
        ROOT/'scripts/test_spreadsheet_w2_formula_v5.py',CANDIDATE]
    files.update({str(p.relative_to(ROOT)):digest(p) for p in paths})
    sha=hashlib.sha256(canonical(files).encode()).hexdigest();save(OUT/'Freeze.json',{'sha256':sha,'files':files})
    a=read(OLD/'Authorization_Template.json');p=read(OUT/'Protocol.json')
    for k in ('run_id','teacher_max','usd_cap','online_wall_seconds','deadline','gate_episodes_max'):a[k]=p[k]
    a.update(approved=False,protocol_sha256=sha,actor_max=p['gate_actor_requests_max'],local_probes_max=p['local_probe_total_max'],user_approval_reference='')
    save(OUT/'Authorization_Template.json',a);print(sha)


def verify():
    previous.verify();f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for path,sha in f['files'].items():assert digest(ROOT/path)==sha,path
    assert old_unchanged()
    import run_spreadsheet_w2_formula_v5 as run
    from spreadsheet_w2_validation_v5 import validate_candidate
    assert run.validate.__globals__['parse_delivery'] is parse_delivery
    assert run.validate.__globals__['validate_candidate'] is validate_candidate
    assert run.Runtime._send.__globals__['LIMITS']==transport.LIMITS
    return f['sha256']


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','diagnose','build','freeze','verify'])
    result=globals()[p.parse_args().command]()
    if result:print(canonical({'status':'PASS','sha256':result}))
