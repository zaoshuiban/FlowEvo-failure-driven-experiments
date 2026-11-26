"""Bounded preparation for one fixed-library natural-workload experiment."""
import argparse
import datetime as dt
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import prepare_reasoning_gap_acquisition as ancestor
import prepare_absorption_transfer as closed
import training_demand_references as refs
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from run_natural_failure_acquisition import copy_library

REPO = ancestor.REPO
RUN = REPO/'runs/natural_training_demand_transfer_20261125'
OUT = REPO/'reports'/RUN.name
LIVE = RUN/'real_01'
read,sha,p,c = ancestor.read,ancestor.sha,ancestor.p,ancestor.c
ORIGINAL = ancestor.ORIGINAL
DEADLINE = '2026-11-30T15:59:59+00:00'
SOURCES = {'modular_sum':'omni-row-1176','integer_grid':'omni-row-1083',
           'polynomial_permutations':'omni-row-1326'}
POLICY = closed.POLICY

def base(): return read(RUN/'Baseline/Cards.json')
def example(): return read(RUN/'Actor_Call_Example.json')['object']
def catalog(cards): return p.prior.catalog(cards)

RESPONSIBILITIES = {
 'modular_sum': 'From public integer weights, an independent uniform positive integer range and a modulus, compute the exact expectation of the remainder of the entire weighted sum. Residue multiplicities, dependence through carries and final reduction belong inside the program; do not sum separate expected residues.',
 'integer_grid': 'From public square dimensions and common row/column sum, count all nonnegative integer fillings with no repeated nonzero entry in any row or column. Generate possibilities and enforce all row/column constraints inside the module, including repeated zeros. Do not receive a host-solved list of allowed rows or final counts.',
 'polynomial_permutations': 'From public set size and requested degree, count real polynomials of exactly that degree permuting {1,...,n}, within a declared finite degree range where interpolation determines the answer. Build and count the exact-degree conditions inside the module, not a supplied finite-difference coefficient list or exceptional permutation count.',
 'score_ordered_tournaments': 'From the public number of distinguishable players, count all no-tie round-robin outcomes for which a larger total win count implies a head-to-head victory. Player labels, allowed classes, score constraints and complete aggregation belong inside the program, not a precomputed score sequence or partition list.'}
ERRORS = {
 'modular_sum':'Final response adds unreduced expected contributions and assumes nonuniform residues uniform, yielding359/2 outside[0,63]. Earlier long raw reasoning was not valid delivery.',
 'integer_grid':'Actor asserts an enumeration gives12 without executing it; the complete row-and-column constraints give more fillings.',
 'polynomial_permutations':'Correct interpolation/finite-difference setup, but an unexecuted claimed96 exceptional permutations produces624.',
 'score_ordered_tournaments':'Final response invents regular even-size classes, drops label multiplicities and class orders, then totals64.'}

