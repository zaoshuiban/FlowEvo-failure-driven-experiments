#!/usr/bin/env python3
"""Independent, fixed-library evaluation of one verified archived draft.

No acquisition, candidate editing, task selection or learning entry is exposed.
The prior experiments are immutable inputs, never execution destinations.
"""
import argparse
import copy
import datetime as dt
import fcntl
import json
import math
import time
from dataclasses import asdict
from pathlib import Path

import prepare_natural_failure_acquisition as prior
import validate_normalized_math_candidates as normalization
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import (
    VERSION, RECORD_VERSION, SYSTEM, actor_messages, capacity_check,
    validate_actor_messages,
)
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.math_stream import DurableSolver
from failure_evo.network_transport import DefinitelyNotSent
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import write_json
from failure_evo.runtime import BudgetExhausted
from failure_evo.skill_runtime import check_development_permission
from run_natural_failure_acquisition import copy_library, known_unsent_lock

REPO = prior.REPO
RUN = REPO / 'runs/natural_hamilton_future_eval_20261123'
OUT = REPO / 'reports' / RUN.name
LIVE = RUN / 'real_01'
NORMAL = REPO / 'runs/natural_contract_normalization_20261123'
GROUP = 'candidate_1e739659c22c219d'
SOURCE_SHA = '0a51df5952c2fa81c5e86c04a207d58a0cf99eb20303abff388ee047322074e2'
CONTRACT_SHA = '346aff6e33bff816dfec5fe5f933473020e51f06af8add6277dde3c3ece72a69'
DEADLINE = '2026-11-25T15:59:59+00:00'
POLICY = prior.POLICY
read, sha = prior.read, prior.sha
ARMS = ('B', 'B+F')
SCRIPTS = ['scripts/prepare_natural_hamilton_evaluation.py',
           'scripts/report_natural_hamilton_evaluation.py',
           'scripts/tests/test_natural_hamilton_evaluation.py']


def records(path):
    return EvidenceStore(path).records() if Path(path).exists() else []


def cards(arm):
    if arm not in ARMS:
        raise ValueError('UNKNOWN_ARM')
    return read(RUN / ('L0/Cards.json' if arm == 'B' else 'Enhanced/Cards.json'))


def permission(arm):
    return read(RUN / 'permissions' / (arm + '.json'))


def preserve():
    for rel, digest in read(RUN / 'Preservation.json')['files'].items():
        if sha(REPO / rel) != digest:
            raise ValueError('CLOSED_EXPERIMENT_DRIFT:' + rel)
    normalization.verify()
    return True


