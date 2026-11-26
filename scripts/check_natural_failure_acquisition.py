#!/usr/bin/env python3
"""One finite engineering fixture: real Docker, replay-only models, no natural solve."""
import copy
import json
from pathlib import Path
import prepare_natural_failure_acquisition as p
from code_math.no_gold import PublicMathTask,NoGoldMathController
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_stream import DurableSolver
from failure_evo.math_scalar_protocol import grade_locked
from failure_evo.math_acquisition import (source_event,MathSourceValidator,candidate_identity,
    HostValidationReviewRequired,immutable)
from failure_evo.teacher_acquisition import AcquisitionScheduler,ReplayTeacher
from failure_evo.pilot_runtime import IsolatedCodeSandbox
from failure_evo.persistent_budget import PersistentBudget
from memory.primitive_store import PrimitiveStore

ROOT=p.RUN/'preparation/math_path_v2'
CODE='def sum_to(n):\n    return n*(n+1)//2\n'
ADAPTER='from flowevo_skills import learned_op\ndef recover_source():\n    intermediate = learned_op(4)\n    return str(intermediate + 1)\n'
CONTRACT=dict(purpose='Sum all integers from 0 through n.',parameters={'n':'Integer upper bound.'},
    preconditions='0 <= n <= 10000.',output='Integer sum.',side_effects='None.',failure='Reject outside contract.',
    input_schema=dict(type='object',properties={'n':dict(type='integer',minimum=0,maximum=10000)},required=['n'],additionalProperties=False))

def candidate():return dict(decision='candidate',reason='MOCK_INTERFACE_ONLY; host-authored fixture, not evidence of learning.',
    code=CODE,entry_point='sum_to',operations={'sum_to':CONTRACT},source_arguments={'n':4},
    source_adapter_code=ADAPTER,validation_proposals=[],parent_operation_ids=[])

def mock_source():
    folder=ROOT/'actor';task=PublicMathTask('engineering-math-source','Engineering interface fixture only: find the sum of integers 0 through 4, then add 1.')
    budget=p.old.account(folder/'budget.jsonl','engineering:natural-math-source',fingerprint(task.to_dict()),calls=4,tools=0,cost=200000,seconds=3600)
    def sender(wire):
        return dict(model='deepseek-flash',choices=[dict(message=dict(content=canonical(dict(action='answer',answer='10'))),finish_reason='stop')],usage=dict(prompt_tokens=100,completion_tokens=10,total_tokens=110))
    client=DurableSolver(folder,budget,engineering=True,sender=sender,mode=p.VERSION)
    ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY)
    lock=ctl.solve(task,episode_id='engineering-math-source',sequence=0,resume=True)
    score=dict(task_id=task.task_id,locked_sha256=lock['locked_sha256'],math_verdict=grade_locked(lock,'11'),draft_math_verdict='FAIL',origin='ENGINEERING_PUBLIC_FIXTURE')
    immutable(folder/'score.json',score)
    event=source_event(task,dict(data_role='train',sequence=0,domain='algebra',family_id='engineering-only-fixture'),
        lock,score,controller_journal=folder/'controller.jsonl',score_path=folder/'score.json',engineering=True)
    immutable(ROOT/'source_event.json',event);return event

def reference_plan(response):
    identity,issues=candidate_identity(response);assert not issues
    values=[dict(n=n,value=sum(range(n+1))) for n in (0,1,3)]
    ref=ROOT/'independent_reference.json'
    immutable(ref,dict(method='Python integer summation of range; independent from closed-form fixture.',
        origin='HOST_ENGINEERING_REFERENCE',values=values,no_natural_tasks=True))
    return dict(source_identity=identity,decision='validate',reviewer='host-authored engineering fixture',
        baseline_gap_reason='Interface fixture only; never admitted into the real study library.',no_future_material_used=True,
        reference_provenance=[dict(kind='exact_arithmetic',path=str(ref),sha256=p.sha(ref))],
        checks=[dict(kind='basic',arguments={'n':1},expected=1),dict(kind='basic',arguments={'n':3},expected=6),
                dict(kind='boundary',arguments={'n':0},expected=0),dict(kind='unsupported',arguments={'n':-1},expect_error=True)])

