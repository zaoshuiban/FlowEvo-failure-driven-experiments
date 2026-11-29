"""Freeze two existing skills and controlled full tasks; never acquire new code."""
import argparse
import datetime as dt
import hashlib
import json
import math
import sys
from pathlib import Path
from dataclasses import asdict
REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'FlowEvo/src'),str(REPO/'runs/taco_function_acquisition_20261120/preparation/python_deps')]
import prepare_training_demand_transfer as prior
import prepare_natural_failure_acquisition as permission_api
import demand_aligned_observation as obs
from catalog_resource_policy import CatalogResourcePolicy
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from run_natural_failure_acquisition import copy_library
from code_math.no_gold import PublicMathTask
RUN=REPO/'runs/fixed_skill_value_20261127'
LIVE=RUN/'real_01'
OUT=REPO/'reports'/RUN.name
DEADLINE='2026-11-30T15:59:59+00:00'
POLICY=prior.POLICY

def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def cards(group):
    if group not in ('B','R'):raise ValueError('FIXED_GROUP_REQUIRED')
    return read(RUN/'Baseline/Cards.json')+(read(RUN/'Increment/Cards.json') if group=='R' else [])
def policy():return CatalogResourcePolicy(read(RUN/'Resource_Config.json'))
def catalog(cs):return policy().catalog(cs)

def initialize():
    if (RUN/'Artifact_Manifest.json').exists():return verify_initial()
    OUT.mkdir(parents=True,exist_ok=True)
    adm=REPO/'runs/nonattacking_admission_v2_20261127'
    selected=read(adm/'real_01/Selected_Draft_Manifest.json')
    assert selected['stage']=='IMPLEMENT' and selected['identity']['source_sha256']=='238d1871e7ef4d67cec73b9a705a35906182f414112a0b0d8e8184135b32b196'
    af=read(adm/'real_01/Artifact_Freeze.json')
    assert fingerprint(af)==read(adm/'real_01/Artifact_Freeze_Receipt.json')['artifact_freeze_sha256']
    for f,h in af['files'].items():assert sha(f)==h,f
    old=REPO/'runs/natural_training_demand_transfer_20261125'
    mod=next(a for a in read(old/'Qualified_Draft_Manifest.json') if a['job_id']=='modular_sum')
    v=read(mod['validation_ref']);assert v['qualified'] and v['source']['passed'] and all(x['passed'] for x in v['parameter_checks']) and v['compiled']['passed']
    assert mod['card']['source_sha256']=='cc97b5d6fec942e95a8204d5e84debb7b18452e9afce2f33e3b72f0a55d0b0f5'
    base=read(adm/'Baseline/Cards.json');adds=[selected['card'],mod['card']]
    protected={str(adm/'real_01/Selected_Draft_Manifest.json'):sha(adm/'real_01/Selected_Draft_Manifest.json'),str(old/'Qualified_Draft_Manifest.json'):sha(old/'Qualified_Draft_Manifest.json')}
    protected.update(af['files'])
    for f in (mod['validation_ref'],mod['checks_ref'],mod['original_response_ref'],mod['compiled_ref']):protected[str(f)]=sha(f)
    for c in base+adds:
        assert sha(c['code_path'])==c['source_sha256'];protected[c['code_path']]=c['source_sha256']
    immutable(RUN/'Selection_Rules.json',dict(version='fixed-skill-value-v1',run_id=RUN.name,
        created_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),research_role='FIXED_LEARNED_ARTIFACT_CONDITIONAL_VALUE_VALIDATION',
        selection_owner='Codex-assisted offline research design, not autonomous learning selection',
        selected_operations=['count_nonattacking_placements','mod_rem_expectation'],
        rationale='Two qualified error-derived exact computations with distinct graph-counting and residue-probability responsibilities. Construct full tasks whose core subcalculation fits their unchanged contracts; include changed-rule controls.',
        no_source_or_version_selection_by_new_outcomes=True,teacher=0,new_acquisition=0,revision=0,
        task_design='12 controlled tasks:4 related and2 boundary per mechanism. All task statements/independent exact references locked before any B/R request. No natural-original claim.',
        groups=['B','R'],repeats=1,rounds=4,tool_calls_per_episode=2,
        order='Interleave related mechanisms then boundary mechanisms in generator order; alternate B-first/R-first by task index.',
        stop='Complete fixed panel or real safety/identity/time/budget/infrastructure stop; no replacement, no repeats or learning after results.',
        publication_limits='Package effect only. No D group or code-only causal attribution; family dependence disclosed; no claim of new prospective learning or natural distribution benefit.'))
    immutable(RUN/'Resource_Config.json',read(adm/'Resource_Config.json'))
    immutable(RUN/'Baseline/Cards.json',copy_library(base,RUN/'Baseline'))
    immutable(RUN/'Increment/Cards.json',copy_library(adds,RUN/'Increment'))
    immutable(RUN/'Artifact_Manifest.json',dict(protected=protected,
        records=[dict(mechanism='nonattacking',historical_identity=selected['identity'],original_manifest=str(adm/'real_01/Selected_Draft_Manifest.json'),admission='source+sixparameters+return-dependency+compiled-call'),
                 dict(mechanism='modular_sum',historical_identity=mod['candidate_identity'],original_manifest=str(old/'Qualified_Draft_Manifest.json'),source_task=mod['source_task'],validation_ref=mod['validation_ref'],compiled_ref=mod['compiled_ref'])],
        B_original_ids=[c['primitive_id'] for c in base],R_added_ids=[c['primitive_id'] for c in adds],
        original_card_source_contents_unchanged=True,global_activation=False,
        historical_information='Both are historical model-generated programs obtained from real errors with correct TRAIN references and execution feedback; no claim of pure failure-only learning.'))
    return verify_initial()

