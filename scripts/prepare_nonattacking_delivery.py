"""TRAIN-only preparation for a new staged delivery experiment; zero API."""
import argparse
import datetime as dt
from pathlib import Path
from unittest.mock import patch

import board_counting_run as old
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import write_json

REPO=old.p.REPO
PARENT=old.p.RUN
CONT=REPO/'runs/board_counting_continuation_20261126'
RUN=REPO/'runs/nonattacking_delivery_v1_20261126'
LIVE=RUN/'real_01'
OUT=REPO/'reports'/RUN.name
DEADLINE='2026-11-30T15:59:59+00:00'
BASE_COMMIT='35f70efd4c6268d92c9427cb69598bdfb54a5859'
SOURCES={'board_job_1':'omni-row-453'}
read,sha=old.p.read,old.p.sha
POLICY=old.POLICY
# Names retained solely for the existing deterministic validation namespace.
c=old.prior.c
p=old.prior.p

def base():return read(RUN/'Baseline/Cards.json')
def catalog(cards):return old.catalog(cards)
def base_payload():return read(RUN/'Train_Payload.json')

def verify_input_whitelist():
    manifest=read(RUN/'Input_Whitelist.json')
    for item in manifest['inputs']:
        if sha(item['path'])!=item['sha256']:raise ValueError('TRAIN_INPUT_IDENTITY_CHANGED:'+item['path'])
    job=read(RUN/'Selected_Learning_Jobs.json')[0]
    with patch.object(old,'verify_jobs',return_value=[job]):
        import json
        body=json.loads(old.teacher_messages('board_job_1')[1]['content'])
    schema=body.pop('delivery_schema');body.pop('instructions')
    if body!=base_payload() or schema!=read(RUN/'Delivery_Schema.json'):raise ValueError('TRAIN_PUBLIC_PROJECTION_DRIFT')
    if fingerprint(body)!=manifest['emitted_payload_sha256']:raise ValueError('TRAIN_PROJECTION_IDENTITY')
    return dict(passed=True,input_files=len(manifest['inputs']),projection_verified=True,only_job1=True)


