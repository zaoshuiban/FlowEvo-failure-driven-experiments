"""Pre-acquisition natural distribution sampling; no tool-applicability filter."""
import re
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
import prepare_training_demand_transfer as p
import multimechanism_panel as old
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_bounded_protocol import capacity_check
from code_math.no_gold import PublicMathTask

data=old.data

def prepare_candidates():
    p.verify_initial()
    target=p.RUN/'selection/Public_Candidates.json'
    if target.exists():return dict(candidate_count=len(p.read(target)),status='HOST_REFERENCE_REVIEW')
    with patch.object(old,'p',SimpleNamespace(REPO=p.REPO,RUN=p.RUN,read=p.read,sha=p.sha,
                                            prior=SimpleNamespace(RUN=p.ORIGINAL))):
        old.exposure_snapshot()
    texts=set(p.read(p.RUN/'private/Exposure_Texts.json'));ids=set(p.read(p.RUN/'private/Exposure_Ids.json'))
    masks={data.mask(s) for s in texts};near=data.NearIndex()
    for t in sorted(texts):near.add(t,fingerprint(t))
    rules=p.read(p.RUN/'Future_Distribution_Rules.json')
    import pyarrow.parquet as pq
    candidates=[];references={};funnel=[]
    for source in rules['sources']:
        path=Path(source['path']);assert p.sha(path)==source['sha256']
        rows=pq.read_table(path).to_pylist()
        order=sorted(range(len(rows)),key=lambda i:fingerprint([rules['seed'],source['revision'],f'math-train-{path.stem}-{i}']))
        count=0
        for index in order:
            if count>=rules['review_caps'][source['subject']]:break
            row=rows[index];tid=f'math-train-{path.stem}-{index}';text=row['problem'];reason=None
            if tid in ids or 'hard140-'+tid in ids or data.norm(text) in texts or 'hash:'+fingerprint(text) in ids:
                reason='EXPOSED_OR_RESERVED'
            elif data.mask(text) in masks:reason='EXACT_EXPOSED_PARAMETER_REWRITE'
            elif re.search(r'(?i)\[asy\]|<img|!\[|\b(diagram|pictured|shown below|figure shown|prove|show that|nearest|approximate|rounded|rounding)\b',text):
                reason='MATERIAL_OR_SCALAR_UNSUPPORTED'
            ref=data.reference(row['solution']) if not reason else None
            if not reason and not ref:reason='NO_RELIABLE_EXACT_SCALAR_REFERENCE'
            if reason:funnel.append(dict(task_id=tid,reason=reason));continue
            count+=1
            # A near hit is an audit flag, NOT an automatic mechanism exclusion.
            hit=near.match(text)
            cap=capacity_check(PublicMathTask(tid,text),p.catalog(p.base()))
            meta=dict(task_id=tid,problem=text,problem_sha256=fingerprint(text),subject=source['subject'],
                dataset=source['dataset'],dataset_revision=source['revision'],source_path=str(path),source_sha256=source['sha256'],
                original_dataset_row=index,original_contest_id=row.get('source'),family_id='text-family:'+fingerprint(data.mask(text)),
                lineage_status='NATURAL_DATASET_RECORD; ORIGINAL_CONTEST_LINEAGE_NOT_FULLY_RECOVERED',
                known_rewrite_excluded=True,exposure_status='NO_MATCH_IN_FIXED_EXPOSURE_INVENTORY',
                natural=True,generated=False,tool_applicability_used_for_selection=False,
                near_text_review=hit,near_text_if_any=next((t for t in texts if fingerprint(t)==hit),None),
                order_key=fingerprint([rules['seed'],source['revision'],tid]),subject_review_rank=count,
                maximum_package_input_upper=cap['full_schedule_input_proxy_upper']+4*2049+1024)
            candidates.append(meta)
            references[tid]=dict(task_id=tid,gold_answer=ref['canonical_answer'],solution=row['solution'],
                solution_sha256=fingerprint(row['solution']),reference_kind='PINNED_DATASET_PLUS_HOST_MATH_REVIEW')
    immutable(target,candidates);immutable(p.RUN/'selection/private/References.json',references)
    immutable(p.RUN/'selection/Automatic_Exclusions.json',funnel)
    immutable(p.RUN/'selection/Review_Rules.json',dict(
        review_in_fixed_subject_order=True,stop_at_quota=True,acceptance='complete public question, trustworthy exact scalar answer, no known same-item derivative, fixed capacity',
        no_candidate_calls_or_baseline_solving=True,applicability_not_collected_or_used=True,
        near_hits_require_same_item_evidence_not_mechanism_similarity=True,
        required_fields=['task_id','include','reason','independent_check','lineage_review']))
    return dict(candidate_count=len(candidates),automatic_exclusions=len(funnel),model_calls=0,workers=0)

