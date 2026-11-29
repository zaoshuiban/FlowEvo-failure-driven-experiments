"""Archive-only, zero-model posthoc normalization and original development validation."""
import argparse
from contextlib import contextmanager
import copy
import datetime as dt
import fcntl
import json
from pathlib import Path
import sys
from unittest.mock import patch

import prepare_nonattacking_delivery as original
import training_demand_learning as learning
import acquisition_feedback_checks as checks
import archive_bundle_adapter as adapter
from failure_evo.contracts import canonical, fingerprint
from failure_evo.deadline_transport import receipt_at
from failure_evo.math_acquisition import immutable
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import IsolatedCodeSandbox, PilotStop
from memory.primitive_store import PrimitiveStore

REPO=original.REPO
OLD=original.RUN
RUN=REPO/'runs/nonattacking_archive_validation_v1_20261126'
LIVE=RUN/'real_01'
OUT=REPO/'reports'/RUN.name
PHASE='POSTHOC_ARCHIVE_NORMALIZATION_AND_DEVELOPMENT_VALIDATION'
ORDER=(('IMPLEMENT',0),('REVISE',1))
JOB='board_job_1'
SOURCES={JOB:'omni-row-453'}
read,sha=original.read,original.sha
p=original.p  # Existing deterministic compiler permission helper; no paid entry.
catalog=original.catalog
REQUIRED_FIELDS=('code','decision','entry_point','operations','parent_operation_ids','reason',
                 'research_note','source_adapter_code','source_arguments','usage_guide')

def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines()] if Path(path).exists() else []

def prepare():
    if (RUN/'Input_Manifest.json').exists():return read(RUN/'Input_Manifest.json')
    original.verify()
    RUN.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    original_files={str(x):sha(x) for x in OLD.rglob('*') if x.is_file()}
    original_files.update({str(x):sha(x) for x in original.OUT.rglob('*') if x.is_file()})
    original_files.update(read(OLD/'Old_Protected_Identities.json'))
    immutable(RUN/'Old_Protected_Identities.json',original_files)
    copy_names=['Delivery_Schema.json','Effective_Validation_Policy.json','Allowed_Training_References.json',
                'Selected_Learning_Jobs.json','sources/board_job_1.json','Baseline/Cards.json',
                'private/Training_References.json','Execution_Config.json']
    for rel in copy_names:immutable(RUN/rel,read(OLD/rel))
    manifest=dict(assessment_phase=PHASE,original_run=OLD.name,inputs=[],candidate_order=list(ORDER),
                  original_selection_unchanged=True,new_model_requests=0,new_tasks=0,new_math_cases=0)
    for stage,index in ORDER:
        src=OLD/'real_01/jobs'/JOB/f'attempt_{index}'
        raw=read(src/'Full_Provider_Response.json')
        fields=read(src/'Provider_Delivery_Fields.json')
        assert fields['content']==raw['choices'][0]['message']['content']
        request_id=f'{OLD.name}/{JOB}/{stage.lower()}/1'
        wire=read(OLD/'real_01/channel/requests'/request_id/'request.json')
        complete=receipt_at(OLD/'real_01/channel/http'/fingerprint(request_id),request_id,fingerprint(wire))
        assert complete and complete[0]['http_status']==200 and json.loads(complete[1])==raw
        folder=RUN/'archives'/f'attempt_{index}'
        immutable(folder/'Original_Response.json',raw)
        immutable(folder/'Original_Checks.json',read(src/'Checks.json'))
        normalized=adapter.normalize_archived_response(raw,REQUIRED_FIELDS)
        immutable(folder/'Normalization.json',normalized)
        immutable(folder/'Original_Structure_Diagnostic.json',adapter.diagnose_bundle_structure(raw))
        if normalized['accepted']:
            candidate=normalized['candidate']
            immutable(folder/'Normalized_Candidate.json',candidate)
            # JSON serialization changes only the surrounding representation.
            # Parse the new artifact with the original strict parser/checker.
            provider=copy.deepcopy(raw)
            provider['choices'][0]['message']['content']=canonical(candidate)
            checked=checks.parse_delivery(provider)
            immutable(folder/'Checks.json',checked)
            assert checked['candidate']['code'].encode()==candidate['code'].encode()
            assert checked['candidate']['source_adapter_code'].encode()==candidate['source_adapter_code'].encode()
            immutable(folder/'Operations_Adaptation.json',dict(rule=checked['normalization'],
                before_sha256=fingerprint(candidate['operations']),after_sha256=fingerprint(checked['candidate']['operations']),
                outer_unwrap_separately_recorded=True))
            if checked['diagnostic_execution_allowed']:
                immutable(folder/'Host_Validation_Plan.json',binding_plan(checked))
        else:
            immutable(folder/'Checks.json',dict(parse=dict(status='REJECTED',error=normalized['audit']),
                candidate=None,diagnostic_execution_allowed=False,source_execution_allowed=False,
                identity=None,checks={k:dict(status='NOT_EVALUATED',reason='NORMALIZATION_REJECTED') for k in checks.CHECKS},
                normalization='NOT_EXECUTED',admission_status='NOT_EVALUATED',source_and_parameters='NOT_EXECUTED'))
        immutable(folder/'Future_Teacher_Prompt_Offline.json',dict(version=adapter.PROMPT_VERSION,
            source_request_sha256=fingerprint(wire),messages=adapter.top_level_teacher_messages(wire['messages']),
            sent=False,not_used_to_generate_either_archive=True))
        manifest['inputs'].append(dict(stage=stage,attempt=index,original_response_ref=str(src/'Full_Provider_Response.json'),
            original_response_file_sha256=sha(src/'Full_Provider_Response.json'),request_id=request_id,
            http_receipt_sha256=fingerprint(complete[0]),normalization_ref=str(folder/'Normalization.json'),accepted=normalized['accepted']))
    immutable(RUN/'Input_Manifest.json',manifest)
    return manifest

