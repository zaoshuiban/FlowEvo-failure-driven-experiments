#!/usr/bin/env python3
"""Freeze/verify one natural train-and-future study; paid execution is separate."""
import argparse
import ast
import datetime as dt
import json
import math
import sys
from dataclasses import asdict
from pathlib import Path
import natural_failure_data as data
import artifact_transfer_v2_support as old
from code_math.no_gold import NoGoldPolicy,PublicMathTask
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_bounded_protocol import VERSION,RECORD_VERSION,SYSTEM,actor_messages,capacity_check
from failure_evo.math_acquisition import INSTRUCTIONS,MAX_PARAMETER_CHECKS,MAX_CANDIDATE_PUBLIC_BYTES,LEARNING_FEEDBACK_CAP
from failure_evo.network_transport import DEFAULT_POLICY
from failure_evo.persistent_budget import PersistentBudget

REPO,RUN=data.REPO,data.RUN
OUT=REPO/'reports'/RUN.name
read,save,sha=data.read,data.save,data.sha
POLICY=NoGoldPolicy(mode=VERSION,actor_requests=4,tool_calls=2,reflection_calls=0)
CHANGED={'FlowEvo/src/failure_evo/acquisition_adapters.py','FlowEvo/src/failure_evo/acquisition_selectors.py',
         'FlowEvo/src/failure_evo/teacher_acquisition.py','FlowEvo/src/failure_evo/skill_runtime.py'}
DEADLINE='2026-11-25T15:59:59+00:00'

def catalog(cards):
    return sorted([dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
        contract_sha256=fingerprint(c['operation_contracts'][c['helper_name']]),
        contract=c['operation_contracts'][c['helper_name']]) for c in cards],key=lambda c:c['operation_id'])
def l0():return read(RUN/'L0/Cards.json')
def permission(cards,task_ids,max_calls,scope,run_id=None):
    p=old.grant(cards,run_id or RUN.name,task_ids,max_calls);p['scope']=scope;return p

def preserve():
    manifest=read(RUN/'Inherited_Implementation.json')
    for rel,digest in manifest['protected_prior_records'].items():
        if sha(REPO/rel)!=digest:raise ValueError('OLD_RECORD_DRIFT:'+rel)
    for rel,digest in manifest['source_snapshot'].items():
        if sha(RUN/'prior_source_snapshot'/rel)!=digest:raise ValueError('OLD_SOURCE_SNAPSHOT_DRIFT:'+rel)
        if rel not in CHANGED and sha(REPO/rel)!=digest:raise ValueError('UNRELATED_SOURCE_CHANGED:'+rel)
    # Previous repair's historical protection chain remains valid, without
    # requiring its superseded live source hashes to describe this new run.
    prior=read(REPO/'runs/common_interface_offline_repair_20261122/Preservation_Manifest.json')
    for key in ('protected_prior_records','older_v2_records'):
        for rel,digest in prior[key].items():
            if sha(REPO/rel)!=digest:raise ValueError('EARLIER_EXPERIMENT_CHANGED:'+rel)
    for c in l0():
        if sha(c['code_path'])!=c['source_sha256']:raise ValueError('BASELINE_SOURCE_CHANGED')
    return dict(protected_recent_files=len(manifest['protected_prior_records']),old_algorithms=2)

def budget_preview():
    actor=2464;learning=12
    actual_prep=read(RUN/'Preparation_Receipt.json')['real_worker_calls']
    prior=read(RUN/'Preparation_Attempts.json') if (RUN/'Preparation_Attempts.json').exists() else {}
    prep=actual_prep+prior.get('rejected_before_worker_execution',0)
    return dict(actor_requests=actor,learning_model_requests=learning,total_model_requests=actor+learning,
        actor_phase_caps=dict(A=64,B=800,D=1600),learning_jobs=4,initial_plus_revision_calls_per_job=2,
        deterministic_compiler_model_calls=0,actual_current_learning_callgraph_max=8,
        reserved_unused_learning_calls=4,actor_input_proxy_upper=32768,actor_output_tokens=4096,
        teacher_input_proxy_upper=65536,teacher_output_tokens=8192,
        runtime_worker_calls=1216,learning_and_preparation_worker_calls=192,total_worker_calls=1408,
        preparation_worker_calls=actual_prep,preparation_worker_reservations=prep,remaining_worker_cap=1408-prep,
        host_scalar_checks=822,phase_host_scalar_checks=816,preparation_scalar_checks=6,host_scalar_breakdown=dict(A=0,B=400,C=16,D=400),
        independent_parameter_checks_per_version=MAX_PARAMETER_CHECKS,host_reference_computations_max=64,
        wall_seconds=43200,absolute_deadline_utc=DEADLINE,concurrency=1,max_cost_microusd=114000000,
        actor_classified_peak_upper_usd=actor*(32768*.30+4096*1.20)/1e6,
        learning_classified_peak_upper_usd=learning*(65536*1.32+8192*3.96)/1e6,
        ledger_conservative_reservation_upper_usd=(actor*math.ceil(36864*1.2)+learning*math.ceil(73728*3.96))/1e6,
        supplier_actual_billed_usd=None,usage_estimate_not_invoice=True,
        prices=dict(checked_utc_date='2026-11-22',official_url='https://api-docs.deepseek.com/quick_start/pricing/',
            actor=dict(model='deepseek-flash',documented_version='DeepSeek-V4.1-Flash-1017',peak_cache_hit=.006,peak_cache_miss=.30,peak_output=1.20),
            teacher=dict(model='deepseek-v4-pro',documented_version='DeepSeek-V4-Pro-0813',peak_cache_hit=.044,peak_cache_miss=1.32,peak_output=3.96),
            currency='USD per million tokens',off_peak_multiplier=.5),
        fixed_worker=dict(timeout_seconds=5,memory_mb=256,network='none'),
        host_reference_and_annotation_time='Recorded separately; not experimental model requests. Host review is disclosed, not called automatic learning.')

