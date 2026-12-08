"""New run preparation only; prior frozen code, artifacts and ledgers untouched."""
import argparse
import copy
import hashlib
import json
import shutil
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import prepare_spreadsheet_w2_execution as old
from failure_evo.workflow_delivery_v2 import FIELDS,closed_schema_instruction
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_fixtures import read,save,FORMULA,BINDING,cells
from diagnose_spreadsheet_w2_archive import OUT as DIAG,verify as verify_diagnostic

OUT=ROOT/'runs/spreadsheet_w2_recovery_20261203'
REPORT=ROOT/'reports/spreadsheet_w2_recovery_20261203'
W0=old.W0;OLD=old.OUT
capacity=old.capacity;revision_wire=old.revision_wire;check_boundary=old.check_boundary


def diagnostic_feedback():
    records=read(DIAG/'live/Validation.json');feedback=[];supplement=[]
    for r in records:
        dest=(ROOT/r['receipt']).parent
        specs=read(DIAG/r['section']/'Matrix.json')['specifications']
        spec=next(s for s in specs if s['test_id']==r['test_id'] and s['variant']==r['variant'])
        request=read(DIAG/r['section']/spec['fixture']/'Request.json')
        processes=read(dest/'Process_Observations.json')
        recalc=[]
        for process in processes:
            if not process.get('libreoffice') or process.get('returncode')!=0:continue
            argv=process['argv'];directory=argv[argv.index('--outdir')+1]
            for p in (dest/directory.removeprefix('/workspace/')).glob('*.xlsx'):
                cache=cells(p,True)
                import openpyxl.utils.cell
                observed=[]
                for target in request['targets']:
                    c1,r1,c2,r2=openpyxl.utils.cell.range_boundaries(target['range'])
                    for row in range(r1,r2+1):
                        for col in range(c1,c2+1):
                            cell=f'{openpyxl.utils.cell.get_column_letter(col)}{row}'
                            observed.append({'sheet':target['sheet'],'cell':cell,'value':cache.get(target['sheet'],{}).get(cell,{}).get('value')})
                recalc.append({'artifact_sha256':digest(p),'values':observed,
                               'basis':'Read-only inspection of actual Worker-produced LO copy; not a new execution or hidden reference.'})
        feedback.append({'section':r['section'],'test_id':r['test_id'],'variant':r['variant'],
            'semantic_guard':r['guard'],'request':request,'oracle':spec['oracle'],
            'execution':'EXECUTED','worker_status':r['worker_status'],
            'actual_return':r['oracle'].get('candidate_result'),'oracle_errors':r['oracle'].get('errors'),
            'passed_original_oracle':r['oracle']['passed'],'receipt_sha256':digest(ROOT/r['receipt']),
            'actual_lo_processes':processes,'actual_saved_recalc_cache':recalc,
            'intentional_output_corruption':r['intentional_postexecution_mutation']})
        result=r['oracle'].get('candidate_result',{})
        if any('error' in x for x in result.get('array_metadata',[])):
            supplement.append({'test_id':r['test_id'],'evidence':'ACTUAL_RETURN',
                'issue':'Array metadata inspection returned an exception despite overall OK.',
                'actual':result['array_metadata']})
    return {'version':'public-archive-computational-feedback-v1','candidate_source_sha256':read(DIAG/'Normalization_Audit.json')['source_sha256_after'],
        'records':feedback,'additional_observations':supplement,
        'source_59358_limitation':'Original diagnostic oracle accepted generic DECLINE, but the returned reason was missing assertions, not proven template detection. New-run request includes public equals assertions; original result is retained.',
        'static_findings':[{'evidence':'STATIC_CODE_REVIEW','issue':'Formula verifier ignores semantic_guard when deciding refusal; both real pair executions DECLINE.'},
            {'evidence':'STATIC_CODE_REVIEW_PLUS_WORKER','issue':'Failure branch drops collected caches/checks and does not copy the recalculated artifact to requested diagnostic output.'}],
        'qualification':'NOT_QUALIFIED. 7/8 includes an intentional output-mutation oracle test, not seven full-task recoveries.',
        'private_answers_or_scorer_used':False}


