"""Bounded, zero-API preparation. No solver, candidate execution or model sender.

Search rules are persisted before retrieval. Lexical indexing inspects only public
problem fields; no more than 160 full records are exported for host review.
"""
import argparse
import datetime as dt
import hashlib
import json
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / 'FlowEvo/src'), str(REPO / 'scripts')]
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
import natural_failure_data as data

RUN = REPO / 'runs/demand_aligned_reuse_diagnostic_20261126'
OUT = REPO / 'reports' / RUN.name
PRIOR = REPO / 'runs/natural_training_demand_transfer_20261125'
VERSION = 'demand-aligned-preparation-v1'
SEED = 'demand-aligned-natural-development-20261126-v1'


def read(path):
    return json.loads(Path(path).read_text())


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


PATTERNS = {
    'modular_sum': {
        'sampling': r'(?i)\b(random|uniform|probability|expected|expectation|dice|die|roll|chosen|choose|selected)\b',
        'residue': r'(?i)\b(remainder|modulo|divisible|divisibility|even|odd|multiple|last digit|units digit)\b',
    },
    'integer_grid': {
        'array': r'(?i)\b(grid|matrix|matrices|array|square|rows?|columns?|cells?|table)\b',
        'constraint': r'(?i)\b(sum|sums|integer|integers|numbers?|entries|entry|fill|filled|filling|place|placed)\b',
    },
}


def initialize():
    target = RUN / 'Search_Rules.json'
    if target.exists():
        return verify()
    OUT.mkdir(parents=True, exist_ok=True)
    closure = read(PRIOR / 'postrun/Closure.json')
    assert closure['status'] == 'CLOSED_COMPLETE'
    protected = dict(closure['files'])
    for rel, digest in protected.items():
        assert sha(REPO / rel) == digest, rel
    required = ['Freeze.json', 'Freeze_Receipt.json', 'Package_Freeze.json',
                'Qualified_Draft_Manifest.json', 'Training_Demand_Table.json',
                'Inventory_Event_Index.json', 'Future_Public_Tasks.json',
                'Actor_Call_Example.json', 'Baseline/Cards.json', 'Increment/Cards.json',
                'postrun/Posthoc_Opportunity_Review.json', 'postrun/Semantic_Review.json',
                'postrun/Execution_Audit.json', 'postrun/Resource_Accounting.json']
    for rel in required:
        protected[str((PRIOR / rel).relative_to(REPO))] = sha(PRIOR / rel)
    cards = read(PRIOR / 'Baseline/Cards.json') + read(PRIOR / 'Increment/Cards.json')
    for card in cards:
        assert sha(card['code_path']) == card['source_sha256']
        protected[str(Path(card['code_path']).relative_to(REPO))] = card['source_sha256']
    manifests = read(PRIOR / 'Qualified_Draft_Manifest.json')
    for item in manifests:
        v = read(item['validation_ref'])
        assert v['qualified'] and v['source']['math_verdict'] == 'PASS'
        assert all(x['passed'] for x in v['parameter_checks']) and v['compiled']['passed']
    immutable(RUN / 'Prior_State.json', dict(
        prior_run=PRIOR.name, historical_training_records=200, credible_errors_reviewed=18,
        programs=[m['card']['helper_name'] for m in manifests], B_PASS=76, R_PASS=77,
        future_records=80, episodes=160, new_program_executions=0,
        previous80_now_exposed=True, shared_pre_post_reminder_already_used=True,
        historical_error_baseline='ORIGINAL_TWO_TOOL_L0', current_baseline='C5',
        C5_failure_on_sources_not_retested=True, new_model_calls=0))
    allsources = read(REPO / 'runs/artifact_transfer_v2_20261121/Rules_Freeze.json')['data_sources']
    sources = [s for s in allsources if Path(s['path']).stem in
               {'algebra', 'intermediate_algebra', 'number_theory', 'counting_and_probability'}
               or s['dataset'] == 'KbsdJames/Omni-MATH']
    for src in sources:
        assert sha(src['path']) == src['sha256']
    rules = dict(
        version=VERSION, seed=SEED, created_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        sources=sources, workload_duties=['modular_sum', 'integer_grid'], patterns=PATTERNS,
        duty_selection_reason={
            'modular_sum': 'Verified actual unreduced-expectation failure; exact residue aggregation from raw weights/range. Study natural random integer sums including probability/expectation demands, independently of this candidate range.',
            'integer_grid': 'Verified missed coupled row/column enumeration; explicit count from dimensions/total. Study natural constrained integer-array counts including different constraints outside current contract.',
        },
        other_artifacts='C5 remains common; polynomial-permutation duty has only its source in prior opportunity review. Historical zero-free/periodic absorption/754 searches are reused, not restarted. No new algorithm or source requests.',
        indexing='One deterministic lexical pass over pinned public problem fields; no solution or result consulted for retrieval. Counts reported separately from full-record host review.',
        review_caps={'modular_sum': 78, 'integer_grid': 78, 'ordinary_controls': 4},
        max_full_record_review=160, cap_transfer=False,
        ordering='Confirmed exposed training200/old80 first, then other eligible dataset records; within each category SHA256(seed,duty,task_id). Each duty fixed lexical conjunction; no search expansion after results.',
        exposed_development_allowed=True, unknown_reserved_ids_excluded=True,
        raw_source_task_exclusions=['omni-row-1176','omni-row-1083','omni-row-1326',
                                    'omni-row-1216','omni-row-754'],
        source_rewrites_excluded=True, exact_and_number_mask_duplicates=True,
        same_mechanism_is_not_duplicate=True,
        lineage='Use original source metadata if present; exact/normalized/numeric-masked text matches and known provenance. Unrecovered contest lineage stays UNKNOWN, not an independent-source claim.',
        task_role='EXPOSED_OR_NEWLY_EXPOSED_NATURAL_DEVELOPMENT_ONLY',
        candidate_coverage='Separate primary demand, ancillary use, uncertain applicability; do not drop out-of-range demands from workload inventory.',
        panel_rule='At most8 covered nontrivial primary-demand tasks, then at most2 natural boundary tasks and2 ordinary controls, all in fixed screening order. No primary task means no Actor panel, no control-only spend. Smaller panels permitted.',
        primary_requirement='Different from acquisition item/known rewrites; credible full scalar question/reference; frozen operation can replace substantive computation without host-solved categories or hidden postprocessing.',
        prohibited='No B/R preview, no candidate outputs as gold, no generated fillers, no search expansion, no repeat of1216/754/old20, no Teacher.',
    )
    immutable(target, rules)
    immutable(RUN / 'Search_Freeze_Receipt.json', dict(
        search_rules_sha256=fingerprint(rules), file_sha256=sha(target),
        before_candidate_retrieval=True, model_calls=0, workers=0))
    immutable(RUN / 'Preservation.json', protected)
    immutable(RUN / 'Prospective_Artifacts.json', [m for m in manifests
        if m['job_id'] in rules['workload_duties']])
    return verify()


