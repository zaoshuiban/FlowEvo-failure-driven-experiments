"""Thin run-local acquisition adapter; shared compiler/Worker remain unchanged."""
import ast
import copy
import json
from pathlib import Path
import prepare_multimechanism_natural as p
import archived_math_contract_normalizer as normalizer
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import (INSTRUCTIONS as OLD_INSTRUCTIONS,MathSourceValidator,
    immutable,validate_public_source,MAX_CANDIDATE_PUBLIC_BYTES,LEARNING_FEEDBACK_CAP,HostValidationReviewRequired)
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.pilot_runtime import PilotTeacher,PilotTransport,IsolatedCodeSandbox,PilotStop
from failure_evo.teacher_acquisition import AcquisitionScheduler
from failure_evo.skill_runtime import bundle_from_cards
from memory.primitive_store import PrimitiveStore

INSTRUCTIONS=OLD_INSTRUCTIONS+(
    ' This run targets the recorded recurring training operation. Choose the algorithm yourself; '
    'do not specialize on a task ID or a source answer. Use operations={entry_point: contract}; '
    'a deterministic lossless wrapper may accept an unambiguous flat contract, never repair Python. '
    'Also provide usage_guide with exactly applicability, parameter_meanings, training_example, postprocessing. '
    'applicability must equal contract.preconditions; parameter_meanings must equal contract.parameters. '
    'training_example must contain exactly problem_id, mapping, arguments: use the given training_task_id, '
    'a concise 20..320 character natural-problem-to-parameters explanation, and source_arguments verbatim. '
    'Include that exact mapping sentence in contract.purpose so future Actors see a genuine training example. '
    'postprocessing must be a nonempty short explanation of what the Actor must still do with the return; '
    'include that exact text in contract.output. The catalog still uses the existing contract fields only, '
    'and its entry must still fit 2048 escaped wire bytes. Extra guide metadata stays outside the catalog. '
    'Keep all public candidate fields including usage_guide within 24576 escaped wire bytes. '
    'An unsupported length relation must not refer to an integer; omit length_relations and validate dimensions '
    'inside your code if the existing schema cannot express them. This is an interface rule, not an algorithm. '
    'No future task, reference solution, source gold answer, private audit or scorer is supplied.')
SYSTEM=('Return JSON with complete Python code and operations contracts keyed by helper name. '
        'Solve only the public training task. For natural reusable operations provide purpose, parameters/types, '
        'preconditions, output, side_effects, failure. No external access. When a frozen operation is supplied, '
        'import its stable name, use its returned result, and never redefine or modify it.')
PUBLIC_KEYS={'decision','reason','code','entry_point','operations','source_arguments','source_adapter_code',
             'validation_proposals','parent_operation_ids','usage_guide'}


def jobs():return p.read(p.RUN/'Selected_Learning_Jobs.json')


def learning_payload(payload,job):
    body=copy.deepcopy(payload);validate_public_source(body['source'])
    body['instructions']=INSTRUCTIONS
    body['training_task_id']=job['source_task_id']
    body['operation_request']={k:job[k] for k in ('mechanism_id','operation','input_output','scope','gap')}
    # Ranking audit and its private reference reasoning are not projected.
    allowed={'domain','instructions','source','L0_catalog','revision','training_task_id','operation_request'}
    if set(body)-allowed:raise ValueError('NONPUBLIC_LEARNING_PAYLOAD')
    return body


