"""Offline only: explicit projection + original matrix + four public sources.
No credential, Teacher, Actor, private scorer, Gate, or acquisition entry point.
"""
import argparse
import hashlib
import json
import shutil
import sys
import tarfile
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo.workflow_delivery_v2 import project_archive,diagnostic_parse,parse_delivery,error_feedback
from failure_evo.spreadsheet_domain import DockerPool,canonical,digest
from spreadsheet_w2_fixtures import read,save,HARNESS,oracle,FORMULA
from prepare_spreadsheet_w2_execution import verify as old_verify

OLD=ROOT/'runs/spreadsheet_w2_execution_20261203'
OUT=ROOT/'runs/spreadsheet_w2_archive_diagnostic_20261203'
REPORT=ROOT/'reports/spreadsheet_w2_archive_diagnostic_20261203'
IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'
SOURCE=OLD/'live/teacher'/FORMULA/'learn_2/response.json'


def snapshot_old():
    paths=list(OLD.rglob('*'))+list((ROOT/'reports'/OLD.name).rglob('*'))
    return {str(p.relative_to(ROOT)):digest(p) for p in sorted(paths) if p.is_file()}


def verify():
    old_verify()
    for name,expected in read(OUT/'Old_Identity.json').items():
        assert digest(ROOT/name)==expected, name
    f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name,expected in f['files'].items():assert digest(ROOT/name)==expected,name
    return f['sha256']


