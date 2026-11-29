"""Resource-policy-only admission of two unchanged archived programs; no model entry."""
import argparse
from contextlib import contextmanager
import fcntl
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import run_nonattacking_archive_validation as prior
import acquisition_loop_revision as validation
import training_demand_runtime as actor_protocol
from catalog_resource_policy import CatalogResourcePolicy
from code_math.no_gold import PublicMathTask
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.pilot_runtime import IsolatedCodeSandbox, PilotStop
from failure_evo.skill_runtime import logger_identity
from memory.primitive_store import PrimitiveStore

REPO=prior.REPO
OLD=prior.RUN
RUN=REPO/'runs/nonattacking_admission_v2_20261127'
LIVE=RUN/'real_01'
OUT=REPO/'reports'/RUN.name
ORDER=prior.ORDER
JOB=prior.JOB
read,sha=prior.read,prior.sha
PHASE='POSTHOC_CATALOG_RESOURCE_ADMISSION'

def rows(path):return prior.rows(path)
def resource_policy():return CatalogResourcePolicy(read(RUN/'Resource_Config.json'))
def fixture_task():
    event=read(RUN/'sources/board_job_1.json')
    return PublicMathTask(event['problem_id'],event['public_source']['problem'])

def verify_reused_evidence(index):
    if index not in (0,1):raise ValueError('FIXED_ARCHIVE_ONLY')
    oldplan=prior.verify()
    archive=OLD/'archives'/f'attempt_{index}'
    folder=prior.LIVE/'jobs'/JOB/f'attempt_{index}'
    checked=read(archive/'Checks.json');identity=checked['identity']
    candidate=read(archive/'Normalized_Candidate.json')
    value=read(folder/'Validation.json');source=value['source']
    host=read(archive/'Host_Validation_Plan.json')
    policy=read(OLD/'Effective_Validation_Policy.json')['cases'][JOB]
    assert checked['candidate']==candidate and source['source_identity']==identity
    assert identity['source_sha256']==prior.checks.sha(candidate['code'])
    assert identity['adapter_sha256']==prior.checks.sha(candidate['source_adapter_code'])
    assert host['candidate_identity']==identity and host['mode']=='FULL_ERROR'
    assert source['passed'] and source['math_verdict']=='PASS' and source['source_argument_mapping_verified']
    assert oldplan['sandbox_timeout_seconds']==5
    refs={str(x):sha(x) for x in [folder/'Validation.json',folder/'source.json',archive/'Checks.json',
         archive/'Normalized_Candidate.json',archive/'Normalization.json',archive/'Host_Validation_Plan.json',
         OLD/'Effective_Validation_Policy.json',OLD/'private/Training_References.json',OLD/'Freeze.json']}
    for ref in host['reference_provenance']:
        assert sha(ref['path'])==ref['sha256'];refs[ref['path']]=ref['sha256']
    numerical=value['parameter_checks']
    assert len(numerical)==6 and [x['case']['label'] for x in numerical]==[x['label'] for x in policy]
    records=[('source',source['execution'],folder/'source.json')]
    for item,case in zip(numerical,policy):
        assert item['candidate_identity']==identity and item['executed'] and item['passed']
        assert item['case']['arguments']=={name:case['raw_conditions'][name] for name in identity['parameter_names']}
        assert item['case']['expected']==int(case['expected']) and item['output']=={'returned':int(case['expected'])}
        receipt=folder/'parameters'/(case['label']+'.json')
        assert read(receipt)==item
        records.append((case['label'],item['execution'],receipt))
    proof=[]
    for label,execution,receipt in records:
        base=prior.LIVE/'execution/executions/acquire_validation'/JOB/f'attempt_{index}'/label/'1'
        inp=read(base/'input.json');stored=read(base/'result.json')
        assert stored==execution and execution['status']=='OK' and execution['passed']
        assert execution['identity']==fingerprint(dict(code=inp['code'],bundle=inp['bundle'],
            image=oldplan['worker']['image'],logger_identity=logger_identity()))
        modules=inp['bundle']['modules'];entries=inp['bundle']['entries']
        assert len(modules)==1 and next(iter(modules.values()))==dict(source=candidate['code'],sha256=identity['source_sha256'])
        assert entries['learned_op']['entry']==identity['entry_point'] and entries['learned_op']['sha256']==identity['source_sha256']
        assert not entries['learned_op'].get('ablate_return')
        assert len([x for x in execution['skill_events'] if x['event']=='returned' and x['sha256']==identity['source_sha256']])==1
        for path in [receipt,base/'input.json',base/'result.json']:refs[str(path)]=sha(path)
        proof.append(dict(label=label,status='VERIFIED_IN_PRIOR_RUN_NOT_REEXECUTED',receipt_ref=str(receipt),
            receipt_sha256=sha(receipt),worker_result_ref=str(base/'result.json'),worker_result_sha256=sha(base/'result.json'),
            execution_identity=execution['identity'],new_request_id=None,new_execution=False))
    return dict(index=index,candidate=candidate,identity=identity,source=source,parameter_rows=numerical,
        proof=proof,references=refs,worker=oldplan['worker'],sandbox_timeout_seconds=5,
        reuse_allowed=True,same_run_required_by_compiler=False,
        rationale='Original compile_probe accepts validated parameter rows and does not demand same-Run source receipts; unchanged numeric evidence remains at original IDs.')

