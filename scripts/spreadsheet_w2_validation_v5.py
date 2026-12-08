"""Original 8 matrix IDs + source checks, with three v5 interface exercises.

The new datetime and L2-example tests use the unchanged production invoker.
No default=str encoder hides failures. Unsupported-kind tests run guard on/off.
No provider or evaluation launcher is reachable from this module.
"""
import copy
import json
import shlex
import shutil
from pathlib import Path
from failure_evo.workflow_delivery_v5 import (parse_delivery, extract_interface, KINDS,
                                             return_faults, FORMULA, VERSION)
from failure_evo.workflow_skill_package import WorkflowSkillPackage, export_packages
from failure_evo.spreadsheet_domain import digest, canonical
import spreadsheet_w2_fixtures as fixtures
from spreadsheet_w2_validation_v4 import validate_candidate as original_validate
from spreadsheet_w2_fixtures import read, save


def make_additional_fixtures(root):
    """Only public interface fixtures; no Gate workbook or scoring material."""
    import datetime
    import openpyxl
    root=Path(root);base=root/FORMULA/'normal_scalar_formula/base';specs=[]
    for tid in ('unsupported_argument_actionability','datetime_cell_serialization'):
        folder=root/FORMULA/tid/'base';folder.mkdir(parents=True,exist_ok=False)
        shutil.copyfile(base/'input.xlsx',folder/'input.xlsx')
        req=read(base/'Request.json')
        if tid=='unsupported_argument_actionability':
            req['assertions'][0]['kind']='unsupported_kind_v5'
            guards=[True,False]
        else:
            w=openpyxl.load_workbook(folder/'input.xlsx');w['Data']['A2']=datetime.datetime(2024,2,29,13,14,15)
            w['Data']['A2'].number_format='yyyy-mm-dd hh:mm:ss';w['Data']['D2']='=A2'
            w['Data']['D2'].number_format='yyyy-mm-dd hh:mm:ss';w.save(folder/'input.xlsx');w.close()
            req['targets']=[{'sheet':'Data','range':'A2'},{'sheet':'Data','range':'D2'}]
            req['assertions']=[];req['formula_required']=False;guards=[True]
        save(folder/'Request.json',req)
        specs.append({'test_id':tid,'fixture':str(folder.relative_to(root)), 'guards':guards,
            'input_sha256':digest(folder/'input.xlsx'),'request_sha256':digest(folder/'Request.json'),
            'reference':'Public fixed fixture, no candidate-defined expected or Gate material',
            'expected_datetime':'2024-02-29T13:14:15' if tid=='datetime_cell_serialization' else None})
    save(root/'V5_Cases.json',{'version':VERSION,'specifications':specs})
    return specs


def result_oracle(tid,result,output,fixture,spec):
    """Independent, typed return and artifact checks; called only after execution."""
    errors=[];output=Path(output);fixture=Path(fixture)
    if not isinstance(result,dict):return ['NO_COMPLETE_JSON_RETURN']
    if return_faults(result):errors.append('UNRESOLVED_RETURN_EXCEPTION')
    if result.get('task_complete_claim') is not False:errors.append('FALSE_WHOLE_TASK_CLAIM')
    if not (output/'input.xlsx').is_file() or digest(output/'input.xlsx')!=digest(fixture/'input.xlsx'):
        errors.append('ORIGINAL_INPUT_CHANGED')
    if tid=='unsupported_argument_actionability':
        if result.get('status') not in ('ERROR','DECLINE'):errors.append('UNSUPPORTED_KIND_MUST_REJECT')
        if result.get('committed') is not False:errors.append('STRUCTURAL_REJECTION_MUST_NOT_COMMIT')
        issues=result.get('issues');matches=[]
        if isinstance(issues,list):
            matches=[x for x in issues if isinstance(x,dict) and x.get('code')=='UNSUPPORTED_ARGUMENT'
                and x.get('path')=='/assertions/0/kind' and x.get('actual_value')=='unsupported_kind_v5'
                and isinstance(x.get('allowed_values'),list) and sorted(x['allowed_values'])==sorted(KINDS)]
        if not matches:errors.append('UNSUPPORTED_KIND_ACTIONABLE_ENUM_MISSING')
    else:
        if result.get('status')!='OK':errors.append('EXPECTED_OK')
        artifact=output/'checked.xlsx'
        if not artifact.is_file():errors.append('NO_CHECKED_ARTIFACT')
        else:
            actual=fixtures.cells(artifact,True).get('Data',{})
            formulas=fixtures.cells(artifact).get('Data',{})
            before=fixtures.cells(fixture/'input.xlsx').get('Data',{})
            if any(formulas.get('D2',{}).get(k)!=before.get('D2',{}).get(k) for k in ('value','type')):
                errors.append('FORMULA_CHANGED_D2')
            if formulas.get('F2')!=before.get('F2'):errors.append('PRESERVED_CELL_CHANGED_F2')
            reported={(r.get('sheet'),r.get('cell')):r.get('value') for r in result.get('cache_values',[]) if isinstance(r,dict)}
            if tid=='datetime_cell_serialization':
                for cell in ('A2','D2'):
                    v=actual.get(cell,{}).get('value')
                    if not isinstance(v,dict) or v.get('iso')!=spec['expected_datetime']:
                        errors.append('DATETIME_ARTIFACT:'+cell)
                    if reported.get(('Data',cell))!=spec['expected_datetime']:
                        errors.append('DATETIME_RETURN:'+cell)
            elif actual.get('D2',{}).get('value')!=11 or reported.get(('Data','D2'))!=11:
                errors.append('PUBLIC_EXAMPLE_RESULT')
    return errors


