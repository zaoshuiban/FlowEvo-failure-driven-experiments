"""Final zero-provider amendments; supersedes an UNAPPROVED preparation only."""
import argparse, copy, hashlib, json, shutil, sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import prepare_spreadsheet_w2_recovery as prior
from failure_evo.workflow_delivery_v3 import FIELDS,closed_schema_instruction,return_faults,operation_diagnostics
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_fixtures import read,save,FORMULA,BINDING
from spreadsheet_w2_validation_v3 import binding_reference
OUT=ROOT/'runs/spreadsheet_w2_recovery_v2_20261203'
REPORT=ROOT/'reports/spreadsheet_w2_recovery_v2_20261203'
OLD=prior.OLD;PREVIOUS=prior.OUT;DIAG=prior.DIAG
capacity=prior.capacity;revision_wire=prior.revision_wire;check_boundary=prior.check_boundary


def add_binding_sources():
    import openpyxl
    public=ROOT/'runs/spreadsheet_w2_selection_20261202/learn_public'
    specs=read(OUT/'source_checks/Matrix.json')['specifications']
    for tid in ['42216','50811']:
        dest=OUT/'source_checks'/BINDING/tid;dest.mkdir(parents=True)
        source=public/tid/'input.xlsx';shutil.copyfile(source,dest/'input.xlsx')
        request={'workbook_path':'/workspace/input.xlsx','output_path':'/workspace/checked.xlsx',
                 'remaining_requirements':['Scoped check only. Actor must still solve the complete original task and finish.']}
        if tid=='42216':
            # Public requested row insertion, matching the archived Actor action.
            # No transform/flattening, expected answer or hidden workbook is used.
            w=openpyxl.load_workbook(dest/'input.xlsx');s=w['Sheet1']
            assert s['A18'].value=='Date' and s['A19'].value.year==1951
            v=s['B3'].value;s.insert_rows(6)
            assert s['A19'].value=='Date' and s['A18'].value=='Group B'
            w.save(dest/'input.xlsx');w.close()
            request.update(operation='guarded_write',mode='explicit_cells',
                writes=[{'sheet':'Sheet1','cell':'B20','value':v}],
                anchor={'sheet':'Sheet1','cell':'A18','expected':'Date'},preserve_regions=[])
            oracle={'status_on':'DECLINE','no_commit':True}
            reference={'public_input_sha256':digest(source),'derivation':'Insert exactly one blank row at 6, as requested by the public task and performed in the old Actor action; old A18 Date shifts to A19. Reject stale A18=Date anchor before the proposed write. No entire conversion answer is supplied.',
                       'fixture_transform':'openpyxl.Worksheet.insert_rows(6)', 'expected_anchor_actual':'Group B',
                       'scope':'Public-source-derived stale anchor probe, not a whole-task replay or recovery.'}
        else:
            request.update(operation='profile_workbook',header_rows={'Sheet1':4},
                example_regions=[{'sheet':'Sheet1','range':'B20:D21'}],summary_bytes_max=2048)
            oracle={'status_on':['OK','NEEDS_INFO'],'no_commit':True}
            reference={'public_input_sha256':digest(source),
                'derivation':'Read public row4 headers, occupied bounds and sheet identity. Repeated Helper/% labels must be retained; multi-column Rep/Client lookup remains the Actor responsibility.',
                'scope':'Compact profile only; does NOT assert the key-join writer solves the full 2D lookup.'}
        save(dest/'Request.json',request)
        spec={'skill_id':BINDING,'task_id':tid,'test_id':'learn_'+tid,'variant':'public_source_operation',
            'fixture':str(dest.relative_to(OUT/'source_checks')),'input_sha256':digest(dest/'input.xlsx'),
            'request_sha256':digest(dest/'Request.json'),'guards':[True],'mutation':None,'oracle':oracle,
            'reference_source':reference,'artifact_source':str(source.relative_to(ROOT)),
            'interpretation':reference['scope']}
        if tid=='50811':
            w=openpyxl.load_workbook(source);s=w['Sheet1'];headers={}
            for c in s[4]:
                if c.value is not None:headers.setdefault(str(c.value),[]).append(c.column_letter)
            w.close()
            spec['profile_reference']={'Sheet1':{'occupied_bounds':'A2:T23','header_map':headers,
                'duplicate_headers':sorted(k for k,v in headers.items() if len(v)>1)}}
        specs.append(spec)
    save(OUT/'source_checks/Matrix.json',{'specifications':specs,'private_scoring_used':False,
        'scope':'Four scoped public-source operations per package; not full-task recovery.'})


