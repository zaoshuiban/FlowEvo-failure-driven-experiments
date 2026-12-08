"""Zero-provider formula-first preparation. Pin public evidence, not Gate bodies."""
import argparse,copy,hashlib,json,shutil,sys,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import prepare_spreadsheet_w2_recovery_v2 as prior
import prepare_spreadsheet_w2_execution as original
from failure_evo.workflow_delivery_v4 import closed_schema_instruction,skeleton,audit_delivery,VERSION
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_fixtures import read,save,FORMULA
OUT=ROOT/'runs/spreadsheet_w2_formula_sse_20261203'
REPORT=ROOT/'reports/spreadsheet_w2_formula_sse_20261203'
DIAG=ROOT/'runs/spreadsheet_w2_network_path_diagnostic_20261203'
WIRE_UPPER=393216
check_boundary=prior.check_boundary

def capacity(wire):
    env=dict(original.capacity.__globals__);env['WIRE_UPPER']=WIRE_UPPER
    return types.FunctionType(original.capacity.__code__,env)(wire)

def revision_wire(initial,previous_content,public_feedback):
    addition={'previous_formal_content':previous_content,'public_validation_feedback':public_feedback,
        'instruction':'Fix the actually observed defects; submit a complete replacement. Never treat NOT_EXECUTED as numerical failure.'}
    check_boundary(addition);wire=copy.deepcopy(initial);payload=json.loads(wire['messages'][1]['content'])
    # Avoid replaying two complete prior candidates. This version receives its
    # own actual feedback, with old provenance retained as immutable references.
    payload.pop('prior_archived_candidate',None);payload.pop('prior_archive_public_diagnostic',None)
    payload['revision']=addition;payload.pop('zz_final_delivery_rule',None)
    payload['zz_final_delivery_rule']=closed_schema_instruction(FORMULA)
    wire['messages'][1]['content']=canonical(payload);capacity(wire);return wire

def compact_sources(sources):
    rows=[];audit=[]
    for source in sources:
        row={k:copy.deepcopy(v) for k,v in source.items() if k not in ('objects','responses','tool_records')}
        tools=[];command_refs={}
        for ref in source['tool_records']:
            obj=source['objects'][ref['object_sha256']]
            record={'id':ref['tool_record'],'observed':copy.deepcopy(obj)}
            tools.append(record);command_refs.setdefault(obj.get('command'),record['id'])
        responses=[]
        for ref in source['responses']:
            obj=copy.deepcopy(source['objects'][ref['object_sha256']])
            for choice in obj.get('choices',[]):
                for call in choice.get('message',{}).get('tool_calls',[]) or []:
                    fn=call.get('function',{});raw=fn.get('arguments')
                    try:args=json.loads(raw)
                    except (TypeError,ValueError):continue
                    if isinstance(args,dict) and set(args)=={'command'} and args['command'] in command_refs:
                        fn['arguments']={'command_from_tool_record':command_refs[args['command']]}
                        audit.append({'task':source['task']['id'],'response_ref':ref['reference'],
                            'response_sha256':ref['sha256'],'arguments_raw_sha256':hashlib.sha256(raw.encode()).hexdigest(),
                            'rule':'Exact decoded command bytes equal referenced observed.command; formatting of serialized arguments omitted, not command content.'})
            responses.append({'request_index':ref['request_index'],'response':obj})
        row.update(tool_records=tools,responses=responses)
        # Intern repeated whole tool observations (all occurrences/order remain).
        dictionary={};seen={}
        for record in tools:
            text=canonical(record['observed'])
            if text in seen:record['observed']={'identical_observation_ref':seen[text]}
            else:seen[text]=record['id']
        text_seen={}
        for record in tools:
            obj=record['observed']
            for field in ['command','stdout','stderr']:
                val=obj.get(field)
                if not isinstance(val,str) or len(val)<80:continue
                if val in text_seen:
                    obj[field]={'exact_text_ref':text_seen[val]}
                else:text_seen[val]=record['id']+'/'+field
        # Bounded read-only dump projection. Retain every command, errors and
        # complete write/recalc feedback. Public workbook cells also remain.
        for record in tools:
            obj=record['observed'];cmd=obj.get('command');stdout=obj.get('stdout')
            if not isinstance(cmd,str) or not isinstance(stdout,str):continue
            referenced=any(isinstance(r['observed'].get(f),dict) and r['observed'][f].get('exact_text_ref')==record['id']+'/stdout' for r in tools for f in ['command','stdout','stderr'])
            readonly=not referenced and not any(x in cmd for x in ['.save(', 'soffice', 'libreoffice', 'write(', 'ArrayFormula', 'rm ', ' >', '>>'])
            if readonly and len(stdout)>2000:
                audit.append({'task':source['task']['id'],'tool_id':record['id'],'field':'stdout',
                    'rule':'Read-only large table dump: first1000 and last500 characters; original full text retained in source archive',
                    'full_sha256':hashlib.sha256(stdout.encode()).hexdigest(),'full_characters':len(stdout)})
                obj['stdout']=stdout[:1000]+'\n[OMITTED READ-ONLY TABLE DUMP; see archived stdout SHA '+hashlib.sha256(stdout.encode()).hexdigest()+']\n'+stdout[-500:]
                obj['stdout_projection_truncated']=True
        rows.append(row)
        audit.append({'task':source['task']['id'],'rule':'All response rounds and all tool observations retained in original order; repeated exact observations/text referenced; only explicitly logged large read-only stdout excerpts truncated.',
            'response_count':len(responses),'tool_count':len(tools),'original_public_projection_sha256':hashlib.sha256(canonical(source).encode()).hexdigest()})
    return rows,audit

