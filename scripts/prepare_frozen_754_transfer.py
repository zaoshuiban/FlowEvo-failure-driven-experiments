"""New fixed B/D/R experiment; preparation and identity checks, no acquisition."""
import argparse
import datetime as dt
import json
import math
import re
from pathlib import Path
from types import SimpleNamespace

import prepare_error_step_acquisition as origin
import natural_failure_data as data
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from run_natural_failure_acquisition import copy_library

REPO=origin.REPO
RUN=REPO/'runs/frozen_754_transfer_20261124'
OUT=REPO/'reports'/RUN.name
LIVE=RUN/'real_01'
read,sha=origin.read,origin.sha
POLICY=origin.p.POLICY
CODE_SHA='ae2a81c14872149785e92e4705d17f6328465f9ae35a5bfbcf6fce291657de9b'
CONTRACT_SHA='f4bf7004e7d71177d7fd883371a7ac6b554a163e6e2e531359cb1a13da17700d'
DEADLINE='2026-11-28T15:59:59+00:00'
HINT=r'(?i)\b(omino|ominoes|domino|dominoes|tiling|tilings|tiled|tiles|monomer|fibonacci|ladder)\b|two[- ]rows|two[- ]strips|2\s*(?:by|\\times|[x×])'


def base():return read(RUN/'Baseline/Cards.json')
def added():return read(RUN/'Increment/Cards.json')
def cards(group):return base()+added() if group=='R' else base()
def catalog(group):return origin.p.prior.catalog(cards(group))