def verify_initial():
    a=read(RUN/'Artifact_Manifest.json')
    for f,h in a['protected'].items():assert sha(f)==h,f
    assert len(cards('B'))==5 and len(cards('R'))==7
    for c in cards('R'):assert sha(c['code_path'])==c['source_sha256']
    assert [c['primitive_id'] for c in cards('B')]==a['B_original_ids']
    original=read(REPO/'runs/nonattacking_admission_v2_20261127/Baseline/Cards.json')
    assert [{k:v for k,v in c.items() if k!='code_path'} for c in cards('B')]==[{k:v for k,v in c.items() if k!='code_path'} for c in original]
    return dict(status='PASS',model_requests=0)

def prepare_panel():
    verify_initial()
    if (RUN/'Panel_Freeze.json').exists():return read(RUN/'Panel_Freeze.json')
    import fixed_value_panel as panel
    immutable(RUN/'Task_Generator_Freeze.json',dict(path=str(Path(panel.__file__)),sha256=sha(panel.__file__),selection_sha256=sha(RUN/'Selection_Rules.json'),before_outcomes=True,candidate_execution_for_reference=False))
    public,meta,scoring=panel.build_panel()
    assert len(public)==len(meta)==len(scoring)==12
    assert len({x['task_id'] for x in public})==12
    # Exact/masked identity check against confirmed prior project records; no prior scores used.
    import natural_failure_data as data
    e=REPO/'runs/nonattacking_natural_transfer_v1_20261127'
    texts=read(e/'private/Exposure_Texts.json')+[t['problem'] for t in read(e/'Reviewed_Public_Tasks.json')]
    seen={data.norm(t) for t in texts};masks={data.mask(t) for t in texts}
    exposure=[]
    for t in public:
        assert data.norm(t['problem']) not in seen and data.mask(t['problem']) not in masks
        exposure.append(dict(task_id=t['task_id'],exact_or_numeric_mask_match=False,kind='CONTROLLED_HOST_CONSTRUCTED',natural_original=False,
            prior_task_outcomes_used=False,shared_mechanism_with_learning_intentional=True,
            independence='New task texts and specifications; controlled-family transfer only, not natural independent-original evidence.'))
    immutable(RUN/'Public_Tasks.json',public);immutable(RUN/'Task_Manifest.json',meta);immutable(RUN/'private/Scoring.json',scoring)
    immutable(RUN/'Exposure_Audit.json',dict(rows=exposure,prior_index_ref=str(e/'private/Exposure_Texts.json'),prior_index_sha256=sha(e/'private/Exposure_Texts.json'),task_generator_sha256=sha(panel.__file__)))
    ids=[t['task_id'] for t in public]
    schedule=[dict(sequence=2*i+j,task_id=t['task_id'],repeat=0,group=g,episode_id=f'{RUN.name}/{t["task_id"]}/r0/{g}') for i,t in enumerate(public) for j,g in enumerate(('B','R') if i%2==0 else ('R','B'))]
    immutable(RUN/'Schedule.json',schedule)
    previews=[]
    with obs.scope():
        for g in ('B','R'):
            immutable(RUN/'permissions'/f'{g}.json',permission_api.permission(cards(g),ids,2,'fixed_library_evaluation',RUN.name))
            for t in public:
                preview=policy().capacity_preview(PublicMathTask.parse(t),cards(g))
                immutable(RUN/'previews'/g/(t['task_id']+'.json'),preview)
                previews.append(dict(task_id=t['task_id'],group=g,input_upper=preview['capacity']['full_schedule_input_proxy_upper'],catalog_sha256=fingerprint(preview['catalog'])))
    immutable(RUN/'Capacity_Preview.json',previews)
    immutable(RUN/'Evaluation_Scope_Manifest.json',dict(run_id=RUN.name,task_ids=ids,R_all_tasks_same_permission=True,no_private_label_based_grant=True,global_activation=False,permission_files={g:sha(RUN/'permissions'/f'{g}.json') for g in ('B','R')}))
    b=dict(tasks=12,related=8,boundary=4,natural_tasks=0,episodes=24,actor_requests=96,teacher_requests=0,other_model_requests=0,
        formal_worker_cap=48,preparation_worker_cap=2,total_worker_cap=50,host_scores=24,
        input_proxy_upper=32768,output_tokens=4096,wall_seconds=14400,max_cost_microusd=5000000,
        absolute_deadline_utc=DEADLINE,price_url='https://api-docs.deepseek.com/quick_start/pricing/',price_checked_date='2026-11-27',
        actual_model='deepseek-flash',documented_model_version='DeepSeek-V4.1-Flash-1017',peak_input_usd_per_million=.30,peak_output_usd_per_million=1.20,
        classified_peak_upper_usd=96*(32768*.30+4096*1.20)/1e6,
        ledger_conservative_upper_usd=96*math.ceil(36864*1.2)/1e6,
        token_bound_method='Existing serializedUTF8-byte input proxy plus2048 envelope. Used conservatively as upper reservation, not observed tokenizer usage. Output4096 token cap. No cache/discount assumed.',
        actual_usage_unknown_before_run=True,old_balance_reused=False,SEND_UNKNOWN='retain full reserve and stop; no resend',before_send_allowance_seconds=640)
    immutable(RUN/'Budget_Plan.json',b)
    immutable(RUN/'Panel_Freeze.json',dict(tasks=12,groups=['B','R'],repeats=1,natural=0,controlled=12,teacher=0,models_sent=0,
        files={f:sha(RUN/f) for f in ['Public_Tasks.json','Task_Manifest.json','private/Scoring.json','Schedule.json','Exposure_Audit.json','Capacity_Preview.json','Budget_Plan.json']}))
    return read(RUN/'Panel_Freeze.json')