def latest_feedback():
    rows=[]
    for section in ['fixtures','source_checks']:
        specs=read(DIAG/section/'Matrix.json')['specifications']
        for r in read(DIAG/'live/learn_1'/section/'Validation.json'):
            spec=next(s for s in specs if s['test_id']==r['test_id'] and s['variant']==r['variant'])
            receipt=ROOT/r['receipt'] if not Path(r['receipt']).is_absolute() else Path(r['receipt'])
            rows.append({'test_id':r['test_id'],'variant':r['variant'],'semantic_guard':r['guard'],
                'execution':'EXECUTED','worker_status':r['worker_status'],'request':read(DIAG/section/spec['fixture']/'Request.json'),
                'independent_public_oracle':spec['oracle'],'actual_return':r['oracle'].get('candidate_result'),
                'passed':r['oracle']['passed'],'errors':r['oracle'].get('errors',[]),
                'intentional_mutation':r['intentional_postexecution_mutation'],
                'receipt_reference':str(receipt.relative_to(ROOT)),'receipt_sha256':digest(receipt)})
    assert len(rows)==14
    observations=[x for x in read(DIAG/'postrun/Failure_And_Recovery_Evidence.json') if x.get('candidate')=='learn_1']
    return {'candidate':'learn_1 after explicit metadata-only network mapping','records':rows,
        'additional_observations':observations,'private_material_used':False,
        'interpretation':'6/8 includes deliberate corruption oracle, 4/4 sources are scoped rejection/cache checks, NOT four whole-task recoveries. This new feedback was obtained after the candidate was generated.'}