def main():
    if (p.RUN/'Preparation_Receipt.json').exists():return p.read(p.RUN/'Preparation_Receipt.json')
    p.preserve();event=mock_source()
    budget=PersistentBudget(ROOT/'worker_budget.jsonl',run_id='engineering:natural-math-acquisition',
        protocol_hash=fingerprint([CODE,ADAPTER,CONTRACT]),max_calls=0,max_tokens=0,max_tools=7,max_cost_microusd=0,
        token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,max_tool_milliseconds=105000,
        tool_milliseconds_upper=15000,wall_seconds=3600)
    sandbox=IsolatedCodeSandbox(image=p.old.backend().image,budget=budget,root=ROOT/'execution',timeout_seconds=5)
    sandbox.root.mkdir(parents=True,exist_ok=True)
    good=candidate();bad=copy.deepcopy(good);bad['code']='def sum_to(n):\n    return 0\n'
    no_call=copy.deepcopy(good);no_call['source_adapter_code']='def recover_source():\n    return "11"\n'
    teacher=ReplayTeacher([good,bad,no_call])
    store=PrimitiveStore(str(ROOT/'primitives.json'),str(ROOT/'primitives'))
    scheduler=AcquisitionScheduler(root=ROOT/'jobs',teacher=teacher,registry=None,primitive_store=store,
        sandbox=sandbox,phase='train',max_items=3,max_attempts=1,max_operations=1)
    private_reads=[]
    def reference(task_id):
        # The validator must persist the corresponding source submission first.
        locks=list((ROOT/'jobs').glob('*/attempt_0/*_locked.json'))
        if not locks:raise AssertionError('PRIVATE_SCORE_BEFORE_SOURCE_LOCK')
        private_reads.append(task_id);return '11'
    validator=MathSourceValidator(sandbox=sandbox,private_reference=reference,root=scheduler.root)
    try:
        scheduler.on_math_task_end(event,validator=validator,baseline_catalog=p.catalog(p.l0()),job_id='good')
        raise AssertionError('HOST_REFERENCE_MUST_NOT_BE_INVENTED_BY_TEACHER')
    except HostValidationReviewRequired:
        pass
    assert teacher.calls==1 and budget.tool_calls==2
    immutable(ROOT/'jobs/good/attempt_0/Host_Validation_Plan.json',reference_plan(good))
    positive=scheduler.on_math_task_end(event,validator=validator,baseline_catalog=p.catalog(p.l0()),job_id='good')
    assert teacher.calls==1 and positive['status']=='VALIDATED_RESTRICTED_DRAFT'
    wrong=scheduler.on_math_task_end(event,validator=validator,baseline_catalog=p.catalog(p.l0()),job_id='wrong')
    missed=scheduler.on_math_task_end(event,validator=validator,baseline_catalog=p.catalog(p.l0()),job_id='no_call')
    assert wrong['status']=='NO_VALIDATED_ARTIFACT' and missed['status']=='NO_VALIDATED_ARTIFACT'
    assert len(store.list_all())==1 and budget.tool_calls==7 and teacher.calls==3
    validation=p.read(ROOT/'jobs/good/attempt_0/validation.json')
    assert validation['source']['source_answer']=='11'
    assert validation['source']['execution']['skill_events'][-1]['result_preview']=='10'
    trace=p.read(ROOT/'jobs/good/compiler_public_trace.json')
    assert all(not f.get('executed_code') for f in trace['verifier_feedback'])
    summary=dict(passed=True,origin='ENGINEERING_ONLY_NOT_LEARNED_ARTIFACT',
        real_model_requests=0,mock_actor_requests=4,mock_teacher_requests=3,real_worker_calls=budget.tool_calls,
        source_success_with_different_intermediate=True,exported_entry_actual_call_verified=True,
        wrong_source_rejected=True,uncalled_entry_rejected=True,independent_reference_required=True,
        pending_review_resume_reissues_no_models_or_workers=True,private_source_checks=len(private_reads),
        independent_parameter_reference_checks=4,natural_tasks_executed=0,future_tasks_exposed_to_learning=0,
        worker_budget=budget.snapshot(),positive_result=str(ROOT/'jobs/good/result.json'),
        wrong_result=str(ROOT/'jobs/wrong/result.json'),uncalled_result=str(ROOT/'jobs/no_call/result.json'))
    p.save(p.RUN/'Preparation_Receipt.json',summary);p.preserve();return summary

if __name__=='__main__':print(canonical(main()))
