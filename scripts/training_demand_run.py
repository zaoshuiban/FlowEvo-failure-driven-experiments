"""One authorized acquisition then fixed80-task B/R batch; no online learning."""
from collections import Counter
from dataclasses import asdict
import datetime as dt
import fcntl
import math
from pathlib import Path
import time

import prepare_training_demand_transfer as p
import training_demand_runtime as runtime
import training_demand_learning as learning
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,HostValidationReviewRequired,require_lock
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop,IsolatedCodeSandbox,write_json
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_scalar_protocol import grade_locked,SCORER_VERSION
from failure_evo.run_health import trusted_usage
from failure_evo.workflow_protocol_v2 import prepare,Limits
from failure_evo import math_bounded_protocol as bp
from code_math.no_gold import PublicMathTask,NoGoldMathController
from memory.primitive_store import PrimitiveStore
from run_natural_failure_acquisition import copy_library
from request_time_guard import RunClock,NotSentTimeBudget

def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',source_tasks=list(p.SOURCES.values()),
        teacher_model='deepseek-v4-pro',thinking={'type':'enabled'},reasoning_effort='high',teacher_output_tokens=32768,
        max_teacher_requests=6,max_requests_per_source=2,actor_model='deepseek-flash',max_actor_requests=b['actor_requests'],
        max_model_requests=b['actor_requests']+6,future_tasks=b['tasks'],groups=['B','R'],repeats=1,episodes=b['episodes'],
        max_validation_workers=54,max_evaluation_workers=b['formal_worker_cap'],max_preparation_workers=4,
        preparation_workers_used=b['preparation_workers_used'],total_worker_cap=b['total_worker_cap'],
        source_host_scores=12,future_host_scores=b['episodes'],fixture_host_scores=2,
        compiler_retrieval_clustering_scoring_models=0,max_cost_microusd=b['max_cost_microusd'],
        wall_seconds=b['wall_seconds'],absolute_deadline_utc=p.DEADLINE,
        data_scope='Three fixed exposed public training problems, real original two-tool Actor traces, disclosed correct training references/mathematics, currentC5 catalog, legal interface example, own candidate/actual feedback; future Actor receives only frozen80 public natural dataset problems, actual fixedC5/C5+qualified catalog, own public records and Worker feedback. No future problem/answer in Teacher; no private scorer or reference implementation in any model input.',
        conditional_evaluation='All and only qualifying first-pass-or-one-revision artifacts, at most3, frozen before evaluation. Zero qualified means no future requests. No source Actor repeats.',
        no_new_1216_754_or_old20=True,old_balances_not_reused=True,unknown_stop_no_resend=True)