def prepare():
    if (RUN/'Input_Manifest.json').exists():return read(RUN/'Input_Manifest.json')
    prior.verify();RUN.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    protected=read(OLD/'Old_Protected_Identities.json')
    protected.update({str(x):sha(x) for root in (OLD,prior.OUT) for x in root.rglob('*') if x.is_file()})
    immutable(RUN/'Old_Protected_Identities.json',protected)
    policy=CatalogResourcePolicy(dict(catalog_entry_wire_cap=4096))
    immutable(RUN/'Resource_Config.json',policy.config)
    for rel in ('sources/board_job_1.json','private/Training_References.json','Baseline/Cards.json','Effective_Validation_Policy.json'):
        immutable(RUN/rel,read(OLD/rel))
    items=[];preview_cards=[]
    for stage,index in ORDER:
        reused=verify_reused_evidence(index);candidate=reused['candidate'];identity=reused['identity']
        folder=RUN/'candidates'/f'attempt_{index}'
        immutable(folder/'Candidate.json',candidate)
        # These are new check results under the explicit resource policy, not a copied old Validation with qualified changed.
        checked=policy.inspect_candidate(candidate)
        assert checked['identity']==identity and checked['candidate']==candidate
        immutable(folder/'Checks.json',checked)
        immutable(folder/'Reused_Numerical_Evidence.json',{k:v for k,v in reused.items() if k not in {'candidate','source','parameter_rows'}})
        entry=policy.project_candidate(candidate,identity)
        capacity=policy.check_entry(entry,layer='actual_operation_id')
        immutable(folder/'Projected_Entry_Capacity.json',capacity)
        if not capacity['passed'] or checked['checks']['actor_catalog']['status']!='PASS':raise ValueError('NEW_CAPACITY_REJECTED')
        card=dict(primitive_id=entry['operation_id'],source_sha256=identity['source_sha256'],helper_name=identity['entry_point'],
                  operation_contracts=candidate['operations'])
        preview_cards.append(card)
        with actor_protocol.scope():preview=policy.capacity_preview(fixture_task(),read(RUN/'Baseline/Cards.json')+[card])
        immutable(folder/'Precompile_Request_Preview.json',dict(preview=preview,sent=False,
            source='EXPOSED_SOURCE_FIXTURE',candidate_projection_only=True,policy_config=policy.config))
        items.append(dict(stage=stage,index=index,candidate_identity=identity,original_candidate_ref=str(OLD/'archives'/f'attempt_{index}'/'Normalized_Candidate.json'),
            original_candidate_sha256=sha(OLD/'archives'/f'attempt_{index}'/'Normalized_Candidate.json'),reused_evidence_ref=str(folder/'Reused_Numerical_Evidence.json')))
    with actor_protocol.scope():combined=policy.capacity_preview(fixture_task(),read(RUN/'Baseline/Cards.json')+preview_cards)
    immutable(RUN/'Combined_Request_Preview.json',dict(preview=combined,sent=False,role='CAPACITY_ONLY_NOT_EVALUATION',policy_config=policy.config))
    manifest=dict(run_id=RUN.name,phase=PHASE,candidates=items,original_numeric_run=OLD.name,
        no_source_adapter_contract_or_algorithm_change=True,numerical_receipts_reused=14,
        expected_new_workers=4,hard_worker_limit=18,fallback_replay_activated=False,
        fallback_reason='No compiler requirement for same-Run numerical receipts; original checks will not be re-dispatched.',
        new_models=0,future_evaluation=False,selection='FIRST_QUALIFIED_IN_ORIGINAL_ORDER_VALIDATE_BOTH')
    immutable(RUN/'Input_Manifest.json',manifest)
    return manifest