def initialize():
    if (RUN/'Selection_Initialization.json').exists():return verify_initial()
    origin.verify()
    assert read(origin.RUN/'postrun/Closure.json')['review_complete']
    manifest=read(origin.RUN/'Qualified_Draft_Manifest.json')
    assert manifest['qualified_count']==1
    card=manifest['artifacts'][0]['card']
    attempt=origin.LIVE/'jobs/layout_754/attempt_1'
    delivery=read(attempt/'Checks.json')['candidate']
    assert sha(card['code_path'])==CODE_SHA
    assert fingerprint(card['operation_contracts'][card['helper_name']])==CONTRACT_SHA
    assert delivery['code']==Path(card['code_path']).read_text()
    baseline=copy_library(origin.base(),RUN/'Baseline')
    increment=copy_library([card],RUN/'Increment')
    immutable(RUN/'Baseline/Cards.json',baseline)
    immutable(RUN/'Increment/Cards.json',increment)
    immutable(RUN/'Frozen_754_Delivery.json',delivery)
    # Verbatim substantive knowledge; no new example, task hint or changed scope.
    knowledge=dict(presentation='Frozen skill knowledge only. This entry does not register a callable tool. Only operation IDs present in the actual catalog are callable.',
        operation_name=delivery['entry_point'],operation_id=card['primitive_id'],
        contract=delivery['operations'][delivery['entry_point']],usage_guide=delivery['usage_guide'],
        original_learning_reason=delivery['reason'],original_research_note=delivery['research_note'])
    immutable(RUN/'Frozen_Knowledge.json',knowledge)
    required=[origin.RUN/'Qualified_Draft_Manifest.json',origin.RUN/'Baseline_Manifest.json',
        origin.RUN/'Training_Reference_Disclosure.json',origin.OUT/'Error_Step_Acquisition_Result.md',
        origin.OUT/'Error_Step_Acquisition_Result.json',attempt/'Full_Provider_Response.json',
        attempt/'Checks.json',attempt/'source.json',attempt/'Validation.json',attempt/'Compiled_Call.json',
        attempt/'Compiler_Public_Trace.json',attempt/'Error_Coverage_Validation.json']
    protected={str(f.relative_to(REPO)):sha(f) for root in (origin.RUN,origin.OUT)
               for f in root.rglob('*') if f.is_file() and f.suffix!='.lock'}
    sources=read(origin.p.RUN/'Panel_Selection_Rules.json')['sources']
    for s in sources:assert sha(s['path'])==s['sha256']
    rules=dict(version='754-fixed-bounded-search-v1',sources=sources,seed=RUN.name,
        traversal='One full scan of these5 pinned source files, at most12000 rows. No web task search or pool extension.',
        ordering='sha256(canonical([seed,dataset_revision,task_id])) ascending',
        domains=list(data.SUBJECTS),related_public_regex=HINT,
        maximum_related_full_reviews=80,maximum_control_full_reviews=20,
        selection='After exposure/material/scalar prefilters and masked-family/near dedup, review related queue in order. First12 credible whole-task/legal-subquantity opportunities, first6 credible confusable boundaries. Review first20 no-hint controls; first6 reliable unrelated tasks.',
        exposure='Exclude IDs and normalized text, masked numeric families, masked4gram Jaccard>=0.85 against all recorded exposures/reservations. Explicitly exclude old754/1216 and37-panel identities.',
        independence='Natural dataset rows retain original source field. Exact/near/translated/known derived problem family excluded; uncertain original contest identity is disclosed, never treated as proven independence.',
        scalar='Existing exact scalar protocol; complete statement, exact unique scalar, independent reference consistency required. No images/missing definitions or unsupported approximations.',
        mapping='Actual frozen2-row monomer/horizontal-domino function only; alternative domains require a private explicit bijection/identity. Candidate is not executed on new tasks during selection.',
        target=dict(applicable_natural=12,boundary=6,unrelated=6),
        scarce_rule='If fewer than6 applicable natural tasks or fewer than3 known/normalized source families, limit boundary and unrelated strata to3 each; include at most2 separately labeled constructed probes below. Never fill independent natural count with variants.',
        constructed_fallback=[dict(task_id='constructed-754-perimeter-v1',family_id='derived:omni-row-754',
            purpose='Infer public width from perimeter, then whole-layout count; constructed derivative, not independent natural.',
            problem='A rectangular board has exactly two rows of unit cells and perimeter 16 units. It is tiled with 1-by-1 squares and 1-by-2 horizontal rectangles, with no overlap and no gaps. How many tilings are possible?'),
            dict(task_id='constructed-754-identical-rows-v1',family_id='derived:omni-row-754',
            purpose='Whole-layout count is a legal intermediate in a probability; requires further reasoning. Same derived family.',
            problem='A 2-by-8 rectangle is tiled using 1-by-1 squares and 1-by-2 horizontal rectangles. A tiling is selected uniformly from all such tilings. What is the probability that the arrangements of tiles in the two rows are identical?')],
        search_end='Stop after the fixed queues, even if no natural applicable item qualifies. No Actor or candidate-result based replacement.',
        no_model_selection=True,no_teacher=True)
    immutable(RUN/'Selection_Rules.json',rules)
    immutable(RUN/'Preservation.json',protected)
    artifact=dict(operation_id=card['primitive_id'],source_sha256=CODE_SHA,contract_sha256=CONTRACT_SHA,
        original_source=card['code_path'],copied_source=increment[0]['code_path'],
        source_adapter_sha256=fingerprint(delivery['source_adapter_code']),
        adapter_byte_sha256=__import__('hashlib').sha256(delivery['source_adapter_code'].encode()).hexdigest(),
        dependencies=card['executable_dependencies'],status='draft',global_activation=False,
        baseline=origin.p.prior.catalog(baseline),knowledge_sha256=fingerprint(knowledge),
        origin_evidence=[dict(path=str(f),sha256=sha(f)) for f in required],
        original_permission='training_support in natural_error_step_acquisition_20261124',
        new_permission='To be created for exact selected panel IDs, R only; B/D keep only5 tools. Source adapter never dispatched on new tasks.',
        scope='Exactly2 rows; 1x1 and horizontal1x2 tiles only; no holes/coupling. Width0..1000; whole-board count. Agent identifies applicability.',
        annotation='D/R receive identical verbatim original contract,guide,example,reason,research_note. R catalog additionally registers the unchanged callable; catalog duplication cost retained.')
    immutable(RUN/'Frozen_754_Artifact_Manifest.json',artifact)
    files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    immutable(RUN/'Selection_Initialization.json',dict(files=files,rules_sha256=fingerprint(rules),
        created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),fresh_pool_not_yet_read=True,real_model_requests=0))
    return verify_initial()


def verify_initial():
    origin.verify()
    init=read(RUN/'Selection_Initialization.json')
    for rel,h in init['files'].items():
        if sha(RUN/rel)!=h:raise ValueError('INITIAL_ASSET_DRIFT:'+rel)
    for rel,h in read(RUN/'Preservation.json').items():
        if sha(REPO/rel)!=h:raise ValueError('PRIOR_RUN_CHANGED:'+rel)
    for c in base()+added():assert sha(c['code_path'])==c['source_sha256']
    return init


