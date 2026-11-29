"""One shared workflow, one exposed development pass, one frozen new panel.

All preparation is local. No candidate generation, algorithm editing, or model
dispatch is reachable from this module's CLI.
"""
import argparse
import datetime as dt
import hashlib
import math
from pathlib import Path
from dataclasses import asdict
import sys

import prepare_fixed_skill_value as old
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from code_math.no_gold import PublicMathTask
from catalog_resource_policy import CatalogResourcePolicy
from run_natural_failure_acquisition import copy_library
from prepare_natural_failure_acquisition import permission

REPO=old.REPO
RUN=REPO/'runs/shared_workflow_skill_value_20261129'
LIVE=RUN/'real_01'
OUT=REPO/'reports'/RUN.name
DEADLINE='2026-12-03T15:59:59+00:00'
POLICY=old.POLICY
STAGES=('development','evaluation')
GROUPS=('B1','R1')
read=old.read
sha=old.sha


def cards(group):
    if group not in GROUPS:raise ValueError('FROZEN_GROUP_REQUIRED')
    return read(RUN/'Baseline/Cards.json')+(read(RUN/'Increment/Cards.json') if group=='R1' else [])


def resourcepolicy():return CatalogResourcePolicy(read(RUN/'Resource_Config.json'))
def policy():return resourcepolicy()
def catalog(cs):return resourcepolicy().catalog(cs)


def initialize():
    if (RUN/'Artifact_Manifest.json').exists():return verify_initial()
    previous=old.verify()
    assert read(old.RUN/'postrun/Final_Completion.json')['status']=='CLOSED_COMPLETE'
    OUT.mkdir(parents=True,exist_ok=True)
    immutable(RUN/'Design_Rules.json',dict(version='shared-workflow-value-v1',run_id=RUN.name,
        created_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        role='FIXED_LEARNED_PACKAGE_VALUE_UNDER_SHARED_WORKFLOW',
        design_owner='Researcher/Codex-assisted controlled design; not autonomous acquisition',
        unchanged_skills=['count_nonattacking_placements','mod_rem_expectation'],
        teacher=0,new_acquisition=0,revision=0,other_model_requests=0,
        development='Exactly the exposed previous12 tasks, B1/R1 once. Old scores unchanged. Diagnostic only; never pool with new24.',
        evaluation='24 new controlled tasks:16 related compositions and8 boundary tasks,8+4 per mechanism. No natural-original claim.',
        freeze_before_development=True,
        workflow='One shared textual workflow with no new response schema or mandatory planning round; both first rounds retain call rights. Final value checked by Actor, not host.',
        groups=list(GROUPS),repeats=1,rounds=4,tool_calls_per_episode=2,
        development_transition='Only identity, protocol, completed accounting and infrastructure checks. Mathematics scores and number of tool calls cannot gate or modify new evaluation.',
        no_postdevelopment_prompt_tuning=True,no_outcome_based_task_replacement=True,
        task_order='Development prior task order, then new generator order; B1/R1 first position alternates by task index within stage.',
        stop='No unknown resend. No new Teacher, repetitions, task expansion or prompt versions after results. Stop on real integrity/ledger/time/infrastructure failure.',
        interpretation='B1/R1 tests entire fixed package under common workflow; old/new cross-run differences are descriptive, not randomized workflow effects; no code-only or natural-distribution claim.'))
    immutable(RUN/'Resource_Config.json',read(old.RUN/'Resource_Config.json'))
    immutable(RUN/'Baseline/Cards.json',copy_library(read(old.RUN/'Baseline/Cards.json'),RUN/'Baseline'))
    immutable(RUN/'Increment/Cards.json',copy_library(read(old.RUN/'Increment/Cards.json'),RUN/'Increment'))
    protected={str(old.RUN/f):sha(old.RUN/f) for f in (
        'Freeze.json','Freeze_Receipt.json','Artifact_Manifest.json','Baseline/Cards.json','Increment/Cards.json',
        'Public_Tasks.json','Task_Manifest.json','private/Scoring.json','real_01/Completion.json','real_01/budget.jsonl',
        'postrun/Final_Completion.json','postrun/Nonattacking_Semantic_Review.json','postrun/Modular_Semantic_Review.json',
        'postrun/Accounting_Audit.json','postrun/Strata_Result.json','postrun/Historical_Cost_Audit.json')}
    protected.update(read(old.RUN/'Artifact_Manifest.json')['protected'])
    immutable(RUN/'Artifact_Manifest.json',dict(previous_run=old.RUN.name,
        previous_protocol_sha256=fingerprint(previous),protected=protected,
        original_manifest=read(old.RUN/'Artifact_Manifest.json'),
        baseline_complete=True,unchanged_code_contract_entry_dependencies=True,
        unchanged_description_and_source_examples=True,global_activation=False,
        copied_paths_only=True,existing_draft_permissions_are_run_local=True))
    return verify_initial()