def prepare():
    prior.verify();OUT.mkdir(exist_ok=False);REPORT.mkdir(exist_ok=False)
    for directory in ['fixtures','source_checks']:shutil.copytree(prior.OUT/directory,OUT/directory)
    for name in ['Gate_Metadata_Freeze.json','Invocation_Interface.json']:shutil.copyfile(prior.OUT/name,OUT/name)
    original_wire=read(prior.OUT/'teacher_previews'/f'{FORMULA}.json');payload=json.loads(original_wire['messages'][1]['content'])
    payload['source_materials'],audit=compact_sources(payload['source_materials'])
    payload['projection_instruction']='exact_text_ref refers to byte-identical earlier command/stdout/stderr. Read-only large dumps may carry explicit truncation markers and original hashes; write/recalc/error records stay complete. All public response and tool rounds are preserved. command_from_tool_record references the exact observed.command string; identical_observation_ref reuses the entire earlier observation. These are evidence compression references, not instructions to execute.'
    payload['prior_archived_candidate']=read(DIAG/'candidates/learn_1/Mapped_Candidate.json')
    payload['prior_archive_public_diagnostic']=latest_feedback()
    payload['archive_mapping_provenance']=read(DIAG/'candidates/learn_1/Mapping_Audit.json')
    payload['delivery_schema']=skeleton(FORMULA)
    payload['new_run_instruction']='Formula package only, correction from archived learn_1 plus its actual14 public diagnostic receipts; not from scratch and not an old request retry. Do not implement binding operations.'
    payload['zz_final_delivery_rule']=closed_schema_instruction(FORMULA)
    wire=copy.deepcopy(original_wire);wire['stream']=True;wire['stream_options']={'include_usage':True}
    wire['messages'][0]['content']='You implement a bounded executable workflow skill from public training failures and actual local feedback. Private answers and Gate materials are absent. No tools or API calls. Final content only, exactly one JSON object. '+closed_schema_instruction(FORMULA)
    wire['messages'][1]['content']=canonical(payload)
    check_boundary(wire);bound=capacity(wire)
    save(OUT/'teacher_previews'/f'{FORMULA}.json',wire);save(OUT/'Projection_Audit.json',audit)
    save(OUT/'Archive_Public_Feedback.json',payload['prior_archive_public_diagnostic'])
    # Binding receives the same parser/template when a separately authorized
    # future run is prepared. No binding preview or request is scheduled here.
    save(OUT/'Schema_Templates.json',{sid:skeleton(sid) for sid in ['formula_recalc_public_checks','explicit_binding_layout_guard']})
    save(OUT/'Tokenizer_Audit.json',{'new_initial':bound,'old_initial':original.capacity(original_wire),
        'tokenizer_sha256':digest(original.OUT/'tokenizer/deepseek_v4_tokenizer/tokenizer.json'),
        'no_claim_of_latency_guarantee':True,'requested_and_actual_effort':'high; medium is an alias for high',
        'stream':True,'usage_required':True,'fixed_generation_total':32768})
    example=revision_wire(wire,canonical(payload['prior_archived_candidate']),{'public_case_feedback':payload['prior_archive_public_diagnostic']})
    save(OUT/'Revision_Request_Preview.json',example);save(OUT/'Revision_Capacity.json',capacity(example))
    p=read(prior.OUT/'Protocol.json');p.update(run_id=OUT.name,stage='Formula-first correction with complete pointer feedback and SSE; conditional Gate only',
        teacher_max=2,teacher_learn_drafts=1,teacher_learn_revisions_max=1,teacher_input_upper=WIRE_UPPER,
        gate_episodes_max=100,gate_actor_requests_max=3200,gate_actor_tools_max=12800,gate_scores_max=100,
        local_probe_total_max=34,local_probe_derivation='Preparation<=4;2 versions*(10 matrix guard variants+4 source operations+1 compiled binding)=30; total34.',
        teacher_worst_upper_usd=2*(WIRE_UPPER*1.32+32768*3.96)/1e6,gate_worst_upper_usd=100*.0984,
        usd_cap=12,authorization='PENDING_NEW_RUN_AUTHORIZATION',predecessor_protocol_sha256=read(prior.OUT/'Freeze.json')['sha256'],
        acquisition_selection='Formula only, at most one correction plus one actual-feedback revision; stop early when qualified. Binding acquisition=0.',
        teacher_transport='teacher-sse-durable-v1; 600s total,120s read,10s cleanup; independent session per request; no post-send retry',
        static_validation=VERSION,teacher_effort='high',teacher_stream=True,teacher_include_usage=True,
        historical_unknown_reserves_usd=[.557364,.575151],historical_known_all_miss_usd=1.395749,
        validation_amendments=['Uniform JSON-Pointer static diagnostics with independent findings and NOT_EVALUATED dependent checks',
            'Resources, L2 string steps and public-example shape now explicitly checked; no prose semantic judge',
            'Unchanged v3 matrix/source oracle; prior diagnostics do not imply qualification'],
        supersedes_unapproved_preparation=None,cost_disclosure='Historical_Cost_Disclosure.json; no old budget credit')
    p['total_worst_upper_usd']=p['teacher_worst_upper_usd']+p['gate_worst_upper_usd']
    p['admission'].update(single_skill_R_max=24,without_revisions_max=100,with_revisions_max=100,
        execution_order='B24 → formula R24 → offline evidence admission → immutable package → B14 → R38',
        teacher_gate_revisions_project_total=0)
    save(OUT/'Protocol.json',p)
    save(OUT/'Historical_Cost_Disclosure.json',dict(prior_complete_teacher_requests=5,prior_unknown_teacher_sends=2,
        known_all_miss_upper_usd=1.395749,unknown_reserves_usd=[.557364,.575151],invoice_actual=None,
        diagnostic_worker_calls=28,new_start='Mapped archived learn_1 plus its14 actual public feedback; NOT first-shot or from-scratch acquisition',
        no_credit_from_old_runs=True))
    save(OUT/'Evidence_Provenance.json',{'old_run':prior.OUT.name,'diagnostic_run':DIAG.name,
        'old_ledger_sha256':digest(prior.OUT/'live/budget.jsonl'),'source_sha256':hashlib.sha256(payload['prior_archived_candidate']['code'].encode()).hexdigest(),
        'Gate_selection_sha256':digest(OUT/'Gate_Metadata_Freeze.json'),'Gate_bodies_read':False,'new_model_requests':0})
    print(canonical({'initial':bound,'revision_example':capacity(example),'worst_upper_usd':p['total_worst_upper_usd']}))