def freeze():
    verify_initial();assert read(RUN/'Acceptance.json')['passed']
    if (RUN/'Freeze.json').exists():return verify()
    net=read(REPO/'runs/board_counting_failure_transfer_20261126/Freeze.json')['network_policy']
    source_names=['scripts/prepare_fixed_skill_value.py','scripts/run_fixed_skill_value.py','scripts/fixed_value_panel.py','scripts/catalog_resource_policy.py','scripts/training_demand_runtime.py','scripts/demand_aligned_observation.py','scripts/request_time_guard.py','FlowEvo/src/failure_evo/math_actor_tools.py','FlowEvo/src/failure_evo/math_bounded_protocol.py','FlowEvo/src/failure_evo/math_delivery_refinement.py','FlowEvo/src/failure_evo/deadline_solver.py','FlowEvo/src/failure_evo/deadline_transport.py','FlowEvo/src/failure_evo/skill_runtime.py','FlowEvo/src/failure_evo/math_scalar_protocol.py','FlowEvo/src/failure_evo/persistent_budget.py','FlowEvo/src/code_math/no_gold.py']
    source_names += ['scripts/prepare_training_demand_transfer.py','scripts/prepare_natural_failure_acquisition.py','scripts/artifact_transfer_v2_support.py','scripts/run_natural_failure_acquisition.py','FlowEvo/src/failure_evo/workflow_protocol_v2.py','FlowEvo/src/failure_evo/math_transport.py','FlowEvo/src/failure_evo/model_api.py','FlowEvo/src/failure_evo/contracts.py','FlowEvo/src/failure_evo/evidence.py','FlowEvo/src/failure_evo/run_health.py']
    plan=dict(run_id=RUN.name,role='FIXED_LEARNED_ARTIFACT_CONTROLLED_VALUE_VALIDATION',budget=read(RUN/'Budget_Plan.json'),policy=asdict(POLICY),network_policy=net,
        actor=dict(model='deepseek-flash',thinking={'type':'disabled'},reasoning_effort='none',temperature=0,stream=False,max_tokens=4096),
        files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()},
        sources={f:sha(REPO/f) for f in source_names},no_teacher=True,no_learning=True,no_library_updates=True,
        stop_rule='No unknown resend; full time allowance before send; complete fixed schedule unless real failure, retain all missing records',
        result_rule='All12tasks as denominator; compare R-B task pairs, related/boundary and generator families separately; missing not mathematical FAIL; actual call chain separate; package effect, not code-only causality')
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return verify()

