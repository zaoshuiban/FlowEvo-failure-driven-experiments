"""Math source projection and thin acquisition/PrimitiveCompiler integration.

Private scalar scoring is supplied by the host after durable submission. It is
never represented as a code-task verifier or copied into compiler replay tests.
Independent parameter references require an explicit, recorded host review;
Teacher-proposed expected values cannot authorize a draft.
"""
import ast
import copy
import json
import time
from pathlib import Path
from .contracts import canonical,fingerprint
from .evidence import EvidenceStore
from .math_bounded_protocol import public_record,embedded_bytes,validate_record,bounded_value,excerpt
from .math_scalar_protocol import grade_locked,scalar
from .math_actor_tools import validate_json_value
from .artifact_import import validate_contract,compile_verified_operations
from .skill_runtime import check_source,sha
from .pilot_runtime import write_json

VERSION='math-natural-acquisition-v1'
CATALOG_ENTRY_CAP=2048
MAX_CANDIDATE_PUBLIC_BYTES=24576
MAX_PARAMETER_CHECKS=8
LEARNING_FEEDBACK_CAP=8192

class HostValidationReviewRequired(Exception):
    """A deterministic validation plan is missing; no user/API authorization request."""

def read(path):return json.loads(Path(path).read_text())
def immutable(path,value):
    path=Path(path)
    if path.exists() and read(path)!=value:raise ValueError('MATH_ACQUISITION_IDENTITY_DRIFT:'+str(path))
    if not path.exists():write_json(path,value)

def require_lock(lock,journal):
    if fingerprint({k:v for k,v in lock.items() if k!='locked_sha256'})!=lock.get('locked_sha256'):
        raise ValueError('MATH_LOCK_HASH')
    if not any(r['kind']=='MATH_ANSWER_LOCKED' and r['payload']==lock for r in EvidenceStore(journal).records()):
        raise PermissionError('DURABLE_MATH_LOCK_REQUIRED')

def source_event(task,metadata,lock,score,*,controller_journal,score_path,engineering=False):
    if metadata['data_role']!='train':raise PermissionError('MATH_LEARNING_TRAIN_ONLY')
    require_lock(lock,controller_journal)
    if not engineering and any(r.get('origin')!='DEEPSEEK' for r in lock['responses']):raise PermissionError('REAL_MATH_SOURCE_REQUIRED')
    if (lock['task_id']!=task.task_id or score['locked_sha256']!=lock['locked_sha256']
        or read(score_path)!=score or score['task_id']!=task.task_id):raise ValueError('MATH_SOURCE_BINDING')
    final=score['math_verdict'];draft=score.get('draft_math_verdict','UNVERIFIED')
    recovered=final=='PASS' and draft=='FAIL'
    kind='unresolved_failure' if final=='FAIL' else 'recovered_failure' if recovered else 'ordinary_success' if final=='PASS' else 'unverified_delivery'
    record=dict(problem_id=task.task_id,domain='math',data_role='train',sequence=metadata['sequence'],
        success=True if final=='PASS' else False if final=='FAIL' else None,
        source_kind=kind,recovered_failure=recovered,failure_type='LOCKED_SCALAR_MISMATCH' if final=='FAIL' else None,
        capability_family_id=metadata['domain'],source_lineage_id=metadata['family_id'],
        duplicate_group_id=metadata['family_id'],exposure_status='exposed',execution_confirmed=True,
        observation_kind='LOCKED_MATH_SUBMISSION_AND_HOST_SCORE',private_material_exposed=False,
        locked_sha256=lock['locked_sha256'],score_receipt_sha256=fingerprint(score),
        evidence_id='math-source:'+fingerprint([lock['locked_sha256'],fingerprint(score)]),
        evidence_ref=str(score_path),controller_journal=str(controller_journal),
        capability_status='CAPABILITY_STATUS_UNKNOWN',final_math_verdict=final,draft_math_verdict=draft)
    record['origin']='MOCK_INTERFACE_ONLY' if engineering else 'DEEPSEEK'
    rows=copy.deepcopy(lock.get('public_transcript',[]))
    for i,row in enumerate(rows):
        validate_record(row)
        if row['raw_sha256']!=sha(lock['responses'][i]['text']):raise ValueError('PUBLIC_RECORD_RAW_BINDING')
    rows.extend(public_record(r['text'],dict(status='LOCKED_SUBMISSION')) for r in lock['responses'][len(rows):])
    record['public_source']=dict(problem=task.problem,source_kind=kind,records=rows,
        locked_submission=lock.get('final_answer'),provisional_submission=lock.get('draft_answer'),
        training_feedback=dict(final=final,provisional=draft,kind='POSTLOCK_BINARY_ONLY'),
        evidence_id=record['evidence_id'])
    return record

