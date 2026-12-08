"""Bounded zero-API acceptance. Real Docker only for the invocation/handoff test.
The tiny stub is TEST_ONLY, not a learned algorithm or an admitted skill.
"""
import copy
import hashlib
import json
import shutil
import sys
import tarfile
import time
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.workflow_skill_package import *
from failure_evo.spreadsheet_domain import DockerPool
from failure_evo.spreadsheet_domain_v22 import PreservingEpisode
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from prepare_spreadsheet_w2_execution import OUT, OLD, INTERFACE, capacity, revision_wire, gate_metadata_sample
from prepare_spreadsheet_w2_selection import check_boundary, verify as verify_selection
from spreadsheet_w2_fixtures import read, save, cells, oracle, FORMULA, BINDING

IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'

def fresh_directory(prefix):
    for n in range(1,20):
        p=OUT/'zero_api'/(prefix+f'_{n:02}')
        if not p.exists():
            p.mkdir();return p
    raise RuntimeError('NO_EXTRA_TEST_ATTEMPTS')

def reserve_preparation(record):
    existing=list((OUT/'zero_api').glob('Dispatch_*.json'))
    units=sum(read(p).get('planned_bash_calls',1)+read(p).get('finish_artifact_checks',0) for p in existing)
    if units+record.get('planned_bash_calls',1)+record.get('finish_artifact_checks',0)>16:
        raise RuntimeError('PREPARATION_CAP')
    save(OUT/'zero_api'/f'Dispatch_{len(existing)+1:03}.json',record)


def stub_candidate():
    return dict(skill_id=BINDING,version='TEST_ONLY_NO_LEARNED_LOGIC',
        l1_index='Acceptance fixture only: explicit binding test; refuses and returns control.',
        l2_workflow=['TEST_ONLY: use the same bash budget; DECLINE means continue ordinary solving.'],
        code='''def run(request, semantic_guard=True):
    return {"status":"DECLINE","committed":False,"task_complete_claim":False,
            "remaining_requirements":["Test-only decline; Actor continues."]}
''',entry_point='run',contract={'operations':['profile_workbook','guarded_write'],'network':'none',
        'scope':'TEST_ONLY mock for real invocation mechanics, no domain correctness claim'},
        source_examples=[],diagnostic_guard='TEST_ONLY no semantic implementation')


def expect_rejection(fn):
    try:fn()
    except (ValueError,AssertionError,TypeError,KeyError,SyntaxError):return
    raise AssertionError('MUST_REJECT')


