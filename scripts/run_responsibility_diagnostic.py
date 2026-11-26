"""Run-local A/B acquisition; existing transport, guards, Worker and compiler."""
from contextlib import contextmanager
import datetime as dt
import fcntl
import json
import time
from unittest.mock import patch

import prepare_responsibility_diagnostic as p
import run_error_step_acquisition as inherited
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, HostValidationReviewRequired, validate_public_source
from failure_evo.math_bounded_protocol import embedded_bytes, capacity_check, bounded_value
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import IsolatedCodeSandbox, PilotStop, write_json
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.deadline_solver import DeadlineSolver
from memory.primitive_store import PrimitiveStore
from run_natural_failure_acquisition import copy_library

INPUT_CAP=131072;OUTPUT_CAP=12288;PREVIOUS_CAP=49152;FEEDBACK_CAP=16384
SYSTEM='Return one complete strict JSON object for a new bounded computation. Choose and explain its responsibility, then supply complete executable code and a truthful contract. A reasoned decline is allowed.'
COMMON_INSTRUCTIONS=(
    'This is a new from-scratch acquisition job, not an edit of an old candidate. You may freely choose a new entry '
    'name, parameter signature, core implementation and source adapter. Existing archives are immutable evidence; '
    'that does NOT constrain newly generated code. Reusing algorithm ideas is allowed; novelty is not required. '
    'Identify the actual error, the operation you propose, its public inputs, return meaning, responsibilities '
    'remaining with the Agent, and whether the original error can remain. Explain these in research_note and '
    'usage_guide; no literal-word matching determines execution. Safe candidates may execute before coverage review. '
    'Emit the fields described in delivery_schema. A pure stdlib Python module may define internal helpers; one '
    'explicit parameterized positional entry is exported. That entry may call its own helpers repeatedly inside '
    'the module. One entry does not mean one function body. No source-task/answer lookup, network/files, dynamic '
    'code, external packages or implicit external skill calls. Emit all needed module code yourself. The host '
    'will not modify your code or adapter. Module<=16000 UTF8 bytes; adapter<=6000. Isolated execution5s/256MB. '
    'Bound parameter types/sizes, numeric magnitude<=10^12, argument JSON<=32768 bytes. Catalog entry including '
    'ID/hash metadata<=2048 escaped wire bytes. Honest narrow scope is permitted and is reported as such. '
    'operations maps entry_point directly to its contract, with no inner contract wrapper. Include purpose, '
    'parameters(name-to-meaning), preconditions, output, side_effects, failure and input_schema; input_schema is '
    'a closed object requiring every declared parameter. The same existing deterministic normalizer may wrap '
    'unambiguous flat contract fields; no missing meanings or code are repaired. '
    'source_arguments is a dictionary with every entry parameter. source_adapter_code imports learned_op from '
    'flowevo_skills and defines zero-argument recover_source(). It maps public raw source conditions, makes '
    'exactly ONE positional learned_op call in declared parameter order, and formats its true returned value '
    'as a scalar-string source answer. The adapter cannot perform the difficult step being acquired or contain '
    'a pre-solved source-specific list/answer. Only the outer source call is limited; internal helper calls are '
    'allowed. Do not require the host to invent parameters or fill missing mathematics. The common old-development '
    'binding_example illustrates this interface only; it is not this task solution or a requested signature. '
    'Correct TRAIN references and mathematical explanations are explicitly provided equally to both conditions; '
    'no future tasks, reference implementation or private scoring code is provided. validation_proposals are '
    'suggestions, never trusted expected outputs. All original responses are archived; invalid/truncated JSON '
    'is not reconstructed. One initial delivery and at most one revision after its actual checks; first qualified '
    'delivery freezes. Only your own new draft/feedback can appear in your revision. Deterministic compilation '
    'uses zero model requests. Return JSON only, with no Markdown fences or outside prose.')
DELIVERY_SCHEMA=dict(
    mode='Existing strict JSON object and dynamic operation contract; this description adds no new text gate.',
    decision='propose or decline (decline requires reason)',reason='short explanation',
    code='complete stdlib Python module, one exported parameterized entry; internal helpers allowed',
    entry_point='actual callable name, freely selected',
    operations='object {entry_point: {purpose, parameters, preconditions, output, side_effects, failure, input_schema}}',
    source_arguments='object keyed by all entry parameter names, not a list',
    source_adapter_code='complete Python recover_source() with one positional learned_op call',
    usage_guide='object with applicability, parameter_meanings, training_example={problem_id,mapping,arguments}, postprocessing',
    validation_proposals='optional suggested checks, not trusted references',parent_operation_ids='array, normally empty for standalone code',
    research_note='short responsibility explanation, recorded rather than wording-gated')
