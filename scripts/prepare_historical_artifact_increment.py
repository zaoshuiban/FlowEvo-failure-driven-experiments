#!/usr/bin/env python3
"""Bounded offline import/entry acceptance and frozen G/R preparation.

prepare: two public fixture validations and one Actor/Worker continuation check.
freeze: no model, no Worker; consumes focused acceptance results.
run: explicit new authorization file required; never enabled by preparation.
"""
import argparse
import copy
import fcntl
import json
import sys
import time
from dataclasses import asdict
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'FlowEvo/src'))
from failure_evo.contracts import canonical, fingerprint
from failure_evo.skill_runtime import sha
from failure_evo.artifact_import import freeze_baseline
from failure_evo.teacher_acquisition import AcquisitionScheduler
from failure_evo.math_actor_tools import FrozenOperationRuntime, actor_messages
from failure_evo.autonomous_mvp import FrozenLinuxBackend
from failure_evo.math_stream import DurableSolver
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.network_transport import DEFAULT_POLICY
from memory.primitive_store import PrimitiveStore
from code_math.no_gold import PublicMathTask, NoGoldPolicy, NoGoldMathController

RUN=REPO/'runs/historical_artifact_increment_20261121'
OUT=REPO/'reports/historical_artifact_increment_20261121'
SOURCE=REPO/'runs/math_p2_all12_20261027_01/candidates_bound/43cda71416fe598643a93400f493c22ad510b0e5232a44d5927cbe2d9ebe43f8.py'
ORIGINAL=SOURCE.parent/'engineering.jsonl'
HISTORY=REPO/'runs/historical_capability_gap_review_20261120/freeze.json'
PRIVATE=REPO/'reports/math_no_gold_p0_20261027/data/private/design.jsonl'
ARTIFACT='p2-candidate3-distinct-values'
POLICY=NoGoldPolicy(mode='actor_tools_v1',actor_requests=3,tool_calls=2,input_upper=32768,output_tokens=4096,reflection_calls=0)
CONTRACT=dict(
    purpose='Count distinct numerical results of all full binary parenthesizations of the supplied ordered arithmetic expression.',
    parameters={'nums':'Ordered integer operands.', 'ops':'Ordered binary operators; len(ops) = len(nums) - 1.'},
    preconditions='2 to 7 integer operands in [1, 100], operators +, -, *. Preserve the given order. No division or unary operators.',
    output='Integer count of distinct values. Does not return a minimum, maximum, or number of parenthesization forms.',
    side_effects='None; isolated frozen Python module.',
    failure='Unsupported arguments are rejected; actual runtime errors are returned. Applicability to the requested quantity is the Actor decision.',
    input_schema={'type':'object','properties':{
        'nums':{'type':'array','minItems':2,'maxItems':7,'items':{'type':'integer','minimum':1,'maximum':100}},
        'ops':{'type':'array','minItems':1,'maxItems':6,'items':{'type':'string','enum':['+','-','*']}}},
        'required':['nums','ops'],'additionalProperties':False},
    length_relations=[dict(left='nums',right='ops',offset=1)])

def read(path):return json.loads(Path(path).read_text())
def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    raw=canonical(value)+'\n'
    if path.exists() and path.read_text()!=raw:raise PermissionError('IMMUTABLE_PREPARATION_FILE:'+str(path))
    path.write_text(raw)
def digest(path):return sha(Path(path).read_text())
def scheduler(root):
    store=PrimitiveStore(str(root/'primitives.json'),str(root/'primitives'))
    return AcquisitionScheduler(root=root/'imports',registry=None,primitive_store=store,sandbox=None,
                                phase='development',max_items=1)
def grant(card,run_id,task_ids,max_calls):
    return dict(version='draft-permission-v1',scope='development_diagnostic',run_id=run_id,
        task_ids=task_ids,max_calls=max_calls,allowed={card['primitive_id']:dict(source_sha256=card['source_sha256'],
        contract_sha256=fingerprint(card['operation_contracts'][card['helper_name']]),
        dependency_sha256=fingerprint(card['executable_dependencies']),entry_point=card['helper_name'])})