def teacher_config(plan):
    return dict(absolute_deadline_utc=plan['budget']['absolute_deadline_utc'],network=plan['network_policy'],
        actor=dict(model='deepseek-flash',input_token_upper=32768,output_tokens=4096,request_bytes=32768),
        teacher=dict(model='deepseek-v4-pro',input_token_upper=65536,output_tokens=8192,request_bytes=65280),
        budget=dict(actor_calls=2464,teacher_calls=12,model_rates=dict(actor=[300000,1200000],teacher=[1320000,3960000])))

def account(path,plan,*,engineering=False):
    b=plan['budget'];calls=0 if engineering else b['total_model_requests']
    tools=b['remaining_worker_cap']
    return PersistentBudget(path,run_id=('engineering:' if engineering else '')+RUN.name,
        protocol_hash=fingerprint(plan),max_calls=calls,max_tokens=2464*36864+12*73728,
        max_tools=tools,max_cost_microusd=b['max_cost_microusd'],token_rate_microusd_per_million=1200000,
        model_rates={'teacher':[3960000,3960000]},tool_cost_upper_microusd=0,
        max_tool_milliseconds=tools*15000,tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])

def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),endpoint=plan['endpoint'],
        actor_model='deepseek-flash',learning_model='deepseek-v4-pro',max_actor_requests=2464,
        max_learning_requests=12,max_model_requests=2476,max_runtime_worker_calls=1216,
        max_learning_and_preparation_worker_calls=192,max_host_scalar_checks=b['host_scalar_checks'],
        max_cost_microusd=b['max_cost_microusd'],wall_seconds=b['wall_seconds'],
        absolute_deadline_utc=b['absolute_deadline_utc'],paid_api_authorized=True)

def learning_capacity_preview():
    tree=ast.parse((REPO/'FlowEvo/src/failure_evo/pilot_runtime.py').read_text())
    system=next(n.value for n in ast.walk(tree) if isinstance(n,ast.Constant) and isinstance(n.value,str)
        and n.value.startswith('Return JSON with complete Python code and operations contracts'))
    rows=[]
    for task in read(RUN/'Train_Public_Tasks.json'):
        source=dict(problem=task['problem'],source_kind='unresolved_failure',records=[],
            locked_submission='9'*256,provisional_submission='9'*256,
            training_feedback=dict(final='UNVERIFIED',provisional='UNVERIFIED',kind='POSTLOCK_BINARY_ONLY'),evidence_id='math-source:'+'f'*64)
        payload=dict(domain='math',instructions=INSTRUCTIONS,source=source,L0_catalog=catalog(l0()),
            revision=dict(previous_candidate={},feedback={}))
        wire=dict(model='deepseek-v4-pro',messages=[dict(role='system',content=system),dict(role='user',content=canonical(payload))],
            max_tokens=8192,thinking={'type':'disabled'},temperature=0,stream=False,response_format={'type':'json_object'})
        base=len(canonical(wire).encode())+256
        # Existing [] stays in place, four bounded records add three commas.
        # Replace the two empty objects (2 bytes each in the outer string).
        upper=base+4*4096+3+MAX_CANDIDATE_PUBLIC_BYTES+LEARNING_FEEDBACK_CAP-4
        if upper>65536:raise ValueError('LEARNING_REVISION_CAPACITY:'+task['task_id'])
        rows.append(dict(task_id=task['task_id'],revision_input_proxy_upper=upper))
    return dict(input_limit=65536,output_limit=8192,record_count=4,candidate_wire_cap=MAX_CANDIDATE_PUBLIC_BYTES,
        feedback_wire_cap=LEARNING_FEEDBACK_CAP,max_revision_proxy=max(r['revision_input_proxy_upper'] for r in rows),rows=rows,
        metric='serialized UTF8 bytes plus existing Teacher 256-byte envelope; not provider tokenizer count')

