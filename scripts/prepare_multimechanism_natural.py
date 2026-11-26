"""Run-local preparation, identity gates and one bounded authorization.

The shared Actor, Worker, compiler, public-record and accounting implementations
are imported unchanged. This module never reads fresh evaluation problems.
"""
import argparse
import datetime as dt
import json
import math
from dataclasses import asdict
from pathlib import Path
import multimechanism_training_audit as audit
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, validate_public_source
from failure_evo.math_bounded_protocol import VERSION, SYSTEM, RECORD_VERSION, embedded_bytes
from failure_evo.persistent_budget import PersistentBudget

REPO,RUN,OUT=audit.REPO,audit.RUN,audit.OUT
prior=audit.prior
read,sha=audit.read,audit.sha
LIVE=RUN/'real_01'
DEADLINE='2026-11-26T15:59:59+00:00'
POLICY=prior.POLICY
SCRIPTS=['scripts/multimechanism_training_audit.py','scripts/prepare_multimechanism_natural.py',
         'scripts/multimechanism_learning.py','scripts/multimechanism_panel.py',
         'scripts/run_multimechanism_natural.py','scripts/report_multimechanism_natural.py',
         'scripts/tests/test_multimechanism_natural.py']


def base():return read(RUN/'L0/Cards.json')


def prepare_jobs():
    audit.initialize()
    events=read(prior.RUN/'real_01/Training_Source_Events.json')
    byid={e['problem_id']:e for e in events}
    qualified={r['task_id']:r for r in read(RUN/'Training_Source_Qualification.json')['rows']}
    # Each relation is a host assessment of an actually present TRAIN problem.
    # Counts are planning evidence, not a promise of support by an unseen contract.
    specs=[
        dict(mechanism_id='integer_prime_factorization',source='omni-row-709',
             operation='Exact prime factors and exponents of a positive integer, with explicit bounded support and failure behavior.',
             input_output='A positive integer -> prime/exponent data; Actor retains responsibility for the requested sum, divisor quantity or other postprocessing.',
             scope='Support the source 32-digit integer with small prime factors. State resource limits honestly; never label an unproved residual prime. Choose the algorithm and exact interface yourself.',
             gap='Neither arithmetic-parenthesization count nor bounded uniform lattice first-hit m+n computes prime factorization.',
             references='Independent trial division, exact product reconstruction and primality checks; small primes, powers, composite and unsupported cases.',
             relations=[
                 ('omni-row-709','direct','Factor the given integer and sum its six prime factors.'),
                 ('omni-row-2481','partial','Factor 2020*2021; factorial valuation argument remains with the solver.'),
                 ('math-train-number_theory-185','direct','Prime exponents of 1512 determine its largest square factor.'),
                 ('omni-row-1805','direct','Prime exponents of 10^10 determine the number of square divisors.'),
                 ('omni-row-3121','direct','Factor 2010, then compare factor pairs.'),
                 ('math-train-number_theory-318','direct','Prime factorization of 91 supplies its divisor sum.'),
                 ('omni-row-491','partial','Factor numbers 2..2003 to evaluate divisor count; repeated calls or further enumeration may exceed Actor budget.'),
                 ('omni-row-562','partial','Divisor count via factor exponents, but finding the candidate still needs reasoning.'),
                 ('math-train-number_theory-425','partial','Prime-exponent constraints from 12,15 and the divisor count; search not supplied.'),
                 ('omni-row-906','partial','Divisors of 30 are useful inputs to the quadruple count; the count is separate.')]),
        dict(mechanism_id='restricted_bijection_count',source='omni-row-457',
             operation='Count one-to-one assignments between labeled sources and destinations subject to an allowed-pair relation.',
             input_output='A bounded allowed assignment relation -> exact integer number of bijections.',
             scope='The hotel source has 16 guests and 16 rooms. Choose a clear supported size and an exact algorithm; do not replace the task with Hamilton paths.',
             gap='Hamilton visits every vertex in one path and is restricted to 12 vertices; the hotel is a cycle cover/bijection on 16 labeled rooms. L0 has neither operation.',
             references='Independent small permutation enumeration; full-source memoized assignment enumeration and domino-tiling identity; empty/no-match/unique/dense cases within contract.',
             relations=[
                 ('omni-row-457','direct','Each guest chooses an adjacent destination, with each destination used once.'),
                 ('math-train-counting_and_probability-590','direct','Four people assigned to positions, youngest forbidden in first position.'),
                 ('math-train-counting_and_probability-173','direct','Count six distinct die outcomes as bijections, then subtract from 6^6 and divide.'),
                 ('math-train-counting_and_probability-274','weak','Unrestricted labeled placements divided by 2!*2!; weaker than constrained matching.'),
                 ('omni-row-1083','partial','A validated decomposition into three independent row-column matchings exists; deriving it is not supplied by the operation.'),
                 ('omni-row-1326','not_covered','Polynomial fifth-difference constraint is global, not an allowed source-destination relation.'),
                 ('omni-row-941','not_covered','Cube labeling has pairwise label-distance constraints, not a plain assignment mask.')]),
        dict(mechanism_id='finite_state_absorption_probability',source='omni-row-2363',
             operation='Exact eventual probability of reaching designated absorbing outcomes in a bounded finite rational stochastic process.',
             input_output='Finite rational transition data, start and target conditions -> exact rational hitting probability.',
             scope='Handle unequal transition probabilities and make initial-state versus first-return semantics explicit. Choose interface and algorithm; retain responsibility for public source modeling.',
             gap='L0 first_hit uses uniform small lattice steps, a finite horizon <=20 and returns only m+n; it does not supply unequal-probability infinite-horizon absorption.',
             references='Exact one-step and acyclic enumeration, independently justified geometric/gambler-ruin identities, unreachable absorbing outcomes and malformed input checks.',
             relations=[
                 ('omni-row-2363','direct','Biased +3/+7 process stops at a multiple of 5; distinguish dime and nickel absorption.'),
                 ('omni-row-1468','direct','Tennis-like two-point lead with probability 3/5; finite score-difference states.'),
                 ('math-train-counting_and_probability-379','conditional','Triangle walk at step 10 can be encoded with a clock if the learned size limit permits; it is not automatically the same as first return.'),
                 ('omni-row-1248','not_covered','2012-car farthest-placement process has a much larger configuration space; no claim that a small chain handles it.'),
                 ('omni-row-2067','excluded_material','Public townspeople/goon game lacks transition rules; not counted as validated recurring demand.')])]
    jobs=[]
    for i,s in enumerate(specs,1):
        tid=s.pop('source');rels=s.pop('relations')
        assert qualified[tid]['eligible_for_new_acquisition']
        event=byid[tid];validate_public_source(event['public_source'])
        related=[dict(task_id=t,relation=r,role_in_answer=reason,old_verdict=byid[t]['final_math_verdict'],
                      public_problem_sha256=fingerprint(byid[t]['public_source']['problem'])) for t,r,reason in rels]
        job=dict(s,job_id='job_'+str(i),rank=i,source_task_id=tid,
            source_event_sha256=fingerprint(event),source_qualification_sha256=fingerprint(qualified[tid]),
            related_training_tasks=related,
            direct_demand_count=sum(r['relation']=='direct' for r in related),
            ranking_basis='Direct recurring operations first, then partial/conditional opportunities; source correctness independently checked before selection. No future tasks inspected.',
            teacher_attempt_limit=2,deterministic_compile_model_calls=0,
            estimated_learning_model_calls=[1,2],max_validation_workers_per_job=30,
            historical_source_note=('Correct provisional text regressed to a wrong final answer; no existing verified callable absorption implementation in L0.' if tid=='omni-row-2363' else 'Locked real Actor final answer is mathematically incorrect.'))
        immutable(RUN/'learning_sources'/f'{job["job_id"]}.json',event);jobs.append(job)
    immutable(RUN/'Selected_Learning_Jobs.json',jobs)
    immutable(RUN/'Demand_Priority.json',dict(jobs=jobs,unselected=[
        dict(mechanism='digit-constrained sum pairs',source='math-train-counting_and_probability-392',
             reason='Trusted source and archived wrong program retained. Other training digit tasks constrain single numbers, palindromes or digit sums; not counted as repetitions of this exact two-addend operation. Lower priority than the selected direct recurring demands.'),
        dict(mechanism='tournament score-sequence count',source='omni-row-1069',
             reason='Trusted failure. One broader tournament probability task exists, but its requirement differs; old unexecuted candidate remains archived, not labeled mathematically incorrect.'),
        dict(mechanism='Hamilton paths',source='omni-row-2536',reason='Reuse the existing unchanged restricted draft. No reacquisition or Hamilton-specific evaluation quota.')],
        broader_review='All 200 old public training problems reviewed for demand; only the 23 old FAIL labels received source-qualification audit.',
        no_new_evaluation_problem_access=True))
    sources=read(REPO/'runs/artifact_transfer_v2_20261121/Rules_Freeze.json')['data_sources']
    sources=[s for s in sources if Path(s['path']).stem in prior.data.SUBJECTS or s['dataset']=='KbsdJames/Omni-MATH']
    for s in sources:
        if sha(s['path'])!=s['sha256']:raise ValueError('DATASET_VERSION_DRIFT')
    immutable(RUN/'Panel_Selection_Rules.json',dict(
        version='independent-natural-multimechanism-panel-v1',sources=sources,seed='natural-multimechanism-20261123',
        task_order='sha256(canonical([seed,dataset_revision,task_id])) ascending',
        source_read_gate='Package_Freeze.json must exist with at least one new verified mechanism before new public/reference problem loading.',
        domains=list(prior.data.SUBJECTS),max_source_candidates_reviewed=600,
        exposure='Exclude all prior exposed/reserved IDs, exact normalized text, digit-masked families, and >=0.85 masked 4-gram Jaccard neighbors. Explicitly exclude old training200 and future200.',
        lineage='Natural source rows only; one item per known source/text family; record original source provenance and unresolved lineage. A different ID alone is insufficient.',
        no_generation=True,no_retranscription_fill=True,maximum_per_new_mechanism=16,maximum_controls=24,
        relevance='Host labels AFTER package freeze from public problem, frozen contracts and an independent scoring-side solution. No baseline pilot or candidate execution on selection problems.',
        labels=['DIRECT_OR_REQUIRED_INTERMEDIATE','NOT_APPLICABLE','UNCERTAIN'],
        primary_assignment='Among applicable NEW mechanisms, first by frozen job rank. Keep all additional labels; count task once. Controls must be not applicable to every increment including Hamilton.',
        completeness='Exclude missing figures/options/context, contradictory public conditions, ambiguous sample spaces, inconsistent references and unreliable scoring. Store every reviewed inclusion/exclusion reason.',
        scoring='Exact rational/integer scalar only, existing exact-scalar-v2. Reject genuine multiple-valid-answer, estimate/tolerance, symbolic/unit ambiguities rather than silently accepting one reference. No new scorer after outputs.',
        independent_solution='Each accepted row requires a host-reviewed derivation/witness distinct from candidate outputs; private solution stays separate.',
        quotas='16 per new qualified mechanism +24 controls; shrink if exhausted, never replace with generated variants or prior exposed tasks.',
        statistics='Related/control and mechanism strata primary; overall enriched-panel score descriptive only.',
        repeats=2,groups=['B','R'],no_future_feedback_to_learning=True))
    immutable(RUN/'Price_Precheck.json',dict(checked_utc_date='2026-11-23',
        official_url='https://api-docs.deepseek.com/quick_start/pricing/',
        actor=dict(model='deepseek-flash',documented_version='DeepSeek-V4.1-Flash-1017',input_peak=0.30,output_peak=1.20),
        teacher=dict(model='deepseek-v4-pro',documented_version='DeepSeek-V4-Pro-0813',input_peak=1.32,output_peak=3.96),
        unit='USD per million tokens',actual_supplier_bill_usd=None,
        alias_version_check='Record response model and system fingerprint; documentation name is not a guarantee of immutable provider weights.'))
    return dict(jobs=len(jobs),real_model_requests=0)


