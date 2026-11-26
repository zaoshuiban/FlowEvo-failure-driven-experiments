"""Bounded, immediate-feedback revision using the existing transport/compiler."""
import copy
import datetime as dt
import fcntl
import json
import time
from pathlib import Path
import repair_acquisition_loop as p
import acquisition_feedback_checks as checks
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, validate_public_source, HostValidationReviewRequired, MathSourceValidator
from failure_evo.math_bounded_protocol import embedded_bytes, bounded_value
from failure_evo.pilot_runtime import PilotTransport, PilotStop, write_json
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.artifact_import import compile_verified_operations
from failure_evo.skill_runtime import bundle_from_cards
from core.schemas import ExecutionTrace, AttemptRecord, VerifierFeedback
from memory.primitive_store import PrimitiveStore

SYSTEM = 'Return one complete strict JSON object. Develop only the requested bounded training computation. No external access or source-answer lookup. Preserve honest input/output scope.'
INSTRUCTIONS = (
    'This is a follow-up to archived failed deliveries. Choose and repair the algorithm yourself. '
    'You may decline. Return decision, reason, code, entry_point, operations={entry_point: contract}, '
    'source_arguments, source_adapter_code, usage_guide, validation_proposals, parent_operation_ids. '
    'The pure stdlib Python module is <=16000 UTF8 bytes. Internal helpers are allowed; the explicit exported '
    'entry must be unique and take explicit positional parameters. Dependencies must be declared; no file/network '
    'access, dynamic code, or imports of external libraries. Contract fields: purpose, parameters (name->meaning), '
    'preconditions, output, side_effects, failure, input_schema (closed object, all parameters required). '
    'Schema types: object/array/string/integer/number/boolean/null. Declare bounded array lengths and numeric ranges. '
    'Numeric minimum/maximum default to +/-10^12 if omitted; this is a framework default, not a mathematical limit. '
    'For factorization ONLY, explicitly declared exact Python integers up to 10^32-1 are allowed; JSON transport '
    'was verified lossless. Explicit trial bound <=1000000, at most 1000000 trial iterations, and 5 CPU/wall seconds '
    'per isolated call; do not claim arbitrary huge-number factorization. Other jobs remain bounded to numeric '
    'magnitude <=10^12, finite structures <=32768 JSON bytes, and the same 5-second/256MB Worker. '
    'Contract semantics may be a narrow useful special case. The hotel operation may return a correct one-direction '
    '2xn grid matching count; the model-written adapter and future Actor perform the necessary composition. '
    'usage_guide must describe applicability, parameter_meanings, training_example={problem_id,mapping,arguments}, '
    'postprocessing. Exact wording repetition between guide and contract is NOT required and is NOT an execution gate. '
    'Actual scope/return/mapping contradictions still prevent admission. Keep the full Actor catalog item '
    '(contract plus ID/SHA metadata) <=2048 escaped wire bytes; keep the contract concise. '
    'The module returns a reusable intermediate JSON value, not necessarily a final task answer. '
    'source_adapter_code <=6000 UTF8 bytes must import learned_op from flowevo_skills, define recover_source() '
    'with no arguments, call learned_op exactly once using source_arguments, depend on its returned value, '
    'then return the complete source answer as a scalar string. The host will not repair this adapter. '
    'No hardcoded source answer or task-ID dispatch. Proposed tests are suggestions, not trusted references. '
    'Only documented exposed TRAIN references and counterexamples are provided under the new user permission; '
    'no future tasks, private scoring code or hidden test material. Full JSON must be syntactically valid; '
    'do not add Markdown fences. An invalid/truncated response will not be repaired or executed. '
    'One additional revision is possible only after this delivery has received actual validation. '
    'Deterministic compilation makes zero model calls. Passing stops this job; unused attempts are not transferable.')
INPUT_CAP = 131072
OUTPUT_CAP = 12288
PREVIOUS_CAP = 49152
FEEDBACK_CAP = 16384