def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(p.RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_AUTHORIZATION_REQUIRED')
    if p.read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_PROTOCOL_BUDGET_AUTHORIZATION_REQUIRED')
    record=p.read(p.RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=p.sha(path):
        raise PermissionError('USER_AUTHORIZATION_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(p.DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')

def verify():
    p.verify_initial();plan=p.read(p.RUN/'Freeze.json')
    assert fingerprint(plan)==p.read(p.RUN/'Freeze_Receipt.json')['protocol_sha256']
    assert plan['source_tasks']==p.SOURCES and plan['policy']==asdict(p.POLICY)
    for rel,h in plan['sources'].items():
        if p.sha(p.REPO/rel)!=h:raise ValueError('FROZEN_SOURCE_DRIFT:'+rel)
    for rel,h in plan['files'].items():
        if p.sha(p.RUN/rel)!=h:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    return plan

def account(plan):
    b=plan['budget']
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=b['actor_requests']+6,max_tokens=b['max_tokens'],max_tools=54+b['formal_worker_cap'],
        max_cost_microusd=b['max_cost_microusd'],token_rate_microusd_per_million=1200000,
        model_rates={'teacher':[3960000,3960000]},tool_cost_upper_microusd=0,
        max_tool_milliseconds=(54+b['formal_worker_cap'])*15000,tool_milliseconds_upper=15000,wall_seconds=b['wall_seconds'])

class EvaluationBudget:
    def __init__(self,shared,cap):self.shared=shared;self.cap=cap
    def __getattr__(self,k):return getattr(self.shared,k)
    def tool(self,**kwargs):
        used=sum(x['kind']=='RESERVED' and x['payload']['kind']=='tool' and x['payload'].get('capability')=='frozen-math-entry'
                 for x in p.c.rows(self.shared.path))
        if used>=self.cap:raise PilotStop('FORMAL_WORKER_CAP_NO_PHASE_TRANSFER')
        return self.shared.tool(**kwargs)

def freeze_package(plan,results):
    target=p.RUN/'Package_Freeze.json'
    if target.exists():return verify_package(plan)
    qualified=[r for r in results if r['qualified']]
    if not qualified:return None
    added=copy_library([r['card'] for r in qualified],p.RUN/'Increment')
    immutable(p.RUN/'Increment/Cards.json',added)
    enhanced=p.base()+added;assert len(enhanced)<=8
    artifacts=[]
    for result,card in zip(qualified,added):
        root=Path(result['validation_ref']).parent;checked=p.read(root/'Checks.json');identity=checked['identity']
        assert card['source_sha256']==identity['source_sha256']==p.sha(card['code_path'])
        artifacts.append(dict(job_id=result['job_id'],source_task=p.SOURCES[result['job_id']],card=card,
            candidate_identity=identity,validation_ref=result['validation_ref'],checks_ref=str(root/'Checks.json'),
            original_response_ref=str(root/'Full_Provider_Response.json'),guide=checked['candidate']['usage_guide'],
            guide_in_actor='Only its purpose/parameters/output/limits already present in the original contract. Full guide retained for audit, not separately injected.',
            directory=p.catalog([card])[0],compiled_ref=str(root/'Compiled_Call.json'),status='RUN_RESTRICTED_DRAFT'))
    immutable(p.RUN/'Qualified_Draft_Manifest.json',artifacts)
    immutable(p.RUN/'Enhanced/Cards.json',enhanced)
    ids=[t['task_id'] for t in p.read(p.RUN/'Future_Public_Tasks.json')]
    for group,cards in [('B',p.base()),('R',enhanced)]:
        immutable(p.RUN/'permissions'/f'{group}.json',p.p.prior.permission(cards,ids,2,'fixed_library_evaluation',p.RUN.name))
    capacities=[dict(task_id=t['task_id'],group=g,**runtime.capacity(PublicMathTask.parse(t),cards))
                for t in p.read(p.RUN/'Future_Public_Tasks.json') for g,cards in [('B',p.base()),('R',enhanced)]]
    immutable(p.RUN/'Actual_Package_Capacity.json',capacities)
    paths=[p.RUN/x for x in ['Increment/Cards.json','Enhanced/Cards.json','Qualified_Draft_Manifest.json','Actual_Package_Capacity.json','permissions/B.json','permissions/R.json']]
    paths += [Path(c['code_path']) for c in added]
    for a in artifacts:
        paths += [Path(a[k]) for k in ('validation_ref','checks_ref','original_response_ref','compiled_ref')]
    body=dict(root_protocol_sha256=fingerprint(plan),qualification_rule_frozen_before_learning=True,
        increment_count=len(added),selected_jobs=[a['job_id'] for a in artifacts],baseline_catalog=p.catalog(p.base()),
        R_catalog=p.catalog(enhanced),files={str(f.relative_to(p.RUN)):p.sha(f) for f in paths},
        global_activation=False,source_adapters_not_actor_tools=True,no_further_learning=True)
    immutable(target,body);immutable(p.RUN/'Package_Freeze_Receipt.json',dict(sha256=fingerprint(body)))
    return verify_package(plan)

def verify_package(plan):
    body=p.read(p.RUN/'Package_Freeze.json')
    assert body['root_protocol_sha256']==fingerprint(plan) and fingerprint(body)==p.read(p.RUN/'Package_Freeze_Receipt.json')['sha256']
    for rel,h in body['files'].items():
        if p.sha(p.RUN/rel)!=h:raise ValueError('FROZEN_PACKAGE_DRIFT:'+rel)
    return body

def folder(item):return p.LIVE/'episodes'/item['task_id']/item['group']

def score_pair(tid,schedule):
    items=[x for x in schedule if x['task_id']==tid]
    if not all((folder(x)/'Locked.json').exists() for x in items):return
    reference=p.read(p.RUN/'private/Future_Scoring.json')[tid]
    locks={x['group']:p.read(folder(x)/'Locked.json') for x in items}
    for x in items:
        f=folder(x);lock=locks[x['group']];require_lock(lock,f/'controller.jsonl')
        if not (f/'score.json').exists():
            began=time.monotonic();verdict=grade_locked(lock,reference['gold_answer'])
            immutable(f/'score.json',dict(math_verdict=verdict,scorer_version=SCORER_VERSION,
                reference_sha256=fingerprint(reference),locked_sha256=lock['locked_sha256'],
                paired_locks={g:v['locked_sha256'] for g,v in locks.items()},host_seconds=time.monotonic()-began,private_feedback_to_actor=False))

def run_evaluation(plan,budget,clock,health):
    verify_package(plan);schedule=p.read(p.RUN/'Schedule.json')
    allowed={x['episode_id']+f'/s{i}' for x in schedule for i in range(4)}
    tasks={t['task_id']:PublicMathTask.parse(t) for t in p.read(p.RUN/'Future_Public_Tasks.json')}
    toolbudget=EvaluationBudget(budget,plan['budget']['formal_worker_cap'])
    for item in schedule:
        verify();verify_package(plan);f=folder(item)
        if (f/'Locked.json').exists():score_pair(item['task_id'],schedule);continue
        health();cs=copy_library(p.base() if item['group']=='B' else p.read(p.RUN/'Enhanced/Cards.json'),f)
        tools=FrozenOperationRuntime(cs,permission=p.read(p.RUN/'permissions'/f'{item["group"]}.json'),run_id=p.RUN.name,
            task_id=item['task_id'],backend=p.p.prior.old.backend(),journal=f/'tools.jsonl',budget=toolbudget)
        solver=runtime.Solver(f,budget,clock=clock,expected_catalog=p.catalog(cs),network_policy=plan['network_policy'],health=health,allowed_request_ids=allowed)
        print(canonical(dict(event='FUTURE_EPISODE_START',**item)),flush=True)
        with runtime.scope():
            lock=NoGoldMathController(solver,f/'controller.jsonl',policy=p.POLICY,tools=tools).solve(
                tasks[item['task_id']],episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
        immutable(f/'Locked.json',lock);score_pair(item['task_id'],schedule)
        print(canonical(dict(event='FUTURE_EPISODE_COMPLETE',**item,budget=budget.snapshot())),flush=True)

def run(authorization):
    plan=verify();check_authorization(plan,authorization);p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,p.DEADLINE)
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if clock.remaining()<=0:raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')
        transport=learning.TeacherTransport(dict(absolute_deadline_utc=p.DEADLINE,network=plan['network_policy']),
            p.LIVE/'channel',budget,authorized=True,clock=clock)
        box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=learning.ValidationBudget(budget),
            root=p.LIVE/'execution',timeout_seconds=5,absolute_deadline=p.DEADLINE)
        box.root.mkdir(parents=True,exist_ok=True)
        refs=p.read(p.RUN/'private/Independent_Reference_Facts.json')['jobs']
        answers={p.SOURCES[j]:refs[j]['source_answer'] for j in p.SOURCES}
        validator=learning.inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:answers[tid],root=box.root)
        store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'));results=[]
        try:
            for job in p.SOURCES:
                dest=p.LIVE/'jobs'/job/'Result.json'
                if dest.exists():result=p.read(dest)
                else:
                    previous=None;feedback=None
                    for attempt in range(2):
                        health();verify();print(canonical(dict(event='TEACHER_DELIVERY_START',job_id=job,attempt=attempt)),flush=True)
                        raw,checked=learning.request_delivery(transport,job,attempt,previous,feedback)
                        if (checked.get('candidate') or {}).get('decision')=='decline':
                            result=dict(job_id=job,qualified=False,status='MODEL_DECLINED',attempts=attempt+1,reason=checked['candidate'].get('reason'));break
                        validation=learning.validate_delivery(job,attempt,checked,validator,store)
                        result=dict(job_id=job,qualified=validation['qualified'],status=validation['status'],attempts=attempt+1,
                            validation_ref=str(p.LIVE/'jobs'/job/f'attempt_{attempt}'/'Validation.json'))
                        if validation['qualified']:result['card']=validation['card'];break
                        previous,feedback=raw,validation['public_feedback']
                    immutable(dest,result)
                results.append(result)
            immutable(p.LIVE/'Learning_Results.json',results)
            package=freeze_package(plan,results)
            if package:run_evaluation(plan,budget,clock,health)
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(path=str(exc),user_approval_needed=False,
                clock_continues=True,budget=budget.snapshot(),scope='Bind only the frozen rawTRAIN cases and review declared mathematical responsibility; no future input or algorithm editing.'))
            return dict(status='HOST_REFERENCE_REVIEW_PENDING',path=str(exc))
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(error_type=type(exc).__name__,reason=str(exc),
                budget=budget.snapshot(),unknown_reserve_preserved=True,no_auto_resend=True));raise
        result=dict(status='EXECUTION_COMPLETE_SEMANTIC_REVIEW_PENDING' if package else 'ACQUISITION_NO_QUALIFIED_PACKAGE',
            results=results,qualified_count=sum(x['qualified'] for x in results),
            future_episodes=plan['budget']['episodes'] if package else 0,budget=budget.snapshot(),preparation_workers=3,
            source_actor_checks=0,new_1216_754_old20=0)
        immutable(p.LIVE/'Completion.json',result);return result

