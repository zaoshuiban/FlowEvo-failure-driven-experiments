"""Additive, zero-acquisition evaluation of the actual train-time L0 plus drafts."""
import argparse
import datetime as dt
import json
import math
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
import prepare_multimechanism_natural as parent
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_bounded_protocol import VERSION, SYSTEM, RECORD_VERSION, capacity_check
from failure_evo.persistent_budget import PersistentBudget
from run_natural_failure_acquisition import copy_library

REPO=parent.REPO
RUN=REPO/'runs/natural_frozen_package_transfer_20261123'
OUT=REPO/'reports'/RUN.name
LIVE=RUN/'real_01'
ACQ=REPO/'runs/natural_acquisition_loop_repair_20261123'
prior=parent.prior
read,sha=parent.read,parent.sha
POLICY=parent.POLICY
DEADLINE='2026-11-27T15:59:59+00:00'
FACTOR_HINT=r'(?i)\b(prime|factor|factors|factorization|divisor|divisors|divisible|multiple|multiples|gcd|lcm|square)\b'
GRID_HINT=r'(?i)\b(domino|dominoes|tiling|tilings|tiled|tiles|matching|matchings|ladder|hotel|rooms|fibonacci)\b|2\s*(?:\\times|[x×])'

def base():return read(RUN/'L0/Cards.json')
def enhanced():return read(RUN/'Enhanced/Cards.json')