def verify():
    rules = read(RUN / 'Search_Rules.json')
    assert fingerprint(rules) == read(RUN / 'Search_Freeze_Receipt.json')['search_rules_sha256']
    for rel, h in read(RUN / 'Preservation.json').items():
        assert sha(REPO / rel) == h, rel
    return rules


def public_rows(sources):
    import pyarrow.parquet as pq
    for src in sources:
        p = Path(src['path'])
        if p.suffix == '.parquet':
            # Project only question plus public metadata. No answer is loaded.
            columns = pq.read_schema(p).names
            projected = [k for k in ('problem','type','level','source') if k in columns]
            for i, row in enumerate(pq.read_table(p, columns=projected).to_pylist()):
                yield src, i, f'math-train-{p.stem}-{i}', row['problem'], {k:v for k,v in row.items() if k != 'problem'}
        else:
            with p.open() as f:
                for i, line in enumerate(f):
                    row = json.loads(line)
                    # The dataset stores references on the same line; do not use,
                    # export or route those fields to retrieval/review requests.
                    yield src, i, f'omni-row-{i}', row['problem'], {
                        k:row[k] for k in ('source','id','domain','difficulty') if k in row}


def screen():
    rules = verify()
    target = RUN / 'selection/Public_Review_Records.json'
    if target.exists():
        return read(RUN / 'selection/Screening_Summary.json')
    original = REPO / 'runs/natural_failure_acquisition_and_transfer_v1'
    exposed = read(original / 'Train_Public_Tasks.json') + read(PRIOR / 'Future_Public_Tasks.json')
    known_ids = {x['task_id'] for x in exposed}
    known_texts = {data.norm(x['problem']) for x in exposed}
    prior_ids = set(read(PRIOR / 'private/Exposure_Ids.json'))
    source_texts = {data.mask(x['problem']) for x in exposed if x['task_id'] in rules['raw_source_task_exclusions']}
    source_texts.update(data.mask(read(PRIOR / 'sources'/f'{d}.json')['public_source']['problem'])
                        for d in rules['workload_duties'])
    pools = {d:[] for d in rules['workload_duties']}
    inventory=[]; exclusions=[]; scanned=0
    for src, i, tid, text, meta in public_rows(rules['sources']):
        scanned += 1
        known = tid in known_ids or data.norm(text) in known_texts
        reason = None
        if tid in rules['raw_source_task_exclusions'] or data.mask(text) in source_texts:
            reason = 'ACQUISITION_ITEM_OR_CLOSED_BRANCH_OR_EXACT_PARAMETER_REWRITE'
        elif (tid in prior_ids or 'hard140-'+tid in prior_ids or 'hash:'+fingerprint(text) in prior_ids) and not known:
            reason = 'PRIOR_EXPOSED_OR_RESERVED_NOT_CONFIRMED_DEVELOPMENT'
        if reason:
            exclusions.append(dict(task_id=tid,reason=reason));continue
        matches=[d for d,ps in rules['patterns'].items() if all(re.search(p,text) for p in ps.values())]
        if not matches:continue
        item=dict(task_id=tid,problem=text,problem_sha256=fingerprint(text),dataset=src['dataset'],
            revision=src['revision'],source_path=src['path'],source_sha256=src['sha256'],row_index=i,
            original_metadata=meta,family_id='text-family:'+fingerprint(data.mask(text)),
            known_exposed=known,role='EXPOSED_DEVELOPMENT' if known else 'NEW_NATURAL_DEVELOPMENT_FROM_REVIEW',
            lineage_status='ORIGINAL_SOURCE_METADATA_ONLY_NOT_YET_VERIFIED',natural=True,generated=False,
            matched_duties=matches)
        inventory.append(dict(task_id=tid,matched_duties=matches,problem_sha256=fingerprint(text),known_exposed=known))
        for d in matches:
            pools[d].append(dict(item,review_duty=d,order_key=fingerprint([SEED,d,tid])))
    chosen=[];used_ids=set();used_families=set();trims=[]
    for duty in rules['workload_duties']:
        pool=sorted(pools[duty],key=lambda x:(not x['known_exposed'],x['order_key']))
        count=0
        for x in pool:
            if x['task_id'] in used_ids or x['family_id'] in used_families:
                trims.append(dict(task_id=x['task_id'],reason='WITHIN_REVIEW_DUPLICATE_OR_CROSS_DUTY'));continue
            if count>=rules['review_caps'][duty]:break
            count+=1;x['duty_review_rank']=count
            chosen.append(x);used_ids.add(x['task_id']);used_families.add(x['family_id'])
    controls=sorted(read(PRIOR/'Future_Public_Tasks.json'),key=lambda x:fingerprint([SEED,'controls',x['task_id']]))
    for x in controls:
        if sum(y['review_duty']=='ordinary_controls' for y in chosen)>=4:break
        if x['task_id'] in used_ids:continue
        if any(all(re.search(p,x['problem']) for p in ps.values()) for ps in PATTERNS.values()):continue
        chosen.append(dict(task_id=x['task_id'],problem=x['problem'],problem_sha256=fingerprint(x['problem']),
            dataset='PINNED_PRIOR80_NATURAL_RECORD',source_path=str(PRIOR/'Future_Public_Tasks.json'),
            source_sha256=sha(PRIOR/'Future_Public_Tasks.json'),family_id='text-family:'+fingerprint(data.mask(x['problem'])),
            known_exposed=True,role='EXPOSED_DEVELOPMENT',natural=True,generated=False,review_duty='ordinary_controls',
            order_key=fingerprint([SEED,'controls',x['task_id']]),original_metadata={},
            lineage_status='ORIGINAL_CONTEST_LINEAGE_NOT_FULLY_RECOVERED'))
    assert len(chosen)<=160
    immutable(target,chosen)
    immutable(RUN/'selection/Lexical_Index.json',inventory)
    immutable(RUN/'selection/Exclusions.json',exclusions+trims)
    summary=dict(search_rules_sha256=fingerprint(rules),indexed_public_records=scanned,
        lexical_hits_by_duty={d:len(v) for d,v in pools.items()},full_review_records=len(chosen),
        review_counts={d:sum(x['review_duty']==d for x in chosen) for d in rules['review_caps']},
        newly_exposed_records=sum(not x['known_exposed'] for x in chosen),model_calls=0,workers=0,
        solution_fields_used_for_retrieval=False,candidate_executed_for_selection=False,
        no_further_retrieval=True)
    immutable(RUN/'selection/Screening_Summary.json',summary)
    return summary


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['initialize','screen','verify'])
    args=parser.parse_args()
    result=globals()[args.phase]()
    print(canonical(result if args.phase=='screen' else dict(status='PASS',phase=args.phase,run_id=RUN.name)))