def wire_for(messages):
    return dict(model='deepseek-v4-pro',messages=messages,max_tokens=OUTPUT_CAP,
        thinking={'type':'disabled'},temperature=0,stream=False,response_format={'type':'json_object'})


def compact_checks(report):
    public=checks.feedback_projection(report)
    guide=public.get('checks',{}).get('usage_guide',{})
    if 'value' in guide:
        value=guide.pop('value');guide['original_value_sha256']=fingerprint(value)
        guide['original_value_location']='Verbatim usage_guide in the separately archived and attached candidate response.'
    return public


def case_feedback(row):
    return dict(label=row['case']['label'],arguments=row['case']['arguments'],
        expected=row['case'].get('expected'),expected_error=row['case'].get('expected_error'),
        unsupported=row['case'].get('unsupported',False),status=row['status'],executed=row['executed'],
        actual=bounded_value(row.get('output'),1024),reason=row.get('reason'),factor_invariants=row.get('factor_invariants'),
        provenance=row['provenance'],worker_identity=row.get('execution',{}).get('identity'))


def initial_feedback(job):
    replay=p.read(p.RUN/'Archive_Replay.json');diagnostic=p.read(p.RUN/'Archive_Diagnostics.json')
    reports=[p.read(row['checks_ref']) for row in replay['rows'] if row['job_id']==job]
    body=dict(archival_checks=[compact_checks(x) for x in reports],
              private_scoring_code_included=False)
    if job in diagnostic['jobs']:
        actual=diagnostic['jobs'][job]
        body['actual_parameter_checks']=[case_feedback(x) for x in actual['parameters']]
        source=actual['source']
        body['source_check']=dict(executed=bool(source.get('execution')),answer=source.get('source_answer'),
            verdict=source.get('math_verdict','NOT_EXECUTED'),reason=source.get('reason'),
            actual_argument_mapping=source.get('source_argument_mapping_verified'),
            worker_identity=source.get('execution',{}).get('identity'))
    if job=='job_1':
        body['independent_issues']=[
            dict(provenance='Independent exact training reference',issue='The source prime factors are all greater than the archived bound=200000; the catalog factor list has a different product. See allowed_training_reference.'),
            dict(provenance='Contract guard, NOT source execution',issue='Original source integer exceeds default schema maximum=10^12 because maximum is omitted. Archived source was NOT executed.'),
            dict(provenance='Real Worker small checks',issue='The legal complete factorizations and product/primality checks passed. Inputs with residual prime/composite above bound raised documented ValueError; these are unsupported cases, not successful full factorizations.'),
            dict(provenance='Real engineering Worker transport fixture',issue='32-digit Python integer JSON roundtrip is exact. Any new larger input range must be explicitly declared and computationally bounded; old candidate contract is not modified.')]
    elif job=='job_2':
        body['independent_issues']=[
            dict(provenance='Real Worker plus independent edge-cover enumeration',issue='Original n=2 returns3 instead of2; n=8 returns55 instead of34.'),
            dict(provenance='Independent whole-source injective-assignment enumeration and bipartite decomposition',issue='Two independent directions of bijections are required. The whole-source answer is34^2=1156, not one matching. Original adapter actually submitted55.'),
            dict(provenance='Static interface and mathematical scope review',issue='The current function is only a2xn grid special case, not arbitrary relation matrices. Retaining this honest restricted scope is permitted; do not expand solely to look generic.')]
    else:
        body['independent_issues']=[dict(provenance='Exact strict JSON parser; all dependent checks NOT_EVALUATED',
            issue='Neither archived response is an executable candidate. Generate a NEW complete JSON delivery. No Python has been extracted or reconstructed from either malformed response.')]
    return body


