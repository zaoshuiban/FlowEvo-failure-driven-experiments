"""Post-package natural panel preparation and explicit private host review.

No candidate is executed on a selection problem. No model is called here.
Fresh problem access is gated behind qualified, immutable learning artifacts.
"""
import argparse
import copy
import json
import re
import subprocess
from pathlib import Path
import prepare_multimechanism_natural as p
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_bounded_protocol import capacity_check
from failure_evo.math_scalar_protocol import scalar
from code_math.no_gold import PublicMathTask
from run_natural_failure_acquisition import copy_library

data=p.prior.data


def exposure_snapshot():
    path=p.RUN/'private/Exposure_Texts.json'
    if path.exists():return dict(texts=len(p.read(path)),ids=len(p.read(p.RUN/'private/Exposure_Ids.json')))
    old=p.REPO/'runs/artifact_transfer_v2_20261121'
    texts={data.norm(x) for x in p.read(old/'private/Exposure_Texts.json')}
    ids=set(p.read(old/'private/Exposure_Ids.json'));inventory=[]
    paths=subprocess.check_output(['rg','--files','--hidden','--no-ignore','-g','*.json','-g','*.jsonl',
        'runs','reports','datasets','experiments'],cwd=p.REPO,text=True).splitlines()
    for rel in sorted(paths):
        f=p.REPO/rel
        if p.RUN in f.parents or any(s in f.parts for s in ('private','frozen_source','prior_source_snapshot','.git','node_modules','__pycache__')):continue
        name=f.name.lower()
        if any(x in name for x in ('private','gold','solution','score','response_cache','budget','provider')):continue
        if not any(x in name for x in ('task','prompt','role','bundle','evidence','public','case','manifest','failure','request','freeze','lineage','metadata','sealed')):continue
        if 'sealed' in name:
            raw=f.read_text()
            for _,value in re.findall(r'"(task_id|problem_id|original_problem_id|source_original_id)"\s*:\s*"([^"\\]*)"',raw):ids.add(value)
            for _,value in re.findall(r'"(problem_sha256|problem_text_hash|normalized_problem_hash)"\s*:\s*"([^"\\]*)"',raw):ids.add('hash:'+value)
            inventory.append(dict(path=rel,sha256=p.sha(f),projection='RESERVED_IDENTITIES_ONLY'));continue
        if f.stat().st_size>25_000_000:raise ValueError('EXPOSURE_FILE_REVIEW_REQUIRED:'+rel)
        raw=f.read_text()
        items=[json.loads(l) for l in raw.splitlines() if l.strip()] if f.suffix=='.jsonl' else [json.loads(raw)]
        for item in items:data.walk(item,texts,ids)
        inventory.append(dict(path=rel,sha256=p.sha(f),projection='PUBLIC_EXPOSURE_ONLY'))
    # Explicit boundary independent of inventory filename heuristics.
    for split in ('Train','FutureEval'):
        for task in p.read(p.prior.RUN/f'{split}_Public_Tasks.json'):
            ids.add(task['task_id']);texts.add(data.norm(task['problem']))
    immutable(path,sorted(texts));immutable(p.RUN/'private/Exposure_Ids.json',sorted(ids))
    immutable(p.RUN/'Exposure_Inventory.json',dict(files=inventory,text_count=len(texts),id_count=len(ids),
        source='Existing recorded public exposure plus explicit old 200 train and 200 evaluated future tasks. Reserved identities excluded.',
        no_new_evaluation_problem_loading=True))
    return dict(texts=len(texts),ids=len(ids))


