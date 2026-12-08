"""WF-SB-2.1 W0 only: archived packages, exposed data, no model sends."""
import argparse
import ast
import collections
import hashlib
import json
import re
import shutil
import statistics
import sys
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo.spreadsheet_domain import canonical,digest
from failure_evo import wf_sb21_library as library,wf_sb21_runtime as runtime
from failure_evo import spreadsheet_semantic_v22 as semantic
from spreadsheet_binding_dev_v52 import dev_record_index
from spreadsheet_w2_fixtures import read,save
from run_spreadsheet_w2_execution import IMAGE

OUT=ROOT/'runs/wf_sb_2_1_preparation_20261207'
REPORT=ROOT/'reports/wf_sb_2_1_preparation_20261207'
OLD=ROOT/'runs/spreadsheet_binding_learn1_dev_v52_20261205'
W0=ROOT/'runs/spreadsheet_workflow_w0_20261201'
SEED=20261206
SEEDS=['44913','58499','56419','59358','52305','302-1','290-1','42216','50811','54196']

def order(row):
    return hashlib.sha256(f"{SEED}|{row['group_id']}|{row['id']}".encode()).hexdigest()

def selected_records(ids):
    """Only metadata scan over sealed manifest; decode whitelisted records."""
    path=W0/'.private/dataset_manifest.private.json'
    index=dev_record_index(path,ids)
    result={}
    with path.open('rb') as f:
        for tid,loc in index['records'].items():
            f.seek(loc['offset']);raw=f.read(loc['length']);assert hashlib.sha256(raw).hexdigest()==loc['sha256']
            r=json.loads(raw);assert r['id']==tid and r['split']!='Future'
            result[tid]=r
    return result,index

def teacher_exposure(membership):
    known={r['id']:r['group_id'] for r in membership};records=[];union=set(SEEDS)
    # Actual archived wire only, not candidate validation input or preview.
    paths=[]
    for root in (ROOT/'runs').glob('spreadsheet*'):
        for p in root.glob('**/request.json'):
            rel=p.relative_to(root).parts
            if 'teacher' in rel and 'validation' not in rel and 'staged' not in rel and len(rel)<9:
                paths.append(p)
    for p in sorted(set(paths)):
        wire=read(p)
        if 'messages' not in wire or not str(wire.get('model','')).startswith('deepseek-v4-pro'):
            continue
        text=canonical(wire)
        if not any(s in text for s in ('formula_recalc_public_checks','explicit_binding_layout_guard')):
            continue
        ids=set();unknown=set()
        def walk(x,context=''):
            if isinstance(x,dict):
                if isinstance(x.get('task'),dict):
                    tid=str(x['task'].get('id',''))
                    if tid in known:ids.add(tid)
                for k,v in x.items():
                    if k in ('task_id','source_task_id') and isinstance(v,(str,int)):
                        tid=str(v)
                        if tid in known:ids.add(tid)
                        elif not tid.startswith(('fixture','test','synthetic')):unknown.add(tid)
                    if k in ('task_ids','source_ids') and isinstance(v,list):
                        ids.update(str(t) for t in v if str(t) in known)
                    walk(v,k)
            elif isinstance(x,list):
                for y in x:walk(y,context)
            elif isinstance(x,str):
                stripped=x.strip()
                if stripped.startswith(('{','[')):
                    try:walk(json.loads(stripped))
                    except (ValueError,RecursionError):pass
                for tid in re.findall(r'(?:learn_|/learn_public/|/learn_result/)([0-9]+(?:-[0-9]+)?)',x):
                    if tid in known:ids.add(tid)
        walk(wire);union.update(ids)
        records.append({'path':str(p.relative_to(ROOT)),'sha256':digest(p),
                        'request_id':str(p.parent.relative_to(ROOT)), 'task_ids':sorted(ids),
                        'unresolved_explicit_ids':sorted(unknown)})
    groups=sorted({known[t] for t in union if t in known})
    result={'seed_ids':SEEDS,'teacher_exposed_task_ids':sorted(union),
            'teacher_exposed_source_groups':groups,'exposure_request_ids':records,
            'scope':'All archived Teacher actual request.json records for the two packages; nested formal content/feedback included. Seed 54196 excluded conservatively even if offline-only.',
            'source_group_definition':'Pinned group-split-v1: exact instructions, workbook cell data or >=.90 text similarity AND same workbook structure; no mechanism-based exclusion.',
            'lineage_limitation':'Original publisher genealogy not fully verified; current archive source groups are used, not numeric ID prefixes.',
            'unresolved':sorted({x for r in records for x in r['unresolved_explicit_ids'] if re.fullmatch(r'[0-9]+(?:-[0-9]+)?',x)}), 'non_dataset_fixture_identifiers':sorted({x for r in records for x in r['unresolved_explicit_ids'] if not re.fullmatch(r'[0-9]+(?:-[0-9]+)?',x)})}
    result['exposure_manifest_sha256']=hashlib.sha256(canonical(result).encode()).hexdigest()
    save(OUT/'Teacher_Exposure_Exclusions.private.json',result)
    return result