def backend():
    m=read(HISTORY)['worker'];b=FrozenLinuxBackend(image=m['image'],worker_script=m['worker_script'])
    if b.manifest()!=m:raise ValueError('HISTORICAL_WORKER_DRIFT')
    return b
def budget(path,run_id,ph,*,calls,tools,cost=4000000):
    return PersistentBudget(path,run_id=run_id,protocol_hash=ph,max_calls=calls,max_tokens=calls*36864,
        max_tools=tools,max_cost_microusd=cost,token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=tools*15000,
        tool_milliseconds_upper=15000,wall_seconds=3600)

def prepare():
    if (RUN/'prepared.json').exists():
        print(canonical(read(RUN/'prepared.json')));return
    if RUN.exists():raise RuntimeError('PARTIAL_PREPARATION_REQUIRES_AUDIT_NO_AUTOMATIC_REEXECUTION')
    RUN.mkdir(parents=True)
    old={str(p.relative_to(REPO)):digest(p) for p in [SOURCE,ORIGINAL,HISTORY,PRIVATE,
         REPO/'runs/math_p2_all12_20261027_01/source_failures.json',REPO/'runs/math_p3_functional_audit_20261027_01/scores.json']}
    save(RUN/'historical_identity.json',old)
    original=next(r['payload']['artifact'] for r in map(json.loads,ORIGINAL.read_text().splitlines())
                  if r.get('payload',{}).get('artifact',{}).get('code_sha256')==digest(SOURCE))
    if sha(original['response']['code'])!=digest(SOURCE):raise ValueError('ORIGINAL_RESPONSE_SOURCE_MISMATCH')
    baseline=freeze_baseline('共同基础库＋归档产物增量实验',[],
        stage='Current explicit no_gold controller entry, no supplied router. CodeSkillLibrary is not constructed on this branch of runner; no callable archive is removed.',
        increments=[ARTIFACT])
    save(RUN/'Baseline_Manifest.json',baseline)
    m=dict(artifact_id=ARTIFACT,artifact_origin='historical_failure_learning',
        original_source_run='math_p2_all12_20261027_01',original_generation_receipt=dict(
            path=str(ORIGINAL),sha256=digest(ORIGINAL),model=original['model'],
            response_sha256=original['response']['response_sha256'],wire_sha256=original['response']['wire_sha256']),
        source_evidence_ids=original['source_event_ids'],source_sha256=digest(SOURCE),
        dependency_sha256=fingerprint({}),entry_point='_count_distinct_values',contract_sha256=fingerprint(CONTRACT),
        baseline_snapshot_id=baseline['snapshot_id'],baseline_membership='increment',
        imported_at=time.strftime('%Y-%m-%dT%H:%M:%SZ',time.gmtime()),source_path=str(SOURCE),
        dependencies={},operation_contract=CONTRACT,source_lineage_ids=['legacy-source-failure-index:7'])
    save(RUN/'Artifact_Manifest.json',m)
    b=backend();checks=[]
    # Public arithmetic fixtures; no study test, private assertion, or answer in Worker.
    for i,(args,expected) in enumerate([([[1,2,3],['+','*']],2),([[5,2,1],['-','-']],2)]):
        save(RUN/f'checks/{i}.started.json',dict(source_sha256=m['source_sha256'],entry_point=m['entry_point'],args=args))
        start=time.monotonic()
        with b(SOURCE) as worker:result=worker.call(dict(mode='function',function=m['entry_point'],args=args,timeout=5))
        check=dict(args=args,expected_public=expected,result=result,passed=result.get('status')=='OK' and result.get('value')==expected,host_seconds=time.monotonic()-start)
        save(RUN/f'checks/{i}.json',check);checks.append(check)
    receipt=dict(kind='frozen-entry-validation-v1',origin='LOCAL_DOCKER',worker_manifest=b.manifest(),checks=checks,
        passed=all(c['passed'] for c in checks),**{k:m[k] for k in ('source_sha256','dependency_sha256','entry_point','contract_sha256')})
    save(RUN/'entry_validation.json',receipt)
    receipt['receipt_ref']=dict(path=str(RUN/'entry_validation.json'),sha256=digest(RUN/'entry_validation.json'))
    save(RUN/'entry_validation_ref.json',receipt)
    acq=scheduler(RUN/'development_library')
    imported=acq.import_verified_artifact(m,receipt,baseline)
    save(RUN/'import_result.json',imported);card=imported['compiled_operations'][0]
    # Mock only the Actor boundary. The third tool execution uses the real original module.
    task=PublicMathTask('engineering-public-fixture','For 2 * 3 + 4, count the distinct values obtainable by full parenthesization.')
    offline=RUN/'offline_continuation';per=grant(card,'engineering:archive-entry',[task.task_id],1)
    tool=FrozenOperationRuntime([card],permission=per,run_id=per['run_id'],task_id=task.task_id,backend=b,journal=offline/'tools.jsonl')
    outputs=iter([canonical(dict(action='call',operation_id=card['primitive_id'],arguments=dict(nums=[2,3,4],ops=['*','+']))),
                  canonical(dict(action='final',answer='2'))])
    def sender(wire):
        text=next(outputs)
        return dict(id='MOCK_INTERFACE_ONLY',model='deepseek-flash',choices=[dict(message=dict(content=text),finish_reason='stop')],
                    usage=dict(prompt_tokens=40,completion_tokens=10,total_tokens=50))
    account=budget(offline/'budget.jsonl','engineering:archive-entry',fingerprint(m),calls=3,tools=0)
    client=DurableSolver(offline,account,engineering=True,sender=sender,mode='actor_tools_v1')
    ctl=NoGoldMathController(client,offline/'controller.jsonl',policy=POLICY,tools=tool)
    locked=ctl.solve(task,episode_id='engineering-fixture',sequence=0,resume=True)
    assert locked['model_calls']==2 and locked['operator_events'][0]['value']==2 and locked['selection']=='actor_final'
    assert ctl.solve(task,episode_id='engineering-fixture',sequence=0,resume=True)==locked
    summary=dict(status='OFFLINE_PREPARED',paid_model_requests=0,teacher_requests=0,new_algorithm_generations=0,
        mock_actor_requests=2,real_worker_jobs=3,import_counts=acq.counters(),artifact_status=card['status'],
        math_frozen_execution_ready=True,math_teacher_acquisition_ready=False,
        source_sha256=m['source_sha256'],public_validation_passed=receipt['passed'],actor_continuation_passed=True)
    save(RUN/'prepared.json',summary)
    assert all(digest(REPO/p)==h for p,h in old.items())
    print(canonical(summary))