def verify_initial():
    manifest=read(RUN/'Artifact_Manifest.json')
    for f,h in manifest['protected'].items():assert sha(f)==h,f
    for name in ('Baseline','Increment'):
        actual=read(RUN/name/'Cards.json');original=read(old.RUN/name/'Cards.json')
        assert [{k:v for k,v in c.items() if k!='code_path'} for c in actual]==[{k:v for k,v in c.items() if k!='code_path'} for c in original]
    assert len(cards('B1'))==5 and len(cards('R1'))==7
    for c in cards('R1'):assert sha(c['code_path'])==c['source_sha256']
    return dict(status='PASS',model_requests=0)


def prepare_panel():
    verify_initial()
    if (RUN/'Panel_Freeze.json').exists():return read(RUN/'Panel_Freeze.json')
    import shared_workflow_value_panel as panel
    import shared_skill_workflow as workflow
    import natural_failure_data as data
    immutable(RUN/'Shared_Workflow.json',workflow.manifest())
    immutable(RUN/'Task_Generator_Freeze.json',dict(path=str(Path(panel.__file__)),sha256=sha(panel.__file__),
        design_rules_sha256=sha(RUN/'Design_Rules.json'),before_any_model_request=True,candidate_used_for_reference=False))
    evaluation,metadata,scoring=panel.build_panel()
    assert len(evaluation)==len(metadata)==len(scoring)==24
    assert len({t['task_id'] for t in evaluation})==24
    assert sum(t['stratum']=='related' for t in metadata)==16
    assert sum(t['stratum']=='boundary' for t in metadata)==8
    development=read(old.RUN/'Public_Tasks.json')
    oldmeta=read(old.RUN/'Task_Manifest.json')
    devmeta=[dict(m,data_role='EXPOSED_DEVELOPMENT_ONLY',previous_run=old.RUN.name,
        old_scores_preserved=True,independent_evaluation=False) for m in oldmeta]
    reviewed=REPO/'runs/nonattacking_natural_transfer_v1_20261127'
    texts=read(reviewed/'private/Exposure_Texts.json')+[t['problem'] for t in read(reviewed/'Reviewed_Public_Tasks.json')]+[t['problem'] for t in development]
    known={data.norm(t) for t in texts};masked={data.mask(t) for t in texts}
    assert not set(t['task_id'] for t in evaluation)&set(t['task_id'] for t in development)
    exposure=[]
    for t in evaluation:
        assert data.norm(t['problem']) not in known,t['task_id']
        assert data.mask(t['problem']) not in masked,t['task_id']
        exposure.append(dict(task_id=t['task_id'],exact_text_or_numeric_mask_match=False,
            status='NEW_CONTROLLED_SPECIFICATION',natural_original=False,
            known_training_development_relation='Shares frozen responsibilities and some design families intentionally; no independent-natural-original claim.',
            candidate_outputs_used_for_reference=False,actor_outcomes_used_for_selection=False))
    immutable(RUN/'Exposure_Audit.json',dict(rows=exposure,
        known_text_refs={str(reviewed/'private/Exposure_Texts.json'):sha(reviewed/'private/Exposure_Texts.json'),
            str(reviewed/'Reviewed_Public_Tasks.json'):sha(reviewed/'Reviewed_Public_Tasks.json'),
            str(old.RUN/'Public_Tasks.json'):sha(old.RUN/'Public_Tasks.json')},
        mechanical_dedup_not_proof_of_family_independence=True))
    panels={'development':(development,devmeta,read(old.RUN/'private/Scoring.json')),
            'evaluation':(evaluation,metadata,scoring)}
    schedule=[];previews=[];permissions={}
    for stage,(public,meta,private) in panels.items():
        immutable(RUN/stage/'Public_Tasks.json',public)
        immutable(RUN/stage/'Task_Manifest.json',meta)
        immutable(RUN/stage/'private/Scoring.json',private)
        for i,t in enumerate(public):
            for g in (GROUPS if i%2==0 else tuple(reversed(GROUPS))):
                schedule.append(dict(stage=stage,sequence=len(schedule),task_id=t['task_id'],repeat=0,group=g,
                    episode_id=f'{RUN.name}/{stage}/{t["task_id"]}/r0/{g}'))
        ids=[t['task_id'] for t in public]
        with workflow.scope():
            for g in GROUPS:
                f=RUN/'permissions'/stage/(g+'.json')
                immutable(f,permission(cards(g),ids,2,'development_diagnostic' if stage=='development' else 'fixed_library_evaluation',RUN.name))
                permissions[str(f.relative_to(RUN))]=sha(f)
                for t in public:
                    preview=resourcepolicy().capacity_preview(PublicMathTask.parse(t),cards(g))
                    immutable(RUN/'previews'/stage/g/(t['task_id']+'.json'),preview)
                    previews.append(dict(stage=stage,task_id=t['task_id'],group=g,
                        input_upper=preview['capacity']['full_schedule_input_proxy_upper'],
                        catalog_sha256=fingerprint(preview['catalog']),
                        system_sha256=fingerprint(preview['first_request']['wire']['messages'][0])))
    assert len({x['system_sha256'] for x in previews})==1
    immutable(RUN/'Schedule.json',schedule)
    immutable(RUN/'Capacity_Preview.json',previews)
    immutable(RUN/'Evaluation_Scope_Manifest.json',dict(run_id=RUN.name,permissions=permissions,
        same_permissions_for_all_tasks_within_group=True,no_private_label_routing=True,global_activation=False,
        source_adapter_not_delivered=True,baseline_tools_preserved=True))
    stage_budgets={s:dict(tasks=len(v[0]),episodes=len(v[0])*2,actor_requests=len(v[0])*8,
        formal_worker_cap=len(v[0])*4,host_scores=len(v[0])*2) for s,v in panels.items()}
    n=sum(x['actor_requests'] for x in stage_budgets.values())
    budget=dict(development_tasks=12,evaluation_tasks=24,tasks=36,natural_tasks=0,episodes=72,
        actor_requests=n,teacher_requests=0,other_model_requests=0,formal_worker_cap=144,
        preparation_worker_cap=2,total_worker_cap=146,host_scores=72,fixture_host_scores=2,
        stage_budgets=stage_budgets,stage_balances_transferable=False,
        input_proxy_upper=32768,output_tokens=4096,wall_seconds=28800,max_cost_microusd=14000000,
        absolute_deadline_utc=DEADLINE,before_send_allowance_seconds=640,
        price_url='https://api-docs.deepseek.com/quick_start/pricing/',price_checked_date='2026-11-29',
        actual_model='deepseek-flash',documented_model_version='DeepSeek-V4.1-Flash-1017',
        peak_input_usd_per_million=.30,peak_output_usd_per_million=1.20,
        classified_peak_upper_usd=n*(32768*.30+4096*1.20)/1e6,
        ledger_conservative_upper_usd=n*math.ceil(36864*1.2)/1e6,
        token_bound_method='Existing serializedUTF8-byte proxy plus2048 envelope. Conservative reservation, not observed tokenizer usage. No cache/off-peak discount assumed.',
        actual_usage_unknown_before_run=True,old_balance_reused=False,
        SEND_UNKNOWN='Preserve full reservation and stop; no resend',no_new_teacher_or_compilation_model=True)
    immutable(RUN/'Budget_Plan.json',budget)
    frozen=['Shared_Workflow.json','Design_Rules.json','Task_Generator_Freeze.json','Exposure_Audit.json',
        'Schedule.json','Capacity_Preview.json','Evaluation_Scope_Manifest.json','Budget_Plan.json']
    frozen += [f'{s}/{f}' for s in STAGES for f in ('Public_Tasks.json','Task_Manifest.json','private/Scoring.json')]
    immutable(RUN/'Panel_Freeze.json',dict(development=12,evaluation=24,groups=list(GROUPS),repeats=1,
        formal_requests_sent=0,all_panels_locked_before_development=True,files={f:sha(RUN/f) for f in frozen}))
    return read(RUN/'Panel_Freeze.json')