def binding_plan(checked):
    candidate,identity=checked['candidate'],checked['identity']
    names=identity['parameter_names']
    if names!=['height','width','pieces','leap_lengths']:
        raise ValueError('ARCHIVE_PARAMETER_REVIEW_REQUIRED_NO_GUESS')
    cases=read(RUN/'Effective_Validation_Policy.json')['cases'][JOB]
    job=read(RUN/'Selected_Learning_Jobs.json')[0]
    bound=[]
    for case in cases:
        arguments={name:copy.deepcopy(case['raw_conditions'][name]) for name in names}
        checks.check_arguments(arguments,candidate['operations'][identity['entry_point']],names)
        bound.append(dict(label=case['label'],arguments=arguments,expected=int(case['expected']),
                          independent_method=case['independent_method']))
    return dict(candidate_identity=identity,mode='FULL_ERROR',checks=bound,
        semantic_review=dict(source_model_valid=True,guide_contract_accurate=True,no_source_answer_bypass=True,
            resource_limits_reviewed=True,
            rationale='Read archived source and adapter: attack relation, components, subset recurrence and convolution are inside module. Adapter passes raw8,8,51,[5,6] once and formats return. Scope bounded8x8; worst-case exponential resource success is not presumed and must be checked under5s. Candidate validation_proposals are not independent references.'),
        error_coverage=dict(responsibility_inside_module=True,adapter_does_error_step=False,inputs_contain_solved_step=False,
            provenance='STATIC_SOURCE_REVIEW_ONLY; correctness determined by actual original checks'),
        raw_input_mapping_review=dict(representation_only=True,fields=names,
            rationale='Identity mapping of raw dimensions, count and leap magnitudes. All signs/swaps are constructed by module, as declared in contract. No attack graph, component sizes, bounds or solved counts are supplied.'),
        frozen_case_disposition=[dict(label=c['label'],status='READY_FOR_ORIGINAL_VALIDATOR') for c in cases],
        reference_provenance=job['reference_provenance'])

def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    prepare()
    acceptance=read(RUN/'Zero_Model_Acceptance.json')
    if acceptance.get('passed') is not True:raise ValueError('OFFLINE_ACCEPTANCE_REQUIRED')
    files={str(x.relative_to(RUN)):sha(x) for x in RUN.rglob('*') if x.is_file()}
    code_paths=['scripts/run_nonattacking_archive_validation.py','scripts/archive_bundle_adapter.py',
                'scripts/tests/test_nonattacking_archive_validation.py','scripts/acquisition_feedback_checks.py',
                'scripts/training_demand_learning.py','scripts/acquisition_loop_revision.py','scripts/run_error_step_acquisition.py',
                'FlowEvo/src/failure_evo/math_acquisition.py','FlowEvo/src/failure_evo/pilot_runtime.py',
                'FlowEvo/src/failure_evo/code_worker.py','FlowEvo/src/failure_evo/skill_runtime.py']
    plan=dict(run_id=RUN.name,assessment_phase=PHASE,files=files,sources={x:sha(REPO/x) for x in code_paths},
        candidates=list(ORDER),selection='FIRST_ALL_CHECKS_PASS_IN_GENERATION_ORDER_BOTH_ALWAYS_VALIDATE',
        source_task='omni-row-453',source_and_six_cases_unchanged=True,normalization_version=adapter.VERSION,
        model_requests=0,actor_requests=0,teacher_requests=0,max_workers=18,per_candidate_workers=9,
        sandbox_timeout_seconds=5,tool_time_reservation_seconds=15,wall_seconds=3600,
        worker=read(RUN/'Execution_Config.json')['worker'],future_evaluation=False,global_activation=False,
        authorization_basis='Explicit current user task authorizes zero-model archive validation and at most18 local Worker calls.')
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    return plan