def frozen_sources():
    paths=list((REPO/'FlowEvo/src').rglob('*.py'))+[Path(__file__),REPO/'scripts/tests/test_historical_artifact_increment.py']
    return {str(p.relative_to(REPO)):digest(p) for p in sorted(paths)}

def freeze():
    acceptance=read(RUN/'acceptance.json')
    if not acceptance['passed']:raise ValueError('OFFLINE_ACCEPTANCE_REQUIRED')
    card=read(RUN/'import_result.json')['compiled_operations'][0]
    # Fixed, already-exposed Design pool. Never relabel as independent generalization.
    tasks=[j['task'] for j in read(HISTORY)['jobs'] if j['role']=='Exposed_Design']
    assert len(tasks)==12 and len({t['task_id'] for t in tasks})==12
    save(RUN/'Stage2_Public_Tasks.json',tasks)
    permission=grant(card,RUN.name,[t['task_id'] for t in tasks],24)
    save(RUN/'Stage2_Permission.json',permission)
    policy=asdict(POLICY)
    plan=dict(version='historical-artifact-increment-v1',run_id=RUN.name,base_commit='52be59638505e4037085a9efe2130aafe8d06133',
        experiment='共同基础库＋归档产物增量实验',evaluation_scope='Exposed Design development reuse; not independent generalization.',
        selection='All 12 previously applied P3 candidate-3 Design cases frozen in prior review. Selection is conditioned on historic application, not current Actor performance.',
        roles='8 distinct-value questions and 4 other-quantity controls; all share legacy source family 7; no active support updates.',
        arms=['G','R'],order='Alternate G/R and R/G by fixed task index.',policy=policy,
        task_ids=[t['task_id'] for t in tasks],tasks_sha256=fingerprint(tasks),
        baseline_sha256=digest(RUN/'Baseline_Manifest.json'),artifact_sha256=digest(RUN/'Artifact_Manifest.json'),
        permission_sha256=fingerprint(permission),card_sha256=fingerprint(card),worker=backend().manifest(),
        learning_store_sha256=digest(RUN/'development_library/primitives.json'),
        budgets=dict(actor_requests=72,teacher_requests=0,requests_per_episode=3,tool_attempts_per_episode=2,
            local_worker_jobs=24,max_cost_microusd=4000000,max_seconds=3600,input_upper=32768,output_tokens=4096,
            maximum_token_reservation_cost_microusd=3185064),
        pricing=dict(checked_date='2026-11-21',url='https://api-docs.deepseek.com/quick_start/pricing/',
            flash_peak_input_per_million_usd=0.3,flash_peak_output_per_million_usd=1.2,reservation_all_tokens_per_million_usd=1.2),
        model='deepseek-flash',endpoint='https://api.deepseek.com/chat/completions',network_policy=DEFAULT_POLICY,
        groups=dict(G='Fresh copy of fixed common baseline, empty operation catalog.',R='Same baseline and Actor budget plus one frozen archived operation.'),
        generic_python_tool=False,per_task_isolation=True,score_after_both_locks=True,no_candidate_revision=True,
        no_support_updates=True,no_evaluation_feedback_to_next_task=True,
        private_scorer=dict(path=str(PRIVATE),sha256=digest(PRIVATE),feedback_to_actor=False),
        sources=frozen_sources(),acceptance_sha256=digest(RUN/'acceptance.json'),
        authorized=False,new_paid_model_requests=0)
    save(RUN/'Stage2_Freeze.json',plan)
    save(RUN/'Stage2_Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    preview=actor_messages(PublicMathTask.parse(tasks[0]),[dict(operation_id=card['primitive_id'],source_sha256=card['source_sha256'],
        contract_sha256=fingerprint(CONTRACT),contract=CONTRACT)],[],remaining_requests=3)
    save(RUN/'First_Request_Preview.json',preview)
    print(canonical(dict(status='FROZEN_NOT_AUTHORIZED',protocol_sha256=fingerprint(plan),tasks=12,paid_requests=0,budget=plan['budgets'])))