def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    prepare();assert read(RUN/'Zero_Model_Acceptance.json')['passed']
    source_paths=['scripts/run_nonattacking_admission.py','scripts/catalog_resource_policy.py','scripts/tests/test_nonattacking_admission.py',
        'scripts/acquisition_feedback_checks.py','scripts/acquisition_loop_revision.py','scripts/training_demand_runtime.py',
        'FlowEvo/src/failure_evo/math_acquisition.py','FlowEvo/src/failure_evo/artifact_import.py','FlowEvo/src/failure_evo/skill_runtime.py',
        'FlowEvo/src/failure_evo/pilot_runtime.py','FlowEvo/src/failure_evo/code_worker.py','FlowEvo/src/failure_evo/math_bounded_protocol.py',
        'FlowEvo/src/failure_evo/math_actor_tools.py']
    plan=dict(run_id=RUN.name,phase=PHASE,resource_config=resource_policy().config,
        files={str(x.relative_to(RUN)):sha(x) for x in RUN.rglob('*') if x.is_file()},
        sources={x:sha(REPO/x) for x in source_paths},worker=prior.verify()['worker'],
        expected_new_workers=4,hard_worker_cap=18,normal_validation_workers_per_candidate=2,
        fallback_replay_activated=False,sandbox_timeout_seconds=5,tool_reservation_seconds=15,
        model_requests=0,actor_requests=0,wall_seconds=3600,
        selection='FIRST_QUALIFIED_IN_ORIGINAL_ORDER_VALIDATE_BOTH',global_activation=False,future_evaluation=False,
        authorization='Explicit user request authorizes zero-model local admission checks and new4096 policy; no paid-model scope.')
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    return plan

def verify():
    plan=read(RUN/'Freeze.json');assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for rel,h in plan['files'].items():
        if sha(RUN/rel)!=h:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    for rel,h in plan['sources'].items():
        if sha(REPO/rel)!=h:raise ValueError('FROZEN_RUNTIME_DRIFT:'+rel)
    for path,h in read(RUN/'Old_Protected_Identities.json').items():
        if sha(path)!=h:raise ValueError('OLD_ARCHIVE_DRIFT:'+path)
    for _,index in ORDER:verify_reused_evidence(index)
    return plan

class AdmissionBudget:
    def __init__(self,shared):self.shared=shared
    def __getattr__(self,k):return getattr(self.shared,k)
    def reserve_network(self,*args,**kwargs):raise PermissionError('MODELS_DISABLED')
    def tool(self,**kwargs):
        parts=kwargs['request_id'].split('/')
        if (len(parts)!=6 or parts[:3]!=['worker','acquire_validation',JOB] or parts[3] not in {'attempt_0','attempt_1'}
                or parts[4] not in {'source_return_none','compiled_probe'} or parts[5]!='1'):
            raise PilotStop('ONLY_FROZEN_REMAINING_CHECKS')
        used=[x['payload'] for x in rows(self.shared.path) if x['kind']=='RESERVED' and x['payload']['kind']=='tool']
        if len(used)>=4 or sum(x['request_id'].split('/')[3]==parts[3] for x in used)>=2:
            raise PilotStop('FOUR_NORMAL_CHECKS_NO_AUTOMATIC_FALLBACK')
        return self.shared.tool(**kwargs)

def account(plan):
    return PersistentBudget(LIVE/'budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),max_calls=0,max_tokens=0,
        max_tools=18,max_cost_microusd=0,token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,
        max_tool_milliseconds=270000,tool_milliseconds_upper=15000,wall_seconds=3600)

def make_sandbox(plan,budget):
    return IsolatedCodeSandbox(image=plan['worker']['image'],budget=AdmissionBudget(budget),root=LIVE/'execution',timeout_seconds=5)