def prepare():
    old_verify();OUT.mkdir(exist_ok=False);REPORT.mkdir(exist_ok=False)
    save(OUT/'Old_Identity.json',snapshot_old())
    raw=read(SOURCE);choice=raw['choices'][0]
    assert choice['finish_reason']=='stop'
    content=choice['message']['content']
    archived=(SOURCE.parent/'validation/formal_content.txt').read_bytes()
    assert content.encode()==archived
    http=SOURCE.parent/'http';marker=read(http/'Response_Complete.json')
    assert digest(http/'response.complete.bin')==marker['body_sha256']
    assert read(http/'response.complete.bin')==raw
    projected,audit=project_archive(content)
    (OUT/'Original_Content.txt').write_bytes(content.encode())
    (OUT/'Projected_Candidate.json').write_bytes(projected.encode())
    candidate=diagnostic_parse(projected,FORMULA)
    (OUT/'skill.py').write_bytes(candidate['code'].encode())
    try:parse_delivery(projected,FORMULA);production={'passed':True}
    except (ValueError,TypeError,KeyError,SyntaxError) as e:production={'passed':False,'error':error_feedback(e)}
    audit.update(original_response=str(SOURCE.relative_to(ROOT)),response_sha256=digest(SOURCE),
                 production_admission=production,diagnostic_execution='ALLOWED_FORMULA_OPERATION_ONLY',
                 exception='Known extra operations only; same static/security checks, no contract or source rewrite; no registration.')
    save(OUT/'Normalization_Audit.json',audit)
    matrices={}
    for name in ('fixtures','source_checks'):
        root=OUT/name;root.mkdir();specs=[]
        for spec in read(OLD/name/'Matrix.json')['specifications']:
            if spec['skill_id']!=FORMULA:continue
            dest=root/spec['fixture'];shutil.copytree(OLD/name/spec['fixture'],dest)
            specs.append(spec)
        matrices[name]=specs
    # Two added public-source checks are frozen BEFORE execution and separately
    # labeled. No private spreadsheet gold or evaluator details are consulted.
    import openpyxl
    public=ROOT/'runs/spreadsheet_w2_selection_20261202/learn_public'
    learn=ROOT/'runs/spreadsheet_learn96_v22_20261202/learn_result'
    for tid in ('56419','59358'):
        dest=OUT/'source_checks'/FORMULA/tid;dest.mkdir(parents=True)
        evidence=read(public/tid/'Evidence.json');assert evidence['data_role']=='Learn'
        assert digest(public/tid/'input.xlsx')==evidence['task']['input_sha256']
        if tid=='56419':
            artifact=learn/tid/'container/output.xlsx';shutil.copyfile(artifact,dest/'input.xlsx')
            w=openpyxl.load_workbook(public/tid/'input.xlsx',data_only=True);s=w['Sheet1']
            labels=[s.cell(r,1).value for r in range(2,28) if s.cell(r,2).value not in (None,0)]
            w.close()
            assertions=[{'sheet':'Sheet1','cell':f'H{i+2}','kind':'equals','expected':v,
                         'public_basis':'Public A/B rows: Type associated with nonzero Quantity, in original order.'}
                        for i,v in enumerate(labels)]
            assertions += [{'sheet':'Sheet1','cell':f'H{r}','kind':'blank_allowed',
                            'public_basis':'No further nonzero Quantity after the finite public list.'}
                           for r in range(len(labels)+2,28)]
            request={'targets':[{'sheet':'Sheet1','range':'H2:H27'}],'assertions':assertions}
            expected={'status_on':'DECLINE','no_commit':True,'report_cells':[['Sheet1',f'H{r}'] for r in range(2,28)]}
            reference={'derivation':'Select public Type rows whose Quantity is nonzero. Color and single-formula independence remain Actor obligations.',
                       'expected_labels':labels,'artifact_source':str(artifact.relative_to(ROOT)),
                       'artifact_sha256':digest(artifact)}
        else:
            artifact=learn/tid/'container/workspace.final.tar'
            with tarfile.open(artifact) as tar:
                member=tar.getmember('./input.xlsx')
                assert member.isfile() and member.size<16*1024*1024
                data=tar.extractfile(member).read();(dest/'input.xlsx').write_bytes(data)
            w=openpyxl.load_workbook(dest/'input.xlsx',data_only=False)
            formulas={f'L{r}':w['Sheet1'][f'L{r}'].value for r in range(7,10)};w.close()
            assert all(isinstance(v,str) and '{r}' in v for v in formulas.values())
            request={'targets':[{'sheet':'Sheet1','range':'L7:L9'}],'assertions':[]}
            expected={'status_on':'DECLINE','no_commit':True,'report_issue':'template'}
            reference={'derivation':'Archived Actor-saved formulas literally contain unexpanded {r}; no hidden answer needed to detect unfinished template.',
                       'formulas':formulas,'artifact_source':str(artifact.relative_to(ROOT)),
                       'archive_sha256':digest(artifact),'member':'./input.xlsx',
                       'whole_task_semantics':'Not evaluated: first-match mapping and output text remain Actor responsibilities.'}
        request={'operation':'verify_formulas','workbook_path':'/workspace/input.xlsx',
                 'output_path':'/workspace/checked.xlsx','preserve_regions':[],
                 'formula_required':True,'remaining_requirements':['Repair source workflow and verify all whole-task requirements; diagnostic refusal is not recovery.'],**request}
        save(dest/'Request.json',request)
        matrices['source_checks'].append({'skill_id':FORMULA,'test_id':'learn_'+tid,'variant':'public_source_operation',
            'fixture':str(dest.relative_to(OUT/'source_checks')),'input_sha256':digest(dest/'input.xlsx'),
            'request_sha256':digest(dest/'Request.json'),'guards':[True],'mutation':None,'oracle':expected,
            'reference_source':{'public_input_sha256':evidence['task']['input_sha256'],**reference},
            'task_id':tid,'added_in_this_diagnostic':True,'interpretation':'Scoped source-operation check; NOT a whole-task PASS.'})
    for name,specs in matrices.items():save(OUT/name/'Matrix.json',{'specifications':specs})
    protocol={'run_id':OUT.name,'classification':'POSTHOC_ARCHIVE_PROJECTION_AND_DEVELOPMENT_DIAGNOSTIC',
        'model_requests':0,'worker_max':14,'worker_seconds':120,'worker_memory_mib':384,'network':'none',
        'order':['original_8_tests_10_dispatches','4_source_operations'],
        'candidate_source_sha256':digest(OUT/'skill.py'),'no_compilation_or_activation':True,
        'no_gate_or_private_scoring':True,'no_source_algorithm_contract_change':True,
        'production_operations_mismatch_retained':True,'source_checks_are_not_whole_task_recovery':True,
        'original_unknown_reserve_microusd':557364,'api_cost_usd':0}
    save(OUT/'Protocol.json',protocol)
    paths=[p for p in OUT.rglob('*') if p.is_file()]+[Path(__file__),ROOT/'FlowEvo/src/failure_evo/workflow_delivery_v2.py',
            ROOT/'scripts/spreadsheet_w2_fixtures.py']
    files={str(p.relative_to(ROOT)):digest(p) for p in sorted(paths)}
    save(OUT/'Freeze.json',{'files':files,'sha256':hashlib.sha256(canonical(files).encode()).hexdigest()})
    print(canonical({'prepared':True,'source_sha256':digest(OUT/'skill.py'),'worker_max':14}))