def prepare():
    prior.verify();OUT.mkdir(exist_ok=False);REPORT.mkdir(exist_ok=False)
    for directory in ['fixtures','source_checks']:shutil.copytree(PREVIOUS/directory,OUT/directory)
    for name in ['Gate_Metadata_Freeze.json','Invocation_Interface.json','Archive_Public_Feedback.json','Transport_Audit.json']:
        shutil.copyfile(PREVIOUS/name,OUT/name)
    add_binding_sources()
    for directory in ['fixtures','source_checks']:
        matrix=read(OUT/directory/'Matrix.json')
        for spec in matrix['specifications']:
            if spec['skill_id']==BINDING:
                fixture=OUT/directory/spec['fixture'];request=read(fixture/'Request.json')
                if request['operation']=='guarded_write':
                    spec['binding_observations']=binding_reference(fixture,request)
        save(OUT/directory/'Matrix.json',matrix)
    interface=read(OUT/'Invocation_Interface.json')
    interface['version']='workflow-interface-v1-with-observable-refusal-v2'
    interface['binding_write_return']={
        'binding_diagnostics':{'sheets':'[{name,occupied_bounds}] for all actual sheets, A1:B3 notation (null if empty)',
            'collisions':'[{sheet,rows:[row numbers]}] for each normalized duplicate source AND target key group; [] if none',
            'unmatched_rows':'[{sheet,row}] for each target row with no source key; [] if none',
            'anchor':'{sheet,cell,expected,actual,matched} for requested anchor; null if none',
            'preserve_conflicts':'[{sheet,cell}] for proposed explicit writes overlapping preserved regions',
            'policy_status':'EXPLICIT | MISSING | NOT_APPLICABLE'},
        'output_path':'/workspace/checked.xlsx; on DECLINE/NEEDS_INFO leave an unchanged diagnostic copy with committed=false',
        'rule':'Return observations also on refusal; do not discard structure/row/anchor evidence. Missing policy: no inferred normalization; collisions/unmatched arrays empty until policy is supplied. Semantic guard OFF still reports observations and really executes the diagnostic write; security always ON.'}
    interface['binding_profile_return']['header_map']='map each exact stringified header to list of column letters; duplicate_headers sorted; occupied_bounds from nonempty cells only'
    interface['return_exception_policy']='Any unresolved Python exception in metadata/diagnostics FAILS the case, including a deliberate mutation case. Cell values/formulas and cache error counts remain data, not Python exceptions.'
    save(OUT/'Invocation_Interface.json',interface)
    feedback=read(OUT/'Archive_Public_Feedback.json')
    for r in feedback['records']:
        faults=return_faults(r.get('actual_return',{}))
        r['new_protocol_return_exception_findings']=faults
        r['new_protocol_exception_gate_passed']=not faults
        if r['test_id']=='learn_59358':
            r['new_protocol_old_record_status']='INSUFFICIENT_EVIDENCE_GENERIC_REFUSAL; no new execution or historical score change'
    clean=read(DIAG/'Projected_Candidate.json')
    feedback['delivery_diagnostics']=operation_diagnostics(clean,FORMULA)
    feedback['delivery_diagnostics'].update(required_keys=sorted(FIELDS),missing_keys=[],unexpected_extra_keys=[],
        original_rev2_unprojected_extra_keys=['l3_module','limitations'])
    save(OUT/'Archive_Public_Feedback.json',feedback)
    sources=read(OUT/'source_checks/Matrix.json')['specifications'];counts=[]
    for sid in [FORMULA,BINDING]:
        wire=read(PREVIOUS/'teacher_previews'/f'{sid}.json');payload=json.loads(wire['messages'][1]['content'])
        payload['invocation_interface']=interface
        payload['public_source_operation_checks']=[{'task_id':s['task_id'],
            'request':read(OUT/'source_checks'/s['fixture']/'Request.json'),
            'public_reference':s['reference_source'],'scope':s['interpretation'],
            'binding_observations':s.get('binding_observations'), 'profile_reference':s.get('profile_reference')}
            for s in sources if s['skill_id']==sid]
        payload['public_refusal_observation_examples']=[{'test_id':s['test_id'],'variant':s['variant'],
            'expected_observations':s['binding_observations']} for s in read(OUT/'fixtures/Matrix.json')['specifications']
            if s['skill_id']==sid and 'binding_observations' in s]
        if sid==FORMULA:
            assert payload['prior_archived_candidate']==clean and set(clean)==FIELDS
            payload['prior_archive_public_diagnostic']=feedback
        payload['zz_final_delivery_rule']=closed_schema_instruction(sid)
        wire['messages'][0]['content']+=closed_schema_instruction(sid)
        wire['messages'][1]['content']=canonical(payload)
        check_boundary(wire);bound=capacity(wire);counts.append({'skill_id':sid,**bound})
        save(OUT/'teacher_previews'/f'{sid}.json',wire)
    save(OUT/'Tokenizer_Audit.json',{'previews':counts,'tokenizer_source':str((OLD/'Tokenizer_Audit.json').relative_to(ROOT)),
        'tokenizer_sha256':digest(OLD/'tokenizer/deepseek_v4_tokenizer/tokenizer.json'),
        'rule':'Official tokenizer + chat template; every actual initial/revision wire checked before send. Context published 1M, independently capped wire524288 bytes; no silent truncation.'})
    initial=read(OUT/'teacher_previews'/f'{FORMULA}.json')
    example=revision_wire(initial,canonical(clean),{'public_case_feedback':feedback,'execution':'EXECUTED_ARCHIVED_ONLY'})
    save(OUT/'Revision_Capacity_Example.json',{**capacity(example),
        'note':'Illustration uses a clean complete candidate and all14 actual records. Real next response can differ; it must separately pass the send-time cap. No guarantee that arbitrary new output fits.'})
    accounting=read(OLD/'postrun/Request_Accounting_Audit.json')
    save(OUT/'Historical_Cost_Disclosure.json',{'original_run':OLD.name,
        'formula_complete_requests':3,'formula_known_usage_all_miss_upper_usd':accounting['known_usage_all_miss_upper_usd'],
        'formula_peak_cache_aware_estimate_usd':accounting['known_usage_peak_cache_aware_estimate_usd'],
        'binding_unknown_requests':1,'binding_unknown_reserve_usd':accounting['unknown_reservation_usd'],
        'invoice_actual':None,'ledger_sha256':accounting['ledger_sha256'],
        'new_start':'Archive Rev2 clean projection + all14 real public feedback; not from scratch, not one-shot generation.',
        'no_credit_from_old_run':True})
    p=read(PREVIOUS/'Protocol.json');p.update(run_id=OUT.name,
        supersedes_unapproved_preparation=PREVIOUS.name,
        superseded_preparation_sha256=read(PREVIOUS/'Freeze.json')['sha256'],
        local_probe_total_max=70,
        local_probe_derivation='Preparation<=4 + two formula versions*(matrix10+source4+binding1) + two binding versions*(matrix13+source4+binding1) =70. Host oracle tests are not candidate executions.',
        validation_amendments=['Per-case unresolved exception veto for BOTH packages',
            '59358 uses cited public assertions and actual cache/artifact checks',
            'Exact operations diff included with top-level fields in actual revision request',
            'Binding:8 tests/13 pair dispatches +4 scoped sources; refusal observations and unchanged copy required'],
        cost_disclosure='Historical_Cost_Disclosure.json; previous unknown557364microUSD retained in old run separately')
    save(OUT/'Protocol.json',p)
    save(OUT/'Preparation_Identity.json',{'previous_preparation_sha256':p['superseded_preparation_sha256'],
        'archive_candidate_source_sha256':hashlib.sha256(clean['code'].encode()).hexdigest(),
        'archive_diagnostic_sha256':digest(ROOT/'reports'/DIAG.name/'Diagnostic_Result.json'),
        'old_ledger_sha256':digest(OLD/'live/budget.jsonl'), 'model_requests':0})
    print(canonical({'prepared':True,'tokenizer':counts,'local_probes_max':70}))