def unit_checks():
    results=[]
    def passed(name):results.append({'check':name,'status':'PASS'})
    original=read(OLD/'Selection_Freeze.json');verify_selection()
    passed('old selection/source/runtime identities unchanged')
    stub=stub_candidate();assert parse_delivery(canonical(stub),BINDING)==stub
    for key,value in [('code','def run(request, semantic_guard=True):\n    pass\n'),
                      ('entry_point','missing'),('code','def run(request):\n return {}\n')]:
        wrong={**stub,key:value};expect_rejection(lambda:parse_delivery(canonical(wrong),BINDING))
    expect_rejection(lambda:parse_delivery('{"delivery_schema":'+canonical(stub)+'}',BINDING))
    expect_rejection(lambda:parse_delivery('{"skill_id":"x","skill_id":"y"}',BINDING))
    expect_rejection(lambda:parse_delivery(canonical(stub)[:-8],BINDING))
    passed('strict final-content parsing, executable L3 and entry binding; no wrapper/reasoning salvage')
    for field in ('.private/','golden_path','executed_code','reference_solution'):
        expect_rejection(lambda:check_boundary({'unapproved':field}))
    passed('positive public projection plus forbidden-field defense')
    for p in (OUT/'teacher_previews').glob('*.json'):
        wire=read(p);assert wire['max_tokens']==32768 and 'temperature' not in wire
        assert wire['thinking']=={'type':'enabled'} and wire['reasoning_effort']=='high'
        capacity(wire);check_boundary(wire)
        revised=revision_wire(wire,canonical(stub),{'execution_state':'NOT_EXECUTED','root_error':'JSONDecodeError at offset 17'})
        assert 'JSONDecodeError at offset 17' in revised['messages'][1]['content']
        assert 'NOT_EXECUTED' in revised['messages'][1]['content']
        expect_rejection(lambda:revision_wire(wire,'x'*181000,{}))
        expect_rejection(lambda:revision_wire(wire,'{}',{'executed_code':'private'}))
    passed('actual final Teacher wires: 32768, original public evidence, root error preserved, oversize/private refuse before send')
    gate=read(OUT/'Gate_Metadata_Freeze.json');assert gate_metadata_sample()==gate
    assert len(set(gate['gate24_order']))==24 and len(set(gate['heldout14_order']))==14
    assert set(gate['gate24_order']).isdisjoint(gate['heldout14_order'])
    assert set(gate['gate24_order'])|set(gate['heldout14_order'])==set(gate['gate38_order'])
    assert gate['quotas']=={'Cell-Level Manipulation':15,'Sheet-Level Manipulation':9}
    assert all(set(row)=={'id','group_id','split','instruction_type'} for row in gate['metadata'])
    passed('Gate24 reproducible native-only stratification; 14 disjoint sealed; no task text')
    public={'id':'fixture','instruction':'Copy the input and set A1 to 42, then finish.',
        'instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'fixture',
        'input_sha256':'fixture'}
    b=WorkflowActor();p=WorkflowSkillPackage(stub,OUT.name);r=WorkflowActor([p])
    args=(public,[],{'status':'COMPLETE','files':[],'fingerprint':'fixture'})
    assert b.build_request(*args)==common.build_request(*args)
    rw,bound=r.build_request(*args);bw,_=b.build_request(*args)
    assert BINDING in rw['messages'][0]['content'] and BINDING not in bw['messages'][0]['content']
    assert rw['tools']==bw['tools'] and rw['max_tokens']==bw['max_tokens']
    assert len(canonical(rw).encode())+256==bound['input_token_upper']
    # Actual worst public replay length, not a preview omitting the catalog.
    blocks=[]
    for i in range(20):
        blocks.append([{'role':'assistant','content':None,'tool_calls':[{'id':str(i),'type':'function',
            'function':{'name':'bash','arguments':canonical({'command':'# '+('x'*8000)})}}]},
            {'role':'tool','tool_call_id':str(i),'content':canonical({'status':'COMPLETED','exit_code':0,
                'stdout':'x'*12000,'stderr':'x'*12000,'stdout_bytes':12000,'stderr_bytes':12000})}])
    longest,lb=r.build_request(public,blocks,args[2],remaining_input=96000,remaining_output=8192)
    assert lb['input_token_upper']<=96000 and BINDING in longest['messages'][0]['content']
    assert lb['history_blocks']<20
    passed('B identical v2.2; R metered catalog, same native tools/budget; max replay bound includes catalog')
    # Independent oracle: consume actual calibration artifacts; never its own expected output.
    specs=read(OUT/'fixtures/Matrix.json')['specifications']
    assert {s['test_id'] for s in specs if s['skill_id']==FORMULA}.__len__()==8
    assert {s['test_id'] for s in specs if s['skill_id']==BINDING}.__len__()==8
    for s in specs:
        assert digest(OUT/'fixtures'/s['fixture']/'input.xlsx')==s['input_sha256']
        assert digest(OUT/'fixtures'/s['fixture']/'Request.json')==s['request_sha256']
    calibrations=read(OUT/'zero_api/calibration_worker/Calibration.json')
    assert calibrations[0]['cache']['Data']['D2']==11
    assert calibrations[3]['cache']['Data']['D2'] is None and calibrations[3]['cache']['Data']['D3']=='#N/A'
    discriminating=read(OUT/'zero_api/calibration_worker2/Calibration.json')
    assert discriminating[0]['cache']['Data']['D3'] is None and discriminating[1]['cache']['Data']['D3']==9
    passed('real LO calibration: simple scalar, legitimate blank/error, discriminatory array guard and minimal repair')
    scratch=fresh_directory('oracle_unit')
    spec=next(s for s in specs if s['test_id']=='normal_scalar_formula')
    fixture=OUT/'fixtures'/spec['fixture']
    shutil.copyfile(fixture/'input.xlsx',scratch/'input.xlsx')
    shutil.copyfile(OUT/'zero_api/calibration_worker/recalculated/case_0.xlsx',scratch/'checked.xlsx')
    # This is an oracle unit fixture, linked to the actual calibration receipt;
    # candidate validation instead uses process observations captured in Worker.
    save(scratch/'Process_Observations.json',[{'libreoffice':True,'returncode':0,
        'source':'zero_api/calibration_worker/Calibration.json case_0'}])
    save(scratch/'Candidate_Result.json',{'executed':True,'result':{'status':'OK','task_complete_claim':False,
        'remaining_requirements':['finish'],'cache_values':[{'sheet':'Data','cell':'D2','value':11}],
        'cache_stats':{'blank':0,'error':0,'value':1}}})
    assert oracle(spec,fixture,scratch,True)['passed']
    mutant=copy.deepcopy(spec);mutant['mutation']={'sheet':'Data','cell':'D2','value':12}
    import openpyxl
    w=openpyxl.load_workbook(scratch/'checked.xlsx');w['Data']['D2']=12;w.save(scratch/'checked.xlsx');w.close()
    assert oracle(mutant,fixture,scratch,True)['mutation_detected']
    assert not oracle(spec,fixture,scratch,True)['passed']
    passed('oracle passes actual independently correct artifact and catches corruption despite self-reported OK')
    # Cross-run source binding: fixture hashes and identity, not source examples or model expected.
    assert sum(len(s['guards']) for s in specs)==23
    for s in specs:
        if len(s['guards'])==2:assert s['guards']==[True,False]
    passed('8 tests per package; 20 variants/23 dispatches; paired source/request identities')
    return results,public,stub