def verify():
    plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for path,h in plan['files'].items():
        if sha(RUN/path)!=h:raise ValueError('FROZEN_INPUT_CHANGED:'+path)
    for path,h in plan['sources'].items():
        if sha(REPO/path)!=h:raise ValueError('FROZEN_CODE_CHANGED:'+path)
    for path,h in read(RUN/'Old_Protected_Identities.json').items():
        if sha(path)!=h:raise ValueError('OLD_ARCHIVE_CHANGED:'+path)
    return plan

class ArchiveValidationBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,name):return getattr(self.shared,name)
    def reserve_network(self,*args,**kwargs):raise PermissionError('MODEL_REQUESTS_DISABLED')
    def tool(self,**kwargs):
        rid=kwargs['request_id']
        parts=rid.split('/')
        if len(parts)<5 or parts[:3]!=['worker','acquire_validation',JOB] or parts[3] not in {'attempt_0','attempt_1'}:
            raise PilotStop('ARCHIVE_VALIDATION_ONLY')
        used=[x['payload'] for x in rows(self.shared.path) if x['kind']=='RESERVED' and x['payload']['kind']=='tool']
        if len(used)>=18 or sum(x['request_id'].split('/')[3]==parts[3] for x in used)>=9:
            raise PilotStop('ARCHIVE_WORKER_9_EACH_18_TOTAL')
        return self.shared.tool(**kwargs)

def account(plan):
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=0,max_tokens=0,max_tools=18,max_cost_microusd=0,token_rate_microusd_per_million=0,
        tool_cost_upper_microusd=0,max_tool_milliseconds=270000,tool_milliseconds_upper=15000,wall_seconds=3600)

def make_sandbox(plan,budget):
    return IsolatedCodeSandbox(image=plan['worker']['image'],budget=ArchiveValidationBudget(budget),
                               root=LIVE/'execution',timeout_seconds=5)

@contextmanager
def validation_scope():
    with patch.object(learning,'p',sys.modules[__name__]):yield

def run():
    plan=verify();LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        budget=account(plan);box=make_sandbox(plan,budget);box.root.mkdir(parents=True,exist_ok=True)
        refs=read(RUN/'private/Training_References.json')
        validator=learning.inherited.old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:refs[tid]['gold_answer'],root=box.root)
        store=PrimitiveStore(str(LIVE/'library/primitives.json'),str(LIVE/'library/modules'))
        results=[]
        for stage,index in ORDER:
            verify()
            archive=RUN/'archives'/f'attempt_{index}'
            folder=LIVE/'jobs'/JOB/f'attempt_{index}'
            checked=read(archive/'Checks.json')
            for name in ['Checks.json','Host_Validation_Plan.json']:
                if (archive/name).exists():immutable(folder/name,read(archive/name))
            print(canonical(dict(event='ARCHIVE_VALIDATION_STARTED',stage=stage,attempt=index,
                diagnostic_execution_allowed=checked['diagnostic_execution_allowed'])),flush=True)
            with validation_scope():value=learning.validate_delivery(JOB,index,checked,validator,store)
            result=dict(stage=stage,attempt=index,qualified=value['qualified'],validation_ref=str(folder/'Validation.json'),
                        identity=checked.get('identity'),source_verdict=value['source'].get('math_verdict','NOT_EXECUTED'))
            immutable(folder/'Stage_Result.json',result);results.append(result)
            print(canonical(dict(event='ARCHIVE_VALIDATION_FINISHED',**result,budget=budget.snapshot())),flush=True)
        selected=next((x for x in results if x['qualified']),None)
        if selected:
            validation=read(selected['validation_ref'])
            immutable(LIVE/'Selected_Draft_Manifest.json',dict(**selected,card=validation['card'],
                selection_rule=plan['selection'],assessment_phase=PHASE,global_activation=False,future_evaluation_permission=False))
        verify()
        completion=dict(status='COMPLETED',assessment_phase=PHASE,run_id=RUN.name,protocol_sha256=fingerprint(plan),
            results=results,selected=selected,qualified_count=sum(x['qualified'] for x in results),
            budget=budget.snapshot(),teacher_requests=0,actor_requests=0,other_model_requests=0,
            future_task_benefit='NOT_MEASURED',old_archives_unchanged=True)
        immutable(LIVE/'Completion.json',completion)
        return completion

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','freeze','verify','run'])
    args=parser.parse_args();print(canonical(globals()[args.command]()))