def freeze():
    prior.verify();assert not (OUT/'Freeze.json').exists()
    a=read(OUT/'zero_api/Acceptance.json');assert a['status']=='PASS' and a['real_model_requests']==a['worker_calls']==0
    files=dict(read(PREVIOUS/'Freeze.json')['files'])
    files[str((PREVIOUS/'Freeze.json').relative_to(ROOT))]=digest(PREVIOUS/'Freeze.json')
    code=[Path(__file__),ROOT/'scripts/run_spreadsheet_w2_recovery_v2.py',ROOT/'scripts/spreadsheet_w2_validation_v3.py',
        ROOT/'scripts/test_spreadsheet_w2_recovery_v2.py',ROOT/'FlowEvo/src/failure_evo/workflow_delivery_v3.py']
    paths=[p for p in OUT.rglob('*') if p.is_file() and 'local_transport' not in p.parts]+code
    # Pin provenance as well as the runnable copied fixtures. Read only Learn;
    # no Gate task body or private answer is consulted during preparation.
    for tid in ['44913','58499','56419','59358','302-1','290-1','42216','50811']:
        public=ROOT/'runs/spreadsheet_w2_selection_20261202/learn_public'/tid
        paths += [public/'Evidence.json',public/'input.xlsx']
    paths += [OLD/'live/budget.jsonl',OLD/'postrun/Request_Accounting_Audit.json',
              ROOT/'reports'/DIAG.name/'Diagnostic_Result.json',
              ROOT/'reports'/DIAG.name/'Archive_Diagnostic_Result.md',DIAG/'Projected_Candidate.json',
              DIAG/'Normalization_Audit.json',DIAG/'live/Validation.json']
    for row in read(DIAG/'live/Validation.json'):
        receipt=ROOT/row['receipt'];paths += [receipt,receipt.parent/'Candidate_Result.json']
    files.update({str(p.relative_to(ROOT)):digest(p) for p in paths})
    sha=hashlib.sha256(canonical(files).encode()).hexdigest();save(OUT/'Freeze.json',{'sha256':sha,'files':files})
    auth=read(PREVIOUS/'Authorization_Template.json');auth.update(approved=False,run_id=OUT.name,protocol_sha256=sha,
        local_probes_max=70,user_approval_reference='')
    save(OUT/'Authorization_Template.json',auth);print(sha)


def verify():
    prior.verify();f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name,sha in f['files'].items():assert digest(ROOT/name)==sha,name
    return f['sha256']

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','freeze','verify'])
    globals()[parser.parse_args().command]()