def budget_preview():
    jobs=len(read(RUN/'Selected_Learning_Jobs.json'));n=16*jobs+24;actor=n*4*4;teacher=2*jobs
    actor_upper=actor*(32768*.30+4096*1.20)/1e6
    teacher_upper=teacher*(65536*1.32+12288*3.96)/1e6
    reserve=(actor*math.ceil(36864*1.2)+teacher*math.ceil(77824*3.96))/1e6
    return dict(max_new_mechanisms=jobs,max_tasks=n,repeats=2,groups=2,max_episodes=n*4,
        actor_requests=actor,learning_requests=teacher,total_model_requests=actor+teacher,
        user_learning_planning_cap=9,deterministic_compiler_model_calls=0,unused_compile_slots_nontransferable=3,
        teacher_attempts_per_job=2,actor_input_proxy_upper=32768,actor_output_tokens=4096,
        teacher_input_proxy_upper=65536,teacher_output_tokens=12288,
        diagnostic_worker_cap=8,diagnostic_workers_used=read(RUN/'diagnostic/Result.json')['worker_calls'],
        acquisition_and_preparation_worker_cap=96,preparation_workers_used=read(RUN/'Acceptance.json')['real_worker_calls'],
        acquisition_worker_cap_remaining=96-read(RUN/'Acceptance.json')['real_worker_calls'],
        evaluation_worker_cap=n*8,total_worker_planning_cap=8+96+n*8,
        evaluation_host_scores=n*4,acquisition_host_scores_max=2*2*jobs,
        public_parameter_reference_cases_max=8*2*jobs,
        max_cost_microusd=math.ceil(reserve)*1000000,wall_seconds=43200,
        absolute_deadline_utc=DEADLINE,concurrency=1,
        supplier_classified_peak_upper_usd=actor_upper+teacher_upper,
        ledger_conservative_reservation_upper_usd=reserve,actual_supplier_bill_usd=None,
        no_old_balance_reuse=True,unused_stage_budgets_nontransferable=True,
        smaller_panel='Actor<=16*actual_tasks; tools<=8*actual_tasks; no spending unused slots on other runs or repairs.')