RESPONSIBILITY={
    'A':'Independently decide which parameterized operation should be learned from the actual failure. Choose its inputs and return, explain which error-prone work the program takes over and what remains with the Agent, and deliver the complete program together with that responsibility explanation.',
    'B':'Decide the precise signature and return from the complete public problem. The program must accept the public original quantitative conditions and directly compute the full count requested by the source problem. Determination of admissible categories, each category\'s valid range, counting and combination must occur inside the program. Explain this responsibility and deliver the complete implementation.'}


def base_payload(condition):
    if condition not in p.SOURCES: raise ValueError('ONLY_FROZEN_CONDITIONS')
    source=p.read(p.RUN/'sources'/f'{condition}.json')['public_source'];validate_public_source(source)
    return dict(version='fresh-responsibility-diagnostic-v1',condition=condition,
        responsibility_instruction=RESPONSIBILITY[condition],instructions=COMMON_INSTRUCTIONS,
        delivery_schema=DELIVERY_SCHEMA,training_task_id='omni-row-1216',source=source,
        actual_actor_record=p.read(p.RUN/'Full_Actor_Record.json'),
        source_setting='EARLIER_TWO_TOOL_B; NOT a newly observed current-five-tool failure',
        common_current_baseline_catalog=p.p.prior.catalog(p.base()),
        allowed_training_reference=p.read(p.RUN/'Allowed_Training_References.json')['public_facts']['lcm_1216'],
        binding_example=p.read(p.RUN/'Binding_Example.json'),
        information_condition='Public source and actual failure/intermediate recovery, disclosed correct TRAIN references, currentC5 catalog and legal interface example. This is from-scratch source-development acquisition; no old1216 candidate code or adapter is supplied.')


def wire_for(messages): return inherited.wire_for(messages)


def messages_for(condition,previous=None,feedback=None):
    body=base_payload(condition)
    if previous is not None:
        if feedback is None: raise ValueError('ACTUAL_FEEDBACK_REQUIRED_BEFORE_REVISION')
        if embedded_bytes(feedback)>FEEDBACK_CAP: raise ValueError('PUBLIC_FEEDBACK_CAP')
        body['revision']=dict(previous_delivery=inherited.old.previous_projection(previous),actual_feedback=feedback)
    messages=[dict(role='system',content=SYSTEM),dict(role='user',content=canonical(body))]
    if len(canonical(wire_for(messages)).encode())+256>INPUT_CAP: raise ValueError('FINAL_TEACHER_WIRE_CAP')
    return messages


@contextmanager
def reuse_scope():
    with patch.object(inherited,'p',p),patch.object(inherited,'messages_for',messages_for),patch.object(inherited,'base_payload',base_payload):
        yield


def public_feedback(checked,source,full_rows,local_rows,review,coverage,ablation,compiled,disposition):
    feedback=inherited.old.public_validation(checked,source,full_rows+local_rows,review,ablation,compiled)
    executed=bool(source.get('execution'))
    partial=[]
    for event in source.get('execution',{}).get('skill_events',[]):
        if event.get('event')=='returned':
            partial.append({key:event.get(key) for key in ('entry','result_preview','preview_truncated','sha256')})
    feedback.update(
        parameter_scope=dict(full_predicate_case_labels=[x['case']['label'] for x in full_rows],
            local_only_case_labels=[x['case']['label'] for x in local_rows],
            whole_predicate_disposition=disposition,local_success_does_not_complete_source=True),
        partial_exported_returns=bounded_value(partial,2048),
        error_step_coverage=dict(review=coverage,provenance=dict(
            source_worker_executed=executed,source_worker_identity=source.get('execution',{}).get('identity'),
            parameter_worker_executions=sum(x.get('executed',False) for x in full_rows+local_rows),
            review_type='Host static responsibility and mapping review; mathematical execution only where corresponding actual receipts exist.'),
            research_note=bounded_value((checked.get('candidate') or {}).get('research_note'),1024),
            research_note_wording_is_not_a_gate=True))
    if embedded_bytes(feedback)>FEEDBACK_CAP: raise ValueError('FINAL_FEEDBACK_CAP_NO_SILENT_DROP')
    return feedback