def initialize():
    if (RUN/'Selection_Initialization.json').exists():return verify_initial()
    import prepare_acquisition_loop_repair as repair
    repair.verify()
    qualified=read(ACQ/'Qualified_Draft_Manifest.json')
    assert qualified['qualified_count']==2
    required=[ACQ/'Qualified_Draft_Manifest.json',ACQ/'Next_Evaluation_Handoff.json',
        ACQ/'Training_Reference_Disclosure.json',
        REPO/'reports/natural_acquisition_loop_repair_20261123/Acquisition_Loop_Repair_Result.md',
        prior.RUN/'Baseline_Manifest.json',prior.RUN/'L0/Cards.json',
        REPO/'runs/natural_contract_normalization_20261123/Draft_Manifest.json',
        REPO/'runs/natural_hamilton_future_eval_20261123/Freeze.json']
    # Protect closed acquisition records and all cited validation evidence.
    protected={str(f.relative_to(REPO)):sha(f) for root in [ACQ,REPO/'reports'/ACQ.name]
               for f in root.rglob('*') if f.is_file()}
    for f in required:protected[str(f.relative_to(REPO))]=sha(f)
    original=prior.l0()
    b=copy_library(original,RUN/'L0');immutable(RUN/'L0/Cards.json',b)
    h=copy_library(read(parent.RUN/'Hamilton/Cards.json'),RUN/'Hamilton')
    immutable(RUN/'Hamilton/Cards.json',h)
    new=copy_library([x['card'] for x in qualified['artifacts']],RUN/'New_Artifacts')
    immutable(RUN/'New_Artifacts/Cards.json',new)
    immutable(RUN/'Enhanced/Cards.json',b+h+new)
    assert prior.catalog(b)==prior.catalog(original) and len(b)==2 and len(h)==1 and len(new)==2
    immutable(RUN/'Qualified_Origins.json',qualified)
    immutable(RUN/'Baseline_Manifest.json',dict(actual_training_L0=str(prior.RUN/'L0/Cards.json'),
        original_manifest_sha256=sha(prior.RUN/'Baseline_Manifest.json'),
        catalog=prior.catalog(b),same_in_B_and_R=True,no_retrospective_additions=True))
    origins=read(ACQ/'Next_Evaluation_Handoff.json')
    immutable(RUN/'Parent_Handoff.json',origins)
    immutable(RUN/'Training_Reference_Disclosure.json',read(ACQ/'Training_Reference_Disclosure.json'))
    immutable(RUN/'Preservation_Manifest.json',protected)
    sources=read(parent.RUN/'Panel_Selection_Rules.json')['sources']
    for source in sources:
        if sha(source['path'])!=source['sha256']:raise ValueError('PINNED_DATASET_DRIFT')
    rules=dict(version='frozen-package-natural-panel-v1',sources=sources,
        seed='natural-frozen-package-transfer-20261123',
        task_order='sha256(canonical([seed,dataset_revision,task_id])) ascending',
        max_source_candidates_reviewed=600,
        source_read_gate='Selection_Initialization and Package_Freeze identities verified before fresh problem loading',
        domains=list(prior.data.SUBJECTS),maximum_factor=16,maximum_grid=16,maximum_controls=24,
        candidate_boundary='First 600 eligible natural rows after exposure, material, scalar and capacity prefilters and within-pool deduplication.',
        review_order='Within each queue, ascending frozen order_key. Review factor then grid then control; first qualifying items up to quota. A row counts once. No outcomes used.',
        public_triage=dict(factor_regex=FACTOR_HINT,grid_regex=GRID_HINT,
            maximum_full_reviews_per_related_queue=80,maximum_control_reviews=80,
            controls='First remaining candidates with neither public hint; full review must rule out all three increments.',
            limitation='Hints are screening only, not applicability evidence. Unreviewed rows are NOT_ASSESSED, not mathematically inapplicable. No pool expansion after observing scarcity.'),
        exposure='Exclude exposed/reserved IDs, normalized text, digit-masked families, masked four-gram Jaccard >=0.85. Explicit old training200 and evaluated future200.',
        lineage='Natural rows only. Exclude known translations/rewrites/parameter siblings and known same-contest-item family. Preserve unresolved original-contest provenance; dataset IDs are not proof of independence.',
        relevance='Complete public problem + actual frozen contract + independent private mathematical derivation, no B/R trial or candidate execution.',
        factor_scope='n<=10^32-1; bound 2..10^6; successful complete factorization needs all prime factors<=bound and runtime within existing resources.',
        grid_scope='Unweighted 2xn grid one-direction perfect matchings only, integer n0..30. Prove any conversion; no generic assignment coverage.',
        control='Not applicable to Hamilton, bounded factorization, or 2xn matching; uncertain means exclude.',
        scoring='Existing exact-scalar-v2. Exclude missing context/figures/options, ambiguous multiple answers, unreliable reference, approximation/tolerance or units not handled.',
        repeats=2,groups=['B','R'],no_generation=True,no_future_material_to_learning=True,
        no_related='Close for coverage insufficiency without paid control-only evaluation')
    immutable(RUN/'Panel_Selection_Rules.json',rules)
    init=dict(version='package-selection-initialization-v1',run_id=RUN.name,
        created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        rules_sha256=sha(RUN/'Panel_Selection_Rules.json'),origin_manifest_sha256=sha(ACQ/'Qualified_Draft_Manifest.json'),
        baseline_catalog=prior.catalog(b),increment_catalog=prior.catalog(h+new),
        teacher_calls=0,acquisition_calls=0,revision_calls=0,compiler_model_calls=0,
        presentation='Existing fixed contract directory unchanged; original usage_guide and training mappings frozen as provenance. Actor sees the complete validated contract, including its original examples/postprocessing. Standalone provenance guides and source adapters are not appended as a new prompt.',
        no_source_adapters_at_evaluation=True)
    immutable(RUN/'Selection_Initialization.json',init)
    files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    package=dict(root_protocol_sha256=fingerprint(init),new_mechanisms=[x['actual_mechanism'] for x in qualified['artifacts']],
        B=prior.catalog(b),R=prior.catalog(b+h+new),files=files,
        complete_identity_preserved=True,scope='Run-local drafts; no global activation')
    immutable(RUN/'Package_Freeze.json',package)
    immutable(RUN/'Package_Freeze_Receipt.json',dict(sha256=fingerprint(package)))
    return init

def verify_initial():
    init=read(RUN/'Selection_Initialization.json');package=read(RUN/'Package_Freeze.json')
    if fingerprint(package)!=read(RUN/'Package_Freeze_Receipt.json')['sha256'] or package['root_protocol_sha256']!=fingerprint(init):
        raise ValueError('PACKAGE_IDENTITY_DRIFT')
    for rel,digest in package['files'].items():
        if sha(RUN/rel)!=digest:raise ValueError('PACKAGE_DRIFT:'+rel)
    for card in base()+enhanced():
        if sha(card['code_path'])!=card['source_sha256']:raise ValueError('MODULE_DRIFT')
    return init

def candidates():
    verify_initial()
    import multimechanism_panel as selection
    selection.p=SimpleNamespace(REPO=REPO,RUN=RUN,prior=prior,read=read,sha=sha,
        verify=verify_initial,base=base)
    selection.exposure_snapshot()
    return selection.prepare_candidates()

