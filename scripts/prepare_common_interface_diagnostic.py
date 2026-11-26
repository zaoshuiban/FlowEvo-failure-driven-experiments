#!/usr/bin/env python3
"""One exposed 32-task diagnostic on the existing Actor, Worker and ledger."""
import argparse
import copy
import datetime as dt
import difflib
import fcntl
import json
import math
import sys
import time
from dataclasses import asdict
from pathlib import Path
import artifact_transfer_v2_support as old
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_diagnostic_protocol import actor_messages, VERSION, SYSTEM
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.math_stream import DurableSolver
from failure_evo.network_transport import DEFAULT_POLICY
from failure_evo.workflow_protocol_v2 import Limits, prepare as prepare_wire, PreflightRejected
from failure_evo.runtime import BudgetExhausted
from code_math.no_gold import PublicMathTask, NoGoldMathController, NoGoldPolicy
from summarize_artifact_transfer_v2 import records

REPO = old.REPO
RUN = REPO/'runs/common_interface_diagnostic_20261122'
OUT = REPO/'reports/common_interface_diagnostic_20261122'
read, save, digest = old.read, old.save, old.digest
POLICY = NoGoldPolicy(mode=VERSION, actor_requests=4, tool_calls=2, reflection_calls=0)
SEED = 2026112201
CHANGED = {'FlowEvo/src/code_math/no_gold.py', 'FlowEvo/src/failure_evo/math_actor_tools.py',
           'FlowEvo/src/failure_evo/math_transport.py'}

def preserve_parent():
    inherited = read(RUN/'Inherited_Implementation.json')
    for rel, sha in inherited['protected_parent_files'].items():
        if digest(REPO/rel) != sha:
            raise ValueError('PARENT_RECORD_CHANGED:'+rel)
    for rel, sha in inherited['source_snapshot'].items():
        if digest(RUN/'prior_source_snapshot'/rel) != sha:
            raise ValueError('PARENT_SNAPSHOT_CHANGED:'+rel)
        if rel not in CHANGED and digest(REPO/rel) != sha:
            raise ValueError('UNPLANNED_SOURCE_CHANGE:'+rel)
    old.preserve_old()

def cards():
    return [x['compiled_operations'][0] for x in read(RUN/'Import_Results.json')]

def catalog():
    return sorted([dict(operation_id=c['primitive_id'], source_sha256=c['source_sha256'],
                        contract_sha256=fingerprint(c['operation_contracts'][c['helper_name']]),
                        contract=c['operation_contracts'][c['helper_name']]) for c in cards()],
                  key=lambda c:c['operation_id'])