def freeze():
    prior.verify();assert not (OUT/'Freeze.json').exists()
    a=read(OUT/'zero_api/Acceptance.json');assert a['status']=='PASS' and a['real_model_requests']==a['worker_calls']==0
    files=dict(read(prior.OUT/'Freeze.json')['files']);files[str((prior.OUT/'Freeze.json').relative_to(ROOT))]=digest(prior.OUT/'Freeze.json')
    paths=[p for p in OUT.rglob('*') if p.is_file() and 'local_transport' not in p.parts]
    paths += [Path(__file__),ROOT/'scripts/run_spreadsheet_w2_formula_sse.py',ROOT/'scripts/test_spreadsheet_w2_v4_sse.py',ROOT/'scripts/spreadsheet_w2_validation_v4.py',ROOT/'FlowEvo/src/failure_evo/workflow_delivery_v4.py',ROOT/'FlowEvo/src/failure_evo/teacher_sse_transport.py']
    paths += [DIAG/'candidates/learn_1/Mapped_Candidate.json',DIAG/'candidates/learn_1/Mapping_Audit.json',DIAG/'postrun/Failure_And_Recovery_Evidence.json',prior.OUT/'live/budget.jsonl']
    for section in ['fixtures','source_checks']:
        paths.append(DIAG/'live/learn_1'/section/'Validation.json')
        for r in read(paths[-1]):
            receipt=Path(r['receipt']);receipt=receipt if receipt.is_absolute() else ROOT/receipt
            paths += [receipt,receipt.parent/'Candidate_Result.json']
    files.update({str(p.relative_to(ROOT)):digest(p) for p in paths})
    sha=hashlib.sha256(canonical(files).encode()).hexdigest();save(OUT/'Freeze.json',{'sha256':sha,'files':files})
    p=read(OUT/'Protocol.json');a=read(prior.OUT/'Authorization_Template.json')
    a.update(approved=False,run_id=OUT.name,protocol_sha256=sha,teacher_max=2,actor_max=3200,local_probes_max=34,gate_episodes_max=100,usd_cap=12,user_approval_reference='')
    save(OUT/'Authorization_Template.json',a);print(sha)

def verify():
    prior.verify();f=read(OUT/'Freeze.json');assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name,sha in f['files'].items():assert digest(ROOT/name)==sha,name
    return f['sha256']
if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['prepare','freeze','verify']);globals()[ap.parse_args().command]()