def finalize_panel():
    verify_initial()
    if (RUN/'Task_Manifest.json').exists():return read(RUN/'Task_Manifest.json')
    rows=read(RUN/'selection/Public_Candidates.json')
    review={r['task_id']:r for r in read(RUN/'selection/private/Host_Panel_Review.json')}
    if set(review)!={r['task_id'] for r in rows}:raise ValueError('INCOMPLETE_REVIEW_INVENTORY')
    chosen=[r for r in rows if review[r['task_id']]['decision']=='include']
    if not any(review[r['task_id']]['primary_stratum']!='control' for r in chosen):
        raise ValueError('NO_RELIABLE_RELATED_NATURAL_TASK_NO_PAID_RUN')
    refs=read(RUN/'selection/private/References.json');ids=[r['task_id'] for r in chosen]
    from code_math.no_gold import PublicMathTask
    from failure_evo.math_bounded_protocol import actor_messages
    from failure_evo.skill_runtime import check_development_permission
    labels={r['task_id']:review[r['task_id']] for r in chosen}
    for r in labels.values():
        assert all(r[k] is True for k in ('material_complete','unique_exact_scalar','reference_consistent'))
        assert set(r['operation_applicability'])=={c['primitive_id'] for c in enhanced()[2:]}
    metadata=[dict({k:v for k,v in r.items() if k not in {'problem','capacity'}},
        primary_stratum=review[r['task_id']]['primary_stratum'],
        mechanism_labels=[review[r['task_id']]['primary_stratum']] if review[r['task_id']]['primary_stratum']!='control' else [],
        data_role='new_fixed_library_evaluation') for r in chosen]
    immutable(RUN/'Evaluation_Public_Tasks.json',[dict(task_id=r['task_id'],problem=r['problem']) for r in chosen])
    immutable(RUN/'Evaluation_Metadata.json',metadata)
    immutable(RUN/'private/Evaluation_Labels.json',labels)
    immutable(RUN/'private/Evaluation_Scoring.json',{tid:{k:v for k,v in refs[tid].items() if k!='original_solution'} for tid in ids})
    caps=[]
    for arm,cards in [('B',base()),('R',enhanced())]:
        grant=prior.permission(cards,ids,2,'fixed_library_evaluation',RUN.name)
        immutable(RUN/'permissions'/f'{arm}.json',grant)
        for row in chosen:
            for card in cards:check_development_permission(card,grant,run_id=RUN.name,task_id=row['task_id'])
            caps.append(dict(task_id=row['task_id'],group=arm,
                **capacity_check(PublicMathTask(row['task_id'],row['problem']),prior.catalog(cards))))
    immutable(RUN/'Capacity_Preview.json',caps)
    schedule=[]
    for repeat in range(2):
        for i,tid in enumerate(ids):
            schedule.append(dict(sequence=len(schedule),task_id=tid,repeat=repeat,
                groups=['B','R'] if (i+repeat)%2==0 else ['R','B']))
    immutable(RUN/'Schedule.json',schedule)
    immutable(RUN/'First_Request_Previews.json',{g:actor_messages(
        PublicMathTask(chosen[0]['task_id'],chosen[0]['problem']),prior.catalog(c),[],remaining_requests=4)
        for g,c in [('B',base()),('R',enhanced())]})
    from collections import Counter
    funnel=read(RUN/'selection/Preselection_Funnel.json')
    manifest=dict(tasks=len(ids),episodes=4*len(ids),repeats=2,task_ids=ids,
        strata=dict(Counter(x['primary_stratum'] for x in metadata)),
        qualified_natural_use_opportunities=sum(x['primary_stratum']!='control' for x in metadata),
        importance=dict(Counter(v['importance'] for r in labels.values()
            for v in r['operation_applicability'].values() if v['status']=='APPLICABLE')),
        natural_dataset_rows=True,parameterized_generation=False,
        original_contest_item_fully_confirmed=0,
        independence='Known exposures/near families excluded;37 distinct retained text families, unresolved contest/year/item and translation lineage. Not proof of absolute original-item independence.',
        initial_candidate_count=len(rows),full_public_reviews=sum(r.get('review_state')=='PUBLIC_REVIEWED' or r['decision']=='include' for r in review.values()),
        prefilter_exclusion_counts=dict(Counter(r['reason'] for r in funnel)),
        host_exclusion_counts=dict(Counter(r['reason'] for r in review.values() if r['decision']=='exclude')),
        public_sha256=sha(RUN/'Evaluation_Public_Tasks.json'),private_scoring_sha256=sha(RUN/'private/Evaluation_Scoring.json'),
        private_labels_sha256=sha(RUN/'private/Evaluation_Labels.json'),schedule_sha256=sha(RUN/'Schedule.json'),
        reference_checks_sha256=sha(RUN/'selection/private/Independent_Reference_Checks.json'),
        task_family_bootstrap=True,no_new_candidate_execution_on_panel=True)
    immutable(RUN/'Task_Manifest.json',manifest)
    return manifest

