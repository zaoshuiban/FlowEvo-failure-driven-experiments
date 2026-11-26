"""Current-C5 TRAIN -> at most2 frozen acquisition jobs -> fixed natural B/R.

Run-local orchestration only. Existing request transport, parser, controller,
source validator, Worker and deterministic compiler remain unchanged.
"""
from contextlib import contextmanager, ExitStack
from dataclasses import asdict
import argparse
import datetime as dt
import fcntl
import json
import math
from pathlib import Path
import time
from types import SimpleNamespace
from unittest.mock import patch

import prepare_board_counting_transfer as p
import prepare_training_demand_transfer as prior
import training_demand_run as existing
import training_demand_learning as learning
import training_demand_runtime as actor_runtime
import demand_aligned_observation as observation
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, require_lock, source_event, validate_public_source, HostValidationReviewRequired
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.math_scalar_protocol import grade_locked, SCORER_VERSION
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import PilotStop, IsolatedCodeSandbox, write_json
from run_natural_failure_acquisition import copy_library
from memory.primitive_store import PrimitiveStore
from request_time_guard import RunClock, NotSentTimeBudget

DEADLINE='2026-11-30T15:59:59+00:00'
POLICY=prior.POLICY
VERSION='board-current-failure-fixed-transfer-v1'
TEACHER_INSTRUCTIONS=(learning.inherited.INSTRUCTIONS
    .replace('Initial draft plus at most two real-feedback revisions','Initial draft plus at most one real-feedback revision')
    + ' This source is a newly observed failure of the current frozen five-tool C5 on a natural board-counting task. '
    'Take over the identified erroneous operation using public raw dimensions, geometry, piece/move rules, allowed '
    'values, initial/fixed cells or actual constraints, as appropriate to your chosen honest responsibility. '
    'Do not fix these varying conditions to the source while merely mentioning broader use in prose. '
    'The module, not a host-built adapter or pre-solved graph/categories/counts, must perform the hard step. '
    'A single exported entry may call any number of its internal helpers. New entry, parameters and implementation '
    'are allowed. No old candidate is a template. Return an exact integer count or rational-string probability '
    'for the declared operation; the source adapter may map public parameters and perform simple remaining answer '
    'format conversion, but not solve the covered error outside the module. '
    'Six independent TRAIN raw cases are frozen before this request; all remain required on revision. '
    'Thinking is enabled high;32768 output tokens includes reasoning and final content. Only the final content '
    'is parsed. No future evaluation task, answer, applicability label or host reference implementation is supplied. '
    'No source Actor repetitions are added. The first qualifying draft is frozen unchanged.')


def base():return p.read(p.RUN/'Baseline/Cards.json')
def catalog(cards):return prior.catalog(cards)
def rows(path):return prior.c.rows(path) if Path(path).exists() else []
def jobs():return p.read(p.RUN/'Selected_Learning_Jobs.json') if (p.RUN/'Selected_Learning_Jobs.json').exists() else []


def authorization_expected(plan):
    return dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',train_task_ids=p.TRAIN_IDS,
        future_task_ids=[x['task_id'] for x in p.read(p.RUN/'Future_Public_Tasks.json')],
        current_C5_train_once=True,max_learning_jobs=2,source_rule_sha256=p.sha(p.RUN/'Demand_Selection.json'),
        teacher_model='deepseek-v4-pro',thinking={'type':'enabled'},reasoning_effort='high',teacher_max_tokens=32768,
        teacher_requests=4,per_job_teacher_requests=2,actor_model='deepseek-flash',train_actor_requests=48,
        future_actor_requests=192,total_model_requests=244,train_episodes=12,future_episodes=48,
        validation_workers=36,train_workers=24,future_workers=96,preparation_workers=0,total_workers=156,
        train_host_scores=12,source_host_scores=8,future_host_scores=48,
        max_cost_microusd=14000000,wall_seconds=43200,absolute_deadline_utc=DEADLINE,
        data_scope='TRAIN public questions and C5 actual bounded public traces, selected true error analysis, disclosed correct TRAIN references and math, fixed six TRAIN cases, own candidate/actual feedback; future Actor receives only public task, actual fixed catalog, own bounded public records and Worker feedback. No future material, private reference implementation or scorer code to Teacher; no private gold to Actor.',
        gate='No credible current gap => no Teacher or future; no qualified new skill => no future. At most2 jobs fixed before first Teacher, no replacement after learning. All qualified jobs freeze together, then whole fixed24 natural-record panel B/R once.',
        host_reviews_authorized_within_frozen_rules=True,no_new_source_actor_repeats=True,
        no_1216_754_old20_repeats=True,old_balances_not_reused=True,unknown_stop_no_resend=True)