def initialize():
    if (RUN/'Input_Whitelist.json').exists():return read(RUN/'Input_Whitelist.json')
    RUN.mkdir(parents=True,exist_ok=True);OUT.mkdir(parents=True,exist_ok=True)
    inputs=[]
    def input_file(rel,purpose,projection):
        path=PARENT/rel
        inputs.append(dict(path=str(path),sha256=sha(path),purpose=purpose,projection=projection))
        return read(path)
    selected=input_file('Selected_Learning_Jobs.json','frozen job selection','job_id=board_job_1 only')
    job=next(x for x in selected if x['job_id']=='board_job_1')
    assert job['source_task']=='omni-row-453' and job['support_train_ids']==['omni-row-453','omni-row-1683','omni-row-2312']
    event=input_file('sources/board_job_1.json','current C5 real failure','public_source only to Teacher')
    cases=input_file('Effective_Validation_Policy.json','six unchanged TRAIN cases','cases.board_job_1; expected stays validation-side until actual feedback')
    allowed=input_file('Allowed_Training_References.json','disclosed correct TRAIN references','public_facts.board_job_1')
    binding=input_file('Binding_Example.json','existing public binding fixture','complete existing fixture')
    cards=input_file('Baseline/Cards.json','actual C5 snapshot','catalog(contract, operation ID and identity), no extra source code')
    records=input_file('Train_Records.json','same-duty TRAIN support','453,1683,2312 only')
    support=[]
    for tid in job['support_train_ids']:
        score=input_file(f'real_01/train/{tid}/score.json','actual TRAIN outcome','math_verdict only')
        if tid!=job['source_task']:
            record=next(x for x in records if x['task_id']==tid)
            support.append(dict(task_id=tid,problem=record['problem'],role='EXPOSED_TRAIN_SUPPORT_NOT_FUTURE',real_score=score['math_verdict']))
    # Reuse the original TRAIN constructor under a job-only identity provider:
    # no old initialize/screen/freeze_panel/verify/full-run path is called.
    with patch.object(old,'verify_jobs',return_value=[job]):
        original_messages=old.teacher_messages('board_job_1')
    import json
    body=json.loads(original_messages[1]['content'])
    assert body['source']==event['public_source'] and body['training_support']==support
    assert body['current_five_tool_catalog']==catalog(cards)
    schema=body.pop('delivery_schema');body.pop('instructions')
    immutable(RUN/'Train_Payload.json',body)
    immutable(RUN/'Delivery_Schema.json',schema)
    immutable(RUN/'sources/board_job_1.json',event)
    immutable(RUN/'Selected_Learning_Jobs.json',[job])
    immutable(RUN/'Effective_Validation_Policy.json',dict(cases={'board_job_1':cases['cases']['board_job_1']},
        parameter_checks=6,per_candidate_workers=9,per_job_workers=18,total_workers=18,
        cases_fixed_before_first_teacher=True,no_replacement_after_outcomes=True))
    immutable(RUN/'Allowed_Training_References.json',dict(public_facts={'board_job_1':allowed['public_facts']['board_job_1']}))
    immutable(RUN/'Binding_Example.json',binding);immutable(RUN/'Baseline/Cards.json',cards)
    # Host-only reference is a separately disclosed projection, never in messages.
    refs=read(PARENT/'private/Training_References.json')
    immutable(RUN/'private/Training_References.json',{'omni-row-453':refs['omni-row-453']})
    immutable(RUN/'Host_Only_Reference_Manifest.json',dict(path=str(PARENT/'private/Training_References.json'),
        sha256=sha(PARENT/'private/Training_References.json'),projection='omni-row-453 only',teacher_visible=False,
        independent_parameter_reference_files=job['reference_provenance']))
    protected=[Path(x['path']) for x in inputs]
    protected += [PARENT/'real_01/Completion.json',PARENT/'real_01/budget.jsonl',CONT/'real_01/Completion.json',CONT/'real_01/budget.jsonl',
        CONT/'Qualified_Draft_Manifest.json',CONT/'Package_Freeze.json',CONT/'permissions/B.json',CONT/'permissions/R.json']
    protected += [REPO/'reports'/run/name for run,name in [
        (PARENT.name,'Training_Outcome_Review.md'),(PARENT.name,'Workload_Failure_Learning_Protocol.md'),
        (CONT.name,'Continuation_Final_Result.md'),(CONT.name,'Continuation_Protocol.md')]]
    for card in cards:protected.append(Path(card['code_path']))
    # Preserve old shape code/contract and the original six-case reference bytes.
    shape=read(CONT/'Qualified_Draft_Manifest.json')[0]
    protected.append(Path(shape['card']['code_path']))
    protected += [Path(x['path']) for x in job['reference_provenance']]
    immutable(RUN/'Old_Protected_Identities.json',{str(f):sha(f) for f in protected})
    whitelist=dict(version='train-input-whitelist-v1',source_task='omni-row-453',job_id='board_job_1',
        inputs=inputs,emitted_payload_sha256=fingerprint(body),emitted_schema_sha256=fingerprint(schema),
        old_constructor='board_counting_run.teacher_messages/teacher_wire_messages, TRAIN-only identity provider; old instructions replaced by explicit new stage rules',
        permitted_dynamic_inputs=['this Run formal PLAN content and hash','this Run own formal candidate content','this Run real public validation feedback'],
        forbidden=['all old24 future material','coverage work package A','host reference implementations','old truncated reasoning_content','old candidate fragments'],
        no_old_reasoning_or_truncated_code_read=True,future_material_not_read_for_B_preparation=True)
    immutable(RUN/'Input_Whitelist.json',whitelist)
    root=read(PARENT/'Freeze.json')
    immutable(RUN/'Execution_Config.json',dict(worker=root['worker'],network_policy=root['network_policy'],
        sandbox_timeout_seconds=5,tool_time_reservation_seconds=15,wall_seconds=7200,
        absolute_deadline_utc=DEADLINE,max_teacher=3,max_actor=0,max_workers=18,max_cost_microusd=2000000,
        request_total_seconds=600,cleanup_seconds=10,presend_required_seconds=790))
    immutable(RUN/'Pricing_Verification.json',dict(checked_date='2026-11-26',
        primary_sources=['https://api-docs.deepseek.com/quick_start/pricing/','https://api-docs.deepseek.com/guides/thinking_mode/'],
        model='deepseek-v4-pro',documented_version='DeepSeek-V4-Pro-0813',
        peak_input_cache_miss_usd_per_million=1.32,peak_input_cache_hit_usd_per_million=.044,
        peak_output_usd_per_million=3.96,output_includes_reasoning=True,
        effective_model_and_usage_must_be_recorded=True,no_determinism_guarantee=True))
    return whitelist