def freeze_panel():
    if (p.RUN/'Panel_Freeze.json').exists():return p.read(p.RUN/'Panel_Freeze.json')
    rules=p.read(p.RUN/'Future_Distribution_Rules.json');allrows=p.read(p.RUN/'selection/Public_Candidates.json')
    reviews={x['task_id']:x for x in p.read(p.RUN/'selection/private/Host_Reviews.json')}
    references=p.read(p.RUN/'selection/private/References.json')
    tasks=[];used=set();counts={s:0 for s in rules['quotas']};dispositions=[]
    for row in allrows:
        subject=row['subject'];tid=row['task_id']
        if counts[subject]>=rules['quotas'][subject]:
            dispositions.append(dict(task_id=tid,status='NOT_REVIEWED_QUOTA_FILLED'));continue
        if tid not in reviews:raise ValueError('REVIEW_REQUIRED_IN_ORDER:'+tid)
        review=reviews[tid]
        if not all(review.get(k) for k in ('reason','independent_check','lineage_review')):raise ValueError('INCOMPLETE_REFERENCE_REVIEW')
        if not review['include']:
            dispositions.append(dict(task_id=tid,status='EXCLUDED_BY_PRESPECIFIED_RULE',reason=review['reason']));continue
        if row['family_id'] in used:raise ValueError('DUPLICATE_PANEL_FAMILY')
        # Initial screening considered4 entries; existing8-tool limit permits
        # only3 increments. Retain a one-byte conservative padding difference.
        final_upper=row['maximum_package_input_upper']-2048
        if final_upper>32768:raise ValueError('PUBLIC_CAPACITY_EXCEEDED')
        row=dict(row,final_maximum_package_input_upper=final_upper)
        used.add(row['family_id']);counts[subject]+=1;tasks.append(row)
        dispositions.append(dict(task_id=tid,status='FROZEN_INCLUDED'))
    # Interleave by hash, independent of subject, correct answer, and future package.
    tasks.sort(key=lambda t:t['order_key'])
    immutable(p.RUN/'Future_Public_Tasks.json',[dict(task_id=t['task_id'],problem=t['problem']) for t in tasks])
    immutable(p.RUN/'Future_Metadata.json',tasks)
    immutable(p.RUN/'private/Future_Scoring.json',{t['task_id']:references[t['task_id']] for t in tasks})
    immutable(p.RUN/'selection/Final_Dispositions.json',dispositions)
    schedule=[dict(sequence=2*i+j,task_id=t['task_id'],group=g,repeat=0,
                   episode_id=f'{p.RUN.name}/{t["task_id"]}/r0/{g}')
              for i,t in enumerate(tasks) for j,g in enumerate(('B','R') if i%2==0 else ('R','B'))]
    immutable(p.RUN/'Schedule.json',schedule)
    body=dict(tasks=len(tasks),subjects=counts,known_text_families=len(used),natural_records=len(tasks),
        fully_confirmed_original_contest_families=0,original_lineage_uncertainty_disclosed=True,
        human_reviewed=sum(d['status']!='NOT_REVIEWED_QUOTA_FILLED' for d in dispositions),
        no_learning_or_actor_requests_before_freeze=True,no_applicability_enrichment=True,
        files={name:p.sha(p.RUN/name) for name in ('Future_Public_Tasks.json','Future_Metadata.json','private/Future_Scoring.json',
            'Schedule.json','Future_Distribution_Rules.json','selection/private/Host_Reviews.json','selection/Final_Dispositions.json')})
    immutable(p.RUN/'Panel_Freeze.json',body)
    return body