def verify():
    plan=read(RUN/'Stage2_Freeze.json')
    if fingerprint(plan)!=read(RUN/'Stage2_Freeze_Receipt.json')['protocol_sha256']:raise ValueError('PLAN_DRIFT')
    for rel,h in plan['sources'].items():
        if digest(REPO/rel)!=h:raise ValueError('FROZEN_CODE_DRIFT:'+rel)
    for name,key in [('Baseline_Manifest.json','baseline_sha256'),('Artifact_Manifest.json','artifact_sha256'),('acceptance.json','acceptance_sha256')]:
        if digest(RUN/name)!=plan[key]:raise ValueError('FROZEN_INPUT_DRIFT:'+name)
    if fingerprint(read(RUN/'Stage2_Public_Tasks.json'))!=plan['tasks_sha256']:raise ValueError('TASK_DRIFT')
    if fingerprint(read(RUN/'Stage2_Permission.json'))!=plan['permission_sha256']:raise ValueError('PERMISSION_DRIFT')
    card=read(RUN/'import_result.json')['compiled_operations'][0]
    if fingerprint(card)!=plan['card_sha256'] or digest(card['code_path'])!=card['source_sha256']:raise ValueError('CARD_DRIFT')
    if digest(RUN/'development_library/primitives.json')!=plan['learning_store_sha256']:raise ValueError('EVALUATION_CHANGED_LEARNING_STORE')
    if digest(PRIVATE)!=plan['private_scorer']['sha256']:raise ValueError('SCORER_MATERIAL_DRIFT')
    if backend().manifest()!=plan['worker']:raise ValueError('WORKER_DRIFT')
    return plan