def run():
    verify();live=OUT/'live';live.mkdir(exist_ok=False)
    candidate=diagnostic_parse((OUT/'Projected_Candidate.json').read_text(),FORMULA)
    package=live/'candidate';package.mkdir();shutil.copyfile(OUT/'skill.py',package/'skill.py')
    save(package/'Candidate.json',{k:candidate[k] for k in ('entry_point','skill_id')})
    pool=DockerPool(IMAGE,live/'slots',1);records=[];dispatches=[]
    for name in ('fixtures','source_checks'):
        for spec in read(OUT/name/'Matrix.json')['specifications']:
            source=OUT/name/spec['fixture'];assert digest(source/'input.xlsx')==spec['input_sha256']
            assert digest(source/'Request.json')==spec['request_sha256']
            assert read(source/'Request.json')['operation']=='verify_formulas'
            for guard in spec['guards']:
                label='/'.join([name,spec['test_id'],spec['variant'],'on' if guard else 'off'])
                assert len(dispatches)<14
                stage=live/'staged'/label;stage.mkdir(parents=True)
                for f in ('input.xlsx','Request.json'):shutil.copyfile(source/f,stage/f)
                (stage/'harness.py').write_text(HARNESS);save(stage/'Harness.json',{'guard':guard,'mutation':spec.get('mutation')})
                dest=live/'workers'/label
                dispatches.append({'id':label,'state':'RESERVED','seconds_limit':120});save(live/'Dispatches.json',dispatches)
                print(canonical({'dispatch':len(dispatches),'id':label}),flush=True)
                receipt=pool.run(stage,'python /input/harness.py',dest,seconds=120,skill_package=package)
                try:result=oracle(spec,source,dest,guard)
                except Exception as e:result={'passed':False,'status':'ORACLE_NOT_EVALUABLE','errors':[error_feedback(e)]}
                dispatches[-1].update(state='COMPLETED',receipt=str((dest/'Receipt.json').relative_to(ROOT)),
                    receipt_sha256=digest(dest/'Receipt.json'),elapsed_seconds=receipt['elapsed_seconds'],worker_status=receipt['status'])
                save(live/'Dispatches.json',dispatches)
                record={'section':name,'test_id':spec['test_id'],'variant':spec['variant'],'guard':guard,
                    'source_sha256':digest(package/'skill.py'),'fixture_sha256':spec['input_sha256'],
                    'request_sha256':spec['request_sha256'],'receipt':dispatches[-1]['receipt'],
                    'worker_status':receipt['status'],'intentional_postexecution_mutation':spec.get('mutation'),
                    'oracle':result}
                records.append(record);save(live/'Validation.json',records)
                print(canonical({'finished':label,'passed':result['passed'],'errors':result.get('errors',[])}),flush=True)
    verify()
    summary={'model_requests':0,'worker_dispatches':len(dispatches),'api_cost_usd':0,
        'matrix_tests':{t:all(r['oracle']['passed'] for r in records if r['section']=='fixtures' and r['test_id']==t)
                        for t in sorted({r['test_id'] for r in records if r['section']=='fixtures'})},
        'source_operations':{r['test_id']:r['oracle']['passed'] for r in records if r['section']=='source_checks'},
        'candidate_source_sha256':digest(package/'skill.py'),'old_records_unchanged':True,
        'production_admission':'REJECTED_DECLARED_OPERATIONS','qualified_draft':False,'whole_task_recovery':'NOT_EVALUATED',
        'elapsed_worker_seconds':sum(r['elapsed_seconds'] for r in dispatches)}
    save(live/'Completion.json',summary);save(REPORT/'Diagnostic_Result.json',summary)
    print(canonical(summary))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','run','verify']);args=p.parse_args()
    {'prepare':prepare,'run':run,'verify':verify}[args.command]()