def candidates():
    verify_initial()
    dest=RUN/'selection/Public_Candidates.json'
    if dest.exists():return read(RUN/'selection/Counts.json')
    import multimechanism_panel as m
    m.p=SimpleNamespace(REPO=REPO,RUN=RUN,prior=origin.p.prior,read=read,sha=sha)
    m.exposure_snapshot()
    texts=set(read(RUN/'private/Exposure_Texts.json'));ids=set(read(RUN/'private/Exposure_Ids.json'))
    assert {'omni-row-754','omni-row-1216'}<=ids
    masks={data.mask(t) for t in texts};near=data.NearIndex()
    for t in sorted(texts):near.add(t,'old:'+fingerprint(t))
    rules=read(RUN/'Selection_Rules.json');funnel=[];eligible=[];count=0
    import pyarrow.parquet as pq
    for s in rules['sources']:
        path=Path(s['path']);assert sha(path)==s['sha256']
        rows=pq.read_table(path).to_pylist() if path.suffix=='.parquet' else [json.loads(l) for l in path.read_text().splitlines()]
        for i,row in enumerate(rows):
            count+=1
            if count>12000:raise ValueError('FIXED_POOL_ROW_CAP')
            tid=f'math-train-{path.stem}-{i}' if path.suffix=='.parquet' else f'omni-row-{i}'
            problem=row['problem'];domain=data.SUBJECTS.get(path.stem) if path.suffix=='.parquet' else data.subject(row)
            reason=None
            if domain is None:reason='OUTSIDE_FIXED_DOMAINS'
            elif tid in ids or 'hard140-'+tid in ids or data.norm(problem) in texts or 'hash:'+fingerprint(problem) in ids or 'hash:'+fingerprint(data.norm(problem)) in ids:reason='EXPOSED_OR_RESERVED'
            elif data.mask(problem) in masks:reason='EXPOSED_NUMERIC_FAMILY'
            elif near.match(problem):reason='EXPOSED_NEAR_FAMILY'
            elif re.search(r'(?i)\[asy\]|<img|!\[|\b(diagram|shown below|shown in|pictured|figure|shaded|previous problem|following choices|estimate|approximate|round(?:ing|ed)?|nearest|prove|show that)\b',problem):reason='MATERIAL_OR_SCALAR_UNSUPPORTED'
            if reason:funnel.append(dict(task_id=tid,reason=reason));continue
            ref=data.reference(row['solution'] if path.suffix=='.parquet' else '\\boxed{'+row['answer']+'}')
            if not ref:funnel.append(dict(task_id=tid,reason='NO_EXACT_SCALAR_REFERENCE'));continue
            meta=dict(task_id=tid,problem=problem,problem_sha256=fingerprint(problem),normalized_text=data.norm(problem),
                dataset=s['dataset'],revision=s['revision'],source_file=str(path),source_sha256=s['sha256'],row=i,
                original_source=row.get('source'),family_id='text-family:'+fingerprint(data.mask(problem)),
                provenance_status='DATASET_NATURAL_ORIGINAL_CONTEST_ID_NOT_YET_CONFIRMED',kind='natural',
                order_key=fingerprint([rules['seed'],s['revision'],tid]),hint=bool(re.search(HINT,problem)))
            private=dict(task_id=tid,gold_answer=ref['canonical_answer'],original_solution=row['solution'],
                original_solution_sha256=fingerprint(row['solution']))
            eligible.append((meta,private))
    queues={'related':[],'control':[]};refs={};within=data.NearIndex();seen=set()
    for meta,ref in sorted(eligible,key=lambda z:z[0]['order_key']):
        tid=meta['task_id'];queue='related' if meta['hint'] else 'control'
        if meta['family_id'] in seen or within.match(meta['problem']):funnel.append(dict(task_id=tid,reason='WITHIN_POOL_FAMILY_DUPLICATE'));continue
        seen.add(meta['family_id']);within.add(meta['problem'],tid)
        cap=80 if queue=='related' else 20
        if len(queues[queue])>=cap:funnel.append(dict(task_id=tid,reason='FIXED_FULL_REVIEW_LIMIT_NOT_ASSESSED'));continue
        queues[queue].append(meta);refs[tid]=ref
    selected=queues['related']+queues['control']
    immutable(dest,selected);immutable(RUN/'selection/private/References.json',refs)
    immutable(RUN/'selection/Queues.json',{k:[r['task_id'] for r in v] for k,v in queues.items()})
    immutable(RUN/'selection/Funnel.json',funnel)
    from collections import Counter
    result=dict(source_rows_scanned=count,eligible_rows=len(eligible),full_review_candidates=len(selected),
        related=len(queues['related']),control=len(queues['control']),exclusions=dict(Counter(r['reason'] for r in funnel)),
        fresh_candidate_execution=0,real_model_requests=0,no_additional_pool_search_allowed=True)
    immutable(RUN/'selection/Counts.json',result);return result


