"""Bounded natural opportunity preparation for the unchanged admitted program.

This module has no model sender and never executes the candidate for selection.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / 'FlowEvo/src'), str(REPO / 'runs/taco_function_acquisition_20261120/preparation/python_deps')]
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
import natural_failure_data as data

RUN = REPO / 'runs/nonattacking_natural_transfer_v1_20261127'
OUT = REPO / 'reports' / RUN.name
ADMISSION = REPO / 'runs/nonattacking_admission_v2_20261127'
SEED = 'nonattacking-natural-opportunities-v1-20261127'
PIECES = r'(?i)\b(knights?|quaggas?|leapers?|non[ -]?attacking|rooks?|queens?|bishops?|kings?|chess(?:board)?|checkerboard)\b'
SPACE = r'(?i)\b(boards?|grids?|cells?|squares?|rectangular|rectangle|rows?|columns?|lattice)\b'
OPERATION = r'(?i)\b(place[ds]?|placing|placements?|occupied|occupy|attacks?|adjacent|neighbors?|neighbours?|independent|counters?|pieces?|chips?|checkers?|tokens?)\b'
COUNT = r'(?i)\b(how many|number of|ways|probability|expected|expectation|count|arrangements?|configurations?)\b'


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def initialize():
    target = RUN / 'Search_Rules.json'
    if target.exists():
        return verify_search()
    OUT.mkdir(parents=True, exist_ok=True)
    sources = read(REPO / 'runs/artifact_transfer_v2_20261121/Rules_Freeze.json')['data_sources']
    for source in sources:
        assert sha(source['path']) == source['sha256']
    selected = read(ADMISSION / 'real_01/Selected_Draft_Manifest.json')
    artifact = read(ADMISSION / 'real_01/Artifact_Freeze.json')
    assert fingerprint(artifact) == read(ADMISSION / 'real_01/Artifact_Freeze_Receipt.json')['artifact_freeze_sha256']
    for path, digest in artifact['files'].items():
        assert sha(path) == digest, path
    assert selected['stage'] == 'IMPLEMENT'
    assert selected['identity']['source_sha256'] == '238d1871e7ef4d67cec73b9a705a35906182f414112a0b0d8e8184135b32b196'
    rules = dict(version='nonattacking-natural-selection-v1', run_id=RUN.name,
        frozen_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(), seed=SEED,
        sources=sources, public_index_only=True, candidate_execution_for_selection=False,
        retrieval=dict(tier0=PIECES, tier1=[SPACE, OPERATION, COUNT],
                       controls='counting/probability metadata plus COUNT, neither opportunity pattern'),
        review_caps=dict(opportunity=108, unrelated=12), max_full_review=120,
        order='Opportunity first: tier0 before tier1, then SHA256 canonical [seed, revision, task_id]. Unrelated controls last by same hash. No cap transfer or search expansion.',
        exposure='Recorded Actor/Teacher input, human full review, scored development and reserved identities excluded. Metadata/text index scans alone are not exposure. Inherited ambiguous records retained as audit flags, not silently asserted to be model exposure.',
        deduplication='Exact normalized and numeric-masked text; near similarity is a manual same-original flag, not automatic mechanism exclusion. Known translations/rewrites excluded; original lineage uncertainty recorded.',
        semantics='Static source and contract, full public problem; no B/R or candidate computation to choose tasks. Necessary nontrivial subcounts may be PRIMARY_APPLICABLE even with Actor postprocessing.',
        classification=['PRIMARY_APPLICABLE','BOUNDARY','UNRELATED','AUXILIARY_APPLICABLE','UNCERTAIN'],
        scoring='Reliable existing scalar final-answer protocol; full public material and independent reference required before inclusion.',
        quotas=dict(primary=24,boundary=12,unrelated=12), controls_rule='Each min(12, ceil(m/2), available); never drop primary to fill ratios.',
        zero_primary='NO_PRIMARY_NATURAL_OPPORTUNITY; no paid control-only run',
        small_primary='1..7: natural case validation, not stable effects; >=8: small conditional transfer diagnostic',
        evaluation=dict(groups=['B','R'],repeats=2,actor_rounds=4,tool_window=[0,1],
                        tools_per_episode=2,new_skill_dispatch_cap_per_task=4,
                        balanced_group_order='B,R if (task_index+repeat)%2==0 else R,B',
                        teacher_calls=0,preparation_worker_cap=2),
        new_model_calls=0, candidate_source_sha256=selected['identity']['source_sha256'])
    immutable(target,rules)
    immutable(RUN / 'Search_Freeze_Receipt.json',dict(search_rules_sha256=fingerprint(rules),file_sha256=sha(target),before_new_record_review=True,models=0,workers=0))
    immutable(RUN / 'Baseline/Cards.json',read(ADMISSION/'Baseline/Cards.json'))
    immutable(RUN / 'Increment/Cards.json',[selected['card']])
    immutable(RUN / 'Resource_Config.json',read(ADMISSION/'Resource_Config.json'))
    protected = {str(ADMISSION/'real_01'/name):sha(ADMISSION/'real_01'/name) for name in
                 ['Selected_Draft_Manifest.json','Artifact_Freeze.json','Artifact_Freeze_Receipt.json','Completion.json']}
    protected.update(artifact['files'])
    for card in read(RUN/'Baseline/Cards.json'):
        assert sha(card['code_path'])==card['source_sha256']
        protected[card['code_path']]=card['source_sha256']
    immutable(RUN/'Artifact_And_C5_Freeze.json',dict(selected_identity=selected['identity'],
        source_admission_run=ADMISSION.name,files=protected,
        B_cards_sha256=sha(RUN/'Baseline/Cards.json'),R_increment_cards_sha256=sha(RUN/'Increment/Cards.json'),
        new_global_activation=False,scope_permission='NOT_ISSUED_BEFORE_PANEL_FREEZE',
        artifact_scope='One admitted IMPLEMENT; unchanged code, adapter, contract, catalog; no REVISE/count_shapes',
        baseline='Same actual C5 snapshot as admission; no later additions'))
    return verify_search()


def verify_search():
    rules=read(RUN/'Search_Rules.json')
    assert fingerprint(rules)==read(RUN/'Search_Freeze_Receipt.json')['search_rules_sha256']
    for path,digest in read(RUN/'Artifact_And_C5_Freeze.json')['files'].items():
        assert sha(path)==digest,path
    return dict(status='PASS',run_id=RUN.name,search_rules_sha256=fingerprint(rules),model_calls=0,workers=0)


def public_rows(sources):
    import pyarrow.parquet as pq
    for source in sources:
        path=Path(source['path']);assert sha(path)==source['sha256']
        if path.suffix=='.parquet':
            fields=pq.read_schema(path).names
            fields=[k for k in ('problem','type','level','source') if k in fields]
            rows=enumerate(pq.read_table(path,columns=fields).to_pylist())
        else:
            rows=((i,json.loads(line)) for i,line in enumerate(path.open()))
        for i,row in rows:
            tid=f'math-train-{path.stem}-{i}' if path.suffix=='.parquet' else f'omni-row-{i}'
            yield source,i,tid,row['problem'],{k:row[k] for k in ('type','level','source','domain','difficulty','id') if k in row}


def screen():
    verify_search()
    target=RUN/'selection/Public_Candidates.json'
    if target.exists():return read(RUN/'selection/Screening_Summary.json')
    rules=read(RUN/'Search_Rules.json')
    audit=read(RUN/'Exposure_Audit.json')
    texts={data.norm(t) for t in read(RUN/'private/Exposure_Texts.json')}
    ids=set(read(RUN/'private/Exposure_Ids.json'))
    masks={data.mask(t) for t in texts};near=data.NearIndex()
    for t in sorted(texts):near.add(t,fingerprint(t))
    pools=dict(opportunity=[],unrelated=[]);index=[];exclusions=[];scanned=0
    for src,i,tid,text,meta in public_rows(rules['sources']):
        scanned+=1
        tier=0 if re.search(PIECES,text) else 1 if all(re.search(x,text) for x in (SPACE,OPERATION,COUNT)) else None
        cp=Path(src['path']).stem=='counting_and_probability' or any(x in str(meta).lower() for x in ('combinatorics','probability'))
        kind='opportunity' if tier is not None else 'unrelated' if cp and re.search(COUNT,text) else None
        if kind is None:continue
        reason=None
        if tid in ids or 'hard140-'+tid in ids or data.norm(text) in texts or any('hash:'+fingerprint(t) in ids for t in (text,data.norm(text))):
            reason='CONFIRMED_EXPOSURE_OR_RESERVED_ID_TEXT'
        elif data.mask(text) in masks:reason='CONFIRMED_EXPOSED_NUMERIC_MASK_REWRITE'
        index.append(dict(task_id=tid,kind=kind,tier=tier,problem_sha256=fingerprint(text),excluded_reason=reason,
                          projection='PUBLIC_TEXT_LEXICAL_INDEX_ONLY_NOT_FULL_REVIEW'))
        if reason:
            exclusions.append(dict(task_id=tid,reason=reason));continue
        item=dict(task_id=tid,problem=text,problem_sha256=fingerprint(text),problem_utf8_sha256=hashlib.sha256(text.encode()).hexdigest(),
                  dataset=src['dataset'],revision=src['revision'],source_path=src['path'],source_sha256=src['sha256'],
                  row_index=i,original_metadata=meta,family_id='text-family:'+fingerprint(data.mask(text)),
                  review_kind=kind,tier=tier,order_key=fingerprint([SEED,src['revision'],tid]),
                  natural=True,generated=False,near_exposure_flag=near.match(text),
                  exposure_status='NO_CONFIRMED_EXPOSURE_OR_RESERVATION_MATCH',
                  original_lineage_status='DATASET_RECORD; CONTEST_ITEM_LINEAGE_REQUIRES_REVIEW')
        pools[kind].append(item)
    chosen=[];families=set();within=data.NearIndex()
    for kind in ('opportunity','unrelated'):
        count=0
        for item in sorted(pools[kind],key=lambda x:(x['tier'] if x['tier'] is not None else 2,x['order_key'])):
            if count>=rules['review_caps'][kind]:break
            if item['family_id'] in families:
                exclusions.append(dict(task_id=item['task_id'],reason='WITHIN_NEW_REVIEW_EXACT_PARAMETER_FAMILY'));continue
            count+=1
            item['kind_review_rank']=count;item['review_rank']=len(chosen)+1
            item['within_review_near_flag']=within.match(item['problem'])
            chosen.append(item);families.add(item['family_id']);within.add(item['problem'],item['task_id'])
    assert len(chosen)<=120
    immutable(target,chosen)
    immutable(RUN/'selection/Public_Lexical_Index.json',index)
    immutable(RUN/'selection/Automatic_Exclusions.json',exclusions)
    summary=dict(indexed_public_records=scanned,lexical_hits=len(index),eligible_lexical={k:len(v) for k,v in pools.items()},
                 exported_full_review_records=len(chosen),counts={k:sum(x['review_kind']==k for x in chosen) for k in pools},
                 search_rules_sha256=fingerprint(rules),exposure_audit_sha256=fingerprint(audit),
                 answers_used_for_retrieval=False,candidate_executed_for_selection=False,models=0,workers=0)
    immutable(RUN/'selection/Screening_Summary.json',summary)
    return summary


def close_no_go():
    """Close only the prespecified m=0 branch; never launch a control-only panel."""
    from collections import Counter
    verify_search()
    target=RUN/'Natural_Transfer_Result.json'
    if target.exists():return read(target)
    candidates=read(RUN/'selection/Public_Candidates.json')
    reviews=[]
    for part in (1,2,3):
        value=read(RUN/'private'/f'Review_Part_{part}.json')
        reviews.extend(value if isinstance(value,list) else value.get('records',value.get('rows',[])))
    reviews.sort(key=lambda x:x['review_rank'])
    assert len(reviews)==len(candidates)<=120
    assert [(x['review_rank'],x['task_id']) for x in reviews]==[(x['review_rank'],x['task_id']) for x in candidates]
    for review,item in zip(reviews,candidates):
        for key in ('problem_sha256','reviewed_public_problem_sha256','problem_utf8_sha256'):
            if key in review:
                assert review[key]==item['problem_utf8_sha256' if key=='problem_utf8_sha256' else 'problem_sha256']
    counts=dict(Counter(x['label'] for x in reviews))
    assert counts.get('PRIMARY_APPLICABLE',0)==0,'NONEMPTY_PRIMARY_REQUIRES_ORDINARY_PANEL_PREPARATION'
    ambiguous=next(x for x in reviews if x['task_id']=='omni-row-2557')
    assert ambiguous['scoring_status']=='REFERENCE_REQUIRES_UNSTATED_INDEPENDENCE'
    assert ambiguous['private_reference']['independent_model_probability']=='209/256'
    assert ambiguous['private_reference']['countermodel_probability']=='1/2'
    immutable(RUN/'private/Applicability_And_Reference_Audit.json',dict(
        rows=reviews,reference_records_actually_checked=3,
        candidate_computation_used_for_selection=False,candidate_defined_gold=False,
        unselected_references_not_all_verified=True,
        review_role='HOST_NATURAL_OPPORTUNITY_PREPARATION; NOT_ACTOR_EVALUATION'))
    immutable(RUN/'Reviewed_Public_Tasks.json',[dict(task_id=x['task_id'],problem=x['problem'],
        role='HOST_REVIEWED_PREPARATION_NOT_FORMAL_EVALUATION',review_rank=x['review_rank']) for x in candidates])
    immutable(RUN/'Natural_Task_Manifest.json',[])
    immutable(RUN/'Evaluation_Public_Tasks.json',[])
    immutable(RUN/'private/Evaluation_Scoring.json',{})
    immutable(RUN/'Schedule.json',[])
    immutable(RUN/'Evaluation_Scope_Manifest.json',dict(status='NOT_ISSUED_NO_ELIGIBLE_PRIMARY',
        run_id=RUN.name,task_ids=[],global_activation=False,
        old_training_permission_not_reused=True,reason='m=0; do not authorize or execute a substitute control-only panel',
        selected_artifact_source_sha256=read(RUN/'Artifact_And_C5_Freeze.json')['selected_identity']['source_sha256']))
    history=[]
    for run in ('board_counting_failure_transfer_20261126','nonattacking_delivery_v1_20261126',
                'nonattacking_archive_validation_v1_20261126','nonattacking_admission_v2_20261127'):
        f=REPO/'runs'/run/'real_01/Completion.json';old=read(f)
        history.append(dict(run_id=run,completion_ref=str(f),sha256=sha(f),status=old['status'],
                            budget=old['budget']))
    immutable(RUN/'Budget_Plan.json',dict(
        status='NO_PAID_PANEL_NO_AUTHORIZATION_REQUEST',currency='USD',actor_request_cap=0,
        teacher_request_cap=0,other_model_request_cap=0,formal_worker_cap=0,
        preparation_worker_cap=2,actual_preparation_workers=0,actual_model_requests=0,
        new_cost_cap_microusd=0,actual_supplier_model_cost_microusd=0,
        inherited_balance=0,unknown_old_reserves_released=0,
        no_supplier_quote_needed_for_zero_send_branch=True,
        historical_components=history,
        historical_scope='These four stages support the artifact; includes original whole12-task training run and unused/failed attempts. Not a complete from-zero C5 or research cost. Unknown reserve is not actual settled spend.',
        worker_cost='No new Worker. Local indexing/host review consumed unpriced local resources and research time.',
        amortization='NOT_ESTIMATED; no new-task reuse observations'))
    static=read(RUN/'preparation/Static_Preflight.json')
    assert static['models']==static['workers']==0
    assert static['actual_new_entry_bytes']==2145
    accepted=dict(status='PASS_APPLICABLE_ZERO_MODEL_PREPARATION_CHECKS',
        frozen_artifact_identity=True,C5_identity=True,selected_IMPLEMENT_only=True,
        per_entry4096_total32768_preserved=True,
        static_old_fixture_wire_refs=static['preview_refs'],
        completed_reviews=len(reviews),review_cap=120,unique_review_ids=len({x['task_id'] for x in reviews}),
        no_candidate_selection_execution=True,no_candidate_output_as_gold=True,
        exact_search_rules_verified=True,no_search_expansion=True,
        new_permission_and_dispatch='NOT_EXECUTED: no nonempty evaluation scope',
        actual_new_task_wire_checks='NOT_APPLICABLE: empty formal panel',
        supplier_budget_and_authorization='NOT_APPLICABLE: zero formal requests',
        new_models=0,new_workers=0,old_admission_evidence_referenced_not_replayed=True)
    immutable(RUN/'Zero_Model_Acceptance.json',accepted)
    result=dict(run_id=RUN.name,status='NO_PRIMARY_NATURAL_OPPORTUNITY',
        phase='BOUNDED_NATURAL_OPPORTUNITY_PREPARATION_CLOSED',
        search=read(RUN/'selection/Screening_Summary.json'),review_counts=counts,
        primary_qualified=0,conditional_semantic_opportunity_with_missing_premise=1,
        legal_light_auxiliary_opportunities=2,formal_tasks=0,formal_families=0,
        full_original_contest_lineages_confirmed=0,reviewed_distinct_text_families=len({x['family_id'] for x in candidates}),
        actor_requests=0,teacher_requests=0,other_model_requests=0,worker_calls=0,
        formal_episodes=0,host_formal_scores=0,actual_program_executions=0,
        program_correctness_on_new_tasks='NOT_MEASURED',
        autonomous_call_rate='NOT_ESTIMABLE_NOT_RUN',
        complete_task_B_R_effect='NOT_ESTIMABLE_NOT_RUN',
        execution_efficiency='NOT_ESTIMABLE_NOT_RUN',
        new_supplier_cost_usd=0,
        controls_only_evaluation_started=False,new_evaluation_permission_issued=False,
        global_activation=False,qualified_artifact_retained=True,
        private_reference_inputs_sent_to_actor=False,
        core_reason='No reviewed record simultaneously provides substantive frozen-operation work, sufficient public conditions and a trustworthy full scalar scoring target. One conditional main opportunity fails missing-independence audit; two legal auxiliary opportunities are very small.',
        interpretation='This is a finite opportunity/scoring preparation outcome, not Actor zero-call failure or a measured lack of skill transfer.',
        next_action='End this search. Keep the admitted skill; future work should consider other independently selected demand gaps, not expand parameter variants or randomly enlarge this same panel.')
    immutable(target,result)
    immutable(RUN/'Completion.json',dict(status=result['status'],models=0,workers=0,
        all_bounded_review_records_processed=True,formal_evaluation='NOT_STARTED_BY_PRESPECIFIED_M_ZERO_RULE',
        request_for_paid_authorization=False,old_results_unchanged=True))
    return result


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['initialize','verify','screen','close-no-go'])
    args=parser.parse_args()
    print(canonical({'initialize':initialize,'verify':verify_search,'screen':screen,'close-no-go':close_no_go}[args.phase]()))