def freeze_package(plan,qualified):
    target=p.RUN/'Package_Freeze.json'
    if target.exists():return verify_package(plan)
    if not qualified:
        immutable(p.LIVE/'Completion.json',dict(status='NO_NEW_QUALIFIED_MECHANISM',future_tasks_run=0))
        return None
    added=copy_library([x['card'] for x in qualified],p.RUN/'New_Artifacts')
    h=p.read(p.RUN/'Hamilton/Cards.json')
    base=p.base();enhanced=base+h+added
    immutable(p.RUN/'Enhanced/Cards.json',enhanced)
    immutable(p.RUN/'New_Artifacts/Cards.json',added)
    artifacts=[]
    for item,card in zip(qualified,added):
        candidate=p.read(item['candidate_ref'])
        if p.sha(card['code_path'])!=card['source_sha256'] or card['source_sha256']!=fingerprint_source(candidate['code']):
            raise ValueError('MODEL_SOURCE_CHANGED')
        if item['guide_sha256']!=fingerprint(candidate['usage_guide']):raise ValueError('GUIDE_CHANGED')
        artifacts.append(dict(item,card=card))
    immutable(p.RUN/'Acquired_Artifact_Manifest.json',artifacts)
    files=['Enhanced/Cards.json','New_Artifacts/Cards.json','Acquired_Artifact_Manifest.json',
           'real_01/Learning_Results.json','real_01/Qualified_Artifacts.json']
    protected={name:p.sha(p.RUN/name) for name in files}
    for item in artifacts:
        for key in ('candidate_ref','source_validation','compiled_probe_ref'):
            f=Path(item[key]);protected[str(f.relative_to(p.RUN))]=p.sha(f)
        f=Path(item['card']['code_path']);protected[str(f.relative_to(p.RUN))]=p.sha(f)
    for directory in ('learning_jobs','learning_channel','learning_execution','learned_library'):
        for f in (p.LIVE/directory).rglob('*'):
            if f.is_file():protected[str(f.relative_to(p.RUN))]=p.sha(f)
    body=dict(root_protocol_sha256=fingerprint(plan),new_mechanisms=[x['mechanism_id'] for x in artifacts],
        B=p.prior.catalog(base),R=p.prior.catalog(enhanced),files=protected,
        L0_unchanged=True,Hamilton_unchanged=True,fixed_drafts_only=True,learning_complete_before_future_access=True,
        no_runtime_library_updates=True,scope='New run restricted fixed-library evaluation; no global promotion')
    immutable(target,body);immutable(p.RUN/'Package_Freeze_Receipt.json',dict(sha256=fingerprint(body)))
    return body


def fingerprint_source(code):
    from failure_evo.skill_runtime import sha
    return sha(code)


def verify_package(plan):
    package=p.read(p.RUN/'Package_Freeze.json')
    if package['root_protocol_sha256']!=fingerprint(plan) or fingerprint(package)!=p.read(p.RUN/'Package_Freeze_Receipt.json')['sha256']:
        raise ValueError('PACKAGE_IDENTITY')
    if not package['new_mechanisms']:raise PermissionError('NO_REPEATED_HAMILTON_ONLY_EVALUATION')
    for rel,digest in package['files'].items():
        if p.sha(p.RUN/rel)!=digest:raise ValueError('FROZEN_PACKAGE_DRIFT:'+rel)
    for card in p.base()+p.read(p.RUN/'Enhanced/Cards.json'):
        if p.sha(card['code_path'])!=card['source_sha256']:raise ValueError('FROZEN_MODULE_DRIFT')
    return package