def actor_smoke(public,stub):
    r=fresh_directory('actor_smoke')
    public_dir=r/'public';public_dir.mkdir()
    import openpyxl
    wb=openpyxl.Workbook();wb.active['A1']=4;wb.save(public_dir/'input.xlsx');wb.close()
    before=digest(public_dir/'input.xlsx');public['input_sha256']=before
    package=WorkflowSkillPackage(stub,OUT.name);export_packages([package],r/'skills')
    actor=WorkflowActor([package]);pool=DockerPool(IMAGE,OUT/'global_slots',1)
    first='''cp /input/input.xlsx /workspace/input.xlsx
cat /skills/explicit_binding_layout_guard/L2.json
cat > /workspace/call.json <<'JSON'
{"operation":"guarded_write","workbook_path":"/workspace/input.xlsx","output_path":"/workspace/checked.xlsx"}
JSON
python /skills/invoke.py explicit_binding_layout_guard /workspace/call.json'''
    second="python - <<'PY'\nimport openpyxl\nw=openpyxl.load_workbook('/workspace/input.xlsx');w.active['A1']=42;w.save('/workspace/output.xlsx')\nPY"
    calls=[('bash','command',first),('bash','command',second),('finish','output_path','/workspace/output.xlsx')]
    wires=[];tools=[]
    def request(wire,bound,index):
        wires.append(wire)
        if index==1:
            assert any('DECLINE' in str(m.get('content')) for m in wire['messages'] if m['role']=='tool')
        name,key,value=calls[index]
        return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,
            'tool_calls':[{'id':f'fixture_{index}','type':'function','function':{'name':name,'arguments':canonical({key:value})}}]}}],
            'usage':{'prompt_tokens':0,'completion_tokens':0},'test_only':True}
    budget=UsageUpperBudget(r/'budget.jsonl',run_id=OUT.name+'/zero_api',protocol_hash='TEST_ONLY',
        max_calls=1,max_tokens=1,max_tools=2,max_cost_microusd=0,token_rate_microusd_per_million=0,
        model_rates={'actor':[300000,1200000]},tool_cost_upper_microusd=0,
        max_tool_milliseconds=240000,tool_milliseconds_upper=120000,wall_seconds=1200)
    class Metered(PreservingEpisode):
        def bash(self,command):
            key=budget.tool(job_id='fixture',capability='actor_tool',request_id=f'fixture/{self.calls}',
                            request_hash=hashlib.sha256(command.encode()).hexdigest())
            start=time.monotonic();event={'logical_call':self.calls+1,'state':'RESERVED',
                'command_sha256':hashlib.sha256(command.encode()).hexdigest(),'seconds_upper':120}
            tools.append(event);save(r/'Tool_Accounting.json',tools)
            result=super().bash(command)
            event.update(state='SETTLED',elapsed_seconds=time.monotonic()-start,executed=result.get('executed'))
            budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,__import__('math').ceil(result['elapsed_seconds']*1000)))
            save(r/'Tool_Accounting.json',tools);return result
    reserve_preparation({'kind':'real_actor_binding_handoff','model_requests':0,
        'container_dispatches':1,'planned_bash_calls':2,'finish_artifact_checks':1,'seconds_limit':1200,'status':'DISPATCHED'})
    with Metered(pool,public_dir,r/'container',skill_package=r/'skills') as session:
        locked=actor.run(public,session,request,r/'episode')
    assert locked['status']=='LOCKED_UNSCORED' and locked['requests']==3
    assert locked['tool_calls']==locked['executed_bash_calls']==2 and locked['external_tool_calls']==3
    assert all(t['state']=='SETTLED' and t['executed'] for t in tools)
    assert budget.snapshot()['tool_calls']==2 and budget.snapshot()['calls']==0
    save(r/'Budget_Snapshot.json',budget.snapshot())
    assert digest(public_dir/'input.xlsx')==before
    assert cells(locked['output_path'])['Sheet']['A1']['value']==42
    with tarfile.open(r/'container/workspace.final.tar') as archive:
        members=[m for m in archive.getmembers() if m.name.startswith('./.workflow_skill_calls/') and m.name.endswith('.json')]
        assert len(members)==1
        log=json.load(archive.extractfile(members[0]))
        assert log['source_sha256']==package.source_sha256 and log['result']['status']=='DECLINE'
        assert log['executed'] and log['semantic_guard'] is True
        original=archive.extractfile('./input.xlsx').read()
        assert hashlib.sha256(original).hexdigest()==before
    save(r/'Invocation_Evidence.json',log)
    # Dedicated actual invocation refusal, without asking any model; same container boundary.
    bad=r/'guard_rejection';bad.mkdir()
    shutil.copyfile(public_dir/'input.xlsx',bad/'input.xlsx')
    (bad/'check.py').write_text('''import json,subprocess,shutil
shutil.copyfile('/input/input.xlsx','/workspace/input.xlsx')
json.dump({'operation':'guarded_write','semantic_guard':False,'workbook_path':'/workspace/input.xlsx'},open('/workspace/call.json','w'))
p=subprocess.run(['python','/skills/invoke.py','explicit_binding_layout_guard','/workspace/call.json'],capture_output=True)
assert p.returncode!=0 and b'PRODUCTION_GUARD_ALWAYS_ON' in p.stderr
print('guard-off rejected before candidate import')
''')
    reserve_preparation({'kind':'production_guard_off_rejected','model_requests':0,'status':'DISPATCHED','seconds_limit':120})
    receipt=pool.run(bad,'python /input/check.py',r/'guard_rejection_worker',seconds=120,skill_package=r/'skills')
    assert receipt['status']=='COMPLETED'
    return {'check':'real read-only L1/L2/L3 mount, actual call, DECLINE → same-budget continuation → finish; guard-off blocked',
        'status':'PASS','model_requests':0,'mock_actor_responses':3,'real_skill_invocations':1,
        'actor_bash_executions':2,'guard_rejection_jobs':1,'input_preserved':True,
        'accounting':str(r/'Tool_Accounting.json'),'invocation':str(r/'Invocation_Evidence.json'),
        'no_candidate_correctness_claim':True}


if __name__=='__main__':
    results,public,stub=unit_checks()
    results.append(actor_smoke(public,stub))
    verify_selection()
    dispatches=list((OUT/'zero_api').glob('Dispatch_*.json'))
    bash_units=sum(read(p).get('planned_bash_calls',1) for p in dispatches)
    finish_units=sum(read(p).get('finish_artifact_checks',0) for p in dispatches)
    units=bash_units+finish_units
    save(OUT/'zero_api/Acceptance.json',{'status':'PASS','checks':results,'model_requests':0,
        'container_dispatches':len(dispatches),'actual_bash_jobs':bash_units,'finish_artifact_checks':finish_units,'candidate_validation_executions':0,
        'local_probe_accounting_units_used':units,
        'note':'Includes initial failed acceptance assertion after successful Worker calls; all attempts counted. '
        'One Actor finish artifact inspection separately recorded; no learned candidate exists yet.',
        'gate_questions_read':0,'gate_episodes':0,'future_access':False})
    print(json.dumps({'status':'PASS','checks':len(results),'model_requests':0,'actual_bash_jobs':units}))