def validate_public_source(source):
    if set(source)!={'problem','source_kind','records','locked_submission','provisional_submission','training_feedback','evidence_id'}:
        raise ValueError('NONPUBLIC_MATH_LEARNING_SOURCE')
    if not isinstance(source['records'],list) or len(source['records'])>4:raise ValueError('MATH_SOURCE_RECORD_BOUND')
    for row in source['records']:validate_record(row)
    if set(source['training_feedback'])!={'final','provisional','kind'} or source['training_feedback']['kind']!='POSTLOCK_BINARY_ONLY':
        raise ValueError('PRIVATE_TRAINING_PROJECTION')
    for k in ('final','provisional'):
        if source['training_feedback'][k] not in {'PASS','FAIL','UNVERIFIED'}:raise ValueError('BINARY_TRAINING_STATUS')
    return source

def select_sources(events,limit=4):
    """Fixed train order, first pass domain diversity. No future material/model grouping."""
    from .acquisition_selectors import eligible_failure
    eligible=[e for e in sorted(events,key=lambda x:x['sequence']) if eligible_failure(e) and e.get('origin')=='DEEPSEEK']
    selected=[];domains=set();families=set()
    for diverse in (True,False):
        for e in eligible:
            if len(selected)>=limit:break
            if e['source_lineage_id'] in families or diverse and e['capability_family_id'] in domains:continue
            selected.append(e);families.add(e['source_lineage_id']);domains.add(e['capability_family_id'])
    return selected

INSTRUCTIONS=(
    'This is a natural mathematics acquisition job, not a programming benchmark. '
    'Use only the public training source and allowed binary postlock feedback. '
    'Decide whether a bounded parameterized operation is worthwhile and not already directly provided by L0. '
    'You may decline; do not invent a skill just to fill a slot. No task-ID/hash/answer lookup or hardcoded source answer. '
    'For a candidate return one JSON object with decision="candidate", reason, code, entry_point, operations, '
    'source_arguments, source_adapter_code, validation_proposals, and parent_operation_ids. '
    'code is a complete stdlib-only pure Python module (<=16000 UTF8 bytes), with one exported positional function. '
    'operations contains exactly its contract: purpose, parameters, preconditions, output, side_effects, failure, '
    'input_schema (closed bounded object JSON schema; supported types object/array/string/integer/number/boolean/null; '
    'all arguments explicit), and optional length_relations. No external packages, file/network access, hidden state or unbounded inputs. '
    'The full Actor catalog item, including ID and SHA fields, must fit 2048 escaped wire bytes; keep the contract concise. '
    'The output may be an intermediate integer, string, JSON list or object (e.g. numerator/denominator), not necessarily the source final answer. '
    'source_arguments maps the operation parameters for this public source. source_adapter_code (<=6000 UTF8 bytes) '
    'must import learned_op from flowevo_skills and define recover_source() with no arguments. '
    'It must call learned_op exactly once using source_arguments, use its returned value, perform your own remaining calculations, '
    'and return the complete numerical answer as a scalar string. The host only runs this adapter; it will not supply your mapping or arithmetic. '
    'validation_proposals are suggestions only, never trusted expected values: propose small basic/boundary/unsupported inputs and '
    'an independent reference method (enumeration, exact arithmetic, existing trusted reference, or mathematical identity). '
    'No future tasks, hidden solutions or private scorer code are available. '
    'All candidate public fields together must fit 24576 escaped wire bytes. '
    'To decline return decision="decline", reason, code="", operations={}. '
    'One actual-feedback revision is available; deterministic compilation uses no extra model. '
    'A correct recovered text is existing recovery experience; compiling it is not rescuing a final baseline failure.')