def prepare_candidates():
    plan=p.verify();package=verify_package(plan)
    target=p.RUN/'selection/Public_Candidates.json'
    if target.exists():return dict(status='HOST_PANEL_REVIEW_REQUIRED',count=len(p.read(target)))
    rules=p.read(p.RUN/'Panel_Selection_Rules.json')
    texts=set(p.read(p.RUN/'private/Exposure_Texts.json'));ids=set(p.read(p.RUN/'private/Exposure_Ids.json'))
    masks={data.mask(x) for x in texts};near=data.NearIndex()
    for x in sorted(texts):near.add(x,'old:'+fingerprint(x))
    pool=[];funnel=[]
    # This is the first fresh problem/solution access, gated above.
    for source in rules['sources']:
        path=Path(source['path'])
        if p.sha(path)!=source['sha256']:raise ValueError('SOURCE_POOL_VERSION_DRIFT')
        if path.suffix=='.parquet':
            import pyarrow.parquet as pq
            rows=pq.read_table(path).to_pylist()
        else:rows=[json.loads(x) for x in path.read_text().splitlines()]
        for index,row in enumerate(rows):
            tid=f'math-train-{path.stem}-{index}' if path.suffix=='.parquet' else f'omni-row-{index}'
            text=row['problem'];domain=data.SUBJECTS.get(path.stem) if path.suffix=='.parquet' else data.subject(row)
            reason=None
            if domain is None:reason='OUTSIDE_FIXED_DOMAIN_POOL'
            elif tid in ids or 'hard140-'+tid in ids or data.norm(text) in texts or 'hash:'+fingerprint(text) in ids or 'hash:'+fingerprint(data.norm(text)) in ids:reason='EXPOSED_OR_RESERVED'
            elif data.mask(text) in masks:reason='EXPOSED_MASKED_FAMILY'
            elif re.search(r'(?i)\[asy\]|<img|!\[|\b(diagram|shown below|shown in|pictured|figure|shaded|previous problem|following choices|estimate|approximate|round(?:ing|ed)?|nearest|prove|show that)\b',text):reason='PUBLIC_MATERIAL_OR_SCORING_UNSUPPORTED'
            if reason:funnel.append(dict(task_id=tid,reason=reason));continue
            match=near.match(text)
            if match:funnel.append(dict(task_id=tid,reason='EXPOSED_NEAR_FAMILY',matched=match));continue
            ref=data.reference(row['solution']) if path.suffix=='.parquet' else data.reference('\\boxed{'+row['answer']+'}')
            if not ref:funnel.append(dict(task_id=tid,reason='NO_EXACT_SCALAR_REFERENCE'));continue
            try:
                scalar(ref['canonical_answer'])
                cap=capacity_check(PublicMathTask(tid,text),package['R'])
            except Exception as exc:
                from failure_evo.workflow_protocol_v2 import PreflightRejected
                if not isinstance(exc,(ValueError,PreflightRejected)):raise
                funnel.append(dict(task_id=tid,reason='FORMAT_OR_FROZEN_CAPACITY:'+str(exc)));continue
            meta=dict(task_id=tid,problem=text,domain=domain,dataset_name=source['dataset'],dataset_revision=source['revision'],
                dataset_stratum='MATH' if path.suffix=='.parquet' else 'Omni-MATH',source_path=str(path),
                source_sha256=source['sha256'],row=index,source_collection=row.get('source'),
                dataset_record_id=f'{path.stem}/{index}',problem_text_hash=fingerprint(text),
                family_id='text-family:'+fingerprint(data.mask(text)),parameterized_generation=False,
                lineage_status='ORIGINAL_CONTEST_ITEM_UNCONFIRMED',capacity=cap,
                order_key=fingerprint([rules['seed'],source['revision'],tid]))
            private=dict(task_id=tid,problem_sha256=fingerprint(text),gold_answer=ref['canonical_answer'],
                original_solution=row['solution'],solution_sha256=fingerprint(row['solution']),
                source_sha256=source['sha256'],reference_kind='fixed_dataset_exact_scalar')
            pool.append((meta,private))
    chosen=[];refs={};within=data.NearIndex();seen=set()
    for meta,private in sorted(pool,key=lambda x:x[0]['order_key']):
        if meta['family_id'] in seen or within.match(meta['problem']):
            funnel.append(dict(task_id=meta['task_id'],reason='DUPLICATE_SELECTION_FAMILY'));continue
        if len(chosen)>=rules['max_source_candidates_reviewed']:break
        seen.add(meta['family_id']);within.add(meta['problem'],meta['family_id'])
        chosen.append(meta);refs[meta['task_id']]=private
    immutable(target,chosen);immutable(p.RUN/'selection/private/References.json',refs)
    immutable(p.RUN/'selection/Preselection_Funnel.json',funnel)
    immutable(p.RUN/'selection/Review_Required.json',dict(package_sha256=fingerprint(package),
        candidate_count=len(chosen),path=str(p.RUN/'selection/private/Host_Panel_Review.json'),
        fields=['task_id','decision','reason','material_complete','unique_exact_scalar','reference_consistent',
                'independent_solution','lineage_review','operation_applicability'],
        applicability='Each frozen increment operation_id maps to {status: APPLICABLE|NOT_APPLICABLE|UNCERTAIN, reason}. No candidate execution.',
        allowed_decisions=['include','exclude'],no_model_calls_for_review=True,no_new_budget_permission_needed=True))
    return dict(status='HOST_PANEL_REVIEW_REQUIRED',count=len(chosen))