def run(authorization):
    plan=verify();ph=fingerprint(plan);auth=read(authorization)
    expected=dict(run_id=plan['run_id'],protocol_sha256=ph,endpoint=plan['endpoint'],model=plan['model'],
                  max_actor_requests=72,max_teacher_requests=0,max_cost_microusd=4000000,paid_api_authorized=True)
    if auth!=expected:raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED')
    live=RUN/'real_01';live.mkdir(exist_ok=True)
    from code_math.private_math_scoring import PrivateMathScorer
    with (live/'run.lock').open('a') as lockfile:
        fcntl.flock(lockfile,fcntl.LOCK_EX|fcntl.LOCK_NB)
        b=budget(live/'budget.jsonl',plan['run_id'],ph,calls=72,tools=24)
        def health():
            verify()
            if b.snapshot()['unknown_or_pending_requests']:
                # DurableSolver may recover only confirmed pre-send connection failures.
                for rid in b.snapshot()['unknown_or_pending_requests']:
                    if not b.safe_pre_send(b.request_state(rid),plan['network_policy']):raise RuntimeError('UNSETTLED_REQUEST_NO_REISSUE')
        client=DurableSolver(live,b,health=health,network_policy=plan['network_policy'],mode='actor_tools_v1')
        private=[json.loads(l) for l in PRIVATE.read_text().splitlines()]
        card=read(RUN/'import_result.json')['compiled_operations'][0]
        baseline=read(RUN/'Baseline_Manifest.json');permission=read(RUN/'Stage2_Permission.json');pairs=[]
        for i,row in enumerate(read(RUN/'Stage2_Public_Tasks.json')):
            task=PublicMathTask.parse(row);locks={};scores={}
            for arm in (['G','R'] if i%2==0 else ['R','G']):
                health();folder=live/arm/task.task_id
                save(folder/'Baseline_Manifest.json',copy.deepcopy(baseline))
                runtime=FrozenOperationRuntime([copy.deepcopy(card)],permission=permission,run_id=plan['run_id'],
                    task_id=task.task_id,backend=backend(),journal=live/'tools.jsonl',budget=b) if arm=='R' else None
                ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=POLICY,tools=runtime)
                locks[arm]=ctl.solve(task,episode_id=arm+'/'+task.task_id,sequence=i,resume=True)
            # Private feedback is unreachable before both immutable final answers.
            for arm in ['G','R']:
                folder=live/arm/task.task_id
                scores[arm]=PrivateMathScorer(private,folder/'controller.jsonl',folder/'scores.jsonl',strict_delivery=True).score(task,locks[arm])
            pairs.append(dict(task_id=task.task_id,correct={a:scores[a]['correct'] for a in scores},
                calls={a:locks[a]['model_calls'] for a in locks},tools={a:len(locks[a]['operator_events']) for a in locks}))
            save(live/f'pairs/{i}.json',pairs[-1])
        result=dict(pairs=pairs,saved=sum(not p['correct']['G'] and p['correct']['R'] for p in pairs),
            harmed=sum(p['correct']['G'] and not p['correct']['R'] for p in pairs),
            calls_saved=sum(p['calls']['G']-p['calls']['R'] for p in pairs),budget=b.snapshot(),
            interpretation=plan['evaluation_scope'],library_changed=False)
        save(live/'result.json',result);print(canonical(result))

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('mode',choices=['prepare','freeze','verify','run'])
    parser.add_argument('--authorization');a=parser.parse_args()
    if a.mode=='run':
        if not a.authorization:parser.error('run requires a new explicit --authorization file')
        run(a.authorization)
    elif a.mode=='prepare':prepare()
    elif a.mode=='freeze':freeze()
    else:print(canonical(dict(status='VERIFIED',protocol_sha256=fingerprint(verify()),paid_requests=0)))