def base_payload(job):
    event=p.read(p.RUN/'sources'/f'{job}.json');validate_public_source(event['public_source'])
    archives=[]
    for attempt in range(2):
        path=p.RUN/'archive'/job/f'attempt_{attempt}'/'Full_Provider_Response.json'
        raw=p.read(path);choice=raw['choices'][0]
        archives.append(dict(attempt=attempt,provider_response_sha256=fingerprint(raw),
            archived_file_sha256=p.sha(path),model=raw.get('model'),finish_reason=choice.get('finish_reason'),
            complete_original_content=choice['message']['content']))
    refs=p.read(p.RUN/'Training_References.json')
    ref=dict(provenance='New independently computed exposed TRAIN reference, authorized by current task sections4/5',
        reference_artifact_sha256=p.sha(p.RUN/'Training_References.json'),facts=refs[job])
    return dict(version='acquisition-loop-repair-v1',instructions=INSTRUCTIONS,job_id=job,
        training_task_id=p.SOURCES[job],source=event['public_source'],
        L0_catalog=p.parent.prior.catalog(p.parent.base()),
        archived_deliveries=archives,allowed_training_reference=ref,archive_feedback=initial_feedback(job))


def previous_projection(raw):
    text=raw['choices'][0]['message']['content']
    item=dict(provider_response_sha256=fingerprint(raw),finish_reason=raw['choices'][0].get('finish_reason'),
              complete_original_content=text)
    if embedded_bytes(item)<=PREVIOUS_CAP:return item
    # Original response remains fully archived. Only this deterministic public
    # continuation record is bounded; JSON root context is independently retained.
    bounded=bounded_value(text,PREVIOUS_CAP-1024)
    result=dict(provider_response_sha256=fingerprint(raw),finish_reason=raw['choices'][0].get('finish_reason'),
                bounded_original_content=bounded,projection='Deterministic bounded public record; full raw response retained locally.')
    if embedded_bytes(result)>PREVIOUS_CAP:raise ValueError('PREVIOUS_RESPONSE_PROJECTION_CAP')
    return result


def messages_for(job,previous=None,feedback=None):
    body=base_payload(job)
    if previous is not None:
        if feedback is None:raise ValueError('ACTUAL_VALIDATION_BEFORE_REVISION')
        if embedded_bytes(feedback)>FEEDBACK_CAP:raise ValueError('PUBLIC_FEEDBACK_CAP')
        body['revision']=dict(previous_delivery=previous_projection(previous),actual_feedback=feedback)
    messages=[dict(role='system',content=SYSTEM),dict(role='user',content=canonical(body))]
    if len(canonical(wire_for(messages)).encode())+256>INPUT_CAP:raise ValueError('FINAL_WIRE_CAP')
    return messages


def request_delivery(transport,job,attempt,previous=None,feedback=None):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}'
    messages=messages_for(job,previous,feedback);wire=wire_for(messages)
    immutable(folder/'Teacher_Wire_Preview.json',wire)
    transport.context('acquire',job,'teacher');transport.ordinal=attempt
    raw=transport.request(messages,json_output=True)
    actual=p.read(transport.root/'requests/acquire'/job/'teacher'/str(attempt+1)/'request.json')
    if actual!=wire:raise ValueError('ACTUAL_TEACHER_WIRE_DRIFT')
    immutable(folder/'Full_Provider_Response.json',raw)
    checked=checks.parse_delivery(raw);immutable(folder/'Checks.json',checked)
    # Receipt proves the precise request was sent and a provider response received.
    immutable(folder/'Feedback_Delivery_Receipt.json',dict(wire_sha256=fingerprint(wire),
        actual_wire_ref=str(transport.root/'requests/acquire'/job/'teacher'/str(attempt+1)/'request.json'),
        response_sha256=fingerprint(raw),archival_parse_errors=[
            r['parse'] for r in initial_feedback(job)['archival_checks'] if r['parse']['status']=='REJECTED'],
        new_revision_root_cause=feedback.get('checks',{}).get('parse') if feedback else None,
        mechanism='Exact inspected message list passed to unchanged PilotTransport; wire equality checked.'))
    return raw,checked


def transport_config(plan):
    return dict(absolute_deadline_utc=plan['deadline'],network=plan['network_policy'],
        teacher=dict(model=plan['teacher_model'],input_token_upper=INPUT_CAP,output_tokens=OUTPUT_CAP,request_bytes=INPUT_CAP-256),
        budget=dict(actor_calls=0,teacher_calls=6,model_rates={'teacher':[1320000,3960000]}))