def capacity_preview():
    rows=[]
    for job in jobs():
        event=p.read(p.RUN/'learning_sources'/f'{job["job_id"]}.json')
        base=learning_payload(dict(domain='math',instructions='',source=event['public_source'],
            L0_catalog=p.prior.catalog(p.base()),revision=dict(previous_candidate={},feedback={})),job)
        wire=dict(model='deepseek-v4-pro',messages=[dict(role='system',content=SYSTEM),dict(role='user',content=canonical(base))],
            max_tokens=12288,thinking={'type':'disabled'},temperature=0,stream=False,response_format={'type':'json_object'})
        upper=len(canonical(wire).encode())+256+MAX_CANDIDATE_PUBLIC_BYTES+LEARNING_FEEDBACK_CAP-4
        if upper>65536:raise ValueError('LEARNING_REVISION_CAPACITY:'+job['job_id'])
        rows.append(dict(job_id=job['job_id'],revision_input_proxy_upper=upper))
        immutable(p.RUN/'First_Learning_Request_Previews'/f'{job["job_id"]}.json',
            dict(base_input=learning_payload(dict(domain='math',instructions='',source=event['public_source'],
                L0_catalog=p.prior.catalog(p.base())),job),endpoint='https://api.deepseek.com/chat/completions',
                model='deepseek-v4-pro',max_output_tokens=12288))
    return dict(rows=rows,input_proxy_limit=65536,output_tokens=12288,
        metric='Final serialized wire UTF8 bytes +256, not provider tokenization',
        source_records='Exact frozen bounded training records, no private originals or gold',
        candidate_plus_guide_wire_cap=MAX_CANDIDATE_PUBLIC_BYTES,feedback_cap=LEARNING_FEEDBACK_CAP)


class LearningTeacher(PilotTeacher):
    def request(self,payload,*,phase):
        if phase!='train':raise PermissionError('LEARNING_TRAIN_ONLY')
        job=next(j for j in jobs() if j['job_id']==self.transport.job)
        index=self.transport.ordinal
        body=learning_payload(payload,job)
        if 'revision' in body:
            previous=p.LIVE/'learning_jobs'/job['job_id']/f'attempt_{index-1}'/'Normalized_Candidate.json'
            if previous.exists() and p.read(previous).get('usage_guide'):
                body['revision']['previous_candidate']['usage_guide']=p.read(previous)['usage_guide']
            if embedded_bytes(body['revision']['previous_candidate'])>MAX_CANDIDATE_PUBLIC_BYTES:
                raise ValueError('REVISION_CANDIDATE_CAP')
        folder=p.LIVE/'learning_jobs'/job['job_id']/f'attempt_{index}'
        immutable(folder/'Actual_Public_Learning_Payload.json',body)
        raw=self.transport.request([dict(role='system',content=SYSTEM),dict(role='user',content=canonical(body))],json_output=True)
        immutable(folder/'Full_Provider_Response.json',raw)
        try:
            if len(raw['choices'])!=1 or raw['choices'][0].get('finish_reason')!='stop':
                raise normalizer.NormalizationError('INCOMPLETE_PROVIDER_DELIVERY')
            candidate=normalizer.strict_json(raw['choices'][0]['message']['content'])
            if not isinstance(candidate,dict):raise ValueError('CANDIDATE_OBJECT_REQUIRED')
            if candidate.get('decision')=='decline':return candidate
            if embedded_bytes({k:v for k,v in candidate.items() if k in PUBLIC_KEYS})>MAX_CANDIDATE_PUBLIC_BYTES:
                raise ValueError('CANDIDATE_AND_GUIDE_CAP')
            normalized,receipt=normalizer.normalize(candidate)
            assert normalizer.normalize(normalized)[0]==normalized
            immutable(folder/'Original_Candidate.json',candidate)
            immutable(folder/'Normalization_Receipt.json',dict(receipt,
                normalizer_version=normalizer.VERSION,normalizer_sha256=p.sha(Path(normalizer.__file__))))
            immutable(folder/'Normalized_Candidate.json',normalized)
            return normalized
        except (ValueError,KeyError,TypeError) as exc:
            immutable(folder/'Delivery_Rejection.json',dict(reason=str(exc),execution='NOT_EXECUTED',raw_sha256=fingerprint(raw)))
            return dict(code='',delivery='REJECTED_INCOMPLETE_OR_AMBIGUOUS',reason=str(exc))