def prepare():
    verify_diagnostic();OUT.mkdir(exist_ok=False);REPORT.mkdir(exist_ok=False)
    for name,source in [('fixtures',OLD/'fixtures'),('source_checks',DIAG/'source_checks')]:shutil.copytree(source,OUT/name)
    # Binding source checks remain the exact two previous public-source probes.
    sources=read(OUT/'source_checks/Matrix.json')['specifications']
    for s in read(OLD/'source_checks/Matrix.json')['specifications']:
        if s['skill_id']==BINDING:
            shutil.copytree(OLD/'source_checks'/s['fixture'],OUT/'source_checks'/s['fixture']);sources.append(s)
    # Fix the known *test ambiguity* before new paid acquisition, never the old
    # result. Public first-match references, not benchmark gold or candidate output.
    import openpyxl
    public=ROOT/'runs/spreadsheet_w2_selection_20261202/learn_public/59358/input.xlsx'
    wb=openpyxl.load_workbook(public,data_only=True);s=wb['Sheet1'];expected=[]
    for row in range(7,10):
        key,category=s.cell(row,11).value,s.cell(row,10).value
        matches=[s.cell(r,6).value for r in range(2,24)
                 if str(s.cell(r,2).value)==str(key) and s.cell(r,4).value==category]
        assert matches;expected.append((f'L{row}',matches[0]))
    wb.close()
    spec=next(s for s in sources if s['task_id']=='59358')
    rp=OUT/'source_checks'/spec['fixture']/'Request.json';request=read(rp)
    request['assertions']=[{'sheet':'Sheet1','cell':c,'kind':'equals','expected':v,
        'public_basis':'First public input row with B equal to the displayed K identifier and D equal to J category, return F; decimal identifier int/text represent same printed key.'} for c,v in expected]
    save(rp,request);spec['request_sha256']=digest(rp)
    spec['oracle']={'status_on':'DECLINE','no_commit':True,'report_cells':[['Sheet1',c] for c,v in expected]}
    spec['reference_source'].update(new_run_expected=expected,new_run_reference_input_sha256=digest(public),
        amendment='Explicit public assertions remove missing-assertions confound; require actual post-LO caches in refusal, as in other formula sources.')
    save(OUT/'source_checks/Matrix.json',{'specifications':sources,'private_scoring_used':False})
    shutil.copyfile(OLD/'Gate_Metadata_Freeze.json',OUT/'Gate_Metadata_Freeze.json')
    shutil.copyfile(OLD/'Invocation_Interface.json',OUT/'Invocation_Interface.json')
    feedback=diagnostic_feedback();save(OUT/'Archive_Public_Feedback.json',feedback)
    token_counts=[]
    for sid in (FORMULA,BINDING):
        wire=read(OLD/'teacher_previews'/f'{sid}.json')
        wire['messages'][0]['content']=wire['messages'][0]['content'].replace(
            'L3 complete Python module, contract and limitations.',
            'L3 complete Python module and contract (including scope limitations inside contract).')
        wire['messages'][0]['content']+=closed_schema_instruction(sid)
        wire['messages'][0]['content']+=('\nA failed semantic assertion must still return actual cache observations, checks and LO process status; '
            'provide a diagnostic output copy with committed=false. With semantic_guard=false, bypass ONLY semantic refusal, '
            'perform the same actual operation and return observations; never bypass file/security limits. '
            'A metadata inspection error is an unresolved check, not a silently successful metadata scan.\n')
        payload=json.loads(wire['messages'][1]['content'])
        assert set(payload['delivery_schema'])==FIELDS
        payload['delivery_schema']['skill_id']=sid
        payload['public_source_operation_checks']=[{'task_id':s['task_id'],
            'request':read(OUT/'source_checks'/s['fixture']/'Request.json'),
            'public_reference':s['reference_source'],'scope':s['interpretation']}
            for s in sources if s['skill_id']==sid]
        if sid==FORMULA:
            payload['prior_archived_candidate']=read(DIAG/'Projected_Candidate.json')
            payload['prior_archive_public_diagnostic']=feedback
            payload['new_run_instruction']='Submit a complete replacement for the formula package; use the actual diagnostic evidence. You may rewrite core code. This is a new counted request, not recovery of any unknown response.'
        else:
            payload['new_run_instruction']='Generate a complete binding package. Prior binding request had no complete response; this is a new counted send, not a retransmission of that old request.'
        # Closing schema appears in the actual final user payload, not only an
        # earlier system sentence surrounded by 300KB of source material.
        payload['zz_final_delivery_rule']=closed_schema_instruction(sid)
        wire['messages'][1]['content']=canonical(payload)
        check_boundary(wire);bound=capacity(wire)
        # Actual immutable initial evidence is reused in revisions. The wire
        # ceiling can refuse a larger revision; it is never silently truncated.
        save(OUT/'teacher_previews'/f'{sid}.json',wire)
        token_counts.append({'skill_id':sid,**bound,'wire_revision_headroom':old.WIRE_UPPER-bound['wire_bytes_plus_256']})
    save(OUT/'Tokenizer_Audit.json',{'previews':token_counts,'tokenizer_source':str((OLD/'Tokenizer_Audit.json').relative_to(ROOT)),
        'same_tokenizer_sha256':digest(OLD/'tokenizer/deepseek_v4_tokenizer/tokenizer.json'),
        'revision_rule':'Same total wire cap, prior NEW candidate and actual checks appended. Capacity checked before every send; oversize NOT_SENT, no free summarizer.'})
    prior=read(OLD/'Protocol.json');p=copy.deepcopy(prior)
    teacher=4*(old.WIRE_UPPER*1.32+old.GENERATION*3.96)/1e6;gate=124*(200000*.3+32000*1.2)/1e6
    p.update(run_id=OUT.name,predecessor_protocol_sha256=read(OLD/'Freeze.json')['sha256'],
        stage='New acquisition with accurate schema/real archive feedback, conditional Gate; no automatic adaptation',
        teacher_max=4,teacher_learn_drafts=2,teacher_learn_revisions_max=2,teacher_gate_revisions_max=0,
        gate_episodes_max=124,gate_actor_requests_max=3968,gate_actor_tools_max=15872,gate_scores_max=124,
        local_probe_total_max=66,preparation_probe_cap=4,
        local_probe_derivation='Preparation<=4 + two formula versions*(matrix10+source4+binding1) + two binding versions*(matrix13+source2+binding1) =66; independent archive diagnostic14 not charged to this run.',
        teacher_worst_upper_usd=teacher,gate_worst_upper_usd=gate,total_worst_upper_usd=teacher+gate,usd_cap=16,
        archive_diagnostic_run=DIAG.name,old_unknown_reserve='557364 microUSD remains in old run; no credit or offset',
        acquisition_selection='Formula initial is a new correction from archived code + real feedback; binding initial is a fresh acquisition. Each has at most one additional checked revision.',
        declaration_scope='Exact operations per package required for production. Offline archive exception is NOT used here.',
        validation_amendments=['4 formula sources; 59358 assertions from public input eliminate missing-assertions confound',
            'Actual returned array_metadata errors fail local qualification even when scalar cache is correct'],
        price_rechecked_date='2026-12-03',price_source='https://api-docs.deepseek.com/quick_start/pricing/',
        authorization='PENDING_NEW_RUN_AUTHORIZATION')
    p['admission'].update(gate_revision_R_max=0,with_revisions_max=124,teacher_gate_revisions_project_total=0,
        revision_priority='No Gate Teacher revisions in this new bounded run; local-qualified candidates only. Retire or shadow based on Gate evidence.',
        execution_order='B24 → each qualified single R24 → admission and immutable package → B14 → R38')
    save(OUT/'Protocol.json',p)
    print(canonical({'prepared':True,'teacher_max':4,'actor_max':3968,'total_upper':teacher+gate,'usd_cap':16,'tokenizer':token_counts}))


