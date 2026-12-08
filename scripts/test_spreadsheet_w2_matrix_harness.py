"""One real Worker tests the candidate driver and process observation.
Human-written TEST_ONLY plumbing fixture; not a learned/admitted algorithm.
"""
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from spreadsheet_w2_fixtures import *
from prepare_spreadsheet_w2_execution import OUT
from test_spreadsheet_w2_execution import stub_candidate,reserve_preparation,IMAGE


def run():
    import shutil
    root=OUT/'zero_api/matrix_harness';root.mkdir(exist_ok=False)
    spec=next(s for s in read(OUT/'fixtures/Matrix.json')['specifications'] if s['test_id']=='normal_scalar_formula')
    fixtures=root/'fixtures';dest=fixtures/spec['fixture'];dest.mkdir(parents=True)
    for name in ('input.xlsx','Request.json'):shutil.copyfile(OUT/'fixtures'/spec['fixture']/name,dest/name)
    save(fixtures/'Matrix.json',{'specifications':[spec]})
    candidate=stub_candidate();candidate.update(skill_id=FORMULA,contract={'operations':['verify_formulas'],'network':'none'},
        l1_index='TEST_ONLY real LO process instrumentation; no guards or domain recovery.',
        code='''def run(request, semantic_guard=True):
    import subprocess, pathlib, shutil, openpyxl
    out=pathlib.Path('/workspace/test_recalc');out.mkdir()
    p=subprocess.run(['libreoffice','-env:UserInstallation=file:///tmp/test_only_lo','--headless','--convert-to','xlsx','--outdir',str(out),request['workbook_path']],capture_output=True,timeout=30)
    assert p.returncode==0
    shutil.copyfile(out/'input.xlsx',request['output_path'])
    w=openpyxl.load_workbook(request['output_path'],data_only=True);v=w['Data']['D2'].value;w.close()
    return {'status':'OK','task_complete_claim':False,'committed':True,'remaining_requirements':['TEST_ONLY'],
            'cache_values':[{'sheet':'Data','cell':'D2','value':v}],'cache_stats':{'blank':0,'error':0,'value':1}}
''')
    save(root/'TEST_ONLY_Candidate.json',candidate)
    pool=DockerPool(IMAGE,OUT/'global_slots',1)
    def dispatch(label):reserve_preparation({'kind':'matrix_harness_plumbing','test_only':True,'status':'DISPATCHED',
                                           'model_requests':0,'seconds_limit':120,'label':label})
    summary=validate_candidate(root/'TEST_ONLY_Candidate.json',fixtures,root/'validation',pool,dispatch)
    assert summary['all_matrix_passed'] and summary['worker_dispatches']==1
    processes=read(root/'validation/workers/normal_scalar_formula/base/on/Process_Observations.json')
    assert any(p['libreoffice'] and p['returncode']==0 for p in processes)
    # No future or private scoring input is staged into this Worker.
    receipt=read(root/'validation/workers/normal_scalar_formula/base/on/Receipt.json')
    assert receipt['network']=='none' and receipt['memory_bytes']==402653184
    assert all(m['Destination'] in ('/input','/skills') and not m['RW'] for m in receipt['mounts'] if m['Type']=='bind')
    acceptance=read(OUT/'zero_api/Acceptance.json')
    acceptance['checks'].append({'check':'real generic matrix driver executes TEST_ONLY module, records LO process, independently checks artifact',
                                 'status':'PASS','learned_candidate_claim':False})
    records=list((OUT/'zero_api').glob('Dispatch_*.json'))
    acceptance.update(container_dispatches=len(records),actual_bash_jobs=sum(read(p).get('planned_bash_calls',1) for p in records),
        local_probe_accounting_units_used=sum(read(p).get('planned_bash_calls',1)+read(p).get('finish_artifact_checks',0) for p in records),
        test_only_module_matrix_executions=1)
    save(OUT/'zero_api/Acceptance.json',acceptance)
    print({'status':'PASS','matrix_worker':1,'total_preparation_units':acceptance['local_probe_accounting_units_used']})


if __name__=='__main__':run()