def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',model='deepseek-flash',
        tasks=b['tasks'],applicable_natural_tasks=0,constructed_tasks=2,boundary_natural_tasks=3,unrelated_natural_tasks=3,
        groups=['B','D','R'],repeats=2,episodes=b['episodes'],actor_requests=b['actor_requests'],
        teacher_requests=0,acquisition_requests=0,revision_requests=0,compiler_model_requests=0,scoring_model_requests=0,
        max_formal_workers=b['formal_worker_cap'],max_new_operation_workers=b['new_operation_worker_cap'],
        max_preparation_workers=10,preparation_workers_used=3,max_host_scores=b['host_scores'],
        max_cost_microusd=b['max_cost_microusd'],wall_seconds=b['wall_seconds'],absolute_deadline_utc=DEADLINE,
        primary_natural_transfer_endpoint='NOT_ESTIMABLE_ZERO_APPLICABLE_NATURAL_TASKS',
        data_scope='Frozen public problems; actual5/6-tool contract catalogs; identical original754 knowledge/guide/example forD/R; own episode Actor records and public Worker feedback. No private labels, task-specific parameters, answers, reference/scorer code.1216 feedback remains unsent.')


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED_USER_SECTION_6')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_PANEL_AND_BUDGET_GRANT_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=sha(path):
        raise PermissionError('USER_GRANT_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')