def authorization_expected(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',
        stages=plan['stages'],stage_configurations=plan['stage_configurations'],source_task='omni-row-453',support_train_ids=['omni-row-1683','omni-row-2312'],
        teacher_requests=3,actor_requests=0,worker_calls=18,compiler_model_calls=0,
        max_cost_microusd=2000000,wall_seconds=7200,absolute_deadline_utc=DEADLINE,
        data_scope='Whitelisted TRAIN public question, actual bounded failure, same-duty support, disclosed correct TRAIN reference, C5 contracts/binding fixture; own new formal PLAN/candidate and actual validation feedback. No A coverage, future tasks or private reference code.',
        old_budget_not_inherited=True,unknown_stop_no_resend=True,first_qualified_stops=True)


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_NEW_AUTHORIZATION_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=sha(path):raise PermissionError('USER_AUTHORIZATION_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')


def verify():
    plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for path,h in plan['files'].items():
        if sha(RUN/path)!=h:raise ValueError('NEW_INPUT_DRIFT:'+path)
    for path,h in plan['sources'].items():
        if sha(REPO/path)!=h:raise ValueError('CODE_DRIFT:'+path)
    for path,h in read(RUN/'Old_Protected_Identities.json').items():
        if sha(path)!=h:raise ValueError('OLD_ARCHIVE_CHANGED:'+path)
    verify_input_whitelist()
    return plan


def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    initialize()
    audit_path=CONT/'postrun/Job1_Delivery_Audit.json'
    audit=read(audit_path)
    immutable(RUN/'Historical_Delivery_Status.json',dict(
        archive_ref=str(audit_path),archive_sha256=sha(audit_path),teacher_visible=False,
        old_teacher_sends=4,old_unknown_sends=1,old_unknown_reservation_usd=.234777,
        replacement_status=audit['status'],finish_reason=audit['finish_reason'],usage=audit['usage'],
        candidate_assembled=False,mathematical_correctness='NOT_EVALUATED',
        old_response_not_recovered_or_resent_by_this_run=True))
    protected=read(RUN/'Old_Protected_Identities.json')
    paths=[audit_path,Path(audit['raw_response_ref'])]
    for root in (PARENT,CONT):
        paths += [x for x in (root/'real_01/channel/requests/acquire/board_job_1/teacher/1').glob('*') if x.is_file()]
    for path in paths:protected[str(path)]=sha(path)
    write_json(RUN/'Old_Protected_Identities.json',protected)
    import run_nonattacking_delivery as runtime
    runtime.prepare_previews()
    assert read(RUN/'Zero_API_Acceptance.json')['passed']
    cfg=read(RUN/'Execution_Config.json')
    sources=['scripts/prepare_nonattacking_delivery.py','scripts/run_nonattacking_delivery.py','scripts/tests/test_nonattacking_delivery.py',
        'scripts/board_counting_run.py','scripts/training_demand_learning.py','scripts/run_reasoning_gap_acquisition.py',
        'scripts/run_error_step_acquisition.py','scripts/repair_acquisition_loop.py','scripts/acquisition_feedback_checks.py',
        'scripts/request_time_guard.py','FlowEvo/src/failure_evo/teacher_deadline_read.py','FlowEvo/src/failure_evo/deadline_transport.py',
        'FlowEvo/src/failure_evo/math_acquisition.py','FlowEvo/src/failure_evo/persistent_budget.py']
    files=[f for f in RUN.rglob('*') if f.is_file() and 'fixtures' not in f.parts and 'real_01' not in f.parts]
    plan=dict(run_id=RUN.name,version='nonattacking-staged-delivery-v1',base_commit=BASE_COMMIT,
        source_task='omni-row-453',job_id='board_job_1',stages=runtime.STAGES,stage_configurations=runtime.STAGE_CONFIGS,
        config=cfg,worker=cfg['worker'],network_policy=cfg['network_policy'],absolute_deadline_utc=DEADLINE,
        budget=dict(teacher_requests=3,actor_requests=0,max_model_requests=3,total_worker_cap=18,
            max_cost_microusd=2000000,wall_seconds=7200,input_upper=131072,output_tokens=16384),
        no_actor_schedule=True,no_future_stage=True,independent_of_shape_coverage=True,
        source_and_six_cases_unchanged=True,teacher_new_max=3,worker_new_max=18,
        old_unknown_preserved_usd=.234777,historical_teacher_send_max=7,
        files={str(f.relative_to(RUN)):sha(f) for f in files},sources={f:sha(REPO/f) for f in sources})
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    immutable(RUN/'Authorization_Status.json',dict(user_authorized=False,status='AWAITING_NEW_RUN_AUTHORIZATION',
        protocol_sha256=fingerprint(plan),old_authorization_not_copied=True,formal_requests=0,worker_calls=0))
    return verify()


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','freeze','verify']);args=parser.parse_args()
    result={'initialize':initialize,'freeze':freeze,'verify':verify}[args.command]()
    print(canonical(result))