def select_tasks():
    """Outcome-informed development strata, never independent evaluation."""
    prior = read(old.OUT/'Artifact_Transfer_Result.json')
    semantic = read(old.OUT/'Postlock_Semantic_Review.json')
    metadata = {t['task_id']:t for t in read(old.RUN/'Task_Metadata.json')}
    public = {t['task_id']:t for t in read(old.RUN/'Public_Tasks.json')}
    refusal = {e['task_id'] for e in semantic['catalog_evidence']
               if e['group']=='G' and e['label']=='EXPLICIT_TOOL_AVAILABILITY_BASED_INABILITY_OR_PLACEHOLDER'}
    groups = {}
    # Two count, four first-hit, two natural-control refusal examples.
    empty = []
    for mechanism, count in [('count',2), ('first_hit',4), ('control',2)]:
        pool = [tid for tid in refusal if (metadata[tid]['mechanism_stratum']==mechanism
                if mechanism!='control' else metadata[tid]['panel']=='exploratory_natural')]
        pool.sort(key=lambda tid:fingerprint([SEED,'refusal',tid]))
        if len(pool)<count:
            raise ValueError('INSUFFICIENT_EXPOSED_REFUSAL_EXAMPLES')
        empty.extend(pool[:count])
    groups['empty_catalog_refusal'] = empty
    groups['answer_self_inconsistency'] = (
        [f'aux-first-hit-7-{i:02d}' for i in range(5)] +
        ['aux-count-3-02','aux-count-5-00','aux-first-hit-0-00'])
    groups['controls'] = ['aux-control-count-0-00','aux-control-count-1-02',
        'aux-control-first-hit-2-01','aux-control-other-0-03','aux-control-other-0-01',
        'omni-row-1094','omni-row-2038','aux-control-first-hit-3-00']
    used = {tid for ids in groups.values() for tid in ids}
    if len(used)!=24:
        raise ValueError('DEVELOPMENT_STRATUM_OVERLAP')
    normal = []
    for mechanism in ('count','first_hit'):
        for relation in ('direct','compositional'):
            pool = [t['task_id'] for t in metadata.values() if t['mechanism_stratum']==mechanism
                    and t['direct_or_compositional']==relation and t['task_id'] not in used]
            pool.sort(key=lambda tid:fingerprint([SEED,'applicable',tid]))
            normal.extend(pool[:2])
    groups['normal_applicability'] = normal
    items = []
    for group, ids in groups.items():
        if len(ids)!=8:
            raise ValueError('EIGHT_TASKS_PER_DIAGNOSTIC_STRATUM')
        for tid in ids:
            item = copy.deepcopy(metadata[tid])
            tags = []
            if tid in refusal:tags.append('HISTORICAL_G_CATALOG_INABILITY')
            if tid in groups['answer_self_inconsistency']:tags.append('HISTORICAL_ANSWER_SELF_INCONSISTENCY')
            tags.append('CONTRACT_RELATED' if item['mechanism_stratum'] in ('count','first_hit') else 'CONTROL_TARGET')
            item.update(diagnostic_stratum=group, development_exposure='EXPOSED_V2_TASK_AND_OUTCOME',
                        phenomenon_tags=tags,
                        selection_role='purposefully selected development diagnostic',
                        historical_episodes=[dict(group=e['group'],repeat=e['repeat'],
                            final_answer=e['final_answer'],math_verdict=e['math_verdict'],
                            score_reference=e['score_reference'],lock_reference=e['lock_reference'])
                            for e in prior['episodes'] if e['task_id']==tid])
            items.append(item)
    if len({t['task_id'] for t in items})!=32:
        raise ValueError('DISTINCT_32_REQUIRED')
    items.sort(key=lambda t:fingerprint([SEED,'order',t['task_id']]))
    selection = dict(seed=SEED, groups=groups, outcome_informed=True,
        normal_selection='Two per mechanism x direct/compositional, fixed hash order; exclude already selected.',
        refusal_selection='Two count, four first-hit, two natural control; fixed hash order within existing refusal audit.',
        inconsistency_selection='Five documented unreachable-task contradictions and three previously inspected explicit self-corrections.',
        control_selection='All five prior loss tasks, both unrelated natural-call tasks, one exact-position boundary task.',
        not_independent_generalization=True, new_model_requests=0)
    save(RUN/'Selection.json',selection)
    save(RUN/'Task_Metadata.json',items)
    save(RUN/'Public_Tasks.json',[public[t['task_id']] for t in items])
    gold = read(old.RUN/'private/Scoring.json')
    save(RUN/'private/Scoring.json',{t['task_id']:gold[t['task_id']] for t in items})
    # Preserve evidence references and explanations on the private audit side.
    save(RUN/'private/Selection_Evidence.json',dict(
        refusal=[e for e in semantic['catalog_evidence'] if e['task_id'] in empty],
        self_inconsistency=[e for e in semantic['answer_explanation_counterexamples']
                            if e['task_id'] in groups['answer_self_inconsistency']],
        extra_inconsistency_receipts=[dict(task_id=tid,path=str(old.RUN/'real_01/episodes'/tid/'r1/G/controller.jsonl'))
                                     for tid in groups['answer_self_inconsistency'][-3:]],
        negative_pairs=semantic['negative_pairs']))
    return items