def validate_delivery(condition,attempt,checked,validator,store):
    folder=p.LIVE/'jobs'/condition/f'attempt_{attempt}';dest=folder/'Validation.json'
    if dest.exists(): return p.read(dest)
    source=dict(status='NOT_EXECUTED',reason='NO_SAFE_COMPLETE_ENTRY')
    full_rows=[];local_rows=[];review={};coverage={};ablation=None;compiled=None
    disposition=[dict(case=x,status='NOT_EXECUTED') for x in p.read(p.RUN/'Validation_Policy.json')['full_predicate_policy']['logical_cases']]
    if checked['diagnostic_execution_allowed']:
        candidate=checked['candidate'];identity=checked['identity']
        if checked['source_execution_allowed']:
            try: inherited.old.job_argument_guard(condition,candidate['source_arguments'])
            except (ValueError,TypeError) as exc: source=dict(status='GUARD_REJECTED',reason=str(exc))
            else: source=validator.source(p.read(p.RUN/'sources'/f'{condition}.json'),candidate,identity,condition,folder)
        else: source=dict(status='NOT_EXECUTED',reason=checked['checks']['source_arguments'] if checked['checks']['source_arguments']['status']!='PASS' else checked['checks']['source_adapter'])
        plan_path=folder/'Host_Validation_Plan.json'
        if not plan_path.exists():
            immutable(folder/'Host_Review_Required.json',dict(candidate_identity=identity,
                source_executed=bool(source.get('execution')),source_status=source.get('math_verdict',source.get('status')),
                fields=['candidate_identity','mode','checks','reference_provenance','semantic_review','error_coverage','full_predicate_disposition'],
                policy_ref=str(p.RUN/'Validation_Policy.json'),
                modes='FULL_PREDICATE:6 frozen cases/alternatives; LOCAL_HELPER:1..3 independent small local cases; UNAVAILABLE:0 with concrete missing reference/semantics. Source guard does not forbid safe local checks.',
                user_approval_needed=False))
            raise HostValidationReviewRequired(str(plan_path))
        plan=p.read(plan_path)
        if plan['candidate_identity']!=identity: raise ValueError('HOST_PLAN_IDENTITY_DRIFT')
        mode=plan['mode'];cases=plan['checks']
        if mode=='FULL_PREDICATE':
            if len(cases)!=6: raise ValueError('SIX_FROZEN_FULL_CASES_REQUIRED')
        elif mode=='LOCAL_HELPER':
            if not 1<=len(cases)<=3: raise ValueError('ONE_TO_THREE_LOCAL_CASES_REQUIRED')
        elif mode=='UNAVAILABLE':
            if cases or not plan.get('reason'): raise ValueError('UNAVAILABLE_NEEDS_CONCRETE_REASON')
        else: raise ValueError('UNKNOWN_PARAMETER_MODE')
        if len({case['label'] for case in cases})!=len(cases): raise ValueError('DUPLICATE_CASE_LABEL')
        if cases and not plan['reference_provenance']: raise ValueError('INDEPENDENT_REFERENCE_REQUIRED')
        for ref in plan['reference_provenance']:
            if ref['kind'] not in {'enumeration','exact_arithmetic','trusted_reference','verified_identity'}: raise ValueError('INDEPENDENT_REFERENCE_KIND')
            if p.sha(ref['path'])!=ref['sha256'] or ref['sha256'] in {identity['source_sha256'],identity['adapter_sha256']}: raise ValueError('REFERENCE_DRIFT_OR_CANDIDATE_REFERENCE')
        review=plan['semantic_review'];coverage=plan['error_coverage'];disposition=plan['full_predicate_disposition']
        for key in ('source_model_valid','guide_contract_accurate','no_source_answer_bypass','resource_limits_reviewed'):
            if type(review.get(key)) is not bool: raise ValueError('CONCRETE_SCOPE_REVIEW_REQUIRED')
        if not isinstance(coverage,dict) or not isinstance(disposition,list) or len(disposition)!=6: raise ValueError('COVERAGE_AND_SIX_DISPOSITIONS_REQUIRED')
        for case in cases:
            inherited.old.job_argument_guard(condition,case['arguments'])
            row=inherited.parameter_probe(validator,candidate,identity,case,condition+'/'+folder.name,folder/'parameters')
            (full_rows if mode=='FULL_PREDICATE' else local_rows).append(row)
        passed=bool(source.get('passed')) and mode=='FULL_PREDICATE' and all(x['passed'] for x in full_rows)
        passed=passed and all(review[k] is True for k in ('source_model_valid','guide_contract_accurate','no_source_answer_bypass','resource_limits_reviewed'))
        covered=(coverage.get('coverage_verdict')=='ERROR_STEP_COVERED' and coverage.get('adapter_does_error_step') is False and coverage.get('inputs_contain_solved_step') is False)
        passed=passed and covered and checked['checks']['actor_catalog']['status']=='PASS' and isinstance(candidate.get('usage_guide'),dict)
        if passed:
            ablation=validator.source(p.read(p.RUN/'sources'/f'{condition}.json'),candidate,identity,condition,folder,ablate=True)
            passed=ablation['math_verdict']!='PASS'
        if passed:
            with inherited.validation_context():
                compiled=inherited.old.compile_probe(condition,attempt,candidate,identity,full_rows,validator,store)
            passed=compiled['passed']
    else: passed=False
    feedback=public_feedback(checked,source,full_rows,local_rows,review,coverage,ablation,compiled,disposition)
    result=dict(condition=condition,attempt=attempt,qualified=bool(passed),status='QUALIFIED_ERROR_STEP_DRAFT' if passed else 'NOT_QUALIFIED',
        parse=checked['parse'],checks=checked['checks'],source=source,
        full_predicate_checks=full_rows,local_helper_checks=local_rows,full_predicate_disposition=disposition,
        error_coverage=coverage,semantic_review=review,return_ablation=ablation,compiled=compiled,
        card=compiled['card'] if passed else None,public_feedback=feedback,compiler_model_requests=0)
    immutable(dest,result);return result