def strict_ablation_pass(receipt,identity,execution_input):
    raw=receipt.get('execution',{});events=raw.get('skill_events',[])
    started=[x for x in events if x.get('event')=='started' and x.get('sha256')==identity['source_sha256']]
    returned=[x for x in events if x.get('event')=='returned' and x.get('sha256')==identity['source_sha256']]
    entry=execution_input.get('bundle',{}).get('entries',{}).get('learned_op',{})
    module=execution_input.get('bundle',{}).get('modules',{}).get(entry.get('module'),{})
    try:output=json.loads(raw.get('stdout',''))
    except (ValueError,TypeError):output=None
    conditions=dict(worker_completed_normally=raw.get('status')=='OK' and raw.get('passed') is True and raw.get('returncode')==0 and not raw.get('timeout'),
        source_identity_matches=receipt.get('source_identity')==identity,
        specified_entry_called_once=len(started)==1 and len(returned)==1,
        no_operation_error=not any(x.get('event')=='error' for x in events),
        source_argument_mapping_verified=receipt.get('source_argument_mapping_verified') is True,
        ablation_enabled=entry.get('ablate_return') is True and receipt.get('ablation') is True,
        entry_identity_matches=entry.get('entry')==identity['entry_point'] and entry.get('sha256')==identity['source_sha256'],
        actual_module_identity_matches=isinstance(module.get('source'),str) and prior.checks.sha(module['source'])==identity['source_sha256'] and module.get('sha256')==identity['source_sha256'],
        logged_entry_and_ablation_match=len(started)==1 and len(returned)==1 and all(x.get('entry')==identity['entry_point'] and x.get('ablate_return') is True for x in started+returned),
        underlying_program_returned_reference=bool(returned) and returned[0].get('result_preview')=='68',
        adapter_observed_none=output=={'answer':'None'},
        correct_source_answer_lost=receipt.get('math_verdict')!='PASS' and receipt.get('source_answer') is None)
    return dict(passed=all(conditions.values()),conditions=conditions,
        reason='Actual operation returned; frozen wrapper substituted None; adapter could not submit a valid source answer.' if all(conditions.values()) else 'Ablation not established; infrastructure/permission/error alone is insufficient.',
        raw_receipt_verdict=receipt.get('math_verdict'))

def choose_first(results):return next((x for x in results if x['qualified']),None)

@contextmanager
def compile_scope():
    namespace=SimpleNamespace(RUN=RUN,LIVE=LIVE,SOURCES={JOB:'omni-row-453'},read=read,sha=sha,
                              parent=SimpleNamespace(prior=prior.p.prior))
    with patch.object(validation,'p',namespace):yield

