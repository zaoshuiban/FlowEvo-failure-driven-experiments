"""Bounded natural workload preparation; no model or candidate execution."""
import argparse
import datetime as dt
import json
import re
from pathlib import Path

import prepare_demand_aligned_diagnostic as previous
import natural_failure_data as data
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from run_natural_failure_acquisition import copy_library

REPO = previous.REPO
RUN = REPO / 'runs/board_counting_failure_transfer_20261126'
OUT = REPO / 'reports' / RUN.name
LIVE = RUN / 'real_01'
read, sha = previous.read, previous.sha
SEED = 'board-counting-natural-workload-v1-20261126'
TRAIN_IDS = ['omni-row-1563', 'omni-row-2853', 'omni-row-839', 'omni-row-2250',
             'math-train-counting_and_probability-565', 'omni-row-453', 'omni-row-1292',
             'omni-row-1683', 'omni-row-1804', 'omni-row-2553', 'omni-row-1844', 'omni-row-2312']
DUTIES = ['binary_margin_probability', 'modular_array_constraints', 'connected_shape_orbits',
          'rank_saddle_probability', 'domino_endpoint_paths', 'nonattacking_placements',
          'row_or_column_occupancy', 'nonattacking_placements', 'switch_image_count',
          'mutual_visibility_placements', 'local_pattern_avoidance', 'nonattacking_placements']
BOARD = r'(?i)\b(grid|board|chessboard|checkerboard|array|matrix|matrices|cells?|rows?|columns?|domino(?:es|s)?|knights?|queens?|rooks?|bishops?|tiles?|tilings?)\b'
COUNT = r'(?i)\b(how many|number of|probability|expected|expectation|ways|arrangements|configurations|colorings|colourings)\b'