def freeze():
    verify_initial()
    if (RUN/'Freeze.json').exists():return verify()
    assert read(RUN/'Acceptance.json')['passed']
    import shared_skill_workflow as workflow
    assert read(RUN/'Shared_Workflow.json')==workflow.manifest()
    oldplan=read(old.RUN/'Freeze.json')
    source_names=list(oldplan['sources'])+['scripts/prepare_shared_workflow_value.py',
        'scripts/shared_skill_workflow.py','scripts/run_shared_workflow_value.py','scripts/shared_workflow_value_panel.py']
    plan=dict(run_id=RUN.name,role='FIXED_PACKAGE_VALUE_UNDER_SHARED_WORKFLOW',
        budget=read(RUN/'Budget_Plan.json'),policy=asdict(POLICY),network_policy=oldplan['network_policy'],
        actor=oldplan['actor'],shared_workflow=read(RUN/'Shared_Workflow.json'),
        files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()},
        sources={f:sha(REPO/f) for f in source_names},
        no_teacher=True,no_learning=True,no_library_updates=True,no_development_driven_prompt_revision=True,
        transition_rule='Fixed operational integrity gate only, never mathematical score/call-count gating.',
        stop_rule='Original deadlines, no unknown resend, stage caps do not transfer. No task/repeat expansion.',
        result_rule='Development12 separately. Evaluation all24 as denominator; B1/R1 full-task pairs, related/boundary/mechanism/family strata. Package effect; no code-only, prospective-learning, or natural-original-generalization claim.')
    immutable(RUN/'Freeze.json',plan)
    immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return verify()