def validate_guide(candidate,task_id):
    guide=candidate.get('usage_guide');entry=candidate.get('entry_point')
    if not isinstance(guide,dict) or set(guide)!={'applicability','parameter_meanings','training_example','postprocessing'}:
        raise ValueError('MODEL_GENERATED_USAGE_GUIDE_REQUIRED')
    contract=candidate['operations'][entry];example=guide['training_example']
    if not isinstance(example,dict) or set(example)!={'problem_id','mapping','arguments'}:
        raise ValueError('TRAINING_MAPPING_EXAMPLE_REQUIRED')
    if (example['problem_id']!=task_id or example['arguments']!=candidate['source_arguments']
            or not isinstance(example['mapping'],str) or not 20<=len(example['mapping'])<=320
            or example['mapping'] not in contract['purpose']):
        raise ValueError('DISPLAYED_TRAINING_MAPPING_MUST_MATCH_SOURCE')
    if guide['applicability']!=contract['preconditions'] or guide['parameter_meanings']!=contract['parameters']:
        raise ValueError('GUIDE_CONTRACT_CONFLICT')
    if (not isinstance(guide['postprocessing'],str) or not 5<=len(guide['postprocessing'])<=240
            or guide['postprocessing'] not in contract['output']):
        raise ValueError('RETURN_POSTPROCESSING_NOT_DISPLAYED')
    return guide


class LearningValidator(MathSourceValidator):
    def validate(self,event,response,job,attempt):
        try:validate_guide(response,event['problem_id'])
        except (ValueError,KeyError,TypeError) as exc:
            return dict(passed=False,execution_status='NOT_EXECUTED',public_feedback=dict(usage_guide_error=str(exc)))
        folder=self.root/job/f'attempt_{attempt}'
        immutable(folder/'Mechanism_Review_Required.json',dict(
            expected_mechanism=next(j['mechanism_id'] for j in jobs() if j['job_id']==job),
            add_to_host_validation_plan='mechanism_review',
            required_fields=['mechanism_id','code_and_contract_reviewed','actual_computation',
                             'matches_requested_operation','already_callable_in_L0','distinct_from_other_new_operations'],
            rule='Review actual input/output responsibility, not function name or different source parameters. No future materials.'))
        plan_path=folder/'Host_Validation_Plan.json'
        if plan_path.exists():
            plan=p.read(plan_path);review=plan.get('mechanism_review',{})
            expected=next(j['mechanism_id'] for j in jobs() if j['job_id']==job)
            if plan.get('decision')!='reject' and not (
                    review.get('mechanism_id')==expected and review.get('code_and_contract_reviewed') is True
                    and review.get('matches_requested_operation') is True and review.get('actual_computation')
                    and review.get('already_callable_in_L0') is False
                    and review.get('distinct_from_other_new_operations') is True):
                raise HostValidationReviewRequired(str(plan_path))
        return super().validate(event,response,job,attempt)


class StageBudget:
    """Additional nontransferable Worker limits over the unchanged durable ledger."""
    def __init__(self,budget,stage,limit):self.shared=budget;self.stage=stage;self.limit=limit
    def __getattr__(self,name):return getattr(self.shared,name)
    def tool(self,**kwargs):
        rows=p.read_records(self.shared.path) if hasattr(p,'read_records') else [
            json.loads(l) for l in self.shared.path.read_text().splitlines()]
        requests=[r['payload'] for r in rows if r['kind']=='RESERVED' and r['payload']['kind']=='tool']
        mine=[r for r in requests if ('worker/acquire_validation/' in r['request_id'])==(self.stage=='acquisition')]
        if len(mine)>=self.limit:raise RuntimeError('NONTRANSFERABLE_STAGE_WORKER_CAP')
        if self.stage=='acquisition':
            matches=[j['job_id'] for j in jobs() if '/'+j['job_id']+'/' in kwargs.get('request_id','')]
            if matches and sum('/'+matches[0]+'/' in r['request_id'] for r in mine)>=30:
                raise RuntimeError('PER_JOB_WORKER_CAP')
        return self.shared.tool(**kwargs)