def prepare():
    preserve_parent()
    if (RUN/'Freeze.json').exists():
        raise PermissionError('ALREADY_FROZEN_NO_REPREPARATION')
    for name in ['Artifact_Manifests.json','Import_Results.json','Baseline_Manifest.json']:
        (RUN/name).write_bytes((old.RUN/name).read_bytes())
    tasks = select_tasks()
    permission = old.grant(cards(),RUN.name,[t['task_id'] for t in tasks],64)
    save(RUN/'Permission.json',permission)
    schedule = []
    for i,t in enumerate(tasks):
        for arm in (('G','R') if i%2==0 else ('R','G')):
            schedule.append(dict(task_id=t['task_id'],group=arm,repeat=1,sequence=len(schedule),
                                 episode_id=f"{t['task_id']}/r1/{arm}",batch=i//8+1))
    save(RUN/'Schedule.json',schedule)
    save(RUN/'Analysis_Plan.json',dict(
        primary='New G/R final VALID_FINAL and PASS; fixed 32-task denominator, one predeclared repeat.',
        secondary='Paired draft-to-final changes, scored only after both final locks; no correctness feedback.',
        old_comparison='Same selected tasks, prior two-repeat means; descriptive exposed comparison, not randomized interface causal effect.',
        strata=['diagnostic_stratum','mechanism_stratum','direct_or_compositional'],
        bootstrap_seed=SEED,bootstrap_samples=10000,cluster='Preserve original/template family; exposed diagnostic only.',
        refusal_audit='Inspect all new G/R final explanations for explicit catalog-based inability; retain quote and receipt. No automatic claim from keyword presence.',
        interpretation='Equal four request slots remove request-count asymmetry; returned values, context tokens and Worker computation remain different.',
        stopping='One complete batch. No prompt/candidate/task revisions or selective reruns based on results.',
        future_priority='Repeated computational needs in real task streams; priority, not a pre-learning transfer eligibility requirement.'))
    # Reuse verified unchanged modules; exercise their return paths under the new four-slot schedule.
    fixture = PublicMathTask('old-public-fixture',
        'Compute the number of distinct values of the ordered expression 1+2*3 under full binary '
        'parenthesization, then add m+n for the probability m/n of hitting (1,0) within one step '
        'from (0,0), choosing uniformly between (1,0) and (-1,0).')
    folder = RUN/'preparation/four_slot_continuation'
    outputs = [canonical(dict(action='call',operation_id=catalog()[0]['operation_id'],
                             arguments=dict(nums=[1,2,3],ops=['+','*']))),
               canonical(dict(action='call',operation_id=catalog()[1]['operation_id'],
                             arguments=dict(parameters=dict(target_x=1,target_y=0,max_steps=1,step_set=[[1,0],[-1,0]])))),
               canonical(dict(action='draft',explanation='Two plus three.',answer='5')),
               canonical(dict(action='final',explanation='Check: 2+3=5.',answer='5'))]
    engineering = 'engineering:common-interface-diagnostic'
    permission = old.grant(cards(),engineering,[fixture.task_id],2)
    budget = old.account(folder/'budget.jsonl',engineering,fingerprint(outputs),calls=4,tools=2,cost=200000,seconds=3600)
    def sender(wire):
        slot=4-json.loads(wire['messages'][1]['content'])['remaining_requests']
        return dict(model='deepseek-flash',choices=[dict(message=dict(content=outputs[slot]),finish_reason='stop')],
                    usage=dict(prompt_tokens=50,completion_tokens=20,total_tokens=70))
    client = DurableSolver(folder,budget,engineering=True,sender=sender,mode=VERSION)
    runtime = FrozenOperationRuntime(cards(),permission=permission,run_id=engineering,
        task_id=fixture.task_id,backend=old.backend(),journal=folder/'tools.jsonl',budget=budget)
    controller = NoGoldMathController(client,folder/'controller.jsonl',policy=POLICY,tools=runtime)
    lock = controller.solve(fixture,episode_id='fixture',sequence=0,resume=True)
    if lock['model_calls']!=4 or lock['final_answer']!='5' or [c.get('value') for c in lock['operator_events']]!=[2,'3']:
        raise ValueError('REAL_WORKER_FIXED_SLOT_CHECK_FAILED')
    save(RUN/'Preparation_Receipt.json',dict(passed=True,new_model_requests=0,teacher_requests=0,
        mock_interface_requests=4,real_worker_calls=2,budget=budget.snapshot(),controller_lock_sha256=lock['locked_sha256'],
        inherited_algorithms_unchanged=True))
    return dict(status='PREPARED',tasks=32,real_worker_calls=2,new_model_requests=0)

def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=plan['run_id'],protocol_sha256=fingerprint(plan),endpoint=plan['endpoint'],
        model=plan['model'],max_actor_requests=256,max_teacher_requests=0,max_worker_calls=64,
        max_host_scores=128,max_cost_microusd=12000000,wall_seconds=3600,
        absolute_deadline_utc=b['absolute_deadline_utc'],paid_api_authorized=True)

def freeze():
    preserve_parent()
    if (RUN/'Freeze.json').exists():
        raise PermissionError('FREEZE_ALREADY_EXISTS')
    if not read(RUN/'Acceptance.json')['passed'] or not read(RUN/'Preparation_Receipt.json')['passed']:
        raise ValueError('ACCEPTANCE_REQUIRED')
    budget=dict(tasks=32,episodes=64,repeats=1,actor_requests=256,teacher_requests=0,
        worker_calls=64,preparation_worker_calls=2,host_scores=128,
        score_definition='64 final plus 64 provisional-draft checks; both after final locks.',
        input_tokens_per_request=32768,output_tokens_per_request=4096,wall_seconds=3600,concurrency=1,
        absolute_deadline_utc='2026-11-23T15:59:59+00:00',suggested_authorization_usd=12,
        vendor_peak_no_cache_upper_usd=256*(32768*.30+4096*1.20)/1e6,
        ledger_conservative_upper_microusd=256*44237,actual_billed_usd=None,
        pricing_checked='2026-11-22',pricing_url='https://api-docs.deepseek.com/quick_start/pricing/',
        input_cache_hit_usd_per_million=.006,input_cache_miss_usd_per_million=.3,output_usd_per_million=1.2,
        worker_timeout_seconds=5,worker_memory_mb=256,worker_network='none')
    save(RUN/'Budget_Preview.json',budget)
    previews=[]
    for task in read(RUN/'Public_Tasks.json'):
        for arm in ('G','R'):
            msgs=actor_messages(PublicMathTask.parse(task),catalog() if arm=='R' else [],[],remaining_requests=4)
            wire=prepare_wire(msgs,limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=0)
            previews.append(dict(task_id=task['task_id'],group=arm,wire_sha256=wire.sha256,measures=wire.measures))
    save(RUN/'Request_Previews.json',previews)
    first=PublicMathTask.parse(read(RUN/'Public_Tasks.json')[0])
    save(RUN/'First_Request_Previews.json',{a:actor_messages(first,catalog() if a=='R' else [],[],remaining_requests=4) for a in ('G','R')})
    inherited=read(RUN/'Inherited_Implementation.json')
    source_names=list(inherited['source_snapshot'])+['FlowEvo/src/failure_evo/math_diagnostic_protocol.py',
        'scripts/prepare_common_interface_diagnostic.py','scripts/summarize_common_interface_diagnostic.py',
        'scripts/tests/test_common_interface_diagnostic.py']
    frozen_names=['Inherited_Implementation.json','Artifact_Manifests.json','Import_Results.json',
        'Baseline_Manifest.json','Permission.json','Selection.json','Task_Metadata.json','Public_Tasks.json',
        'private/Scoring.json','private/Selection_Evidence.json','Schedule.json','Analysis_Plan.json',
        'Preparation_Receipt.json','Acceptance.json','Budget_Preview.json','Request_Previews.json']
    plan=dict(version='common-interface-diagnostic-v1',run_id=RUN.name,
        scope='EXPOSED_DEVELOPMENT_COMMON_INTERFACE_DIAGNOSTIC',policy=asdict(POLICY),
        sources={n:digest(REPO/n) for n in source_names},
        frozen_inputs={n:digest(RUN/n) for n in frozen_names},cards_sha256=fingerprint(cards()),
        worker=old.backend().manifest(),budget=budget,analysis=read(RUN/'Analysis_Plan.json'),
        model='deepseek-flash',endpoint='https://api.deepseek.com/chat/completions',
        thinking={'type':'disabled'},temperature=0,model_seed=None,network_policy=DEFAULT_POLICY,
        teacher_requests=0,algorithm_revisions=0,library_updates=False,old_scores_revised=False,
        parent_protocol_sha256=inherited['parent_protocol_sha256'],prior_authorization_reused=False)
    save(RUN/'Freeze.json',plan);save(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    save(RUN/'Authorization_Template.json',authorization_expected(plan))
    return dict(status='FROZEN_NOT_AUTHORIZED',protocol_sha256=fingerprint(plan),budget=budget)

def verify():
    plan=read(RUN/'Freeze.json')
    if fingerprint(plan)!=read(RUN/'Freeze_Receipt.json')['protocol_sha256']:
        raise ValueError('PROTOCOL_DRIFT')
    for rel,sha in plan['sources'].items():
        if digest(REPO/rel)!=sha:raise ValueError('FROZEN_SOURCE_DRIFT:'+rel)
    for rel,sha in plan['frozen_inputs'].items():
        if digest(RUN/rel)!=sha:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    if fingerprint(cards())!=plan['cards_sha256'] or old.backend().manifest()!=plan['worker']:
        raise ValueError('CATALOG_OR_WORKER_DRIFT')
    for c in cards():
        if digest(c['code_path'])!=c['source_sha256']:raise ValueError('ALGORITHM_DRIFT')
    preserve_parent()
    return plan

def score_task(folder,task,locks,reference):
    if set(locks)!=set(('G','R')):
        raise ValueError('BOTH_FINAL_LOCKS_REQUIRED')
    if reference['problem_sha256']!=fingerprint(task.problem):
        raise ValueError('PRIVATE_REFERENCE_BINDING')
    outputs=[]
    bindings={a:locks[a]['locked_sha256'] for a in ('G','R')}
    for arm,lock in locks.items():
        path=folder/'r1'/arm/'score.json'
        identity=dict(task_id=task.task_id,episode_id=lock['episode_id'],
            locked_sha256=lock['locked_sha256'],all_final_locks=bindings,
            scorer_version=SCORER_VERSION,gold_record_sha256=fingerprint(reference))
        if path.exists():
            saved=read(path)
            if any(saved[k]!=v for k,v in identity.items()):raise ValueError('SCORE_BINDING_DRIFT')
            outputs.append(saved);continue
        began=time.monotonic()
        verdict=grade_locked(lock,reference['gold_answer'])
        draft=dict(delivery_status='VALID_FINAL' if lock.get('draft_delivery_status')=='VALID_DRAFT' else 'NO_FINAL',
                   final_answer=lock.get('draft_answer'))
        draft_verdict=grade_locked(draft,reference['gold_answer'])
        value=dict(identity,math_verdict=verdict,draft_math_verdict=draft_verdict,
            delivery_status=lock['delivery_status'],execution_status=lock['execution_status'],
            correct=True if verdict=='PASS' else False if verdict=='FAIL' else None,
            scored_at=time.time(),scorer_host_seconds=time.monotonic()-began,
            private_feedback_to_actor=False,final_and_draft_checks=2)
        save(path,value);outputs.append(value)
    return outputs

def run(authorization):
    plan=verify();auth=read(authorization)
    if auth!=authorization_expected(plan) or Path(authorization).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('EXACT_NEW_RUN_AUTHORIZATION_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if record.get('user_authorized') is not True or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=digest(authorization):
        raise PermissionError('EXPLICIT_USER_GRANT_RECORD_REQUIRED')
    live=RUN/'real_01';live.mkdir(exist_ok=True)
    with (live/'run.lock').open('a') as stream:
        fcntl.flock(stream,fcntl.LOCK_EX|fcntl.LOCK_NB)
        budget=old.account(live/'budget.jsonl',RUN.name,fingerprint(plan),calls=256,tools=64,cost=12000000,seconds=3600)
        def health():
            verify()
            if time.time()>=dt.datetime.fromisoformat(plan['budget']['absolute_deadline_utc']).timestamp() or budget.remaining_seconds<=0:
                raise BudgetExhausted('ABSOLUTE_OR_RUN_DEADLINE')
            if any(not budget.safe_pre_send(budget.request_state(rid),plan['network_policy']) for rid in budget.snapshot()['unknown_or_pending_requests']):
                raise RuntimeError('UNKNOWN_REQUEST_NO_REISSUE')
        tasks={t['task_id']:PublicMathTask.parse(t) for t in read(RUN/'Public_Tasks.json')}
        locks={};current=None;stage='execution'
        try:
            for item in read(RUN/'Schedule.json'):
                current=item;health();tid=item['task_id'];arm=item['group']
                folder=live/'episodes'/tid/'r1'/arm
                save(folder/'Baseline_Manifest.json',copy.deepcopy(read(RUN/'Baseline_Manifest.json')))
                runtime=FrozenOperationRuntime(copy.deepcopy(cards()),permission=read(RUN/'Permission.json'),
                    run_id=RUN.name,task_id=tid,backend=old.backend(),journal=folder/'tools.jsonl',budget=budget) if arm=='R' else None
                client=DurableSolver(folder,budget,health=health,network_policy=plan['network_policy'],mode=VERSION)
                ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=POLICY,tools=runtime)
                # Input/pre-send infrastructure limits stop the batch without a fifth request or synthetic answer.
                lock=ctl.solve(tasks[tid],episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
                locks.setdefault(tid,{})[arm]=lock
                if len(locks[tid])==2:
                    stage='scoring'
                    # Gold is first read here, after both final locks, and never passed to the controller.
                    reference=read(RUN/'private/Scoring.json')[tid]
                    score_task(live/'episodes'/tid,tasks[tid],locks[tid],reference)
                    stage='execution'
                    print(canonical(dict(completed_tasks=len(locks),task_id=tid,actor_requests=budget.calls,worker_calls=budget.tool_calls)),flush=True)
                    if len(locks)%8==0:
                        save(live/f"batches/{item['batch']}.json",dict(completed_tasks=len(locks),budget=budget.snapshot()))
            verify()
            save(live/'Completion.json',dict(status='COMPLETE',tasks=32,episodes=64,host_scores=128,
                                            budget=budget.snapshot(),completed_at=time.time()))
        except BaseException as exc:
            state='RUN_BUDGET_STOP' if isinstance(exc,(BudgetExhausted,PreflightRejected)) else 'MODEL_UNKNOWN' if budget.snapshot()['unknown_or_pending_requests'] else 'SYSTEM_ERROR'
            row=dict(execution_status=state,item=current,stage=stage,error_type=type(exc).__name__,
                     reason=str(exc)[:1000],at=time.time(),budget=budget.snapshot(),new_sends_stopped=True)
            save(live/f'interruptions/{time.time_ns()}.json',row)
            if current:save(live/'episodes'/current['task_id']/'r1'/current['group']/'interruption.json',row)
            raise
    return report()

def report():
    from summarize_common_interface_diagnostic import summarize, render
    result=summarize(RUN);OUT.mkdir(exist_ok=True,parents=True)
    save(OUT/'Common_Interface_Diagnostic_Result.json',result)
    (OUT/'Common_Interface_Diagnostic_Result.md').write_text(render(result))
    return dict(status=result['status'],summary=result['summary'])

def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','freeze','verify','run','report']);p.add_argument('--authorization',type=Path)
    a=p.parse_args()
    if a.command=='prepare':result=prepare()
    elif a.command=='freeze':result=freeze()
    elif a.command=='verify':plan=verify();result=dict(status='VERIFIED',protocol_sha256=fingerprint(plan),budget=plan['budget'])
    elif a.command=='run':
        if a.authorization is None:p.error('--authorization is required')
        result=run(a.authorization)
    else:result=report()
    print(canonical(result))

if __name__=='__main__':main()