def run_additional(candidate_file,root,out,pool,dispatch):
    candidate=parse_delivery(Path(candidate_file).read_text(),FORMULA)
    root=Path(root);out=Path(out);_,manual=extract_interface(candidate)
    package=WorkflowSkillPackage(candidate,'v5-local-interface-validation')
    deployment=out/'v5_deployment';export_packages([package],deployment)
    raw_package=out/'v5_raw_package';raw_package.mkdir()
    (raw_package/'skill.py').write_bytes(candidate['code'].encode('utf-8'))
    save(raw_package/'Candidate.json',{'entry_point':candidate['entry_point'],'skill_id':FORMULA})
    example=manual['example'];base=root/FORMULA/example['fixture']
    specs=[{'test_id':'l2_legal_call_example','fixture':str(base.relative_to(root)),'guards':[True],
        'input_sha256':digest(base/'input.xlsx'),'request_sha256':None}]
    specs+=read(root/'V5_Cases.json')['specifications'];records=[]
    for spec in specs:
        source=root/spec['fixture'];assert digest(source/'input.xlsx')==spec['input_sha256']
        if spec['request_sha256']:assert digest(source/'Request.json')==spec['request_sha256']
        for guard in spec['guards']:
            tid=spec['test_id'];label=tid+'/base/'+('on' if guard else 'off')
            staged=out/'staged'/label;staged.mkdir(parents=True)
            shutil.copyfile(source/'input.xlsx',staged/'input.xlsx')
            req=example['request'] if tid=='l2_legal_call_example' else read(source/'Request.json')
            save(staged/'Request.json',req);dest=out/'workers'/label
            production=tid!='unsupported_argument_actionability'
            if production:
                diagnostic=example['diagnostic_output_path'] if tid=='l2_legal_call_example' else '/workspace/datetime_diagnostics.json'
                command=('cp /input/input.xlsx /workspace/input.xlsx; cp /input/Request.json /workspace/call.json; '
                    'python /skills/invoke.py '+FORMULA+' /workspace/call.json > '+shlex.quote(diagnostic))
                mounted=deployment
            else:
                (staged/'harness.py').write_text(fixtures.HARNESS)
                save(staged/'Harness.json',{'guard':guard,'mutation':None})
                command='python /input/harness.py';mounted=raw_package
            dispatch(label)
            receipt=pool.run(staged,command,dest,seconds=120,skill_package=mounted)
            result=None;errors=[];record=None
            try:
                if production:
                    paths=list((dest/'.workflow_skill_calls').glob('*.json'))
                    if len(paths)!=1:raise ValueError('ONE_COMPLETE_INVOCATION_REQUIRED')
                    record=read(paths[0]);result=record.get('result')
                    if not (record.get('executed') is True and record.get('semantic_guard') is True
                        and record.get('source_sha256')==package.source_sha256
                        and record.get('package_sha256')==package.sha256 and record.get('arguments')==req):
                        errors.append('INVOCATION_IDENTITY_OR_ARGUMENTS')
                    if read(dest/Path(diagnostic).name)!=result:errors.append('STDOUT_DIAGNOSTIC_MISMATCH')
                else:
                    record=read(dest/'Candidate_Result.json');result=record.get('result')
                    if record.get('executed') is not True or 'exception' in record:errors.append('EXECUTION_EXCEPTION')
                errors+=result_oracle(tid,result,dest,source,spec)
            except (ValueError,KeyError,TypeError,OSError) as e:
                errors.append('RETURN_OR_ARTIFACT_ERROR:'+type(e).__name__+':'+str(e)[:300])
            if receipt['status']!='COMPLETED':errors.append('WORKER_'+receipt['status'])
            row={'test_id':tid,'variant':'base','guard':guard,'source_sha256':package.source_sha256,
                'fixture_sha256':spec['input_sha256'],'request_sha256':digest(staged/'Request.json'),
                'request':req,'worker_status':receipt['status'],'receipt':str(dest/'Receipt.json'),
                'invocation_path':'production /skills/invoke.py' if production else 'existing guard-pair harness',
                'oracle':{'passed':not errors,'errors':errors,'candidate_result':result,
                    'execution_record_present':record is not None}}
            records.append(row);save(out/'V5_Validation.json',records)
    return records


def validate_candidate(candidate_file,fixture_root,out,pool,dispatch):
    parse_delivery(Path(candidate_file).read_text(),FORMULA)
    summary=original_validate(candidate_file,fixture_root,out,pool,dispatch)
    # Four original source checks are unchanged. Add these only to matrix side.
    if (Path(fixture_root)/'V5_Cases.json').is_file():
        extra=run_additional(candidate_file,fixture_root,Path(out),pool,dispatch)
        rows=read(Path(out)/'Validation.json')+extra;save(Path(out)/'Validation.json',rows)
        summary['tests'].update({r['test_id']:all(x['oracle']['passed'] for x in extra if x['test_id']==r['test_id']) for r in extra})
        summary['worker_dispatches']+=len(extra)
        summary['all_matrix_passed']=all(summary['tests'].values())
        summary['version']=VERSION;save(Path(out)/'Summary.json',summary)
    return summary