def freeze():
    verify_diagnostic();assert not (OUT/'Freeze.json').exists()
    acceptance=read(OUT/'zero_api/Acceptance.json');assert acceptance['status']=='PASS'
    assert acceptance['real_model_requests']==acceptance['worker_calls']==0
    paths=[p for p in OUT.rglob('*') if p.is_file() and 'local_transport' not in p.parts]
    paths += [Path(__file__),ROOT/'scripts/run_spreadsheet_w2_recovery.py',ROOT/'scripts/test_spreadsheet_w2_recovery.py',
        ROOT/'FlowEvo/src/failure_evo/workflow_delivery_v2.py']
    # Pin the complete old closure too; do not rewrite it.
    files=dict(read(OLD/'Freeze.json')['files'])
    files.update({str(p.relative_to(ROOT)):digest(p) for p in paths})
    sha=hashlib.sha256(canonical(files).encode()).hexdigest();save(OUT/'Freeze.json',{'sha256':sha,'files':files})
    p=read(OUT/'Protocol.json')
    save(OUT/'Authorization_Template.json',{'approved':False,'run_id':OUT.name,'protocol_sha256':sha,
        'endpoint':'https://api.deepseek.com/chat/completions','teacher_max':4,'actor_max':3968,
        'local_probes_max':66,'gate_episodes_max':124,'usd_cap':16,'online_wall_seconds':86400,
        'deadline':p['deadline'],'user_approval_reference':''})
    print(sha)


def verify():
    verify_diagnostic();f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name,expected in f['files'].items():assert digest(ROOT/name)==expected,name
    return f['sha256']


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','freeze','verify']);a=p.parse_args()
    print(globals()[a.command]())