def freeze():
    if (RUN/'Freeze.json').exists():raise ValueError('ALREADY_FROZEN')
    preserve()
    if not read(RUN/'Acceptance.json')['passed'] or not read(RUN/'Preparation_Receipt.json')['passed']:raise ValueError('ACCEPTANCE_REQUIRED')
    preview=budget_preview();save(RUN/'Budget_Preview.json',preview)
    save(RUN/'Learning_Capacity_Preview.json',learning_capacity_preview())
    caps=[]
    for split in ('Train','FutureEval'):
        for t in read(RUN/f'{split}_Public_Tasks.json'):
            caps.append(dict(task_id=t['task_id'],data_role=split,**data.reserve_capacity(PublicMathTask.parse(t),catalog(l0()))))
    save(RUN/'Capacity_Preview.json',caps)
    first=PublicMathTask.parse(read(RUN/'Connection_Public_Tasks.json')[0])
    save(RUN/'First_Request_Previews.json',{arm:actor_messages(first,catalog(l0()) if arm=='D1' else [],[],remaining_requests=4) for arm in ('D0','D1')})
    inputs=['Baseline_Manifest.json','Execution_Config.json','L0/Cards.json','Data_Split.json',
        'Train_Public_Tasks.json','Train_Metadata.json','FutureEval_Public_Tasks.json','FutureEval_Metadata.json',
        'private/Train_Scoring.json','private/FutureEval_Scoring.json','Connection_Public_Tasks.json','Connection_Selection.json',
        'data/Exposure_Inventory.json','data/Selection_Funnel.json','Preparation_Receipt.json','Acceptance.json',
        'Budget_Preview.json','Capacity_Preview.json','Learning_Capacity_Preview.json','First_Request_Previews.json',
        'Preparation_Attempts.json','Learning_and_Validation_Rules.json','Analysis_Plan.json',
        'Inherited_Implementation.json','Implementation.patch']
    scripts=['scripts/natural_failure_data.py','scripts/prepare_natural_failure_acquisition.py',
             'scripts/run_natural_failure_acquisition.py','scripts/report_natural_failure_acquisition.py',
             'scripts/check_natural_failure_acquisition.py','scripts/tests/test_natural_failure_acquisition.py',
             'scripts/artifact_transfer_v2_support.py','scripts/prepare_historical_artifact_increment.py']
    sources={str(p.relative_to(REPO)):sha(p) for p in sorted((REPO/'FlowEvo/src').rglob('*.py'))}
    sources.update({n:sha(REPO/n) for n in scripts})
    protocol_document=str((OUT/'Natural_Failure_Protocol.md').relative_to(REPO))
    sources[protocol_document]=sha(REPO/protocol_document)
    plan=dict(version='natural-failure-acquisition-transfer-v1',run_id=RUN.name,
        research_scope='自然任务失败获取与固定学习库的未来任务增量实验',
        phases=dict(A=dict(tasks=8,conditions=['D0','D1'],formal_sample=False),B=dict(tasks=200,library='L0'),
            C=dict(max_jobs=4,max_learning_requests=12),D=dict(tasks=200,conditions=['B','B+F'],repeats=1)),
        sources=sources,frozen_inputs={n:sha(RUN/n) for n in inputs},policy=asdict(POLICY),
        actor_system=SYSTEM,public_record_policy=RECORD_VERSION,learning_instructions=INSTRUCTIONS,
        worker=old.backend().manifest(),budget=preview,network_policy=DEFAULT_POLICY,
        endpoint='https://api.deepseek.com/chat/completions',actor_model='deepseek-flash',teacher_model='deepseek-v4-pro',
        thinking={'type':'disabled'},temperature=0.0,model_seed=None,
        price_precheck=preview['prices'],native_success_learning='NOT_CONNECTED_ON_THIS_ENTRY; fixed libraries in B and D',
        no_prior_authorization_reuse=True,early_exit='No valid new draft => do not open or run FutureEval.',
        human_involvement='Host reference review and optional postfreeze opportunity annotation are recorded, train/eval role separated, not model API calls or automatic learning claims.')
    save(RUN/'Freeze.json',plan);save(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    save(RUN/'Authorization_Template.json',authorization_expected(plan))
    return dict(status='FROZEN_NOT_AUTHORIZED',protocol_sha256=fingerprint(plan),budget=preview)

def verify(*,history=True):
    plan=read(RUN/'Freeze.json')
    if fingerprint(plan)!=read(RUN/'Freeze_Receipt.json')['protocol_sha256']:raise ValueError('FREEZE_IDENTITY')
    for rel,digest in plan['sources'].items():
        if sha(REPO/rel)!=digest:raise ValueError('SOURCE_DRIFT:'+rel)
    for rel,digest in plan['frozen_inputs'].items():
        if sha(RUN/rel)!=digest:raise ValueError('INPUT_DRIFT:'+rel)
    if old.backend().manifest()!=plan['worker']:raise ValueError('WORKER_DRIFT')
    if history:preserve()
    return plan

def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['freeze','verify','run','report'])
    parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command=='freeze':result=freeze()
    elif args.command=='verify':result=dict(status='VERIFIED',protocol_sha256=fingerprint(verify()))
    elif args.command=='run':
        if not args.authorization:parser.error('--authorization required')
        from run_natural_failure_acquisition import run
        result=run(args.authorization)
    else:
        from report_natural_failure_acquisition import report
        result=report()
    print(canonical(result))

if __name__=='__main__':main()