def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    verify_initial()
    panel=read(RUN/'Frozen_754_Panel.private.json');accept=read(RUN/'Acceptance.json')
    assert accept['passed'] and accept['real_model_requests']==0 and accept['real_worker_calls']==3
    assert read(RUN/'1216_feedback/Audit.json')['real_model_requests']==0
    from frozen_754_runtime import capacity
    from code_math.no_gold import PublicMathTask
    from dataclasses import asdict
    ids=[x['task_id'] for x in panel['tasks']];n=len(ids);schedule=[]
    orders=[['B','D','R'],['R','D','B'],['D','R','B'],['B','R','D'],['R','B','D'],['D','B','R']]
    for i,tid in enumerate(ids):
        for repeat in range(2):
            for group in orders[(2*i+repeat)%6]:
                schedule.append(dict(sequence=len(schedule),task_id=tid,repeat=repeat,group=group,
                    episode_id=f'{RUN.name}/{tid}/r{repeat}/{group}'))
    immutable(RUN/'Schedule.json',schedule)
    for group in ('B','D','R'):
        immutable(RUN/'permissions'/f'{group}.json',origin.p.prior.permission(cards(group),ids,2,'fixed_library_evaluation',RUN.name))
    immutable(RUN/'Permission_Change.json',dict(old='Original training_support only',new='New Run fixed_library_evaluation for exactly8 panel IDs;2 calls per episode; R only registers754.',
        old_permission_unchanged=True,global_status='draft',B_and_D_identical_five_tool_grants=True,
        new_permission_refs={g:str(RUN/'permissions'/f'{g}.json') for g in ('B','D','R')}))
    capacities=[dict(task_id=x['task_id'],**capacity(PublicMathTask.parse({'task_id':x['task_id'],'problem':x['problem']}),g)) for x in panel['tasks'] for g in ('B','D','R')]
    immutable(RUN/'Panel_Capacity.json',capacities)
    requests=n*24;reserve=requests*math.ceil(36864*1.2)
    budget=dict(tasks=n,episodes=n*6,repeats=2,actor_requests=requests,total_model_requests=requests,
        teacher_requests=0,acquisition_requests=0,revision_requests=0,compiler_model_requests=0,scoring_model_requests=0,
        input_upper=32768,output_upper=4096,formal_worker_cap=n*12,new_operation_worker_cap=n*4,
        preparation_worker_cap=10,preparation_workers_used=3,combined_worker_cap=n*12+10,
        host_scores=n*6,fixture_host_scores=3,max_cost_microusd=math.ceil(reserve/1e6)*1000000,
        supplier_classified_peak_upper_usd=requests*(32768*.30+4096*1.20)/1e6,
        ledger_conservative_reservation_upper_microusd=reserve,wall_seconds=28800,absolute_deadline_utc=DEADLINE,
        no_closed_budget_reuse=True,unused_budget_nontransferable=True,concurrency=1)
    immutable(RUN/'Budget_Preview.json',budget)
    immutable(RUN/'Price_Precheck.json',dict(checked_utc_date='2026-11-24',official_url='https://api-docs.deepseek.com/quick_start/pricing/',
        actual_model='deepseek-flash',documented_version='DeepSeek-V4.1-Flash-1017',input_peak_cache_miss=.30,
        input_peak_cache_hit=.006,output_peak=1.20,unit='USD per million tokens',not_an_invoice=True))
    immutable(RUN/'Historical_Costs.json',dict(acquisition_run=str(origin.RUN),
        complete_previous_run=read(origin.OUT/'Error_Step_Acquisition_Result.json')['costs'],
        selected_754_teacher_calls=2,selected_754_known_usage_peak_uncached_estimate_usd=.03304224,
        all_two_job_acquisition_teacher_calls=5,all_two_job_known_usage_peak_uncached_estimate_usd=.082368,
        previous_source_actor_check_usd=.0169899,
        note='Selected754 includes both first draft and revision, not only final success. Full previous two-job cost includes failed1216 attempts. Five-tool historical acquisition/selection and human/infrastructure dollars not fully attributable; no from-zero cost claim.'))
    protocol=OUT/'Frozen_754_Transfer_Protocol.md'
    if not protocol.exists():raise ValueError('REVIEWABLE_PROTOCOL_REQUIRED')
    sources={str(f.relative_to(REPO)):sha(f) for f in (REPO/'FlowEvo/src').rglob('*.py')}
    sources.update(read(origin.RUN/'Freeze.json')['scripts']);sources.update(read(origin.RUN/'Freeze.json')['inherited'])
    for name in ['prepare_frozen_754_transfer.py','review_frozen_754_panel.py','frozen_754_runtime.py','run_frozen_754_transfer.py','repair_1216_feedback_offline.py','report_frozen_754_transfer.py']:
        sources['scripts/'+name]=sha(REPO/'scripts'/name)
    sources[str(protocol.relative_to(REPO))]=sha(protocol)
    # Command stdout can still be appended after freeze() returns. Durable JSON
    # receipts and all experiment assets are pinned; transient logs are not.
    files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file() and f.suffix not in {'.lock','.log'}}
    plan=dict(run_id=RUN.name,role=panel['scope'],task_counts=panel['counts'],
        actor_model='deepseek-flash',policy=asdict(POLICY),network_policy=read(origin.RUN/'Freeze.json')['network_policy'],
        request_deadline_seconds=600,cleanup_seconds=10,unknown_policy='GLOBAL_STOP_PRESERVE_RESERVATION_NO_RESEND',
        groups=dict(B='C5',D='C5+frozen knowledge, no new registration',R='C5+same knowledge+frozen754 callable'),
        primary='R-B final success-rate difference over ALL applicable NATURAL tasks; N=0, NOT_ESTIMABLE.',
        secondary=['D-B','R-D','costs','boundary misuse/negative transfer'],
        statistics=dict(point='Mean of two episode pass indicators within each task, then mean paired task differences; no any-repeat success metric.',
            incomplete='PASS,FAIL,UNVERIFIED,INFRASTRUCTURE_MISSING,NOT_STARTED separate. All frozen units retained; report worst/best difference from unknown outcomes. Complete-pair subset supplementary only.',
            interval='Task/family-cluster percentile bootstrap,10000 samples,seed75420261124; both repeats stay in cluster. For fewer than2 families, report interval NOT_ESTIMABLE rather than degenerate confidence. Missing-data bounds separate from sampling intervals.',
            families='Known derived754 probes form one cluster. Natural original contest identity is uncertain; normalized/known source family aggregation is a limited proxy.'),
        budget=budget,sources=sources,files=files,teacher_calls=0,no_online_learning=True)
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return verify()


def verify():
    verify_initial();plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for rel,h in plan['sources'].items():
        if sha(REPO/rel)!=h:raise ValueError('FROZEN_SOURCE_DRIFT:'+rel)
    for rel,h in plan['files'].items():
        if sha(RUN/rel)!=h:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    return plan


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','candidates','verify_initial','freeze','verify','run','report'])
    parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command=='run':
        from run_frozen_754_transfer import run
        result=run(args.authorization)
    elif args.command=='report':
        from report_frozen_754_transfer import report
        result=report()
    else:result=globals()[args.command]()
    print(canonical(result))