def transport_config(plan):
    b=plan['budget']
    return dict(absolute_deadline_utc=b['absolute_deadline_utc'],network=plan['network_policy'],
        actor=dict(model=plan['actor_model'],input_token_upper=32768,output_tokens=4096,request_bytes=32768),
        teacher=dict(model=plan['teacher_model'],input_token_upper=65536,output_tokens=12288,request_bytes=65280),
        budget=dict(actor_calls=b['actor_requests'],teacher_calls=b['learning_requests'],
                    model_rates=dict(actor=[300000,1200000],teacher=[1320000,3960000])))


def account(plan):
    b=plan['budget'];tools=b['acquisition_worker_cap_remaining']+b['evaluation_worker_cap']
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['total_model_requests'],max_tokens=b['actor_requests']*36864+b['learning_requests']*77824,
        max_tools=tools,max_cost_microusd=b['max_cost_microusd'],token_rate_microusd_per_million=1200000,
        model_rates={'teacher':[3960000,3960000]},tool_cost_upper_microusd=0,
        max_tool_milliseconds=tools*15000,tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])


def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint=plan['endpoint'],actor_model=plan['actor_model'],teacher_model=plan['teacher_model'],
        max_learning_requests=b['learning_requests'],max_actor_requests=b['actor_requests'],
        max_tasks=b['max_tasks'],max_episodes=b['max_episodes'],
        max_acquisition_and_preparation_workers=96,max_evaluation_workers=b['evaluation_worker_cap'],
        max_host_evaluation_scores=b['evaluation_host_scores'],max_cost_microusd=b['max_cost_microusd'],
        wall_seconds=b['wall_seconds'],absolute_deadline_utc=b['absolute_deadline_utc'],
        conditional_scope='No new qualified mechanism => no evaluation. Package then panel frozen under root rules before Actor evaluation. Normal host reference/selection reviews included; no extra model entry.')


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_EXPLICIT_RUN_AUTHORIZATION_REQUIRED')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_HASH_BUDGET_AUTHORIZATION_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=sha(path):
        raise PermissionError('MATCHED_USER_AUTHORIZATION_RECORD_REQUIRED')