def prepare_inputs():
    if (RUN / 'Library_Freeze.json').exists():
        raise ValueError('INPUTS_ALREADY_PREPARED')
    prior.verify()
    normalization.verify()
    old_completion = read(prior.RUN / 'real_01/Completion.json')
    if old_completion['status'] != 'NO_EVALUABLE_ACQUIRED_TREATMENT' or old_completion['future_tasks_run'] != 0:
        raise ValueError('PARENT_EVALUATION_ALREADY_USED_OR_NOT_CLOSED')
    result = read(NORMAL / 'validation' / GROUP / 'Result.json')
    if (result['source_status'] != 'VERIFIED_PASS' or result['parameter_status'] != 'VERIFIED_PASS'
            or result['status'] != 'RESTRICTED_DRAFT_VERIFIED' or not result['return_use_verified']):
        raise ValueError('VALIDATED_DRAFT_REQUIRED')
    draft_list = read(NORMAL / 'Draft_Manifest.json')['cards']
    if len(draft_list) != 1:
        raise ValueError('EXACT_SINGLE_DRAFT_REQUIRED')
    new = draft_list[0]
    if (new['status'] != 'draft' or new['source_sha256'] != SOURCE_SHA
            or sha(new['code_path']) != SOURCE_SHA
            or fingerprint(new['operation_contracts'][new['helper_name']]) != CONTRACT_SHA):
        raise ValueError('ORIGINAL_ARTIFACT_IDENTITY')
    protected = {}
    for root in (prior.RUN, prior.OUT, NORMAL, REPO / 'reports' / NORMAL.name):
        protected.update({str(p.relative_to(REPO)): sha(p) for p in root.rglob('*') if p.is_file()})
    immutable(RUN / 'Preservation.json', dict(files=protected,old_result=old_completion['status']))
    base = copy_library(prior.l0(), RUN / 'L0')
    added = copy_library([new], RUN / 'Increment')
    immutable(RUN / 'L0/Cards.json', base)
    immutable(RUN / 'Increment/Cards.json', added)
    immutable(RUN / 'Enhanced/Cards.json', base + added)
    immutable(RUN / 'Baseline_Manifest.json', read(prior.RUN / 'Baseline_Manifest.json'))
    immutable(RUN / 'Artifact_Manifest.json', dict(
        card=added[0], archived_card_path=str(NORMAL / 'Draft_Manifest.json'),
        archived_card_sha256=sha(NORMAL / 'Draft_Manifest.json'),
        validation_receipt=str(NORMAL / 'validation' / GROUP / 'Result.json'),
        validation_sha256=sha(NORMAL / 'validation' / GROUP / 'Result.json'),
        source_sha256=SOURCE_SHA, contract_sha256=CONTRACT_SHA, algorithm_unchanged=True,
        admission='restricted draft; single training source; no global promotion',
        selection='The sole source-and-parameter-validated draft; chosen before future problem access.',
        exposure='Future tasks never used to generate, revise, normalize or select this program.'))
    immutable(RUN / 'Library_Freeze.json', dict(
        version='natural-hamilton-fixed-libraries-v1', B=prior.catalog(base), BF=prior.catalog(base+added),
        added=prior.catalog(added), no_algorithm_or_contract_edit=True, no_library_updates=True,
        frozen_at_utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    # First access to future public problems in this run, AFTER artifact/library identity is fixed.
    for rel in ('FutureEval_Public_Tasks.json','FutureEval_Metadata.json','private/FutureEval_Scoring.json'):
        src, dst = prior.RUN / rel, RUN / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(src.read_bytes())
        if sha(src) != sha(dst):
            raise ValueError('FUTURE_COPY_IDENTITY')
    tasks = read(RUN / 'FutureEval_Public_Tasks.json')
    metadata = read(RUN / 'FutureEval_Metadata.json')
    ids = [r['task_id'] for r in tasks]
    if len(ids) != 200 or len(set(ids)) != 200 or ids != [r['task_id'] for r in metadata]:
        raise ValueError('EXACT_ORDERED_PANEL_REQUIRED')
    if any(r['data_role'] != 'future_evaluation' or r['parameterized_generation'] for r in metadata):
        raise ValueError('FUTURE_NATURAL_ROLE_REQUIRED')
    train = read(prior.RUN / 'Train_Metadata.json')
    if set(ids) & {r['task_id'] for r in train} or {r['family_id'] for r in metadata} & {r['family_id'] for r in train}:
        raise ValueError('TRAIN_FUTURE_OVERLAP')
    caps = []
    for arm in ARMS:
        grant = prior.permission(cards(arm), ids, 2, 'fixed_library_evaluation', RUN.name)
        immutable(RUN / 'permissions' / (arm+'.json'), grant)
        for row in tasks:
            task = PublicMathTask.parse(row)
            for card in cards(arm):
                check_development_permission(card,grant,run_id=RUN.name,task_id=task.task_id)
            caps.append(dict(task_id=task.task_id,group=arm,**capacity_check(task,prior.catalog(cards(arm)))))
    immutable(RUN / 'Capacity_Preview.json', caps)
    immutable(RUN / 'Schedule.json', [dict(sequence=i,task_id=tid,
        groups=list(ARMS if i%2 == 0 else ARMS[::-1])) for i,tid in enumerate(ids)])
    immutable(RUN / 'Task_Manifest.json', dict(
        count=200,episodes=400,repeats=1,source_run=prior.RUN.name,
        public_sha256=sha(RUN/'FutureEval_Public_Tasks.json'),
        metadata_sha256=sha(RUN/'FutureEval_Metadata.json'),
        private_scoring_sha256=sha(RUN/'private/FutureEval_Scoring.json'),
        selection='Exact prior frozen 200-task panel and order; no new selection or outcome filter.',
        identity_and_lineage='Versioned MATH/Omni-MATH identities; residual original-contest lineage uncertainty retained.',
        task_ids=ids,source_split_sha256=sha(prior.RUN/'Data_Split.json')))
    first = PublicMathTask.parse(tasks[0])
    immutable(RUN / 'First_Request_Previews.json', {a:actor_messages(first,prior.catalog(cards(a)),[],remaining_requests=4) for a in ARMS})
    immutable(RUN / 'Source_Eligibility_Note.json', dict(
        historical_fail_count=23,interpretation='23 old fixed-scorer FAIL labels, not 23 independently established mathematical capability gaps.',
        excluded_source='omni-row-3020',reason='SOURCE_MATERIAL_INSUFFICIENT in normalization audit',
        no_old_label_changes=True,no_new_acquisition=True))
    preserve()
    return dict(status='INPUTS_PREPARED',tasks=200,added_operations=1,real_model_requests=0,
                max_input_proxy=max(r['full_schedule_input_proxy_upper'] for r in caps))


def account(plan, path=None):
    b=plan['budget']
    return PersistentBudget(path or LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests'],max_tokens=b['actor_requests']*36864,max_tools=b['runtime_worker_calls'],
        max_cost_microusd=b['max_cost_microusd'],token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=b['runtime_worker_calls']*15000,
        tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])


def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),endpoint=plan['endpoint'],
        actor_model=plan['actor_model'],paid_api_authorized=True,tasks=200,episodes=400,
        max_actor_requests=1600,max_learning_requests=0,max_runtime_worker_calls=800,
        preparation_worker_calls=b['preparation_worker_calls'],max_host_scalar_checks=400,
        max_cost_microusd=b['max_cost_microusd'],wall_seconds=b['wall_seconds'],absolute_deadline_utc=DEADLINE)


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('EXPLICIT_NEW_RUN_GRANT_REQUIRED')
    if read(path)!=authorization_expected(plan):
        raise PermissionError('EXACT_NEW_RUN_AUTHORIZATION_REQUIRED')
    grant=read(RUN/'Authorization_Record.json')
    if (grant.get('user_authorized') is not True or grant.get('protocol_sha256')!=fingerprint(plan)
            or grant.get('authorization_sha256')!=sha(path)):
        raise PermissionError('EXPLICIT_USER_GRANT_REQUIRED')