def verify():
    verify_initial();x=read(RUN/'Freeze.json');assert fingerprint(x)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for f,h in x['files'].items():assert sha(RUN/f)==h,f
    for f,h in x['sources'].items():assert sha(REPO/f)==h,f
    return x

def authorization_expected(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',actor_model='deepseek-flash',tasks=12,groups=['B','R'],repeats=1,
        episodes=24,max_actor_requests=96,max_teacher_requests=0,other_model_requests=0,formal_workers=48,preparation_workers=2,total_workers=50,
        host_scores=24,max_cost_microusd=5000000,wall_seconds=14400,absolute_deadline_utc=DEADLINE,
        data_scope='Frozen12controlled public problems, fixedC5/C5+two skill contracts, each episode own bounded public Actor records and tool feedback. No private applicability, references, solutions, source adapters or scoring code to Actor.',
        unknown_stop_no_resend=True,no_old_balance=True)

def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED')
    assert read(path)==authorization_expected(plan),'EXACT_RUN_PROTOCOL_BUDGET_AUTHORIZATION_REQUIRED'
    record=read(RUN/'Authorization_Record.json')
    assert record.get('user_authorized') and record.get('protocol_sha256')==fingerprint(plan) and record.get('authorization_sha256')==sha(path)
    assert dt.datetime.now(dt.timezone.utc)<dt.datetime.fromisoformat(DEADLINE),'AUTHORIZATION_EXPIRED'

if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('phase',choices=['initialize','panel','freeze','verify']);ns=a.parse_args()
    result={'initialize':initialize,'panel':prepare_panel,'freeze':freeze,'verify':verify}[ns.phase]()
    print(canonical({'status':'PASS','phase':ns.phase,'run_id':RUN.name,'protocol_sha256':fingerprint(result)}))