def select_condition(results):
    return next((name for name in ('A','B') if any(x['job_id']==name and x['qualified'] for x in results)),None)


def prepare_actor_handoff(results):
    selected=select_condition(results);qualified=[x for x in results if x['qualified']]
    chosen=next((x for x in qualified if x['job_id']==selected),None)
    cards=p.base()+([chosen['card']] if chosen else []);schedule=[]
    if chosen:
        for repeat in (0,1):
            for group in (('B0','R') if repeat==0 else ('R','B0')):
                schedule.append(dict(sequence=len(schedule),job_id=selected,task_id='omni-row-1216',repeat=repeat,group=group,
                    episode_id=f'{p.RUN.name}/omni-row-1216/r{repeat}/{group}'))
        task=PublicMathTask.parse(p.read(p.RUN/'Actor_Public_Tasks.json')[0])
        for cs in (p.base(),cards):capacity_check(task,p.p.prior.catalog(cs))
    grants={g:p.p.prior.permission(cs,['omni-row-1216'],2,'training_support',p.RUN.name)
            for g,cs in [('B0',p.base()),('R',cards)]} if chosen else {}
    handoff=dict(selected_condition=selected,selection_rule='A_IF_QUALIFIED_ELSE_B_ELSE_NONE',
        human_given_responsibility=(selected=='B'),qualified_artifacts=qualified,
        selected_card=chosen['card'] if chosen else None,baseline_cards=p.base(),enhanced_cards=cards,
        permissions=grants,schedule=schedule,max_actor_requests=len(schedule)*4,max_actor_workers=len(schedule)*2,
        role='SOURCE_DEVELOPMENT_NOT_INDEPENDENT_TRANSFER',candidate_switch_after_actor_results=False)
    immutable(p.RUN/'Qualified_Draft_Manifest.json',dict(artifacts=qualified,selected_condition=selected))
    immutable(p.RUN/'Actor_Handoff.json',handoff);immutable(p.RUN/'Actor_Handoff_Freeze.json',dict(sha256=fingerprint(handoff)))
    return handoff


def run_actors(plan,budget,handoff,health):
    assert fingerprint(handoff)==p.read(p.RUN/'Actor_Handoff_Freeze.json')['sha256']
    task=PublicMathTask.parse(p.read(p.RUN/'Actor_Public_Tasks.json')[0])
    allowed={x['episode_id']+'/s'+str(s) for x in handoff['schedule'] for s in range(4)}
    for item in handoff['schedule']:
        p.verify();folder=inherited.actor_folder(item)
        if (folder/'Locked.json').exists():inherited.score_actor_pair(item,handoff);continue
        health();cards=handoff['baseline_cards'] if item['group']=='B0' else handoff['enhanced_cards']
        local=copy_library(cards,folder)
        runtime=FrozenOperationRuntime(local,permission=handoff['permissions'][item['group']],run_id=p.RUN.name,
            task_id=item['task_id'],backend=p.p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
        client=DeadlineSolver(folder,budget,network_policy=plan['network_policy'],health=health,allowed_request_ids=allowed)
        controller=NoGoldMathController(client,folder/'controller.jsonl',policy=p.p.POLICY,tools=runtime)
        print(canonical(dict(event='SOURCE_ACTOR_START',**item)),flush=True)
        lock=controller.solve(task,episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
        immutable(folder/'Locked.json',lock);inherited.score_actor_pair(item,handoff)
        print(canonical(dict(event='SOURCE_ACTOR_COMPLETE',**item,budget=budget.snapshot())),flush=True)


def teacher_config(plan):
    return dict(absolute_deadline_utc=p.DEADLINE,network=plan['network_policy'],
        teacher=dict(model='deepseek-v4-pro',input_token_upper=INPUT_CAP,output_tokens=OUTPUT_CAP,request_bytes=INPUT_CAP-256),
        budget=dict(actor_calls=0,teacher_calls=4,model_rates={'teacher':[1320000,3960000]}))


def account(plan):
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=20,max_tokens=plan['budget']['max_tokens'],max_tools=44,max_cost_microusd=3000000,
        token_rate_microusd_per_million=1200000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=44*15000,tool_milliseconds_upper=15000,wall_seconds=14400)


class LearningBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,key):return getattr(self.shared,key)
    def tool(self,**kwargs):
        rid=kwargs['request_id'];condition=next(x for x in p.SOURCES if '/'+x+'/' in rid)
        used=[row for row in p.c.rows(self.shared.path) if row['kind']=='RESERVED' and row['payload']['kind']=='tool' and '/'+condition+'/' in row['payload']['request_id']]
        if len(used)>=18:raise PilotStop('PER_CONDITION_18_WORKER_CAP')
        return self.shared.tool(**kwargs)