def public_candidate(response):
    keys={'decision','reason','code','entry_point','operations','source_arguments','source_adapter_code','validation_proposals','parent_operation_ids'}
    value={k:v for k,v in response.items() if k in keys}
    if embedded_bytes(value)>MAX_CANDIDATE_PUBLIC_BYTES:raise ValueError('CANDIDATE_PUBLIC_SIZE')
    return value

def learning_feedback(feedback):
    """Keep all check statuses; bound details mechanically, without a model summary."""
    if embedded_bytes(feedback)<=LEARNING_FEEDBACK_CAP:return feedback
    value=copy.deepcopy(feedback)
    if 'public_runtime_error' in value:value['public_runtime_error'],_=excerpt(value['public_runtime_error'])
    if 'independent_public_parameter_checks' in value:
        value['independent_public_parameter_checks']=[dict(kind=c['kind'],passed=c['passed'],execution_status=c['execution_status'],
            details=bounded_value({k:v for k,v in c.items() if k not in {'kind','passed','execution_status'}},512))
            for c in value['independent_public_parameter_checks']]
    value['full_public_feedback_sha256']=fingerprint(feedback)
    if embedded_bytes(value)>LEARNING_FEEDBACK_CAP:
        raise ValueError('BOUNDED_LEARNING_FEEDBACK_CAP')
    return value

def candidate_identity(response):
    candidate=public_candidate(response);issues=[]
    code=candidate.get('code');adapter=candidate.get('source_adapter_code');entry=candidate.get('entry_point')
    for label,value,limit in [('code',code,16000),('source_adapter_code',adapter,6000)]:
        if not isinstance(value,str) or not value or len(value.encode())>limit:issues.append(label+':SIZE_OR_MISSING');continue
        try:check_source(value)
        except (ValueError,SyntaxError) as exc:issues.append(label+':'+str(exc)[:250])
    operations=candidate.get('operations',{})
    if not isinstance(operations,dict) or set(operations)!={entry}:issues.append('ONE_EXPLICIT_OPERATION_REQUIRED')
    contract=operations.get(entry,{}) if isinstance(operations,dict) else {}
    try:
        validate_contract(contract)
        validate_json_value(candidate['source_arguments'],contract['input_schema'])
        args=next(n for n in ast.parse(code).body if isinstance(n,ast.FunctionDef) and n.name==entry).args
        if args.vararg or args.kwarg or args.kwonlyargs:raise ValueError('POSITIONAL_ENTRY_REQUIRED')
        names=[a.arg for a in args.posonlyargs+args.args]
        if not names:raise ValueError('PARAMETERIZED_OPERATION_REQUIRED')
        if set(names)!=set(candidate['source_arguments']):raise ValueError('SOURCE_ARGUMENT_NAMES')
        recover=next(n for n in ast.parse(adapter).body if isinstance(n,ast.FunctionDef) and n.name=='recover_source')
        if recover.args.args or recover.args.posonlyargs or recover.args.vararg or recover.args.kwarg:raise ValueError('SOURCE_ADAPTER_SIGNATURE')
        dummy=dict(operation_id='primitive_math_explicit_computation_'+str(entry)+'_'+'f'*64,
            source_sha256='f'*64,contract_sha256=fingerprint(contract),contract=contract)
        if embedded_bytes(dummy)>CATALOG_ENTRY_CAP:raise ValueError('NEW_CATALOG_ENTRY_CAP')
    except (ValueError,KeyError,TypeError,SyntaxError,StopIteration) as exc:issues.append('contract:'+str(exc)[:250]);names=[]
    if issues:return None,issues
    return dict(source_sha256=sha(code),adapter_sha256=sha(adapter),entry_point=entry,
        contract_sha256=fingerprint(contract),dependency_sha256=fingerprint({}),parameter_names=names),[]