def account(plan):
    return PersistentBudget(p.LIVE/'budget.jsonl',run_id=p.RUN.name,protocol_hash=fingerprint(plan),
        max_calls=6,max_tokens=6*(INPUT_CAP+OUTPUT_CAP),max_tools=60,max_cost_microusd=4000000,
        token_rate_microusd_per_million=3960000,model_rates={'teacher':[3960000,3960000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=900000,tool_milliseconds_upper=15000,wall_seconds=14400)


def public_validation(checked,source,rows,review,ablation=None,compiled=None):
    feedback=dict(checks=compact_checks(checked),
        source=dict(executed=bool(source.get('execution')),verdict=source.get('math_verdict',source.get('status')),
            submitted=source.get('source_answer'),passed=source.get('passed',False),
            argument_mapping=source.get('source_argument_mapping_verified'),reason=source.get('reason'),
            error=source.get('execution',{}).get('stderr','')[-1000:],
            worker_identity=source.get('execution',{}).get('identity')),
        parameter_checks=[case_feedback(x) for x in rows],
        semantic_review=review,
        return_dependency_check=(dict(verdict=ablation.get('math_verdict'),passed=ablation.get('math_verdict')!='PASS') if ablation else 'NOT_EXECUTED'),
        compiled_call=({k:compiled.get(k) for k in ('passed','reason','returned')} if compiled else 'NOT_EXECUTED'))
    if embedded_bytes(feedback)>FEEDBACK_CAP:raise ValueError('PUBLIC_FEEDBACK_CAP')
    return feedback


def job_argument_guard(job,arguments):
    """Additional run-scoped limits; existing schema limits still apply."""
    maximum=10**32-1 if job=='job_1' else 10**12
    def walk(value):
        if isinstance(value,(int,float)) and not isinstance(value,bool) and abs(value)>maximum:
            raise ValueError('JOB_NUMERIC_RANGE')
        if isinstance(value,(list,dict)):
            for child in (value.values() if isinstance(value,dict) else value):walk(child)
    walk(arguments)
    if job=='job_1' and 'bound' in arguments and not 2<=arguments['bound']<=1000000:
        raise ValueError('TRIAL_BOUND_RESOURCE_LIMIT')


class ScopedSourceValidator(MathSourceValidator):
    """Existing Worker with a source-call binding guard, never an algorithm edit."""
    def source(self,event,candidate,identity,job,folder,ablate=False):
        job_argument_guard(job,candidate['source_arguments'])
        self.source_expected=[candidate['source_arguments'][n] for n in identity['parameter_names']]
        try:return super().source(event,candidate,identity,job,folder,ablate)
        finally:self.source_expected=None

    def execute(self,code,bundle,job,label):
        if getattr(self,'source_expected',None) is not None:
            expected=canonical([self.source_expected,{}])
            prefix=('import flowevo_skills as _bound_skills\nimport json as _bound_json\n'
                    '_original_learned_op = _bound_skills.learned_op\n'
                    'def _checked_source_call(*args, **kwargs):\n'
                    '    if _bound_json.dumps([list(args),kwargs],sort_keys=True,separators=(",",":"),ensure_ascii=False) != '+repr(expected)+':\n'
                    '        raise ValueError("SOURCE_CALL_ARGUMENTS_DIFFER_FROM_VALIDATED_BINDING")\n'
                    '    return _original_learned_op(*args, **kwargs)\n'
                    '_bound_skills.learned_op = _checked_source_call\n')
            code=prefix+code
        return super().execute(code,bundle,job,label)


def validate_new(job,attempt,checked,validator,store):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}';path=folder/'Validation.json'
    if path.exists():return p.read(path)
    source=dict(status='NOT_EXECUTED');rows=[];review={};ablation=None;compiled=None
    if checked['diagnostic_execution_allowed']:
        candidate=checked['candidate'];identity=checked['identity']
        # Execute a safely bound source immediately, before parameter-plan review.
        if checked['source_execution_allowed']:
            try:job_argument_guard(job,candidate['source_arguments'])
            except (ValueError,TypeError) as exc:
                source=dict(status='GUARD_REJECTED',reason=str(exc))
            else:source=validator.source(p.read(p.RUN/'sources'/f'{job}.json'),candidate,identity,job,folder)
        else:source=dict(status='NOT_EXECUTED',reason=checked['checks']['source_arguments'])
        plan_path=folder/'Host_Validation_Plan.json'
        if not plan_path.exists():
            immutable(folder/'Host_Review_Required.json',dict(identity=identity,source=source.get('math_verdict','NOT_EXECUTED'),
                rule='Host records 4..6 small independent reference checks and concrete scope/mapping review. No model-generated expected value, algorithm edit or future material. Continue under existing authorization.'))
            raise HostValidationReviewRequired(str(plan_path))
        plan=p.read(plan_path)
        if plan['candidate_identity']!=identity:raise ValueError('HOST_PLAN_IDENTITY_DRIFT')
        if not 4<=len(plan['checks'])<=6:raise ValueError('BOUNDED_INDEPENDENT_CHECKS_REQUIRED')
        for ref in plan['reference_provenance']:
            if ref['kind'] not in {'enumeration','exact_arithmetic','verified_identity','trusted_reference'}:
                raise ValueError('INDEPENDENT_REFERENCE_REQUIRED')
            if p.sha(ref['path'])!=ref['sha256'] or ref['sha256'] in {identity['source_sha256'],identity['adapter_sha256']}:
                raise ValueError('REFERENCE_DRIFT_OR_CANDIDATE_AS_REFERENCE')
        review=plan['semantic_review']
        if set(review)!={'actual_operation','supported_scope','source_model_valid','guide_contract_accurate',
                         'no_source_answer_bypass','resource_limits_reviewed','issues','provenance'}:
            raise ValueError('CONCRETE_SEMANTIC_REVIEW_REQUIRED')
        for case in plan['checks']:
            job_argument_guard(job,case['arguments'])
            rows.append(parameter_probe(validator,candidate,identity,case,job+'/'+folder.name,folder/'parameters'))
        passed=bool(source.get('passed')) and all(x['passed'] for x in rows) and all(review[k] is True for k in
            ('source_model_valid','guide_contract_accurate','no_source_answer_bypass','resource_limits_reviewed'))
        passed=passed and checked['checks']['actor_catalog']['status']=='PASS' and isinstance(candidate.get('usage_guide'),dict)
        if passed:
            ablation=validator.source(p.read(p.RUN/'sources'/f'{job}.json'),candidate,identity,job,folder,ablate=True)
            passed=ablation['math_verdict']!='PASS'
        if passed:
            compiled=compile_probe(job,attempt,candidate,identity,rows,validator,store)
            passed=compiled['passed']
    else:passed=False
    feedback=public_validation(checked,source,rows,review,ablation,compiled)
    result=dict(passed=bool(passed),execution_permission=checked['diagnostic_execution_allowed'],
        source=source,parameter_checks=rows,semantic_review=review,return_ablation=ablation,
        compiled=compiled,public_feedback=feedback,compiler_model_requests=0,
        status='VALIDATED_RESTRICTED_DRAFT' if passed else 'NOT_QUALIFIED')
    immutable(path,result);return result


def parameter_probe(validator,candidate,identity,case,job,folder):
    """Same isolated invocation path; no unbounded host checks of candidate data."""
    path=folder/(case['label']+'.json')
    if path.exists():
        record=p.read(path)
        if record['case']!=case or record['candidate_identity']!=identity:raise ValueError('PARAMETER_REPLAY_DRIFT')
        return record
    try:checks.check_arguments(case['arguments'],candidate['operations'][identity['entry_point']],identity['parameter_names'])
    except (ValueError,TypeError,KeyError) as exc:
        record=dict(case=case,candidate_identity=identity,status='GUARD_REJECTED',executed=False,
                    passed=False,reason=str(exc),provenance='Contract guard; not executed')
        immutable(path,record);return record
    args=[case['arguments'][n] for n in identity['parameter_names']]
    code=('from flowevo_skills import learned_op\nimport json\n'
          'try:\n    result=learned_op(*'+repr(args)+')\n    print(json.dumps({"returned":result}))\n'
          'except Exception as exc:\n    print(json.dumps({"error_type":type(exc).__name__,"error":str(exc)[:512]}))\n')
    raw=validator.execute(code,validator.bundle(candidate,identity),job,case['label'])
    try:output=checks.strict_parse(raw['stdout']) if raw['passed'] else None
    except (ValueError,TypeError):output=None
    passed=(isinstance(output,dict) and output.get('error_type')==case['expected_error']
            if 'expected_error' in case else output=={'returned':case['expected']})
    status='VERIFIED' if passed else ('RESULT_MISMATCH' if isinstance(output,dict) and 'returned' in output
            else 'EXECUTION_TIMEOUT' if raw.get('timeout') else 'EXECUTION_ERROR')
    record=dict(case=case,candidate_identity=identity,status=status,executed=True,passed=passed,
        output=output,execution=raw,provenance='Real Worker; independent expected value and method in Host_Validation_Plan. Candidate output never supplies its own reference.')
    immutable(path,record);return record


def compile_probe(job,attempt,candidate,identity,rows,validator,store):
    folder=p.LIVE/'jobs'/job/f'attempt_{attempt}'
    path=folder/'Compiled_Call.json'
    if path.exists():return p.read(path)
    event=p.read(p.RUN/'sources'/f'{job}.json');entry=identity['entry_point']
    feedback=VerifierFeedback(benchmark='math',task_id=event['problem_id'],passed=True,
        summary='Real source, independent parameter checks, reviewed scope and return-dependency check passed; validation receipt only. No private replay code.')
    trace=ExecutionTrace(trace_id='loop_repair_'+fingerprint([job,attempt,identity])[:24],
        task_id=event['problem_id'],family='math',benchmark='math',query=candidate['operations'][entry]['purpose'],
        success=True,code_history=[candidate['code']],
        attempts=[AttemptRecord(attempt_index=0,stage='actual_feedback_revision',candidate_code=candidate['code'],verifier_feedback=feedback)],
        verifier_feedback=[feedback],executable_dependencies={},validated_entry_point=entry,
        independent_source_ids=[event['source_lineage_id']],operation_contracts=candidate['operations'],
        episode_provenance='actual_feedback_revision',task_pattern='explicit_'+identity['contract_sha256'][:12])
    immutable(folder/'Compiler_Public_Trace.json',trace.model_dump(mode='json'))
    try:cards=compile_verified_operations(trace,store,max_operations=1)
    except (ValueError,SyntaxError,TypeError) as exc:
        result=dict(passed=False,reason='COMPILER_REJECTION:'+str(exc),model_requests=0)
        immutable(path,result);return result
    if not cards:
        result=dict(passed=False,reason='NO_COMPILED_OPERATION',model_requests=0);immutable(path,result);return result
    card=cards[0]
    if card['source_sha256']!=identity['source_sha256']:raise ValueError('COMPILED_CODE_CHANGED')
    stored=store.get(card['primitive_id']);stored.status='draft';store.upsert(stored);card=stored.model_dump(mode='json')
    grant=p.parent.prior.permission([card],[event['problem_id']],1,'training_support',p.RUN.name)
    bundle=bundle_from_cards([card],development_permission=grant,run_id=p.RUN.name,task_id=event['problem_id'])
    case=next(x['case'] for x in rows if x['passed'] and 'expected' in x['case'])
    name=next(iter(bundle['entries']));args=[case['arguments'][n] for n in identity['parameter_names']]
    code='from flowevo_skills import '+name+'\nimport json\nprint(json.dumps({"returned": '+name+'(*'+repr(args)+')}))\n'
    raw=validator.execute(code,bundle,job+'/'+folder.name,'compiled_probe')
    try:returned=checks.strict_parse(raw['stdout']) if raw['passed'] else None
    except (ValueError,TypeError):returned=None
    result=dict(passed=returned=={'returned':case['expected']},returned=returned,execution=raw,
        card=card,permission=grant,case=case,model_requests=0,source_sha256=identity['source_sha256'])
    immutable(path,result);return result


class PerJobBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,name):return getattr(self.shared,name)
    def tool(self,**kwargs):
        rows=[json.loads(l) for l in self.shared.path.read_text().splitlines()]
        job=next(j for j in p.SOURCES if '/'+j+'/' in kwargs['request_id'])
        used=sum(r['kind']=='RESERVED' and r['payload']['kind']=='tool' and '/'+job+'/' in r['payload']['request_id'] for r in rows)
        if used>=20:raise PilotStop('PER_JOB_20_WORKER_CAP')
        return self.shared.tool(**kwargs)