def budget_preview(n):
    requests=16*n;reserve=requests*math.ceil(36864*1.2)/1e6
    return dict(tasks=n,episodes=4*n,repeats=2,actor_requests=requests,total_model_requests=requests,
        learning_requests=0,teacher_requests=0,revision_requests=0,compiler_model_requests=0,
        input_token_upper=32768,output_token_upper=4096,formal_worker_cap=8*n,
        preparation_worker_cap=8,preparation_workers_used=read(RUN/'Acceptance.json')['real_worker_calls'],
        combined_worker_cap=8*n+8,formal_host_scores=4*n,
        fixture_host_scores=read(RUN/'Acceptance.json')['host_fixture_scalar_checks'],
        wall_seconds=28800,absolute_deadline_utc=DEADLINE,concurrency=1,
        max_cost_microusd=math.ceil(reserve)*1000000,
        supplier_classified_peak_upper_usd=requests*(32768*.30+4096*1.20)/1e6,
        ledger_conservative_reservation_upper_usd=reserve,
        actual_supplier_bill_usd=None,not_actual_cost_prediction=True,
        input_proxy_is_serialized_utf8_upper_not_provider_tokenizer=True,
        unused_budget_nontransferable=True,no_old_balance_reuse=True)

def account(plan):
    b=plan['budget']
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests'],max_tokens=b['actor_requests']*36864,
        max_tools=b['formal_worker_cap'],max_cost_microusd=b['max_cost_microusd'],
        token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=b['formal_worker_cap']*15000,tool_milliseconds_upper=15000,
        wall_seconds=b['wall_seconds'])

def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint=plan['endpoint'],actor_model=plan['actor_model'],max_actor_requests=b['actor_requests'],
        teacher_requests=0,acquisition_requests=0,revision_requests=0,compiler_model_requests=0,
        max_tasks=b['tasks'],max_episodes=b['episodes'],max_formal_workers=b['formal_worker_cap'],
        max_preparation_workers=8,max_host_scores=b['formal_host_scores'],
        max_cost_microusd=b['max_cost_microusd'],wall_seconds=b['wall_seconds'],
        absolute_deadline_utc=b['absolute_deadline_utc'],
        data_scope='Public problems, unchanged fixed contract catalogs, current-episode Actor records and public tool feedback only. No labels, parameter mapping, source adapter, gold, reference solution or scorer implementation.')

def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_EXPLICIT_RUN_AUTHORIZATION_REQUIRED')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_HASH_BUDGET_AUTHORIZATION_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=sha(path):
        raise PermissionError('MATCHED_USER_AUTHORIZATION_RECORD_REQUIRED')