def verify():
    plan=p.read(p.RUN/'Freeze.json')
    assert fingerprint(plan)==p.read(p.RUN/'Freeze_Receipt.json')['protocol_sha256']
    assert plan['policy']==asdict(POLICY)
    for rel,h in plan['sources'].items():
        if p.sha(p.REPO/rel)!=h:raise ValueError('FROZEN_CODE_DRIFT:'+rel)
    for rel,h in plan['files'].items():
        if p.sha(p.RUN/rel)!=h:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    for rel,h in p.read(p.RUN/'Preservation.json').items():
        if p.sha(p.REPO/rel)!=h:raise ValueError('OLD_RESULT_CHANGED:'+rel)
    return plan


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(p.RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_AUTHORIZATION_REQUIRED')
    if p.read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_AND_CONDITIONAL_BUDGET_AUTHORIZATION_REQUIRED')
    record=p.read(p.RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=p.sha(path):
        raise PermissionError('USER_AUTHORIZATION_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')


def account(plan):
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=244,max_tokens=240*36864+4*163840,max_tools=156,max_cost_microusd=14000000,
        token_rate_microusd_per_million=1200000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=156*15000,tool_milliseconds_upper=15000,wall_seconds=43200)


class PhaseBudget:
    def __init__(self,shared,phase,cap):self.shared=shared;self.phase=phase;self.cap=cap
    def __getattr__(self,k):return getattr(self.shared,k)
    def tool(self,**kwargs):
        rid=kwargs['request_id']
        if self.phase in ('train','future'):
            marker='/'+self.phase+'/'
            if marker not in rid:raise PilotStop('WORKER_PHASE_ID')
            match=lambda x:marker in x['payload']['request_id']
        else:
            marker='acquire_validation'
            if marker not in rid:raise PilotStop('VALIDATION_WORKER_PHASE_ID')
            match=lambda x:marker in x['payload']['request_id']
        used=[x for x in rows(self.shared.path) if x['kind']=='RESERVED' and x['payload']['kind']=='tool' and match(x)]
        if len(used)>=self.cap:raise PilotStop('PHASE_WORKER_CAP_NO_TRANSFER')
        if self.phase=='validation':
            job=next((x['job_id'] for x in jobs() if '/'+x['job_id']+'/' in rid),None)
            if job is None or sum('/'+job+'/' in x['payload']['request_id'] for x in used)>=18:
                raise PilotStop('PER_JOB_VALIDATION_WORKER_CAP')
        return self.shared.tool(**kwargs)


def observed_runtime(*args,**kwargs):
    kwargs['observation_journal']=Path(kwargs['journal']).with_name('invocation_stages.jsonl')
    return observation.ObservedRuntime(*args,**kwargs)


def capacity(task,cards):
    from failure_evo import math_bounded_protocol as bp
    with observation.scope():return bp.capacity_check(task,catalog(cards))


def rank_sources(reviews,train_records):
    """Predetermined duty repetition then TRAIN order; numerical Teacher outcomes unavailable."""
    lookup={x['task_id']:x for x in train_records};selected=[]
    for duty in dict.fromkeys(x['training_duty'] for x in train_records):
        failures=[x for x in reviews if x['eligible'] and lookup[x['task_id']]['training_duty']==duty]
        if not failures:continue
        first=min(failures,key=lambda x:lookup[x['task_id']]['sequence'])
        members=[x['task_id'] for x in train_records if x['training_duty']==duty]
        selected.append(dict(duty=duty,source_task=first['task_id'],support_train_ids=members,
            repeat_count=len(members),first_sequence=lookup[first['task_id']]['sequence']))
    return sorted(selected,key=lambda x:(-x['repeat_count'],x['first_sequence']))[:2]


def score_train(item,folder):
    lock=p.read(folder/'Locked.json');require_lock(lock,folder/'controller.jsonl')
    dest=folder/'score.json'
    if not dest.exists():
        reference=p.read(p.RUN/'private/Training_References.json')[item['task_id']]
        immutable(dest,dict(task_id=item['task_id'],math_verdict=grade_locked(lock,reference['gold_answer']),
            draft_math_verdict='UNVERIFIED',locked_sha256=lock['locked_sha256'],reference_sha256=fingerprint(reference),
            scorer_version=SCORER_VERSION,postlock_only=True,no_feedback_to_actor=True))
    with observation.scope():
        event=source_event(PublicMathTask(item['task_id'],item['problem']),
            dict(data_role='train',sequence=item['sequence'],domain=item['training_duty'],family_id=item['family_id']),
            lock,p.read(dest),controller_journal=folder/'controller.jsonl',score_path=dest)
    immutable(folder/'Acquisition_Event.json',event)
    return p.read(dest)


def run_training(plan,budget,clock,health):
    records=p.read(p.RUN/'Train_Records.json');results=[]
    allowed={p.RUN.name+'/train/'+x['task_id']+'/C5/s'+str(i) for x in records for i in range(4)}
    for item in records:
        verify();folder=p.LIVE/'train'/item['task_id'];eid=p.RUN.name+'/train/'+item['task_id']+'/C5'
        if not(folder/'Locked.json').exists():
            health();cards=copy_library(base(),folder)
            grant=p.read(p.RUN/'permissions/Train_C5.json')
            tools=observed_runtime(cards,permission=grant,run_id=p.RUN.name,task_id=item['task_id'],backend=prior.p.prior.old.backend(),
                journal=folder/'tools.jsonl',budget=PhaseBudget(budget,'train',24))
            solver=actor_runtime.Solver(folder,budget,clock=clock,expected_catalog=catalog(cards),network_policy=plan['network_policy'],
                health=health,allowed_request_ids=allowed)
            print(canonical(dict(event='TRAIN_EPISODE_START',task_id=item['task_id'],sequence=item['sequence'])),flush=True)
            with observation.scope():
                locked=NoGoldMathController(solver,folder/'controller.jsonl',policy=POLICY,tools=tools).solve(
                    PublicMathTask(item['task_id'],item['problem']),episode_id=eid,sequence=item['sequence'],resume=True)
            immutable(folder/'Locked.json',locked)
        results.append(score_train(item,folder))
        print(canonical(dict(event='TRAIN_EPISODE_COMPLETE',score=results[-1],budget=budget.snapshot())),flush=True)
    immutable(p.LIVE/'Training_Results.json',results)
    return results


def freeze_jobs():
    """Called after a complete task-level host review, never by looking at future scores."""
    verify();records=p.read(p.RUN/'Train_Records.json');scores=p.read(p.LIVE/'Training_Results.json')
    byid={x['task_id']:x for x in scores};review=p.read(p.LIVE/'Training_Failure_Review.json')
    assert len(review)==12 and {x['task_id'] for x in review}==set(p.TRAIN_IDS)
    for x in review:
        if x['score_sha256']!=fingerprint(byid[x['task_id']]):raise ValueError('REVIEW_SCORE_IDENTITY')
        if x['eligible']:
            assert byid[x['task_id']]['math_verdict']=='FAIL'
            assert x['error_step'] and x['evidence_refs'] and x['raw_input_sufficient'] is True and x['current_C5_direct_coverage'] is False
    selected=rank_sources(review,records);spec=p.read(p.LIVE/'Proposed_Learning_Jobs.json')
    assert len(spec)==len(selected)<=2
    facts=p.read(p.RUN/'private/Training_References.json');case_map={};allowed={};manifest=[]
    for i,(selection,s) in enumerate(zip(selected,spec)):
        if {k:s[k] for k in selection}!=selection:raise ValueError('SOURCE_RANKING_DRIFT')
        job='board_job_'+str(i+1);tid=selection['source_task'];folder=p.LIVE/'train'/tid
        event=p.read(folder/'Acquisition_Event.json');assert event['source_kind']=='unresolved_failure'
        assert len(s['cases'])==6 and len({c['label'] for c in s['cases']})==6
        assert s['responsibility'] and s['error_step'] and s['raw_input_conditions']
        for ref in s['reference_provenance']:
            path=Path(ref['path']).resolve()
            # New parameter reference implementations are TRAIN-only and retained separately.
            if p.RUN/'private' not in path.parents or 'Future' in path.name or p.sha(path)!=ref['sha256']:
                raise ValueError('TRAIN_REFERENCE_PROVENANCE')
        for case in s['cases']:
            assert case['raw_conditions'] and case['independent_method'];scalar(str(case['expected']))
        immutable(p.RUN/'sources'/f'{job}.json',event)
        allowed[job]={k:facts[tid][k] for k in ('gold_answer','independent_check','original_solution')}
        allowed[job]['source_answer']=facts[tid]['gold_answer']
        case_map[job]=s['cases']
        manifest.append(dict(selection,job_id=job,responsibility=s['responsibility'],error_step=s['error_step'],
            raw_input_conditions=s['raw_input_conditions'],reference_provenance=s['reference_provenance'],
            original_baseline='CURRENT_C5_ACTUAL_THIS_RUN',training_event_ref=str(p.RUN/'sources'/f'{job}.json')))
    immutable(p.RUN/'Selected_Learning_Jobs.json',manifest)
    immutable(p.RUN/'Effective_Validation_Policy.json',dict(cases=case_map,parameter_checks=6,per_candidate_workers=9,
        per_job_workers=18,total_workers=36,cases_fixed_before_first_teacher=True,no_replacement_after_outcomes=True))
    immutable(p.RUN/'Allowed_Training_References.json',dict(public_facts=allowed))
    paths=[p.RUN/'Selected_Learning_Jobs.json',p.RUN/'Effective_Validation_Policy.json',p.RUN/'Allowed_Training_References.json',
           p.LIVE/'Training_Failure_Review.json',p.LIVE/'Proposed_Learning_Jobs.json']
    paths += [p.RUN/'sources'/f'{s["job_id"]}.json' for s in manifest]
    paths += [Path(ref['path']) for s in spec for ref in s['reference_provenance']]
    immutable(p.RUN/'Learning_Jobs_Freeze.json',dict(parent_protocol=fingerprint(verify()),
        files={str(path.relative_to(p.RUN)):p.sha(path) for path in paths},jobs=len(manifest),
        future_material_used=False,selection_owner='Codex/host, deterministic frozen rank rule'))
    return manifest


def verify_jobs():
    freeze=p.read(p.RUN/'Learning_Jobs_Freeze.json');assert freeze['parent_protocol']==fingerprint(verify())
    for rel,h in freeze['files'].items():
        if p.sha(p.RUN/rel)!=h:raise ValueError('FROZEN_JOB_DRIFT:'+rel)
    return jobs()


def teacher_wire_messages(body,previous=None,feedback=None):
    """Shared actual-wire constructor; fixture tests use only old public material."""
    body=dict(body)
    if embedded_bytes(body)>60000:raise ValueError('TRAIN_PAYLOAD_CAP_NO_UNDECLARED_SUMMARY')
    if previous is not None:
        if feedback is None or embedded_bytes(feedback)>16384:raise ValueError('ACTUAL_BOUNDED_FEEDBACK_REQUIRED')
        body['revision']=dict(previous_delivery=learning.inherited.old.previous_projection(previous),actual_feedback=feedback)
    messages=[dict(role='system',content=learning.SYSTEM),dict(role='user',content=canonical(body))]
    if len(canonical(learning.wire_for(messages)).encode())+256>131072:raise ValueError('TEACHER_WIRE_CAP')
    return messages


def teacher_messages(job,previous=None,feedback=None):
    item=next(x for x in verify_jobs() if x['job_id']==job)
    event=p.read(p.RUN/'sources'/f'{job}.json')
    with observation.scope():validate_public_source(event['public_source'])
    support=[]
    for tid in item['support_train_ids']:
        if tid==item['source_task']:continue
        assert tid in p.TRAIN_IDS
        record=next(x for x in p.read(p.RUN/'Train_Records.json') if x['task_id']==tid)
        support.append(dict(task_id=tid,problem=record['problem'],role='EXPOSED_TRAIN_SUPPORT_NOT_FUTURE',
            real_score=p.read(p.LIVE/'train'/tid/'score.json')['math_verdict']))
    body=dict(version=VERSION,job_id=job,instructions=TEACHER_INSTRUCTIONS,delivery_schema=learning.archived.prior.DELIVERY_SCHEMA,
        source=event['public_source'],source_setting='CURRENT_C5_ACTUAL_THIS_RUN',
        error_step=item['error_step'],responsibility_to_cover=item['responsibility'],raw_public_conditions=item['raw_input_conditions'],
        training_support=support,current_five_tool_catalog=catalog(base()),binding_example=p.read(p.RUN/'Binding_Example.json'),
        allowed_training_reference=p.read(p.RUN/'Allowed_Training_References.json')['public_facts'][job],
        fixed_necessary_raw_cases=[{k:v for k,v in c.items() if k!='expected'} for c in p.read(p.RUN/'Effective_Validation_Policy.json')['cases'][job]],
        information_condition='Real currentC5 failure plus correct TRAIN reference/math and actual executable feedback; Codex-assisted duty selection. No failure-only superiority claim.')
    # Raw responses remain completely archived; the transmitted history is the existing bounded public projection.
    return teacher_wire_messages(body,previous,feedback)


class Teacher(learning.TeacherTransport):
    def request(self,messages,*,json_output=False):
        target=self.root/'requests/acquire'/self.job/'teacher'/str(self.ordinal+1)/'response.json'
        if not target.exists() and len(list((self.root/'requests/acquire').glob('*/teacher/*/request.json')))>=4:
            raise PilotStop('FOUR_TEACHER_REQUEST_CAP')
        verify_jobs()
        return super().request(messages,json_output=json_output)


@contextmanager
def reused_context():
    ns=SimpleNamespace(RUN=p.RUN,OUT=p.OUT,LIVE=p.LIVE,REPO=p.REPO,DEADLINE=DEADLINE,read=p.read,sha=p.sha,
        SOURCES={x['job_id']:x['source_task'] for x in jobs()},base=base,catalog=catalog,c=prior.c,p=prior.p,POLICY=POLICY)
    rt=SimpleNamespace(Solver=actor_runtime.Solver,scope=observation.scope,capacity=capacity)
    with ExitStack() as stack:
        stack.enter_context(patch.object(learning,'p',ns))
        stack.enter_context(patch.object(learning,'messages_for',teacher_messages))
        stack.enter_context(patch.object(existing,'p',ns))
        stack.enter_context(patch.object(existing,'runtime',rt))
        stack.enter_context(patch.object(existing,'verify',verify))
        stack.enter_context(patch.object(existing,'FrozenOperationRuntime',observed_runtime))
        stack.enter_context(patch.object(existing,'EvaluationBudget',lambda shared,cap:PhaseBudget(shared,'future',cap)))
        yield


def run(path):
    plan=verify();check_authorization(plan,path);p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);clock=RunClock(budget,DEADLINE)
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_STOP_NO_RESEND')
            if clock.remaining()<=0:raise NotSentTimeBudget('NOT_SENT_TIME_BUDGET')
        try:
            training=run_training(plan,budget,clock,health)
            if not any(s['math_verdict']=='FAIL' for s in training):
                status='NO_CURRENT_GAP_OBSERVED' if all(s['math_verdict']=='PASS' for s in training) else 'NO_ELIGIBLE_MATH_FAILURE_UNVERIFIED_PRESENT'
                result=dict(status=status,training=training,teacher_requests=0,future_episodes=0,
                    caveat='UNVERIFIED is not a mathematical success or failure',budget=budget.snapshot())
                immutable(p.LIVE/'Completion.json',result);return result
            if not(p.RUN/'Learning_Jobs_Freeze.json').exists():
                write_json(p.LIVE/'Host_Review_Pending.json',dict(status='TRAIN_ERROR_REVIEW_REQUIRED',
                    task='Review all12 actual scores/trajectories, apply frozen ranking; freeze at most2 jobs and six independent TRAIN cases each before Teacher.',
                    user_approval_needed=False,clock_continues=True,budget=budget.snapshot()))
                return dict(status='TRAIN_ERROR_REVIEW_REQUIRED')
            selected=verify_jobs();results=[]
            with reused_context():
                transport=Teacher(dict(absolute_deadline_utc=DEADLINE,network=plan['network_policy']),p.LIVE/'channel',budget,authorized=True,clock=clock)
                box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=PhaseBudget(budget,'validation',36),
                    root=p.LIVE/'execution',timeout_seconds=5,absolute_deadline=DEADLINE)
                box.root.mkdir(parents=True,exist_ok=True)
                refs=p.read(p.RUN/'private/Training_References.json')
                validator=learning.inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:refs[tid]['gold_answer'],root=box.root)
                store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'))
                for item in selected:
                    job=item['job_id'];dest=p.LIVE/'jobs'/job/'Result.json'
                    if dest.exists():result=p.read(dest)
                    else:
                        previous=feedback=None
                        for attempt in range(2):
                            health();verify();verify_jobs()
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
                package=existing.freeze_package(plan,results)
                if package:existing.run_evaluation(plan,budget,clock,health)
            result=dict(status='EXECUTION_COMPLETE_SEMANTIC_REVIEW_PENDING' if package else 'ACQUISITION_NO_QUALIFIED_PACKAGE',
                training=training,results=results,qualified_count=sum(x['qualified'] for x in results),
                future_episodes=48 if package else 0,budget=budget.snapshot(),source_actor_repeats=0)
            immutable(p.LIVE/'Completion.json',result);return result
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(status='CANDIDATE_PARAMETER_BINDING_REVIEW_REQUIRED',path=str(exc),
                user_approval_needed=False,clock_continues=True,budget=budget.snapshot()))
            return dict(status='CANDIDATE_PARAMETER_BINDING_REVIEW_REQUIRED',path=str(exc))
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/str(time.time_ns()),dict(error_type=type(exc).__name__,reason=str(exc),
                budget=budget.snapshot(),unknown_reserve_preserved=True,no_auto_resend=True))
            raise


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['run','verify','freeze-jobs'])
    parser.add_argument('--authorization');args=parser.parse_args()
    value=run(args.authorization) if args.command=='run' else verify() if args.command=='verify' else freeze_jobs()
    print(canonical(value))