def run(authorization):
    import prepare_acquisition_loop_repair as prep
    plan=prep.verify();prep.check_authorization(plan,authorization)
    p.LIVE.mkdir(parents=True,exist_ok=True)
    with (p.LIVE/'run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (p.LIVE/'Completion.json').exists():return p.read(p.LIVE/'Completion.json')
        budget=account(plan);transport=PilotTransport(transport_config(plan),p.LIVE/'channel',budget,authorized=True)
        existing=p.sandbox_for(p.LIVE/'execution',PerJobBudget(budget),plan['deadline'])
        validator=ScopedSourceValidator(sandbox=existing.sandbox,private_reference=existing.private_reference,root=existing.root)
        store=PrimitiveStore(str(p.LIVE/'library/primitives.json'),str(p.LIVE/'library/modules'))
        results=[]
        try:
            for job in p.SOURCES:
                path=p.LIVE/'jobs'/job/'Result.json'
                if path.exists():results.append(p.read(path));continue
                previous=None;feedback=None
                for attempt in range(2):
                    if budget.blocking_requests() or budget.remaining_seconds<=0:raise PilotStop('BUDGET_OR_UNKNOWN_STOP')
                    raw,checked=request_delivery(transport,job,attempt,previous,feedback)
                    if (checked.get('candidate') or {}).get('decision')=='decline':
                        result=dict(job_id=job,passed=False,status='MODEL_DECLINED',attempts=attempt+1)
                        break
                    validation=validate_new(job,attempt,checked,validator,store)
                    if validation['passed']:
                        result=dict(job_id=job,passed=True,status=validation['status'],attempts=attempt+1,
                            validation_ref=str(p.LIVE/'jobs'/job/f'attempt_{attempt}'/'Validation.json'),
                            card=validation['compiled']['card'])
                        break
                    previous,feedback=raw,validation['public_feedback']
                    result=dict(job_id=job,passed=False,status='BOUNDED_REVISIONS_EXHAUSTED',attempts=attempt+1,
                                validation_ref=str(p.LIVE/'jobs'/job/f'attempt_{attempt}'/'Validation.json'))
                immutable(path,result);results.append(result)
        except HostValidationReviewRequired as exc:
            write_json(p.LIVE/'Host_Review_Pending.json',dict(path=str(exc),new_user_approval_needed=False,
                no_second_request_before_review=True,budget=budget.snapshot()))
            return dict(status='HOST_REFERENCE_REVIEW_PENDING',path=str(exc))
        except BaseException as exc:
            write_json(p.LIVE/'Stop_Snapshot.json',dict(error_type=type(exc).__name__,reason=str(exc),
                budget=budget.snapshot(),policy='Unknown reservations retained; no automatic retry or budget transfer.'))
            raise
        completion=dict(status='CLOSED',results=results,qualified_skills=sum(x['passed'] for x in results),
            budget=budget.snapshot(),new_evaluation_actor_requests=0,future_selection_started=False,
            archive_worker_calls=12,unused_attempts_nontransferable=True)
        immutable(p.LIVE/'Completion.json',completion);p.preserve();return completion