def initialize():
    if (RUN / 'Initialization.json').exists():
        return read(RUN / 'Initialization.json')
    OUT.mkdir(parents=True, exist_ok=True)
    prior = previous.RUN
    reviews = read(prior / 'selection/private/Demand_Reviews.json')
    substantive = [x for x in reviews if x['demand_level'] == 'PRIMARY_COMPUTATIONAL_DEMAND']
    assert len(substantive) == 53
    records = {x['task_id']: x for x in read(prior / 'selection/Public_Review_Records.json')}
    assert all(t in {x['task_id'] for x in substantive} for t in TRAIN_IDS)
    immutable(RUN / 'Demand_Selection.json', dict(
        original_review_records=144, reused_substantive_records=53, review_ref=str(prior / 'selection/private/Demand_Reviews.json'),
        review_sha256=sha(prior / 'selection/private/Demand_Reviews.json'), reviewer='Codex-assisted research selection, not autonomous Actor selection',
        workload='Exact finite rectangular-board/array configuration counts, or probabilities reducible to those counts.',
        rationale='Repeated geometric nonattacking-placement requirements (3 tasks) and multiple coupled row/column or local-pattern requirements. These are separate duties within one board-counting workload, not 12 instances of one operation. Avoid simultaneously opening modular probability, number theory and polynomial workloads.',
        selection_order='Prior144 review order among complete fixed-size exact-count or count-reducible-probability board tasks compatible with the existing scalar answer protocol. Host mathematical reference review before any C5 outcome.',
        exclusions=['symbolic all-n proof/existence/extremum/reachability instead of a complete count',
                    'source-only Hamilton already in C5', 'non-board circular arrangements/abstract random graphs',
                    'omni-row-673: huge exact answer exceeds existing 256-character scalar submission budget; no budget weakening'],
        train_tasks=[dict(task_id=t, duty=d, original_review_index=next(x['review_index'] for x in substantive if x['task_id']==t)) for t,d in zip(TRAIN_IDS,DUTIES)],
        current_C5_failures='NOT_YET_OBSERVED', no_failure_inferred_from_old_L0=True,
        no_baseline_weakening=True, no_outcome_based_replacement=True, max_new_duties=2,
        source_selection_after_train=['only current C5 complete, reliably scored mathematical failures with a specific computational error',
          'exclude infrastructure/format-only/material uncertainty and already directly executable C5 coverage',
          'cluster by the actual erroneous operation; shared board terminology alone is not shared duty',
          'rank by count of TRAIN tasks requiring that same operation (successes may be adjacent supporting material), then earliest TRAIN order',
          'take at most two distinct duties; first reliable failing task per duty is source; no replacement after Teacher outcomes'],
        if_all_train_pass='NO_CURRENT_GAP_OBSERVED; no Teacher and no future B/R requests',
        validation_rule='After failures are known, freeze each selected duty, raw-input contract requirements, source reference and at most6 independent parameter cases BEFORE its first Teacher request; cases are never chosen from future tasks. First draft plus one real-feedback revision, stop on qualification.',
        no_reopen_1216_754=True, old_skills_unchanged=True))
    train = [dict(records[t], data_role='TRAIN_EXPOSED_DEVELOPMENT', training_duty=d,
                  current_baseline_retest=True, sequence=i) for i,(t,d) in enumerate(zip(TRAIN_IDS,DUTIES))]
    immutable(RUN / 'Train_Records.json', train)
    immutable(RUN / 'Train_Public_Tasks.json', [dict(task_id=x['task_id'], problem=x['problem']) for x in train])
    # This is the already accepted common clarification, with exactly the same five Python modules and guards.
    origin = prior / 'preparation/C5_Clarified_Cards.json'
    cards = copy_library(read(origin), RUN / 'Baseline')
    assert len(cards)==5 and all(sha(c['code_path'])==c['source_sha256'] for c in cards)
    immutable(RUN / 'Baseline/Cards.json', cards)
    immutable(RUN / 'Baseline_Manifest.json', dict(origin=str(origin), origin_sha256=sha(origin),
        cards_sha256=fingerprint(cards), actual_C5=True, old_L0_not_redefined=True,
        inherited_clarification=str(prior/'preparation/Hamilton_Clarification.json'), added_old_three_programs=False,
        no_754_pair_absorption=True, no_online_library_updates=True))
    for name in ['Actor_Call_Example.json', 'Binding_Example.json']:
        immutable(RUN/name, read(previous.PRIOR/name))
    sources = read(prior/'Search_Rules.json')['sources']
    for s in sources: assert sha(s['path'])==s['sha256']
    rules = dict(version='board-natural-selection-v1', seed=SEED, sources=sources,
        created_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        workload='Finite rectangular board/array configuration counting or probability/expectation reducible to finite configuration counts. Labels, adjacency, row/column rules, tile or piece geometry may vary. Not filtered by a future candidate contract.',
        quotas={'related':16,'controls':8}, full_review_caps={'related':96,'controls':24},
        indexing='One lexical pass over pinned public question fields; no answers, candidate outputs, B or R outcomes used for retrieval.',
        related_patterns=[BOARD,COUNT],
        control_rule='Natural counting/probability dataset category, count/probability text, no board lexical match; ordinary neighboring combinatorial workload controls, not a claim of non-applicability to an as-yet unlearned function.',
        order='SHA256(seed,stratum,revision,task_id); take first qualifying records in that order. No cap transfer, search expansion or generated fillers.',
        exclusions=['all inherited exposed/reserved IDs and texts','all prior160 preparation candidates and prior80 future records',
                    'all144 demand-review records including these12 TRAIN records','exact or numeric-masked rewrite family',
                    'concrete near-text original-item rewrite/translation','incomplete question/diagram/options',
                    'non-scalar/multiple-answer/unreliable reference under existing scorer'],
        same_operation_is_not_a_duplicate=True, no_candidate_applicability_filter=True,
        diagram_policy='A self-contained vector/Asymptote statement may be retained if all determining information is present in text/code; no missing image inferred.',
        future_material_in_teacher=False, freeze_before_C5_training=True,
        insufficient_pool='Freeze actual smaller panel; zero related means no control-only future evaluation.',
        independence='Project-unexposed natural dataset records; original contest lineage is checked where available and uncertainty preserved. Different IDs alone do not establish independent originals. No generated/parameterized records.')
    immutable(RUN/'Future_Search_Rules.json', rules)
    immutable(RUN/'Search_Freeze_Receipt.json',dict(rules_sha256=fingerprint(rules),before_retrieval=True,models=0,workers=0))
    protected = {str((prior/rel).relative_to(REPO)):sha(prior/rel) for rel in
                 ['Freeze.json','Freeze_Receipt.json','Completion.json','preparation/C5_Clarified_Cards.json','preparation/Hamilton_Clarification.json',
                  'selection/Public_Review_Records.json','selection/private/Demand_Reviews.json'] if (prior/rel).exists()}
    immutable(RUN/'Preservation.json',protected)
    immutable(RUN/'Initialization.json',dict(run_id=RUN.name,created_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        train_tasks=12,max_new_duties=2,max_teacher=4,future_target=24,new_model_requests=0,new_workers=0,
        current_status='ZERO_API_PREPARATION',paid_authorization='NOT_PRESENT_FOR_THIS_NEW_RUN'))
    return read(RUN/'Initialization.json')