def freeze():
    if (RUN/'Freeze.json').exists():raise ValueError('ALREADY_FROZEN')
    audit.preserve()
    if not read(RUN/'Acceptance.json')['passed']:raise ValueError('OFFLINE_ACCEPTANCE_REQUIRED')
    b=budget_preview();immutable(RUN/'Budget_Preview.json',b)
    from multimechanism_learning import capacity_preview,INSTRUCTIONS
    immutable(RUN/'Learning_Capacity_Preview.json',capacity_preview())
    sources={str(p.relative_to(REPO)):sha(p) for p in (REPO/'FlowEvo/src').rglob('*.py')}
    inherited=prior.verify()
    sources.update(inherited['sources'])
    for rel in SCRIPTS+['scripts/archived_math_contract_normalizer.py']:
        sources[rel]=sha(REPO/rel)
    sources[str((OUT/'Multimechanism_Protocol.md').relative_to(REPO))]=sha(OUT/'Multimechanism_Protocol.md')
    inputs={str(p.relative_to(RUN)):sha(p) for p in RUN.rglob('*') if p.is_file()}
    plan=dict(version='natural-multimechanism-v1',run_id=RUN.name,sources=sources,frozen_inputs=inputs,
        policy=asdict(POLICY),actor_system=SYSTEM,public_record_policy=RECORD_VERSION,
        learning_instructions=INSTRUCTIONS,worker=prior.old.backend().manifest(),
        network_policy=inherited['network_policy'],endpoint='https://api.deepseek.com/chat/completions',
        actor_model='deepseek-flash',teacher_model='deepseek-v4-pro',
        thinking={'type':'disabled'},temperature=0.0,provider_seed=None,budget=b,
        selected_jobs=read(RUN/'Selected_Learning_Jobs.json'),
        baseline='Actual original train-time L0',enhanced='Same L0 + unchanged Hamilton + newly qualified operations',
        child_freezes='Package_Freeze then Panel_Freeze; identities linked to root. No future materials before Package_Freeze.',
        other_model_entrypoints=[],native_success_learning=False,
        model_callgraph=['existing AcquisitionScheduler -> run-local Teacher projection -> PilotTransport',
                         'existing NoGoldMathController -> DurableSolver -> NoGoldSolverChannel'],
        interruption='SEND_UNKNOWN/unsettled accounting/drift => global stop, never automatically resend. Known pre-send loss consumes scheduled attempt, records incomplete, no free rerun.',
        analysis=dict(unit='independent natural task; two repeats stay clustered in same family',
            primary=['related','not-applicable-controls','new mechanism strata'],bootstrap_samples=10000,seed=2026112301,
            family_sensitivity='source collection / domain',unknowns='retain in PASS/all denominator and report bounds'))
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return dict(status='PREPARED_FROZEN_NOT_AUTHORIZED',protocol_sha256=fingerprint(plan),budget=b)


def verify(history=True):
    plan=read(RUN/'Freeze.json')
    if fingerprint(plan)!=read(RUN/'Freeze_Receipt.json')['protocol_sha256']:raise ValueError('ROOT_PROTOCOL_DRIFT')
    for name,digest in plan['sources'].items():
        if sha(REPO/name)!=digest:raise ValueError('SOURCE_DRIFT:'+name)
    for name,digest in plan['frozen_inputs'].items():
        if sha(RUN/name)!=digest:raise ValueError('INPUT_DRIFT:'+name)
    if prior.old.backend().manifest()!=plan['worker'] or asdict(POLICY)!=plan['policy']:raise ValueError('EXECUTION_CONDITION_DRIFT')
    if history:audit.preserve()
    return plan


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','freeze','verify','run','report'])
    parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command=='prepare':result=prepare_jobs()
    elif args.command=='freeze':result=freeze()
    elif args.command=='verify':result=dict(status='VERIFIED',protocol_sha256=fingerprint(verify()))
    elif args.command=='run':
        from run_multimechanism_natural import run
        result=run(args.authorization)
    else:
        from report_multimechanism_natural import report
        result=report()
    print(canonical(result))