def run():
    plan=verify();LIVE.mkdir(parents=True,exist_ok=True)
    with (LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (LIVE/'Completion.json').exists():return read(LIVE/'Completion.json')
        budget=account(plan);box=make_sandbox(plan,budget);box.root.mkdir(parents=True,exist_ok=True)
        references=read(RUN/'private/Training_References.json')
        validator=validation.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:references[tid]['gold_answer'],root=box.root)
        store=PrimitiveStore(str(LIVE/'library/primitives.json'),str(LIVE/'library/modules'))
        policy=resource_policy();results=[]
        for stage,index in ORDER:
            reused=verify_reused_evidence(index);candidate=reused['candidate'];identity=reused['identity']
            folder=LIVE/'jobs'/JOB/f'attempt_{index}';folder.mkdir(parents=True,exist_ok=True)
            result_path=folder/'Admission_Result.json'
            if result_path.exists():results.append(read(result_path));continue
            checked=policy.inspect_candidate(candidate)
            if not checked['source_execution_allowed'] or checked['checks']['actor_catalog']['status']!='PASS':raise ValueError('ADMISSION_PREFLIGHT_DRIFT')
            print(canonical(dict(stage=stage,event='ADMISSION_STARTED',reused_numeric_checks=7)),flush=True)
            event=read(RUN/'sources/board_job_1.json')
            ablation=validator.source(event,candidate,identity,JOB,folder,ablate=True)
            ablation_input_path=LIVE/'execution/executions/acquire_validation'/JOB/f'attempt_{index}'/'source_return_none/1/input.json'
            dependency=strict_ablation_pass(ablation,identity,read(ablation_input_path))
            immutable(folder/'Return_Dependency_Assessment.json',dict(**dependency,receipt_ref=str(folder/'source_return_none.json'),
                receipt_sha256=sha(folder/'source_return_none.json'),execution_input_ref=str(ablation_input_path),
                execution_input_sha256=sha(ablation_input_path)))
            compiled=None;catalog_receipt=None;runtime_receipt=None;preview=None
            if dependency['passed']:
                with compile_scope():compiled=validation.compile_probe(JOB,index,candidate,identity,reused['parameter_rows'],validator,store)
                if compiled.get('passed'):
                    card=compiled['card'];catalog_receipt=policy.check_compiled(card,identity)
                    raw=compiled['execution']
                    assert raw['status']=='OK' and raw['passed'] and len([e for e in raw['skill_events'] if e['event']=='returned' and e['sha256']==identity['source_sha256']])==1
                    assert Path(card['code_path']).read_bytes()==candidate['code'].encode()
                    # Registration uses the real permission/bundle checks; no Actor or extra tool invocation.
                    runtime=policy.register_runtime([card],permission=compiled['permission'],run_id=RUN.name,task_id=event['problem_id'],
                        backend=None,journal=folder/'Registered_Runtime.jsonl',budget=budget)
                    runtime_receipt=dict(catalog=runtime.catalog,policy_config=policy.config,permission_sha256=fingerprint(compiled['permission']),
                        registered=True,additional_worker_calls=0,actor_requests=0)
                    with actor_protocol.scope():preview=policy.capacity_preview(fixture_task(),read(RUN/'Baseline/Cards.json')+[card])
            qualified=bool(dependency['passed'] and compiled and compiled.get('passed') and catalog_receipt and catalog_receipt['passed'] and runtime_receipt and preview)
            result=dict(stage=stage,index=index,identity=identity,qualified=qualified,
                reused_numerical_evidence_ref=str(RUN/'candidates'/f'attempt_{index}'/'Reused_Numerical_Evidence.json'),
                reused_numerical_checks=7,numerical_checks_reexecuted=0,source_and_six_status='VERIFIED_IN_PRIOR_RUN_NOT_REEXECUTED',
                new_return_dependency=dependency,new_compiled_call=compiled,
                compiled_catalog=catalog_receipt,registered_runtime=runtime_receipt,full_request_preview=preview,
                catalog_entry_wire_cap=policy.config['catalog_entry_wire_cap'],no_model_requests=True,
                origin='Archived model generation, posthoc lossless wrapper adaptation, resource-policy-only admission',
                compiler_legacy_trace_tag_note='Existing deterministic compiler uses actual_feedback_revision tag; this Run has no new model revision.',
                global_activation=False,future_evaluation_permission=False)
            immutable(result_path,result);results.append(result)
            print(canonical(dict(stage=stage,event='ADMISSION_FINISHED',qualified=qualified,budget=budget.snapshot())),flush=True)
        selected=choose_first(results)
        if selected:
            card=selected['new_compiled_call']['card']
            immutable(LIVE/'Selected_Draft_Manifest.json',dict(stage=selected['stage'],index=selected['index'],identity=selected['identity'],card=card,
                source_run=prior.original.RUN.name,numeric_validation_run=OLD.name,admission_run=RUN.name,
                resource_config=policy.config,selection_rule=plan['selection'],status='restricted_draft',
                permission=selected['new_compiled_call']['permission'],global_activation=False,future_evaluation_permission=False,
                result_ref=str(LIVE/'jobs'/JOB/f"attempt_{selected['index']}"/'Admission_Result.json')))
        verify()
        completion=dict(status='COMPLETED',run_id=RUN.name,protocol_sha256=fingerprint(plan),
            qualified_count=sum(x['qualified'] for x in results),selected_stage=selected['stage'] if selected else None,
            results=[dict(stage=x['stage'],index=x['index'],qualified=x['qualified'],result_ref=str(LIVE/'jobs'/JOB/f"attempt_{x['index']}"/'Admission_Result.json')) for x in results],
            reused_numerical_checks=14,new_numerical_replays=0,budget=budget.snapshot(),model_requests=0,
            old_archives_unchanged=True,global_activation=False,future_evaluation='NOT_MEASURED')
        immutable(LIVE/'Completion.json',completion);return completion

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','freeze','verify','run'])
    args=parser.parse_args();print(canonical(globals()[args.command]()))