def exposure():
    prior = previous.PRIOR
    seen = set(read(prior/'private/Exposure_Texts.json'))
    ids = set(read(prior/'private/Exposure_Ids.json'))
    refs = [prior/'private/Exposure_Texts.json',prior/'private/Exposure_Ids.json',
            prior/'selection/Public_Candidates.json',prior/'Future_Public_Tasks.json',
            previous.RUN/'selection/Public_Review_Records.json']
    for f in refs[2:]:data.walk(read(f),seen,ids)
    immutable(RUN/'private/Exposure_Texts.json',sorted(seen))
    immutable(RUN/'private/Exposure_Ids.json',sorted(ids))
    immutable(RUN/'Exposure_Manifest.json',dict(files=[dict(path=str(f),sha256=sha(f)) for f in refs],
        text_count=len(seen),id_count=len(ids),incremental_only=True,old_sealed_material_not_reassigned=True))
    return seen,ids


def screen():
    initialize()
    target=RUN/'selection/Public_Candidates.json'
    if target.exists():return read(RUN/'selection/Screening_Summary.json')
    rules=read(RUN/'Future_Search_Rules.json')
    assert fingerprint(rules)==read(RUN/'Search_Freeze_Receipt.json')['rules_sha256']
    seen,ids=exposure();masks={data.mask(t) for t in seen};near=data.NearIndex()
    for text in sorted(seen):near.add(text,'prior:'+fingerprint(text))
    pools={'related':[],'controls':[]};exclusions=[];indexed=0
    for src,i,tid,text,meta in previous.public_rows(rules['sources']):
        indexed+=1
        board=bool(re.search(BOARD,text));count=bool(re.search(COUNT,text))
        cp=(Path(src['path']).stem=='counting_and_probability' or 'combinatorics' in str(meta).lower() or 'probability' in str(meta).lower())
        stratum='related' if board and count else 'controls' if cp and count and not board else None
        if stratum is None:continue
        norm=data.norm(text);reason=None
        if tid in ids or 'hard140-'+tid in ids or norm in seen or 'hash:'+fingerprint(text) in ids or 'hash:'+fingerprint(norm) in ids:
            reason='EXPOSED_OR_RESERVED_ID_TEXT'
        elif data.mask(text) in masks:reason='EXPOSED_NUMERIC_MASK_REWRITE'
        else:
            hit=near.match(text)
            if hit:reason='EXPOSED_NEAR_TEXT_REQUIRES_CONSERVATIVE_EXCLUSION:'+hit
        if reason:exclusions.append(dict(task_id=tid,reason=reason));continue
        pools[stratum].append(dict(task_id=tid,problem=text,problem_sha256=fingerprint(text),dataset=src['dataset'],
            revision=src['revision'],source_path=src['path'],source_sha256=src['sha256'],row_index=i,original_metadata=meta,
            family_id='text-family:'+fingerprint(data.mask(text)),review_stratum=stratum,
            order_key=fingerprint([SEED,stratum,src['revision'],tid]),natural=True,generated=False,
            exposure_status='NO_PROJECT_EXPOSURE_MATCH_IN_FROZEN_INCREMENTAL_INDEX',
            original_lineage_status='METADATA_AVAILABLE; ORIGINAL_CONTEST_ITEM_NOT_YET_VERIFIED'))
    chosen=[];current=data.NearIndex();used=set()
    for stratum in ('related','controls'):
        count=0
        for item in sorted(pools[stratum],key=lambda t:t['order_key']):
            hit=current.match(item['problem'])
            if item['family_id'] in used or hit:
                exclusions.append(dict(task_id=item['task_id'],reason='WITHIN_NEW_POOL_REWRITE',match=hit));continue
            if count>=rules['full_review_caps'][stratum]:break
            count+=1;item['review_rank']=count;chosen.append(item);used.add(item['family_id']);current.add(item['problem'],item['task_id'])
    immutable(target,chosen)
    immutable(RUN/'selection/Exclusions.json',exclusions)
    result=dict(indexed_public_records=indexed,eligible_lexical={k:len(v) for k,v in pools.items()},
                exported_full_review_records={s:sum(x['review_stratum']==s for x in chosen) for s in pools},
                answers_used_for_retrieval=False,model_calls=0,candidate_runs=0)
    immutable(RUN/'selection/Screening_Summary.json',result)
    return result


def originals(records):
    """Private host reference access only for the bounded named records."""
    import pyarrow.parquet as pq
    result={};by_path={}
    for x in records:by_path.setdefault(x['source_path'],[]).append(x)
    for path,items in by_path.items():
        assert sha(path)==items[0]['source_sha256']
        wanted={x['row_index']:x for x in items}
        if Path(path).suffix=='.parquet':
            table=pq.read_table(path)
            rows=((i,table.slice(i,1).to_pylist()[0]) for i in wanted)
        else:
            rows=((i,json.loads(line)) for i,line in enumerate(Path(path).open()) if i in wanted)
        for i,row in rows:
            assert row['problem']==wanted[i]['problem']
            result[wanted[i]['task_id']]=row
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','screen'])
    args=parser.parse_args();print(canonical(initialize() if args.command=='prepare' else screen()))