def freeze():
    if (p.RUN/'Freeze.json').exists():return verify()
    p.verify_initial();panel=p.read(p.RUN/'Panel_Freeze.json');a=p.read(p.RUN/'Acceptance.json')
    assert a['passed'] and a['real_model_requests']==0 and a['real_worker_calls']<=4
    assert p.read(p.RUN/'Offline_Checks.json')['passed']
    n=panel['tasks'];requests=n*8;teacher=2*len(p.SOURCES)
    reserve=requests*math.ceil(36864*1.2)+teacher*math.ceil((learning.INPUT_CAP+learning.OUTPUT_CAP)*3.96)
    budget=dict(tasks=n,episodes=2*n,actor_requests=requests,teacher_requests=teacher,max_model_requests=requests+teacher,
        validation_workers=54,formal_worker_cap=4*n,preparation_worker_cap=4,preparation_workers_used=a['real_worker_calls'],
        total_worker_cap=54+4*n+4,phase_limits_not_transferable=True,source_host_scores=12,future_host_scores=2*n,
        actor_input_upper=32768,actor_output_upper=4096,teacher_input_upper=learning.INPUT_CAP,teacher_output_upper=32768,
        max_tokens=requests*36864+teacher*(learning.INPUT_CAP+32768),
        max_cost_microusd=math.ceil(reserve/1e6)*1000000,ledger_reservation_upper_microusd=reserve,
        supplier_classified_peak_upper_usd=requests*(32768*.30+4096*1.20)/1e6+teacher*(learning.INPUT_CAP*1.32+32768*3.96)/1e6,
        wall_seconds=43200,absolute_deadline_utc=p.DEADLINE,
        clock_start='First authorized run creates one shared formal PersistentBudget; preparation and authorization wait excluded. Review pauses do not pause/reset formal clock.',
        read_timeout=120,request_total_seconds=600,cleanup_seconds=10,actor_presend_seconds=640,teacher_presend_seconds=790,
        compiler_retrieval_scoring_clustering_model_requests=0,unknown='GLOBAL_STOP_NO_AUTOMATIC_RESEND')
    immutable(p.RUN/'Budget_Preview.json',budget)
    previews={j:dict(wire=learning.wire_for(learning.messages_for(j)),preview_only=True) for j in p.SOURCES}
    immutable(p.RUN/'Teacher_Request_Previews.json',previews)
    teacher_caps={j:len(canonical(v['wire']).encode())+256+learning.PREVIOUS_CAP+learning.FEEDBACK_CAP+1024 for j,v in previews.items()}
    assert max(teacher_caps.values())<=learning.INPUT_CAP
    first=PublicMathTask.parse(p.read(p.RUN/'Future_Public_Tasks.json')[0])
    with runtime.scope():
        wire=prepare(bp.actor_messages(first,p.catalog(p.base()),[],remaining_requests=4),
            limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=p.POLICY.temperature)
    immutable(p.RUN/'Actor_Request_Preview.json',dict(group='B',wire=wire.body,
        R='Exact generated contracts unavailable until qualification. R uses same shared prompt/parser and C5 plus all qualified entries, fixed by Package_Freeze before any future request.',
        old_fixture_actual_R_wire_ref=str(p.RUN/'preparation/R/requests.jsonl'),preview_only=True))
    immutable(p.RUN/'Capacity_Preview.json',dict(teacher_revision_upper=teacher_caps,teacher_input_cap=learning.INPUT_CAP,
        new_entry_wire_cap=2048,max_catalog_entries=8,baseline_entries=5,max_increment_entries=3,
        future=p.read(p.RUN/'Offline_Checks.json')['capacity']))
    from training_demand_report import write_protocol
    write_protocol(budget)
    previous=p.read(p.ancestor.RUN/'Freeze.json')
    sources=dict(previous['inherited']);sources.update(previous['scripts'])
    for f in (p.REPO/'FlowEvo/src').rglob('*.py'):sources[str(f.relative_to(p.REPO))]=p.sha(f)
    for name in ('prepare_training_demand_transfer.py','training_demand_references.py','training_demand_panel.py','review_training_demand_panel.py',
                 'training_demand_runtime.py','training_demand_learning.py','training_demand_run.py','training_demand_report.py',
                 'request_time_guard.py','tests/test_training_demand_transfer.py'):
        sources['scripts/'+name]=p.sha(p.REPO/'scripts'/name)
    sources[str((p.OUT/'Natural_Workload_Protocol.md').relative_to(p.REPO))]=p.sha(p.OUT/'Natural_Workload_Protocol.md')
    files={str(f.relative_to(p.RUN)):p.sha(f) for f in p.RUN.rglob('*') if f.is_file() and f.suffix not in {'.lock','.log'}}
    plan=dict(run_id=p.RUN.name,version='demand-selected-natural-fixed-package-v1',source_tasks=p.SOURCES,
        role='NATURAL_DATASET_FIXED_LIBRARY_PACKAGE_EVALUATION',groups=['B','R'],policy=asdict(p.POLICY),budget=budget,
        network_policy=previous['network_policy'],transport_limits=previous['transport_limits'],worker=previous['worker'],
        teacher_config=dict(model='deepseek-v4-pro',thinking={'type':'enabled'},reasoning_effort='high',max_tokens=32768,stream=False),
        actor_model='deepseek-flash',provider_seed='No seed in existing client; no deterministic-model guarantee',
        generation_rule='Fixed3 sources, draft1/revision1 after actual checks; first qualified stops; all qualified artifacts freeze jointly; no source replacement or cross-job candidate feedback.',
        package_rule='C5 plus0..3 original-SHA qualified drafts; no historicalpair/absorption/754; actual contracts only in catalog; archived guides not separately projected; no source adapters exposed.',
        no_package_rule='No qualified artifacts -> no future evaluation',grading='Both answers lock before independent exact-scalar scoring; no correctness to Actor.',
        statistics='All80 records and160units retained. Task-paired success/loss/missing bounds; subject strata and predeclared conservative dependence clusters. Text-family counts not proof of contest-level independence. Complete-cost pairs supplementary.',
        sources=sources,files=files)
    immutable(p.RUN/'Freeze.json',plan);immutable(p.RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(p.RUN/'Authorization_Template.json',authorization_expected(plan));return verify()

def report():
    from training_demand_report import snapshot
    return snapshot(verify())