def verify():
    verify_initial();plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for f,h in plan['files'].items():assert sha(RUN/f)==h,f
    for f,h in plan['sources'].items():assert sha(REPO/f)==h,f
    return plan


def authorization_expected(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',actor_model='deepseek-flash',
        development_tasks=12,evaluation_tasks=24,groups=list(GROUPS),repeats=1,
        episodes=72,max_actor_requests=288,max_teacher_requests=0,other_model_requests=0,
        development_actor_cap=96,evaluation_actor_cap=192,formal_workers=144,
        preparation_workers=2,total_workers=146,host_scores=72,
        max_cost_microusd=14000000,wall_seconds=28800,absolute_deadline_utc=DEADLINE,
        data_scope='Frozen old12 exposed public problems and new24 controlled public problems, shared workflow, fixedC5/C5+two skill contracts, own episode bounded public Actor records and tool feedback. No private answers, mappings, references, source adapters or scoring code to Actor.',
        no_stage_budget_transfer=True,no_prompt_or_task_tuning_after_development=True,
        unknown_stop_no_resend=True,no_old_balance=True)


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED')
    assert read(path)==authorization_expected(plan),'EXACT_RUN_PROTOCOL_BUDGET_AUTHORIZATION_REQUIRED'
    record=read(RUN/'Authorization_Record.json')
    assert record.get('user_authorized') and record.get('protocol_sha256')==fingerprint(plan) and record.get('authorization_sha256')==sha(path)
    assert dt.datetime.now(dt.timezone.utc)<dt.datetime.fromisoformat(DEADLINE),'AUTHORIZATION_EXPIRED'


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['initialize','panel','freeze','verify'])
    args=parser.parse_args();result={'initialize':initialize,'panel':prepare_panel,'freeze':freeze,'verify':verify}[args.phase]()
    print(canonical(dict(status='PASS',phase=args.phase,run_id=RUN.name,protocol_sha256=fingerprint(result))))