class MathSourceValidator:
    """Existing sandbox, real call logs, scalar scorer; no generated-code host exec."""
    def __init__(self,*,sandbox,private_reference,root):
        self.sandbox=sandbox;self.private_reference=private_reference;self.root=Path(root)

    def bundle(self,candidate,identity,ablate=False):
        module='_frozen_'+identity['source_sha256']
        return dict(modules={module:dict(source=candidate['code'],sha256=identity['source_sha256'])},
            entries={'learned_op':dict(module=module,entry=identity['entry_point'],skill_id='source-candidate',
                version=identity['source_sha256'],sha256=identity['source_sha256'],ablate_return=ablate)},card_names={})

    def execute(self,code,bundle,job,label):
        self.sandbox.context('acquire_validation',job+'/'+label)
        return self.sandbox.run(code,module_bundle=bundle)

    def source(self,event,candidate,identity,job,folder,ablate=False):
        label='source_return_none' if ablate else 'source'
        path=folder/(label+'.json')
        if path.exists():
            stored=read(path)
            if stored['source_identity']!=identity:raise ValueError('SOURCE_VALIDATION_REPLAY_DRIFT')
            return stored
        code=candidate['source_adapter_code']+'\nimport json\nprint(json.dumps({"answer": recover_source()}))\n'
        raw=self.execute(code,self.bundle(candidate,identity,ablate),job+'/'+folder.name,label)
        answer=None
        if raw.get('passed'):
            try:
                output=json.loads(raw['stdout'])
                if set(output)!={'answer'}:raise ValueError('SOURCE_DELIVERY_FIELDS')
                scalar(output['answer']);answer=output['answer']
            except (ValueError,TypeError,KeyError):pass
        lock=dict(kind='SOURCE_ADAPTER_SUBMISSION_LOCKED',task_id=event['problem_id'],answer=answer,
            source_sha256=identity['source_sha256'],adapter_sha256=identity['adapter_sha256'],
            execution_identity=raw['identity'],ablation=ablate)
        immutable(folder/(label+'_locked.json'),lock)
        # The private reference callback is reached only after the persisted submission.
        gold=self.private_reference(event['problem_id'])
        verdict=grade_locked(dict(delivery_status='VALID_FINAL' if answer is not None else 'NO_FINAL',final_answer=answer),gold)
        started=[e for e in raw['skill_events'] if e['event']=='started' and e['sha256']==identity['source_sha256']]
        returned=[e for e in raw['skill_events'] if e['event']=='returned' and e['sha256']==identity['source_sha256']]
        mapped=False
        if len(started)==1 and len(returned)==1:
            try:
                actual,kwargs=ast.literal_eval(started[0]['arguments_preview'])
                mapped=list(actual)==[candidate['source_arguments'][n] for n in identity['parameter_names']] and not kwargs
            except (ValueError,SyntaxError):pass
        result=dict(kind='real_math_source_validation',source_identity=identity,execution=raw,
            source_locked_sha256=fingerprint(lock),source_answer=answer,math_verdict=verdict,
            exported_entry_returned=bool(returned),source_argument_mapping_verified=mapped,
            passed=verdict=='PASS' and mapped,ablation=ablate,host_reference_visible_to_model=False)
        immutable(path,result);return result

    def validate(self,event,response,job,attempt):
        folder=self.root/job/f'attempt_{attempt}';folder.mkdir(parents=True,exist_ok=True)
        identity,issues=candidate_identity(response)
        if issues:return dict(passed=False,static_issues=issues,execution_status='NOT_EXECUTED',public_feedback=dict(static_issues=issues,execution_status='NOT_EXECUTED',model_delivery=response.get('delivery')))
        candidate=public_candidate(response)
        forbidden={event['problem_id'],event['public_source']['problem'],fingerprint(event['public_source']['problem'])}
        if any(isinstance(n,ast.Constant) and isinstance(n.value,str) and n.value in forbidden for n in ast.walk(ast.parse(candidate['code']))):
            return dict(passed=False,identity=identity,execution_status='NOT_EXECUTED',public_feedback=dict(static_issues=['SOURCE_ID_TEXT_OR_HASH_LOOKUP_FORBIDDEN']))
        source=self.source(event,candidate,identity,job,folder)
        feedback=dict(source_verdict=source['math_verdict'],entry_returned=source['exported_entry_returned'],
            source_argument_mapping_verified=source['source_argument_mapping_verified'],
            source_execution_status=source['execution']['status'],
            public_runtime_error=source['execution']['stderr'][:1000])
        if not source['passed']:return dict(passed=False,identity=identity,source=source,public_feedback=feedback,parameter_checks='NOT_EXECUTED_SOURCE_NOT_VERIFIED')
        ablation=self.source(event,candidate,identity,job,folder,ablate=True)
        feedback['return_use_check_failed_as_expected']=ablation['math_verdict']!='PASS'
        if ablation['math_verdict']=='PASS':return dict(passed=False,identity=identity,source=source,public_feedback=feedback,reason='RETURN_USE_NOT_ESTABLISHED')
        plan_path=folder/'Host_Validation_Plan.json'
        if not plan_path.exists():
            immutable(folder/'Host_Review_Required.json',dict(source_identity=identity,source_passed=True,
                contract=candidate['operations'][identity['entry_point']],validation_proposals=candidate.get('validation_proposals'),
                rule='4..8 training-domain checks; independently justified basic/boundary/unsupported inputs. No FutureEval access. Do not use candidate/Teacher self-reported expected values alone. Record host judgment and reference calculation provenance.',
                required_fields=['source_identity','decision','reviewer','baseline_gap_reason','no_future_material_used','reference_provenance','checks']))
            raise HostValidationReviewRequired(str(plan_path))
        plan=read(plan_path)
        if plan['source_identity']!=identity or plan.get('no_future_material_used') is not True:raise ValueError('HOST_VALIDATION_PLAN_BINDING')
        if plan.get('decision')=='reject':return dict(passed=False,identity=identity,source=source,public_feedback=dict(feedback,host_review=plan.get('reason','validation unavailable')),reason='HOST_VALIDATION_UNAVAILABLE',no_revision=True)
        checks=plan['checks'];kinds={x['kind'] for x in checks}
        if not (4<=len(checks)<=MAX_PARAMETER_CHECKS and {'basic','boundary','unsupported'}<=kinds
                and plan.get('reviewer') and plan.get('baseline_gap_reason') and plan.get('reference_provenance')):
            raise ValueError('INDEPENDENT_PARAMETER_CHECKS_REQUIRED')
        for ref in plan['reference_provenance']:
            if ref.get('kind') not in {'enumeration','exact_arithmetic','trusted_reference','verified_identity'}:raise ValueError('INDEPENDENT_REFERENCE_KIND')
            if ref['sha256'] in {identity['source_sha256'],identity['adapter_sha256']}:raise ValueError('CANDIDATE_IS_NOT_AN_INDEPENDENT_REFERENCE')
            if sha(Path(ref['path']).read_text())!=ref['sha256']:raise ValueError('REFERENCE_ARTIFACT_DRIFT')
        valid_arguments=[]
        for case in checks:
            try:validate_json_value(case['arguments'],candidate['operations'][identity['entry_point']]['input_schema'])
            except ValueError:continue
            valid_arguments.append(fingerprint(case['arguments']))
        if len(set(valid_arguments))<3:raise ValueError('THREE_DISTINCT_LEGAL_PARAMETER_CHECKS_REQUIRED')
        results=[]
        for i,case in enumerate(checks):
            if embedded_bytes(case)>768:raise ValueError('PARAMETER_CHECK_PUBLIC_SIZE')
            path=folder/f'parameter_{i}.json'
            if path.exists():
                old=read(path)
                if old['case']!=case:raise ValueError('PARAMETER_REFERENCE_REPLAY_DRIFT')
                results.append(old);continue
            try:validate_json_value(case['arguments'],candidate['operations'][identity['entry_point']]['input_schema'])
            except ValueError as exc:
                result=dict(case=case,executed=False,public_status='CONTRACT_REJECTED',passed=case['kind']=='unsupported',reason=str(exc))
            else:
                args=[case['arguments'][n] for n in identity['parameter_names']]
                code='from flowevo_skills import learned_op\nimport json\nprint(json.dumps({"value": learned_op(*'+repr(args)+')}))\n'
                raw=self.execute(code,self.bundle(candidate,identity),job,f'parameter_{attempt}_{i}')
                value=None
                try:value=json.loads(raw['stdout'])['value'] if raw['passed'] else None
                except (ValueError,TypeError,KeyError):pass
                passed=(not raw.get('passed') and not raw.get('timeout') and raw.get('status') not in {'EVALUATOR_ERROR','MEMORY_LIMIT','OUTPUT_LIMIT'}
                    and case.get('expected_error','ValueError') in raw.get('stderr','')) if case.get('expect_error') else raw.get('passed') and value==case['expected']
                result=dict(case=case,executed=True,execution=raw,value=value,passed=bool(passed))
            immutable(path,result);results.append(result)
        public_cases=[dict(arguments=r['case']['arguments'],kind=r['case']['kind'],passed=r['passed'],
            expected=r['case'].get('expected'),actual=r.get('value'),execution_status=r.get('execution',{}).get('status',r.get('public_status'))) for r in results]
        feedback['independent_public_parameter_checks']=public_cases
        return dict(passed=all(r['passed'] for r in results),identity=identity,source=source,return_use_check=ablation,
            parameter_checks=results,host_plan_sha256=fingerprint(plan),public_feedback=feedback)