def freeze():
    if (RUN/'Freeze.json').exists():
        raise ValueError('ALREADY_FROZEN')
    preserve()
    acceptance=read(RUN/'Acceptance.json')
    if not acceptance['passed'] or acceptance['real_model_requests']!=0:
        raise ValueError('OFFLINE_ACCEPTANCE_REQUIRED')
    budget=dict(actor_requests=1600,learning_requests=0,total_model_requests=1600,
        actor_input_proxy_upper=32768,actor_output_tokens=4096,
        runtime_worker_calls=800,preparation_worker_calls=acceptance['real_worker_calls'],
        total_worker_calls=800+acceptance['real_worker_calls'],host_scalar_checks=400,
        preparation_host_scalar_checks=acceptance['host_fixture_scalar_checks'],
        total_host_scalar_checks=400+acceptance['host_fixture_scalar_checks'],
        wall_seconds=28800,absolute_deadline_utc=DEADLINE,concurrency=1,max_cost_microusd=71000000,
        supplier_classified_peak_upper_usd=1600*(32768*.30+4096*1.20)/1e6,
        ledger_conservative_reservation_upper_usd=1600*math.ceil(36864*1.20)/1e6,
        input_proxy_is_not_provider_tokenizer=True,not_actual_cost_prediction=True,
        actual_supplier_bill_usd=None,no_old_balance_reuse=True)
    immutable(RUN/'Budget_Preview.json',budget)
    prior_plan=prior.verify()
    sources=dict(prior_plan['sources'])
    sources.update({rel:sha(REPO/rel) for rel in SCRIPTS})
    sources['scripts/validate_normalized_math_candidates.py']=sha(REPO/'scripts/validate_normalized_math_candidates.py')
    document=OUT/'Future_Evaluation_Protocol.md'
    sources[str(document.relative_to(REPO))]=sha(document)
    inputs={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    plan=dict(version='natural-hamilton-future-evaluation-v1',run_id=RUN.name,
        scope='自然失败获取产物在预先封存自然题上的固定库配对评价',
        parent_protocol_sha256=fingerprint(prior_plan),normalization_plan_sha256=fingerprint(normalization.verify()),
        policy=asdict(POLICY),actor_system=SYSTEM,public_record_policy=RECORD_VERSION,
        worker=prior.old.backend().manifest(),network_policy=prior_plan['network_policy'],
        actor_model='deepseek-flash',documented_model_version='DeepSeek-V4.1-Flash-1017',
        endpoint='https://api.deepseek.com/chat/completions',thinking={'type':'disabled'},temperature=0.0,
        teacher_requests=0,source_map_to_actor=False,per_task_applicability_hints=False,
        scoring='Both branches locked before private read; exact-scalar-v2; no scoring feedback or retry.',
        failure_policy='Known not-sent local case locks incomplete; uncertainty/drift/privacy/budget/system capacity => global stop, no automatic resend.',
        no_library_updates=True,no_new_training=True,source=sources,frozen_inputs=inputs,budget=budget,
        no_prior_authorization_reuse=True,price_precheck=read(RUN/'Price_Precheck.json'),
        opportunity='No inference of no opportunity from nonuse. Any later public-only annotations are separate and never delivered to Actor.',
        analysis=dict(unit='200 predeclared tasks, not 400 independent tasks',
            pair_categories=['both_correct','confirmed_gain','confirmed_loss','both_wrong','unverified_or_incomplete'],
            incomplete_denominator=200,cluster='family_id',bootstrap_seed=2026112205,bootstrap_samples=10000,
            sensitivity_cluster='dataset/source_collection_or_domain',no_subgroup_selection_for_main_analysis=True),
        model_callgraph=['run -> episode -> NoGoldMathController -> DurableSolver -> NoGoldSolverChannel -> SharedTransport -> api.deepseek.com'],
        worker_callgraph=['FrozenOperationRuntime -> existing DockerWorker'],
        other_model_entrypoints=[],native_success_learning='NOT_CONNECTED; both libraries fixed')
    immutable(RUN/'Freeze.json',plan)
    immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return dict(status='FROZEN_AWAITING_NEW_AUTHORIZATION',protocol_sha256=fingerprint(plan),budget=budget)


def verify(*,history=True):
    plan=read(RUN/'Freeze.json')
    if fingerprint(plan)!=read(RUN/'Freeze_Receipt.json')['protocol_sha256']:
        raise ValueError('FROZEN_PROTOCOL_DRIFT')
    for rel,digest in plan['source'].items():
        if sha(REPO/rel)!=digest:
            raise ValueError('FROZEN_SOURCE_DRIFT:'+rel)
    for rel,digest in plan['frozen_inputs'].items():
        if sha(RUN/rel)!=digest:
            raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    if prior.old.backend().manifest()!=plan['worker'] or asdict(POLICY)!=plan['policy']:
        raise ValueError('SHARED_EXECUTION_CONDITION_DRIFT')
    if history:preserve()
    return plan


def episode(task,arm,sequence,plan,budget,health):
    folder=LIVE/'episodes'/task.task_id/arm
    local=copy_library(cards(arm),folder)
    runtime=FrozenOperationRuntime(local,permission=permission(arm),run_id=RUN.name,
        task_id=task.task_id,backend=prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
    client=DurableSolver(folder,budget,health=health,network_policy=plan['network_policy'],mode=VERSION)
    controller=NoGoldMathController(client,folder/'controller.jsonl',policy=POLICY,tools=runtime)
    eid=f'{RUN.name}/{task.task_id}/{arm}'
    try:lock=controller.solve(task,episode_id=eid,sequence=sequence,resume=True)
    except DefinitelyNotSent as exc:
        lock=known_unsent_lock(controller,client,task,eid,sequence,exc)
    immutable(folder/'Locked.json',lock)
    return lock


def score_pair(task,locks,*,root=None,reference_loader=None):
    root=Path(root or LIVE)
    if set(locks)!=set(ARMS):
        raise PermissionError('BOTH_LOCKS_REQUIRED_BEFORE_PRIVATE_READ')
    for arm,lock in locks.items():
        require_lock(lock,root/'episodes'/task.task_id/arm/'controller.jsonl')
    # No private parser is called above this boundary. Source identity is checked below.
    refs=reference_loader() if reference_loader else read(RUN/'private/FutureEval_Scoring.json')
    ref=refs[task.task_id]
    if ref['problem_sha256']!=fingerprint(task.problem):raise ValueError('SCORER_PROBLEM_DRIFT')
    results={}
    for arm,lock in locks.items():
        path=root/'episodes'/task.task_id/arm/'score.json'
        identity=dict(task_id=task.task_id,group=arm,locked_sha256=lock['locked_sha256'],
            all_final_locks={a:l['locked_sha256'] for a,l in locks.items()},scorer_version=SCORER_VERSION)
        if path.exists():
            results[arm]=read(path)
            if any(results[arm][k]!=v for k,v in identity.items()):raise ValueError('SCORE_REPLAY_DRIFT')
            continue
        start=time.monotonic()
        value=dict(identity,math_verdict=grade_locked(lock,ref['gold_answer']),
            private_feedback_to_actor=False,reference_sha256=fingerprint(ref),
            host_scalar_checks=1,host_seconds=time.monotonic()-start)
        immutable(path,value);results[arm]=value
    return results


def run(authorization):
    plan=verify();check_authorization(plan,authorization)
    LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        budget=account(plan)
        def health():
            if time.time()>=dt.datetime.fromisoformat(DEADLINE).timestamp() or budget.remaining_seconds<=0:
                raise BudgetExhausted('ABSOLUTE_OR_RUN_DEADLINE')
            if budget.blocking_requests():raise RuntimeError('UNKNOWN_OR_PENDING_GLOBAL_STOP')
        current=None
        try:
            if not (LIVE/'Completion.json').exists():
                tasks={t['task_id']:t for t in read(RUN/'FutureEval_Public_Tasks.json')}
                for scheduled in read(RUN/'Schedule.json'):
                    verify(history=False)
                    task=PublicMathTask.parse(tasks[scheduled['task_id']]);locks={}
                    for arm in scheduled['groups']:
                        current=dict(task_id=task.task_id,group=arm,sequence=scheduled['sequence'])
                        health();locks[arm]=episode(task,arm,scheduled['sequence'],plan,budget,health)
                    score_pair(task,locks)
                    immutable(LIVE/'pairs'/f"{scheduled['sequence']:03d}.json",dict(
                        task_id=task.task_id,locks={a:l['locked_sha256'] for a,l in locks.items()}))
                    if (scheduled['sequence']+1)%10==0:
                        print(canonical(dict(completed_tasks=scheduled['sequence']+1,budget=budget.snapshot())),flush=True)
                immutable(LIVE/'Completion.json',dict(status='MODEL_EXECUTION_COMPLETE',tasks=200,episodes=400,
                    teacher_requests=0,library_unchanged=True,budget=budget.snapshot()))
            verify()
        except BaseException as exc:
            write_json(LIVE/f'interruptions/{time.time_ns()}.json',dict(status='GLOBAL_STOP',item=current,
                exception=type(exc).__name__,reason=str(exc)[:1000],budget=budget.snapshot(),no_auto_resend=True))
            raise
    from report_natural_hamilton_evaluation import report
    return report()


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['prepare','freeze','verify','run','report'])
    parser.add_argument('--authorization',type=Path)
    args=parser.parse_args()
    if args.command=='prepare':result=prepare_inputs()
    elif args.command=='freeze':result=freeze()
    elif args.command=='verify':result=dict(status='VERIFIED',protocol_sha256=fingerprint(verify()))
    elif args.command=='run':result=run(args.authorization)
    else:
        from report_natural_hamilton_evaluation import report
        result=report()
    print(canonical(result))


if __name__=='__main__':main()