def freeze_panel():
    plan=p.verify();package=verify_package(plan)
    path=p.RUN/'Panel_Freeze.json'
    if path.exists():return verify_panel(plan)
    candidates=p.read(p.RUN/'selection/Public_Candidates.json');reviews=p.read(p.RUN/'selection/private/Host_Panel_Review.json')
    if len(reviews)!=len(candidates) or {r['task_id'] for r in reviews}!={r['task_id'] for r in candidates}:
        raise ValueError('ONE_EXPLICIT_REVIEW_PER_CANDIDATE')
    review={r['task_id']:r for r in reviews}
    artifacts=p.read(p.RUN/'Acquired_Artifact_Manifest.json')
    mechanism_order=[j['mechanism_id'] for j in p.read(p.RUN/'Selected_Learning_Jobs.json') if j['mechanism_id'] in package['new_mechanisms']]
    bymechanism={a['mechanism_id']:a['card']['primitive_id'] for a in artifacts}
    new_ids={a['card']['primitive_id'] for a in artifacts}
    increment_ids=new_ids|{c['primitive_id'] for c in p.read(p.RUN/'Hamilton/Cards.json')}
    counts={m:0 for m in mechanism_order};counts['control']=0
    selected=[];decisions=[]
    for meta in candidates:
        r=review[meta['task_id']]
        if r['decision']=='exclude':decisions.append(dict(task_id=meta['task_id'],decision='exclude',reason=r['reason']));continue
        if r['decision']!='include' or any(r.get(k) is not True for k in ('material_complete','unique_exact_scalar','reference_consistent')):
            raise ValueError('UNRELIABLE_PANEL_ITEM:'+meta['task_id'])
        if not r.get('independent_solution') or not r.get('lineage_review'):raise ValueError('INDEPENDENT_SCORING_AND_LINEAGE_REVIEW_REQUIRED')
        labels=r['operation_applicability']
        if set(labels)!=increment_ids or any(v['status'] not in {'APPLICABLE','NOT_APPLICABLE','UNCERTAIN'} or not v.get('reason') for v in labels.values()):
            raise ValueError('ALL_INCREMENT_APPLICABILITY_REQUIRED')
        matches=[m for m in mechanism_order if labels[bymechanism[m]]['status']=='APPLICABLE']
        stratum=matches[0] if matches else 'control' if all(v['status']=='NOT_APPLICABLE' for v in labels.values()) else None
        if stratum is None:decisions.append(dict(task_id=meta['task_id'],decision='exclude',reason='NO_UNAMBIGUOUS_NEW_MECHANISM_OR_CONTROL_STRATUM'));continue
        cap=24 if stratum=='control' else 16
        if counts[stratum]>=cap:decisions.append(dict(task_id=meta['task_id'],decision='exclude',reason='PREDECLARED_STRATUM_QUOTA'));continue
        counts[stratum]+=1
        selected.append(dict(meta,primary_stratum=stratum,mechanism_labels=matches,data_role='independent_fixed_library_evaluation'))
    if not selected:raise ValueError('NO_RELIABLE_INDEPENDENT_PANEL')
    if not any(x['primary_stratum']!='control' for x in selected):raise ValueError('NO_RELIABLE_RELATED_NATURAL_TASK')
    refs=p.read(p.RUN/'selection/private/References.json')
    immutable(p.RUN/'Evaluation_Public_Tasks.json',[dict(task_id=x['task_id'],problem=x['problem']) for x in selected])
    immutable(p.RUN/'Evaluation_Metadata.json',[{k:v for k,v in x.items() if k!='problem'} for x in selected])
    immutable(p.RUN/'private/Evaluation_Scoring.json',{x['task_id']:{k:v for k,v in refs[x['task_id']].items() if k!='original_solution'} for x in selected})
    immutable(p.RUN/'private/Evaluation_Labels.json',{x['task_id']:review[x['task_id']] for x in selected})
    immutable(p.RUN/'selection/Final_Selection_Decisions.json',decisions)
    ids=[x['task_id'] for x in selected];schedule=[]
    for repeat in range(2):
        for i,tid in enumerate(ids):
            schedule.append(dict(sequence=len(schedule),task_id=tid,repeat=repeat,
                groups=['B','R'] if (i+repeat)%2==0 else ['R','B']))
    immutable(p.RUN/'Schedule.json',schedule)
    for group in ('B','R'):
        cards=p.base() if group=='B' else p.read(p.RUN/'Enhanced/Cards.json')
        immutable(p.RUN/'permissions'/f'{group}.json',p.prior.permission(cards,ids,2,'fixed_library_evaluation',p.RUN.name))
    files=['Evaluation_Public_Tasks.json','Evaluation_Metadata.json','private/Evaluation_Scoring.json',
           'private/Evaluation_Labels.json','Schedule.json','permissions/B.json','permissions/R.json',
           'selection/Public_Candidates.json','selection/private/Host_Panel_Review.json','selection/Final_Selection_Decisions.json']
    body=dict(root_protocol_sha256=fingerprint(plan),package_sha256=fingerprint(package),files={f:p.sha(p.RUN/f) for f in files},
        counts=counts,tasks=len(ids),repeats=2,episodes=len(ids)*4,actor_cap=len(ids)*16,worker_cap=len(ids)*8,
        host_scores=len(ids)*4,selection_before_any_evaluation_actor=True,
        independent_task_count=len(ids),known_text_family_count=len({x['family_id'] for x in selected}),
        natural_lineage_uncertainty='Recorded per task; unexposed to project is not proof of no model pretraining exposure.')
    immutable(path,body);immutable(p.RUN/'Panel_Freeze_Receipt.json',dict(sha256=fingerprint(body)))
    return body


def verify_panel(plan):
    package=verify_package(plan);panel=p.read(p.RUN/'Panel_Freeze.json')
    if (panel['root_protocol_sha256']!=fingerprint(plan) or panel['package_sha256']!=fingerprint(package)
            or fingerprint(panel)!=p.read(p.RUN/'Panel_Freeze_Receipt.json')['sha256']):
        raise ValueError('PANEL_IDENTITY')
    for rel,digest in panel['files'].items():
        if p.sha(p.RUN/rel)!=digest:raise ValueError('PANEL_DRIFT:'+rel)
    if panel['tasks']>plan['budget']['max_tasks']:raise ValueError('PANEL_BUDGET')
    return panel


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['exposure','candidates','freeze'])
    args=parser.parse_args()
    print(canonical({'exposure':exposure_snapshot,'candidates':prepare_candidates,'freeze':freeze_panel}[args.command]()))