def panels():
    membership=read(W0/'splits.json')['membership']
    future=[x for x in membership if x['split']=='Future']
    assert len(future)==196
    save(OUT/'Future_Seal.json',{'count':196,'role':'SEALED_NOT_AUTHORIZED',
         'membership_sha256':hashlib.sha256(canonical(future).encode()).hexdigest(),
         'split_manifest_sha256':digest(W0/'splits.json'),'task_bodies_workbooks_answers_read':False})
    exposure=teacher_exposure(membership)
    old=read(OLD/'postrun/Result.json');dev={x['id']:x for x in membership if x['split']=='Dev'}
    devpass={x['task_id'] for x in old['rows'] if x['group']=='B' and x['state']=='PASS'}
    a4=[]
    for role,ids in [('structure_excess',['17-35','8942']),
        ('recalc_actual_error',['230-16']),('old_preserve_or_equals_friction',['39931','56786']),
        ('routine_B_success',sorted(devpass-{'17-35','8942','39931','56786','230-16'}))]:
        row=sorted([dev[t] for t in ids if t not in {x['id'] for x in a4}],key=order)[0]
        a4.append({**row,'role':role,'basis':'Existing Dev40 locked results and Actual_Skill_Use/Diagnostic_Observations; no new run outcomes'})
    gate14=read(ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/Schedule.json')['ids']
    poolids={x['id'] for x in membership if x['split']=='Learn'}|set(gate14)
    records,index=selected_records(poolids|{x['id'] for x in a4})
    oldstates={r['id']:r for r in read(ROOT/'runs/spreadsheet_learn96_v22_20261202/Learn120_Task_States.json')}
    gateresult=read(ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/postrun/Result.json')
    for r in gateresult['pairs']:
        oldstates[r['id']]={'state':r['B'],'complete_responses':r['B_requests']}
    forbidden=set(exposure['teacher_exposed_source_groups'])|{x['group_id'] for x in a4}
    # Known extra design evidence is excluded, not silently reused as D20.
    extra=['44389','191-40','32337','41-47']
    forbidden|={x['group_id'] for x in membership if x['id'] in extra}
    candidates=[];flow=collections.Counter(raw_records=len(poolids));seen=set()
    for tid in sorted(poolids,key=lambda t:order(records[t])):
        r=records[tid];g=r['group_id']
        if g in seen:flow['duplicate_group_excluded']+=1;continue
        seen.add(g)
        if g in exposure['teacher_exposed_source_groups']:flow['teacher_group_excluded']+=1;continue
        if g in forbidden:flow['a4_or_design_group_excluded']+=1;continue
        if not all(Path(r[k]).is_file() for k in ('input_path','golden_path')):flow['missing_artifact']+=1;continue
        if digest(r['input_path'])!=r['input_sha256']:raise ValueError('INPUT_IDENTITY')
        text=r['instruction'].lower();state=oldstates.get(tid,{})
        tags=[]
        if re.search(r'formula|sumif|countif|lookup|average\(|index\(|match\(',text):tags.append('recalc_output_contract')
        if re.search(r'\b(key|match|matching|id|ids|lookup|corresponding|replace|update)\b',text):tags.append('explicit_binding_write_opportunity_requires_actor_mapping')
        if re.search(r'preserv|unchanged|do not|existing|example|start.*row|insert.*row',text):tags.append('layout_or_preservation')
        if state.get('state')=='FAIL_NO_FINISH' or state.get('complete_responses',0)>=16:tags.append('structure_or_budget')
        candidates.append({**r,'mechanism_tags':tags,'historical_B':state.get('state','UNKNOWN'),
            'historical_requests':state.get('complete_responses'), 'selection_hash':order(r),
            'label_method':'Frozen public-text rule + archived B workload, researcher-designed development enrichment; not exact applicability promise.'})
    # Round-robin sub-strata by the same hash order, at most one per source.
    relevant=[]
    tags=['explicit_binding_write_opportunity_requires_actor_mapping','recalc_output_contract','layout_or_preservation','structure_or_budget']
    for _ in range(3):
        for tag in tags:
            match=next((r for r in candidates if tag in r['mechanism_tags'] and r['id'] not in {x['id'] for x in relevant}),None)
            if match:relevant.append({**match,'stratum':'related','selection_substratum':tag})
    controls=[{**r,'stratum':'control'} for r in candidates if r['id'] not in {x['id'] for x in relevant}
              and r['historical_B']=='PASS' and (r['historical_requests'] or 99)<=10][:8]
    selected=relevant+controls
    assert len(relevant)==12 and len(controls)==8,'D20_INSUFFICIENT'
    groups={x['group_id'] for x in selected};ids={x['id'] for x in selected}
    assert not ids&set(exposure['teacher_exposed_task_ids'])
    assert not groups&set(exposure['teacher_exposed_source_groups']) and not groups&forbidden
    for row in a4:
        row.update(records[row['id']])
    schedules={}
    for phase,rows,arms in [('integration',a4,['B_DIRECT','R_DIRECT']),('direct',selected,['B_DIRECT','R_DIRECT']),('compiled',selected,['B_COMPILED','R_COMPILED'])]:
        schedules[phase]=[{'task_id':r['id'],'arm':a} for i,r in enumerate(sorted(rows,key=order)) for a in (arms if i%2==0 else arms[::-1])]
    for r in a4+selected:
        r['scorer_sha256']=digest(W0/'upstream/evaluation.py')
        r['golden_sha256']=digest(r['golden_path'])
    flow.update(unique_groups_before_exclusion=len(seen),eligible=len(candidates),related_selected=12,control_selected=8)
    save(OUT/'Panel_Candidate_Review.private.json',{'filter_counts':dict(flow),'rows':candidates,'design_evidence_excluded':extra})
    save(OUT/'Development_Panels.private.json',{'seed':SEED,'method':'12/8 stratified development enrichment',
        'A4':a4,'D20':selected,'schedules':schedules,'exclusion_assertions':'PASS',
        'teacher_exposure_sha256':exposure['exposure_manifest_sha256'],'not_independent_future':True,
        'Future_access':False,'additional_revision_exposure_groups':[x['group_id'] for x in membership if x['id'] in extra]})
    save(OUT/'Allowed_Record_Index.json',index)

def deploy():
    dest=OUT/'deployment';dest.mkdir(exist_ok=True)
    sources={};cap=[]
    for name in ('formula','binding'):
        c=read(OUT/'archive'/name/'Candidate.json');p=OUT/'archive'/name/'learned.py'
        assert p.read_bytes()==c['code'].encode()
        shutil.copyfile(p,dest/(name+'_learned.py'));sources[name]=digest(p)
        cap.append({'package':name,'original_sha256':digest(p),'entry':c['entry_point'],
                    'all_functions':[n.name for n in ast.parse(c['code']).body if isinstance(n,ast.FunctionDef)],
                    'operations':c['contract']['operations'],'unchanged_original':True,
                    'retained_by':'skills_lib.recalc_and_read' if name=='formula' else 'skills_lib.profile_workbook / guarded_write'})
    shutil.copyfile(library.__file__,dest/'skills_lib.py');shutil.copyfile(semantic.__file__,dest/'workbook_semantics.py')
    guide='''# WF-SB-2.1 import library (optional, metered Python)
Three exports: profile_workbook, recalc_and_read, guarded_write. No automatic calls.
Use /input/input.xlsx as immutable input; work/output copies under /workspace.
profile_workbook(path, header_rows={"Data":1}, example_regions=[], max_bytes=6000)
Headers and example regions must be explicitly supplied from public observations. Empty maps mean not supplied, not that no headers exist. Full archived scan may be slow; display truncation is reported.
recalc_and_read(path,[{"sheet":"Data","ref":"B2:B9"}],output_path="/workspace/recalc.xlsx",preserved_ranges=None,reference_path=None)
Returns actual caches, original-input array metadata, unresolved templates, errors and optional preservation differences. status=ok is operation completion, never task correctness. Preservation is cached-value comparison to a distinct explicit reference, not formula/style equality. No reference -> not_checked. No automatic tolerance or required equals assertion. Array presence alone is not an error. Actor chooses relevant cells and handles remaining requirements.
guarded_write(path,write_spec={...},output_path="/workspace/written.xlsx")
write_spec mode=key_join: source/target each {sheet,key_column,value_column,start_row,end_row}; key_policy {strip:bool,numeric_equivalence:bool,casefold:bool}; optional anchor {sheet,cell,expected}; preserve_regions [{sheet,range}]. The archived implementation refuses duplicate normalized keys and mismatched anchors with guards enabled. It reports unmatched rows (it does not implement a general missing_policy); inspect these against public requirements.
mode=explicit_cells: writes [{sheet,cell,value}], same anchor and preserve_regions. No fuzzy binding. Refused writes do not publish a diagnostic workbook over output_path. Change real arguments or use native Python. Two identical failed calls block only the next identical request, not the package.
Imported original modules are for provenance/compatibility only; use instrumented public APIs. No source answers or task-specific coordinates are provided. Example names above are illustrative, not task defaults.
'''
    (dest/'Guide.md').write_text(guide)
    files={p.name:digest(p) for p in dest.iterdir() if p.is_file() and p.name!='Manifest.json'}
    identity={'run_id':OUT.name,'version':library.VERSION,'sources':sources,'files':files,
              'public_exports':library.__all__,'permission':'A4/D20 only after separate authorization; no global activation'}
    identity['package_hash']=hashlib.sha256(canonical(identity).encode()).hexdigest()
    save(dest/'Manifest.json',identity)
    save(OUT/'Capability_Map.json',cap)
    save(OUT/'Artifact_Provenance.json',{'learned_original':sources,'manual_adapter':files,
        'contract_or_controller_change':['Nonblocking explicit-reference preservation; no mandatory equals or formula_required assertions',
         'Transactional copied output publication; original functions unchanged','Deterministic bounded profile projection',
         'Per-identical-error no-progress rejection instead of whole-package permanent lock','Atomic per-event audit files + host JSONL collector',
         'Unique LO profile and bounded child process group cleanup'],
        'new_domain_knowledge':[],'joint_identity':identity['package_hash'],
        'L2_rule_sources':{'structure_bind_write': 'binding candidate l2_workflow[1:3]',
          'recalc_and_inspect': 'formula candidate l2_workflow[0:2], source code cache inspection',
          'task_not_complete':'both candidates task_complete_claim=False',
          'optional_call_and_no_permanent_lock':'manual deployment contract, not new learned knowledge'}})

def previews():
    panel=read(OUT/'Development_Panels.private.json');r=panel['A4'][0]
    public={k:r[k] for k in ('id','instruction','instruction_type','answer_position','group_id','input_sha256')}
    for mode in ('direct','compiled'):
        for group in ('B','R'):
            wire,bound=(runtime.DirectActor(group=='R').build_request(public,[],{'files':[]}) if mode=='direct' else runtime.compiled_request(public,group=='R',[]))
            save(OUT/'request_previews'/f'{group}_{mode}.json',wire)
            save(OUT/'request_previews'/f'{group}_{mode}_bound.json',bound)
    from tokenizers import Tokenizer
    tokpath=ROOT/'runs/spreadsheet_w2_execution_20261203/tokenizer/deepseek_v4_tokenizer/tokenizer.json'
    tok=Tokenizer.from_file(str(tokpath))
    short_tokens=len(tok.encode(runtime.SHORT_L2,add_special_tokens=False).ids)
    old=read(OLD/'postrun/Result.json')
    costs=[r['all_miss_usd'] for r in old['rows']]
    med=statistics.median(costs);q90=sorted(costs)[int(.9*(len(costs)-1))]
    hard_episode=(200000*.3+32000*1.2)/1e6
    budget={'prices_checked':'2026-12-07','official_source':'https://api-docs.deepseek.com/quick_start/pricing/',
        'model':'deepseek-flash','resolved_version':'DeepSeek-V4.1-Flash-1017',
        'peak_usd_per_million':{'cache_hit':.006,'cache_miss':.3,'output':1.2},
        'off_peak_prices_half':True,'reserve_basis':'all input miss at peak price, rounded microusd per request',
        'old_Dev40_episode_median_all_miss':med,'old_Dev40_episode_p90_all_miss':q90,
        'new_static_increment_tokens':short_tokens,'tokenizer_path':str(tokpath.relative_to(ROOT)),
        'tokenizer_sha256':digest(tokpath),'tokenizer_limit':'Pinned archived DeepSeek tokenizer; current provider may tokenize differently. Existing UTF8 upper remains authoritative.',
        'new_static_increment_utf8_bytes':len(runtime.SHORT_L2.encode()),
        'stages':{'A4_initial':{'episodes':8,'requests':256},'A4_conditional_revision':{'episodes':4,'requests':128},
                  'D20_direct':{'episodes':40,'requests':1280},'D20_compiled':{'episodes':40,'requests':160}},
        'max_episodes':92,'max_actor_requests':1824,'teacher_requests':0,
        'median_extrapolation_usd':med*92,'conservative_p90_extrapolation_usd':q90*92,
        'worst_usage_upper_usd':hard_episode*92,'proposed_hard_cap_usd':10,
        'authorized_usd':0,'status':'W0_PREPARATION_ONLY',
        'estimated_not_guaranteed':'Compiled cost extrapolation uses Direct historical distribution, not observed Compiled performance. Hard cap permits common stopping; no result claims.',
        'old_Dev40_ledger_actual_invoice':'not available; historical usage-based estimates, cached/miss distinct'}
    save(OUT/'Budget_Preview.json',budget)
    protocol={'protocol':'WF-SB-2.1','run_id':OUT.name,'status':'PREPARATION_ONLY','model_requests_actual':0,
        'actor':read(OLD/'Protocol.json')['actor'],'provider':'https://api.deepseek.com/chat/completions',
        'teacher_max':0,'auto_profile':False,'future_access':False,'native_success_learning':False,
        'new_failure_learning':False,'S_common':[],'runtime':runtime.VERSION,'library':library.VERSION,
        'limits':{'direct_requests':32,'compiled_requests':'3+probe_used','repairs':2,'output_per_request':8192,'input_tokens':200000,
                  'output_tokens':32000,'tools':128,'episode_seconds':1200,'tool_seconds':120,'worker_memory_mib':384,'concurrency':1},
        'A4_max_adapter_revisions':1,'planned_episodes_max':92,'actor_requests_max':1824,
        'worker_logical_max':92*128,'score_max':92,'preparation_worker_max':40,
        'usd_cap_proposed':10,'authorized_usd':0,'online_seconds_proposed':86400,
        'absolute_deadline':'2026-12-15T23:59:59+08:00',
        'send_rule':'remaining >=640 seconds; old transport; SEND_UNKNOWN stop and keep reserve; no automatic resend',
        'pair_start_rule':'Reserve two maximum episode envelopes before starting pair; preserve all NOT_RUN denominators',
        'selection':'source-group excluded, seed20261206, 12 related +8 routine historical-B-pass controls',
        'compiled_trigger':'same exit/path/readability/timeout only; no stdout keywords or scores',
        'continuation':'Only predetermined A4 -> Direct -> conditional Compiled; no Future; no paid send in W0'}
    save(OUT/'Protocol.json',protocol)
    print(canonical({'A4':[r['id'] for r in panel['A4']],'D20':[r['id'] for r in panel['D20']],
          'short_tokens':short_tokens,'model_requests':0,'teacher_exposure':read(OUT/'Teacher_Exposure_Exclusions.private.json')['teacher_exposed_task_ids']}))

def verify():
    f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for p,h in f['files'].items():assert digest(ROOT/p)==h,p
    for p,h in read(OUT/'Old_Record_Pins.json').items():assert digest(ROOT/p)==h,p
    return f['sha256']

def freeze():
    assert read(OUT/'zero_api/final_acceptance/Acceptance.json')['status']=='PASS'
    assert not (OUT/'Freeze.json').exists()
    files={}
    for p in list(OUT.rglob('*'))+list(REPORT.rglob('*'))+[Path(__file__),Path(library.__file__),Path(runtime.__file__)]:
        if p.is_file() and '__pycache__' not in p.parts:files[str(p.relative_to(ROOT))]=digest(p)
    for m in list(sys.modules.values()):
        f=getattr(m,'__file__',None)
        if f:
            p=Path(f).resolve()
            if p.is_relative_to(ROOT) and p.suffix=='.py':files[str(p.relative_to(ROOT))]=digest(p)
    for p,h in read(OUT/'Old_Record_Pins.json').items():assert digest(ROOT/p)==h
    paths=[ROOT/'scripts/test_wf_sb21.py',ROOT/'scripts/run_wf_sb21.py',ROOT/'scripts/report_wf_sb21_preparation.py',W0/'upstream/evaluation.py',
           W0/'splits.json',ROOT/'runs/spreadsheet_w2_execution_20261203/tokenizer/deepseek_v4_tokenizer/tokenizer.json']
    panels=read(OUT/'Development_Panels.private.json')
    paths += [Path(r[k]) for r in panels['A4']+panels['D20'] for k in ('input_path','golden_path')]
    paths += [ROOT/r['path'] for r in read(OUT/'Teacher_Exposure_Exclusions.private.json')['exposure_request_ids']]
    for p in paths:files[str(p.relative_to(ROOT))]=digest(p)
    save(OUT/'Freeze.json',{'sha256':hashlib.sha256(canonical(files).encode()).hexdigest(),'files':files})
    print(verify())

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--phase',choices=['prepare','freeze','verify'],default='prepare')
    parser.add_argument('--offline',action='store_true');parser.add_argument('--max-paid-requests',type=int,default=0)
    args=parser.parse_args();assert args.max_paid_requests==0,'W0_MODEL_REQUESTS_MUST_BE_ZERO'
    if args.phase=='prepare':
        if (OUT/'Freeze.json').exists():raise RuntimeError('FROZEN_NO_OVERWRITE')
        OUT.mkdir(parents=True,exist_ok=True);REPORT.mkdir(parents=True,exist_ok=True)
        panels();deploy();previews()
    elif args.phase=='freeze':freeze()
    else:print(verify())