class MathAcquisitionAdapter:
    status='READY_LOCKED_SCALAR_TRAINING_SOURCE_V1'
    def acquire(self,scheduler,event,*,validator,baseline_catalog,job_id):
        from .acquisition_selectors import eligible_failure
        from core.schemas import ExecutionTrace,AttemptRecord,VerifierFeedback
        if scheduler.phase!='train' or not eligible_failure(event) or event['domain']!='math':raise PermissionError('MATH_SOURCE_NOT_ELIGIBLE')
        if not scheduler.is_mock and event.get('origin')!='DEEPSEEK':raise PermissionError('ENGINEERING_SOURCE_CANNOT_ENTER_REAL_ACQUISITION')
        if scheduler.teacher is None:raise PermissionError('BUDGETED_TEACHER_REQUIRED')
        folder=scheduler.root/job_id;folder.mkdir(parents=True,exist_ok=True)
        final_path=folder/'result.json'
        if final_path.exists():return read(final_path)
        if not (folder/'job_started.json').exists():
            if scheduler.counters()['processed_jobs']>=scheduler.max_items:raise RuntimeError('ACQUISITION_BUDGET_EXHAUSTED')
            immutable(folder/'job_started.json',dict(source_evidence_id=event['evidence_id'],source_kind=event['source_kind']))
        immutable(folder/'source_event.json',event)
        base=dict(domain='math',instructions=INSTRUCTIONS,source=validate_public_source(event['public_source']),L0_catalog=baseline_catalog)
        records=[];validation=None
        for index in range(scheduler.max_attempts):
            payload=dict(base)
            if records:payload['revision']=dict(previous_candidate=records[-1]['candidate'],feedback=records[-1]['public_feedback'])
            immutable(folder/f'attempt_{index}/request_payload.json',payload)
            response_path=folder/f'attempt_{index}/model_response.json'
            if response_path.exists():response=read(response_path)
            else:
                if getattr(scheduler.teacher,'transport',None):
                    scheduler.teacher.transport.context('acquire',job_id,'teacher');scheduler.teacher.transport.ordinal=index
                response=scheduler.teacher.request(payload,phase='train')
                immutable(response_path,response)
            if response.get('decision')=='decline':
                result=dict(status='DECLINED_NOT_PROGRAMMABLE_OR_ALREADY_AVAILABLE',source_kind=event['source_kind'],
                    reason=response.get('reason'),teacher_attempts=index+1,attempt_records=records,compiled_operations=[])
                immutable(final_path,result);return result
            try:validation=validator.validate(event,response,job_id,index)
            except (ValueError,SyntaxError,TypeError,KeyError) as exc:
                if str(exc).startswith(('SOURCE_VALIDATION_REPLAY_DRIFT','HOST_VALIDATION_PLAN_BINDING',
                        'REFERENCE_ARTIFACT_DRIFT','PARAMETER_REFERENCE_REPLAY_DRIFT','MATH_ACQUISITION_IDENTITY_DRIFT')):
                    raise  # Frozen/cached identity faults are global, never candidate feedback.
                validation=dict(passed=False,public_feedback=dict(delivery_or_contract_error=str(exc)[:1000]),execution_status='NOT_VALIDATED')
            try:previous=public_candidate(response)
            except ValueError:previous=dict(delivery='OVERSIZE',response_sha256=fingerprint(response))
            records.append(dict(candidate=previous,public_feedback=learning_feedback(validation['public_feedback'])))
            immutable(folder/f'attempt_{index}/validation.json',validation)
            if validation['passed'] or validation.get('no_revision'):break
        result=dict(status='NO_VALIDATED_ARTIFACT',source_kind=event['source_kind'],teacher_attempts=len(records),
            attempt_records=records,compiled_operations=[],private_feedback_projection='BINARY_ONLY; public parameter checks separate')
        result['response_kind']='MOCK_INTERFACE_ONLY' if scheduler.is_mock else 'LIVE_BUDGETED_TEACHER'
        if validation and validation['passed']:
            identity=validation['identity'];candidate=records[-1]['candidate'];entry=identity['entry_point']
            feedback=VerifierFeedback(benchmark='math',task_id=event['problem_id'],passed=True,
                summary='Real exported entry and model source adapter passed independent scalar scoring and host-justified parameter checks; receipt reference only.')
            origin='recovery_program_synthesis' if event['recovered_failure'] else 'teacher_new_math_operation'
            trace=ExecutionTrace(trace_id='math_acquisition_'+fingerprint([event['evidence_id'],identity])[:24],
                task_id=event['problem_id'],family='math',benchmark='math',query=candidate['operations'][entry]['purpose'],
                success=True,code_history=[candidate['code']],
                attempts=[AttemptRecord(attempt_index=0,stage=origin,candidate_code=candidate['code'],verifier_feedback=feedback)],
                verifier_feedback=[feedback],executable_dependencies={},validated_entry_point=entry,
                independent_source_ids=[event['source_lineage_id']],operation_contracts=candidate['operations'],
                episode_provenance=origin,task_pattern='explicit_'+fingerprint(candidate['operations'][entry])[:12])
            immutable(folder/'compiler_public_trace.json',trace.model_dump(mode='json'))
            try:
                cards=compile_verified_operations(trace,scheduler.primitive_store,max_operations=1)
            except (SyntaxError,TypeError,ValueError) as exc:
                # Ordinary compiler rejection is a local candidate result. Store
                # I/O faults and later source identity drift still stop the run.
                if str(exc).startswith('PRIMITIVE_'):raise
                result.update(status='CANDIDATE_COMPILE_FAILED',compiler_error=str(exc)[:1000])
                immutable(final_path,result);return result
            if not cards:
                result.update(status='CANDIDATE_COMPILE_FAILED',compiler_error='VERIFIED_EXPLICIT_ENTRY_NOT_COMPILED')
                immutable(final_path,result);return result
            card=cards[0]
            if card['source_sha256']!=identity['source_sha256']:raise ValueError('NEW_DRAFT_IDENTITY')
            # This study grants scoped draft execution; a second observed source
            # must not silently change its admission policy to global activation.
            stored=scheduler.primitive_store.get(card['primitive_id']);stored.status='draft'
            scheduler.primitive_store.upsert(stored);card=stored.model_dump(mode='json');cards=[card]
            catalog_row=dict(operation_id=card['primitive_id'],source_sha256=card['source_sha256'],
                contract_sha256=identity['contract_sha256'],contract=candidate['operations'][entry])
            if embedded_bytes(catalog_row)>CATALOG_ENTRY_CAP:raise ValueError('COMPILED_CATALOG_CAPACITY')
            reused=any(c['source_sha256']==identity['source_sha256'] for c in baseline_catalog)
            result.update(status='VALIDATED_RESTRICTED_DRAFT',artifact_origin='baseline_interface_revision' if reused else origin,compiled_operations=cards,
                validation_receipt=str(folder/f'attempt_{len(records)-1}/validation.json'),
                code_generation='baseline_module_reused' if reused else 'new_model_generated',revision_used=len(records)>1,native_success_learning=False)
        immutable(final_path,result);return result