def run(authorization):
    plan=p.verify();p.check_authorization(plan,authorization);p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as lock,reuse_scope():
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan)
        def health():
            if budget.blocking_requests():raise PilotStop('UNKNOWN_OR_PENDING_STOP_NO_RESEND')
            if budget.remaining_seconds<=0 or dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(p.DEADLINE):raise PilotStop('TIME_LIMIT')
        transport=inherited.TeacherTransport(teacher_config(plan),p.LIVE/'channel',budget,authorized=True)
        box=IsolatedCodeSandbox(image=plan['worker']['image'],budget=LearningBudget(budget),root=p.LIVE/'execution',timeout_seconds=5,absolute_deadline=p.DEADLINE)
        box.root.mkdir(parents=True,exist_ok=True)
        gold=p.read(p.RUN/'private/Independent_Reference_Facts.json')['A']['source_answer']
        validator=inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:gold if tid=='omni-row-1216' else None,root=box.root)
        store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'));results=[]
        try:
            for condition in ('A','B'):
                dest=p.LIVE/'jobs'/condition/'Result.json'
                if dest.exists():results.append(p.read(dest));continue
                previous=None;feedback=None
                for attempt in range(2):
                    health();p.verify()
                    print(canonical(dict(event='TEACHER_DELIVERY',condition=condition,attempt=attempt)),flush=True)
                    raw,checked=inherited.request_delivery(transport,condition,attempt,previous,feedback)
                    if (checked.get('candidate') or {}).get('decision')=='decline':
                        result=dict(job_id=condition,qualified=False,status='MODEL_DECLINED',attempts=attempt+1,reason=checked['candidate'].get('reason'));break
                    validated=validate_delivery(condition,attempt,checked,validator,store)
                    result=dict(job_id=condition,qualified=validated['qualified'],status=validated['status'],attempts=attempt+1,
                        validation_ref=str(p.LIVE/'jobs'/condition/f'attempt_{attempt}'/'Validation.json'))
                    if validated['qualified']:result['card']=validated['card'];break
                    previous,feedback=raw,validated['public_feedback']
                immutable(dest,result);results.append(result)
            immutable(p.LIVE/'Learning_Completion.json',dict(results=results,budget=budget.snapshot(),conditions_complete=True))
            with delivery_scope(p.example()):
                handoff=prepare_actor_handoff(results);run_actors(plan,budget,handoff,health)
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(path=str(exc),user_approval_needed=False,
                scope='Bind declared meaning to the shared frozen full-predicate or bounded local-helper policy; preserve execution provenance and separate coverage. No code/adapter edits.',budget=budget.snapshot()))
            return dict(status='HOST_REFERENCE_REVIEW_PENDING',path=str(exc))
        except BaseException as exc:
            immutable(p.LIVE/'interruptions'/f'{time.time_ns()}.json',dict(error_type=type(exc).__name__,reason=str(exc),budget=budget.snapshot(),unknown_not_resent=True));raise
        final=dict(status='EXECUTION_COMPLETE_REVIEW_PENDING',results=results,selected_condition=handoff['selected_condition'],
            actor_episodes=len(handoff['schedule']),qualified_conditions=sum(x['qualified'] for x in results),
            budget=budget.snapshot(),preparation_workers=1,total_workers=1+budget.snapshot()['tool_calls'],
            future_evaluation=0,skill754_reruns=0,compiler_model_requests=0)
        immutable(p.LIVE/'Completion.json',final);p.verify();return final