def initialize():
    if (RUN/'Initialization.json').exists(): return verify_initial()
    OUT.mkdir(parents=True,exist_ok=True)
    protected={}
    # Protect only relevant closed artifacts/results/unknown reservations, not a new historical audit.
    for name in ('frozen_zero_free_transfer_20261125','frozen_absorption_transfer_20261125',
                 'absorption_revision_supplement_20261125','reasoning_teacher_two_gaps_20261125'):
        for parent in (REPO/'runs'/name,REPO/'reports'/name):
            for f in parent.rglob('*'):
                if f.is_file() and f.suffix not in {'.lock','.log'}: protected[str(f.relative_to(REPO))]=sha(f)
    cards=copy_library(read(closed.RUN/'Baseline/Cards.json'),RUN/'Baseline')
    assert len(cards)==5 and catalog(cards)==catalog(read(closed.RUN/'Baseline/Cards.json'))
    immutable(RUN/'Baseline/Cards.json',cards)
    immutable(RUN/'Baseline_Manifest.json',dict(definition='Actual fixed five-tool C5 used by preceding closed panels',
        origin=str(closed.RUN/'Baseline_Manifest.json'),catalog=catalog(cards),
        not_historical_two_tool_L0=True,no_754_or_pair_or_absorption=True,no_online_success_learning=True))
    events=read(ORIGINAL/'real_01/Training_Source_Events.json');assert len(events)==200
    qualification=read(REPO/'runs/natural_multimechanism_acquisition_transfer_20261123/Training_Source_Qualification.json')
    immutable(RUN/'Inventory_Rules.json',dict(pool=str(ORIGINAL/'real_01/Training_Source_Events.json'),
        sha256=sha(ORIGINAL/'real_01/Training_Source_Events.json'),max_trajectories=200,
        selection_owner='Codex/host-assisted offline research selection; NOT online Actor selection',
        rule_order=['exclude unreliable/mismatched/uncertain training labels and closed1216/754',
                    'separate presentC5 coverage and previously qualified historical repairs',
                    'prioritize complete finite computations with raw public input and a credible wrong step',
                    'rank exact aggregation/constraint workloads with independently auditable bounded references',
                    'use adjacent training demand and computational burden as qualitative tie-breaks, not a two-source gate'],
        max_selected=4,selected_order=list(SOURCES),no_post_generation_substitution=True,
        ranking_is_qualitative_not_an_estimate_of_future_applicability=True))
    immutable(RUN/'Inventory_Event_Index.json',[{k:v for k,v in e.items() if k!='public_source'} for e in events])
    immutable(RUN/'Previous_Training_Qualification.json',qualification)
    fact=refs.references();immutable(RUN/'private/Independent_Reference_Facts.json',fact)
    manifest=[]
    for job,tid in SOURCES.items():
        f=ORIGINAL/'real_01/episodes/B'/tid/'B'
        event=read(f/'Acquisition_Event.json');lock=read(f/'Locked.json');score=read(f/'score.json')
        req=[r['payload'] for r in c.rows(f/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
        raw=[r['payload']['response'] for r in c.rows(f/'requests.jsonl') if r['kind']=='RAW_RESPONSE']
        cats=[json.loads(x['wire']['messages'][1]['content'])['catalog'] for x in req]
        assert len(req)==len(raw)==4 and len(cats[0])==2 and all(x==cats[0] for x in cats)
        assert score['math_verdict']=='FAIL' and [x['text'] for x in lock['responses']]==[x['choices'][0]['message']['content'] for x in raw]
        immutable(RUN/'sources'/f'{job}.json',event)
        immutable(RUN/'sources'/f'{job}_Full_Actor_Record.json',dict(task_id=tid,
            source_setting='ORIGINAL_TWO_TOOL_L0',current_C5_retest=False,source_catalog=cats[0],
            full_public_responses=[dict(slot=i,model=x.get('model'),finish_reason=x['choices'][0].get('finish_reason'),
                content=x['choices'][0]['message']['content'],provider_response_sha256=fingerprint(x)) for i,x in enumerate(raw)]))
        for filename in ('Acquisition_Event.json','Locked.json','score.json','requests.jsonl'):
            protected[str((f/filename).relative_to(REPO))]=sha(f/filename)
        manifest.append(dict(job_id=job,task_id=tid,rank=len(manifest)+1,original_baseline='ORIGINAL_TWO_TOOL_L0',
            baseline_hash=fingerprint(cats[0]),original_episode=str(f),score_sha256=sha(f/'score.json'),
            locked_sha256=lock['locked_sha256'],error=ERRORS[job],responsibility=RESPONSIBILITIES[job],
            original_answer=event['public_source']['locked_submission'],reference=fact['jobs'][job]['source_answer'],
            current_C5_direct_coverage=False,current_C5_failure_not_retested=True,
            finite_enumeration_is_not_trivial_ancillary_arithmetic=True,source_role='EXPOSED_TRAINING',
            exact_same_operation_repeat_count_confirmed=1,
            adjacent_demands_not_direct_reuse_proof=True))
    immutable(RUN/'Selected_Learning_Jobs.json',manifest)
    immutable(RUN/'Validation_Policy.json',dict(cases={j:fact['jobs'][j]['cases'] for j in SOURCES},
        per_candidate_max_parameters=6,per_candidate_max_workers=9,per_source_max_workers=18,
        allocated_new_validation_workers=72,source_scores_cap=16,
        require_source_and_all_six_cases=True,all_cases_fixed_before_generation=True,
        source_executes_before_semantic_coverage_review=True,no_wording_equality_gate=True,
        parameter_mapping='Representation-only from raw public conditions. No host-solved categories, bounds, state models or row lists.',
        unsupported='Record real rejection, not mathematical failure. Required raw cases cannot be removed or narrowed after results; unsupported required cases prevent qualification.',
        local_helper='Safe local execution may be recorded but does not qualify without the full erroneous responsibility.',
        qualified='Source+six independent parameters+coverage+return-dependence+same-SHA compiled call+truthful contract/catalog',
        host_review_authorized=True,no_source_actor_repeats=True))
    explanations={
      'modular_sum':'Remainder of a sum is not the sum of unreduced remainders. Count full outcomes by residue, with exact integer multiplicities, then take the weighted mean. The result must lie between0 and modulus-1.',
      'integer_grid':'Zeros may repeat. Positive entries cannot repeat in either row or column. Enumerating only one row type or ignoring coupling between columns misses valid fillings. Count every labeled cell assignment once.',
      'polynomial_permutations':'Each output permutation on n distinct points gives one interpolating polynomial of degree at most n-1. Exact degree is determined by its successive finite differences, not a guessed count of exceptional permutations.',
      'score_ordered_tournaments':'For each labeled orientation count all players wins. Every directed edge winner->loser must satisfy wins(winner)>=wins(loser). Equal scores permit either orientation; impossible classes and label multiplicities must not be guessed.'}
    immutable(RUN/'Allowed_Training_References.json',dict(public_facts={j:dict(
        source_answer=fact['jobs'][j]['source_answer'],mathematical_explanation=explanations[j],
        independent_method=fact['jobs'][j]['method'],provenance=str(RUN/'private/Independent_Reference_Facts.json')) for j in SOURCES}))
    immutable(RUN/'Training_Reference_Disclosure.json',dict(
        actual_information_condition='Full public TRAIN problems, actual two-tool failure traces, currentC5 catalog, host-selected responsibilities, correct training answers/mathematics, candidate-specific real feedback.',
        future_tasks_or_answers_in_teacher=False,private_reference_implementation_in_teacher=False,
        no_claim_failure_only_or_failure_selection_superiority=True))
    for name in ('Binding_Example.json','Actor_Call_Example.json'):
        immutable(RUN/name,read(ancestor.RUN/name))
    immutable(RUN/'Historical_Reuse_Decisions.json',dict(
        pair=dict(include=False,source_sha256='7b7db5e3f126584398dcb372242258b489a4e9ab882a8037b939ac49c4b53cbf',
            reason='Qualified historical repair preserved. Single exact sum-pair need in this training pool; neighboring digit conditions are different operations. Not selected among the four remaining exact-aggregation gaps.'),
        absorption=dict(include=False,source_sha256='ef5ebc03312137a9409ebd5d3018085ba602db741f1b480a6dcfec53a784d330',
            reason='Qualified historical periodic-jump repair preserved. Tennis lead and finite-horizon walk are adjacent demands, not directly covered by this raw interface. No new acquisition for2363.'),
        five_tool_baseline_kept=True,other_qualified_artifacts_not_revoked=True,selection_before_teacher_and_future_execution=True,
        no_1216_or_754=True))
    rules=dict(seed='natural-workload-demand-v1-20261125',
        distribution='Dataset-record natural exact-scalar tasks:40%number_theory,40%counting_and_probability,20%intermediate_algebra; fixed before acquisition, not tool-applicability screened.',
        quotas={'number_theory':32,'counting_and_probability':32,'intermediate_algebra':16},
        review_caps={'number_theory':64,'counting_and_probability':64,'intermediate_algebra':32},
        max_full_review=160,no_quota_reallocation=True,sources=[],
        exclusions=['exposed/reserved identity or exact text','exact numeric-masked rewrite family','high textual similarity with concrete same-item evidence',
                    'incomplete diagrams/definitions/options','reference not reliable exact scalar under existing scorer'],
        same_math_mechanism_alone_not_excluded=True,applicability_not_selection_filter=True,
        order='SHA256(seed,dataset revision,taskID), per subject; accept in that order until quota, stop at review cap',
        no_generated_fillers=True,original_contest_lineage_may_be_unknown=True)
    for subject in rules['quotas']:
        path=REPO/'runs/hard140_algorithm_20261028_01/private'/f'{subject}.parquet'
        rules['sources'].append(dict(path=str(path),sha256=sha(path),subject=subject,
            dataset='Hendrycks MATH train',revision='21a5633873b6a120296cce3e2df9d5550074f4a3'))
    immutable(RUN/'Future_Distribution_Rules.json',rules)
    immutable(RUN/'Preservation.json',protected)
    immutable(RUN/'Initialization.json',dict(run_id=RUN.name,created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        sources=SOURCES,training_trajectories=200,new_model_requests=0,new_workers=0,
        demand_and_distribution_frozen_before_new_generation=True))
    return verify_initial()

def verify_initial():
    for rel,h in read(RUN/'Preservation.json').items():
        if sha(REPO/rel)!=h: raise ValueError('CLOSED_ARCHIVE_CHANGED:'+rel)
    for card in base():
        if sha(card['code_path'])!=card['source_sha256']: raise ValueError('BASELINE_SOURCE_CHANGED')
    return read(RUN/'Initialization.json')

def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','panel','acceptance','freeze','verify','run','report'])
    parser.add_argument('--authorization');args=parser.parse_args()
    if args.command=='prepare': result=initialize()
    elif args.command=='panel':
        import training_demand_panel as panel
        result=panel.prepare_candidates()
    elif args.command=='acceptance':
        import training_demand_runtime as runtime
        result=runtime.acceptance()
    else:
        import training_demand_run as run
        result=getattr(run,args.command)(args.authorization) if args.command=='run' else getattr(run,args.command)()
    print(canonical(result))

if __name__=='__main__': main()