def compiled_probe(job,result,validator):
    folder=p.LIVE/'learning_jobs'/job['job_id'];path=folder/'Compiled_Call.json'
    if path.exists():return p.read(path)
    card=result['compiled_operations'][0]
    validation=p.read(result['validation_receipt'])
    checks=validation['parameter_checks']
    case=next(r['case'] for r in checks if r.get('executed') and r['passed'] and 'expected' in r['case'])
    grant=p.prior.permission([card],[job['source_task_id']],1,'training_support',p.RUN.name)
    bundle=bundle_from_cards([card],development_permission=grant,run_id=p.RUN.name,task_id=job['source_task_id'])
    name=next(iter(bundle['entries']));identity=validation['identity']
    args=[case['arguments'][n] for n in identity['parameter_names']]
    code='from flowevo_skills import '+name+'\nimport json\nprint(json.dumps({"value": '+name+'(*'+repr(args)+')}))\n'
    raw=validator.execute(code,bundle,job['job_id'],'compiled_probe')
    try:passed=raw['passed'] and normalizer.strict_json(raw['stdout'])=={'value':case['expected']}
    except (ValueError,TypeError):passed=False
    record=dict(passed=bool(passed),card_sha256=fingerprint(card),source_sha256=card['source_sha256'],
        contract_sha256=identity['contract_sha256'],case=case,execution=raw,permission=grant,
        meaning='Real call through compiled library binding; not a future task.')
    immutable(path,record);return record


def acquire(plan,budget,health):
    transport=PilotTransport(p.transport_config(plan),p.LIVE/'learning_channel',budget,authorized=True)
    teacher=LearningTeacher(transport)
    limited=StageBudget(budget,'acquisition',plan['budget']['acquisition_worker_cap_remaining'])
    sandbox=IsolatedCodeSandbox(image=plan['worker']['image'],budget=limited,root=p.LIVE/'learning_execution',
        timeout_seconds=5,absolute_deadline=plan['budget']['absolute_deadline_utc'])
    sandbox.root.mkdir(parents=True,exist_ok=True)
    scheduler=AcquisitionScheduler(root=p.LIVE/'learning_jobs',teacher=teacher,registry=None,
        primitive_store=PrimitiveStore(str(p.LIVE/'learned_library/primitives.json'),str(p.LIVE/'learned_library/modules')),
        sandbox=sandbox,phase='train',max_items=len(jobs()),max_attempts=2,max_operations=1,
        selected_problem_ids=[j['source_task_id'] for j in jobs()])
    validator=LearningValidator(sandbox=sandbox,root=scheduler.root,
        private_reference=lambda tid:p.read(p.prior.RUN/'private/Train_Scoring.json')[tid]['gold_answer'])
    results=[];qualified=[]
    for job in jobs():
        health()
        event=p.read(p.RUN/'learning_sources'/f'{job["job_id"]}.json')
        if fingerprint(event)!=job['source_event_sha256']:raise ValueError('TRAINING_EVENT_DRIFT')
        try:
            result=scheduler.on_math_task_end(event,validator=validator,baseline_catalog=p.prior.catalog(p.base()),job_id=job['job_id'])
        except PilotStop as exc:
            if str(exc) not in {'DefinitelyNotSent','INPUT_BOUND_NO_TRUNCATION'} or budget.blocking_requests():raise
            result=dict(status='LOCAL_LEARNING_NOT_SENT',reason=str(exc),compiled_operations=[],no_free_retry=True)
            immutable(scheduler.root/job['job_id']/'result.json',result)
        result=dict(result,job_id=job['job_id'],mechanism_id=job['mechanism_id'])
        if result.get('compiled_operations'):
            probe=compiled_probe(job,result,validator);result['compiled_call_passed']=probe['passed']
            if probe['passed']:
                attempt=result['teacher_attempts']-1
                candidate=p.read(scheduler.root/job['job_id']/f'attempt_{attempt}'/'Normalized_Candidate.json')
                guide=validate_guide(candidate,job['source_task_id'])
                qualified.append(dict(job_id=job['job_id'],mechanism_id=job['mechanism_id'],
                    card=result['compiled_operations'][0],usage_guide=guide,
                    guide_sha256=fingerprint(guide),candidate_ref=str(scheduler.root/job['job_id']/f'attempt_{attempt}'/'Normalized_Candidate.json'),
                    source_validation=result['validation_receipt'],compiled_probe_ref=str(scheduler.root/job['job_id']/'Compiled_Call.json')))
        results.append(result)
    immutable(p.LIVE/'Learning_Results.json',results)
    immutable(p.LIVE/'Qualified_Artifacts.json',qualified)
    return qualified