def freeze():
    if (RUN/'Freeze.json').exists():return dict(status='FROZEN',protocol_sha256=fingerprint(verify()))
    manifest=finalize_panel()
    if not read(RUN/'Acceptance.json')['passed']:raise ValueError('OFFLINE_ACCEPTANCE_REQUIRED')
    b=budget_preview(manifest['tasks']);immutable(RUN/'Budget_Preview.json',b)
    immutable(RUN/'Price_Precheck.json',dict(checked_utc_date='2026-11-23',
        official_url='https://api-docs.deepseek.com/quick_start/pricing/',
        actor_model='deepseek-flash',documented_version='DeepSeek-V4.1-Flash-1017',
        peak_input_cache_miss=.30,peak_input_cache_hit=.006,peak_output=1.20,
        unit='USD per million tokens',evidence='Official page retrieved with web tool during this preparation; no paid model call.',
        rule='Classified peak upper and stricter existing all-token ledger reservation both shown. Neither is a prediction or invoice.'))
    history={}
    for rel in ['reports/natural_failure_acquisition_and_transfer_v1/Natural_Failure_Transfer_Result.json',
                'reports/natural_contract_normalization_20261123/Contract_Normalization_Result.json',
                'reports/natural_multimechanism_acquisition_transfer_20261123/Multimechanism_Result.json',
                'reports/natural_acquisition_loop_repair_20261123/Acquisition_Loop_Repair_Result.json',
                'reports/natural_hamilton_future_eval_20261123/Future_Evaluation_Result.json']:
        value=read(REPO/rel)
        history[rel]=dict(sha256=sha(REPO/rel),costs=value.get('costs',value.get('accounting',value.get('budget'))))
    immutable(RUN/'Historical_Costs.json',dict(references=history,
        scope='All recorded original training/acquisition attempts, normalization, failed multimechanism acquisition and repair; earlier L0 acquisition/selection remains separately referenced, not fully attributable here.',
        warning='The last repair USD0.139646 is not the from-zero acquisition cost. Old future evaluation is evaluation cost, not acquisition. Host engineering/review labor and infrastructure dollar costs unavailable.'))
    doc=OUT/'Frozen_Package_Transfer_Protocol.md'
    if not doc.exists():raise ValueError('REVIEWABLE_PROTOCOL_REQUIRED')
    sources={str(f.relative_to(REPO)):sha(f) for f in (REPO/'FlowEvo/src').rglob('*.py')}
    # All inherited runtime helpers pinned without modifying their prior records.
    sources.update(parent.verify(history=False)['sources'])
    for name in ['prepare_frozen_package_transfer.py','review_frozen_package_panel.py','check_frozen_package_transfer.py',
                 'run_frozen_package_transfer.py','report_frozen_package_transfer.py','tests/test_frozen_package_transfer.py']:
        sources['scripts/'+name]=sha(REPO/'scripts'/name)
    sources[str(doc.relative_to(REPO))]=sha(doc)
    inputs={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    old=read(REPO/'runs/natural_hamilton_future_eval_20261123/Freeze.json')
    assert old['policy']==asdict(POLICY)
    plan=dict(version='natural-frozen-package-transfer-v1',run_id=RUN.name,
        sources=sources,frozen_inputs=inputs,policy=asdict(POLICY),actor_system=SYSTEM,
        public_record_policy=RECORD_VERSION,worker=prior.old.backend().manifest(),
        endpoint=old['endpoint'],actor_model=old['actor_model'],thinking=old['thinking'],
        temperature=old['temperature'],provider_seed=None,network_policy=old['network_policy'],
        budget=b,package_sha256=fingerprint(read(RUN/'Package_Freeze.json')),
        task_manifest_sha256=fingerprint(manifest),
        groups=dict(B='Actual train-time L0,2 tools',R='Same L0 + unchanged Hamilton + bounded factorization +2xn matching'),
        no_library_updates=True,teacher_calls=0,no_new_training=True,
        model_callgraph=['run -> episode -> NoGoldMathController -> DurableSolver -> NoGoldSolverChannel -> SharedTransport -> api.deepseek.com'],
        worker_callgraph=['FrozenOperationRuntime -> existing guarded DockerWorker'],
        other_model_entrypoints=[],automatic_source_adapters=False,
        scoring='Both B/R final locks before exact-scalar-v2 private scoring; no gold feedback, retry or answer extraction from explanation.',
        interruption='Known-unsent scheduled run incomplete; SEND_UNKNOWN or pending budget/tool execution globally stops, no automatic resend.',
        statistics=dict(unit='Task means over2 repeats, clustered by retained family; not any-of-two success',
            primary=['related','controls','factorization','2xn_matching'],bootstrap_samples=10000,seed=2026112301,
            unknowns='All scheduled records in denominator; confirmed gains/losses and missing-score bounds',
            source_collection_sensitivity=True),
        interpretation='From real failures, with execution feedback and allowed correct training references, acquired package evaluated on a deliberately enriched natural panel; no isolated code causal claim, no broad-distribution or full cumulative FlowEvo claim.')
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return dict(status='PREPARED_FROZEN_NOT_AUTHORIZED',protocol_sha256=fingerprint(plan),budget=b)

def verify(history=True):
    verify_initial()
    plan=read(RUN/'Freeze.json')
    if fingerprint(plan)!=read(RUN/'Freeze_Receipt.json')['protocol_sha256']:raise ValueError('ROOT_PROTOCOL_DRIFT')
    for rel,digest in plan['sources'].items():
        if sha(REPO/rel)!=digest:raise ValueError('SOURCE_DRIFT:'+rel)
    for rel,digest in plan['frozen_inputs'].items():
        if sha(RUN/rel)!=digest:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    if asdict(POLICY)!=plan['policy'] or prior.old.backend().manifest()!=plan['worker']:raise ValueError('EXECUTION_DRIFT')
    if history:
        for rel,digest in read(RUN/'Preservation_Manifest.json').items():
            if sha(REPO/rel)!=digest:raise ValueError('OLD_RECORD_DRIFT:'+rel)
    return plan

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','candidates','freeze','verify','run','report'])
    parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command=='initialize':result=initialize()
    elif args.command=='candidates':result=candidates()
    elif args.command=='freeze':result=freeze()
    elif args.command=='verify':result=dict(status='VERIFIED',protocol_sha256=fingerprint(verify()))
    elif args.command=='run':
        from run_frozen_package_transfer import run
        result=run(args.authorization)
    else:
        from report_frozen_package_transfer import report
        result=report()
    print(canonical(result))
