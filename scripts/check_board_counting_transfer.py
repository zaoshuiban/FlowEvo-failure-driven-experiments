"""Small zero-API checks of new phase routing, budgets and frozen projections."""
from copy import deepcopy
import json
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import prepare_board_counting_transfer as p
import board_counting_run as r
from code_math.no_gold import PublicMathTask
from failure_evo import math_bounded_protocol as bp
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, validate_public_source
from failure_evo.workflow_protocol_v2 import prepare, Limits


def check():
    if (p.RUN/'Acceptance.json').exists():return p.read(p.RUN/'Acceptance.json')
    records=p.read(p.RUN/'Train_Records.json');future=p.read(p.RUN/'Future_Public_Tasks.json')
    assert len(records)==12 and len(future)==24 and not(set(p.TRAIN_IDS)&{x['task_id'] for x in future})
    assert len(r.base())==5
    capacities=[]
    for t in p.read(p.RUN/'Train_Public_Tasks.json')+future:
        cap=r.capacity(PublicMathTask.parse(t),r.base())
        upper=cap['full_schedule_input_proxy_upper']+2*(2048+1)
        assert upper<=32768
        capacities.append(dict(task_id=t['task_id'],baseline=cap,maximum_two_entry_input_upper=upper))
    immutable(p.RUN/'Capacity_Preview.json',capacities)
    # Only the first real TRAIN problem is previewed; no score or private reference in body.
    with r.observation.scope():
        messages=bp.actor_messages(PublicMathTask.parse(p.read(p.RUN/'Train_Public_Tasks.json')[0]),r.catalog(r.base()),[],remaining_requests=4)
        wire=prepare(messages,limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=r.POLICY.temperature).body
    body=json.loads(wire['messages'][1]['content'])
    assert body['calls_allowed'] and body['remaining_requests']==4 and body['catalog']==r.catalog(r.base())
    assert wire['model']=='deepseek-flash' and wire['thinking']=={'type':'disabled'} and wire['max_tokens']==4096
    assert 'Your own reasoning and calculation are always allowed' in wire['messages'][0]['content']
    immutable(p.RUN/'Actor_Request_Preview.json',dict(role='TRAIN_C5',wire=wire,preview_only=True,
        no_current_outcome=True,following_24_future_records_never_teacher_input=True))
    # Reuse actual previous3Worker receipts; compare the real common catalog to this copied C5.
    fixture=p.previous.RUN/'preparation/connection_after_socket_permission'
    receipt_refs=[]
    raw_count=0
    for group in ['B','R']:
        events=r.rows(fixture/group/'invocation_stages.jsonl')
        raw=[x for x in events if x['kind']=='RAW_WORKER_RECEIPT'];raw_count+=len(raw)
        wires=[x['payload']['wire'] for x in r.rows(fixture/group/'requests.jsonl') if x['kind']=='NO_GOLD_REQUEST']
        assert len(wires)==4
        actual=json.loads(wires[0]['messages'][1]['content'])['catalog']
        if group=='B':assert actual==r.catalog(r.base())
        receipt_refs.append(dict(group=group,path=str(fixture/group/'invocation_stages.jsonl'),sha256=p.sha(fixture/group/'invocation_stages.jsonl'),
            real_raw_receipts=len(raw),wire_ref=str(fixture/group/'requests.jsonl'),wire_sha256=p.sha(fixture/group/'requests.jsonl')))
    assert raw_count==3
    for card in r.base():assert p.sha(card['code_path'])==card['source_sha256']
    # Predetermined repetition/first-source ordering, not outcomes from the future or Teacher.
    reviews=[dict(task_id=x['task_id'],eligible=x['task_id'] in {'omni-row-2853','omni-row-1683','omni-row-2312','omni-row-1844'}) for x in records]
    selected=r.rank_sources(reviews,records)
    assert [x['source_task'] for x in selected]==['omni-row-1683','omni-row-2853']
    assert r.rank_sources([dict(x,eligible=False) for x in reviews],records)==[]
    # Real historical malformed content, sent through the exact new Teacher-wire constructor.
    source=p.read(p.previous.PRIOR/'sources/modular_sum.json')['public_source']
    with r.observation.scope():
        validate_public_source(source)
        bad=deepcopy(source);bad['executed_code']='PRIVATE_SENTINEL'
        try:validate_public_source(bad)
        except ValueError:pass
        else:raise AssertionError('PRIVATE_SOURCE_PROJECTION_ACCEPTED')
    malformed={'choices':[{'message':{'content':'{"decision":"candidate",'},'finish_reason':'stop'}]}
    checks=r.learning.archived.parse_delivery(malformed)
    feedback=r.learning.inherited.old.public_validation(checks,dict(status='NOT_EXECUTED'),[],{},None,None)
    assert feedback['checks']['parse']['error_type']=='JSONDecodeError'
    preview=r.learning.wire_for(r.teacher_wire_messages(dict(version=r.VERSION,
        role='OLD_DEVELOPMENT_FIXTURE_ONLY_NOT_A_CURRENT_C5_FAILURE',instructions=r.TEACHER_INSTRUCTIONS,
        source=source,delivery_schema=r.learning.archived.prior.DELIVERY_SCHEMA,
        binding_example=p.read(p.RUN/'Binding_Example.json')),malformed,feedback))
    projected=json.loads(preview['messages'][1]['content'])
    assert projected['revision']['actual_feedback']['checks']['parse']['error_type']=='JSONDecodeError'
    assert preview['thinking']=={'type':'enabled'} and preview['reasoning_effort']=='high' and preview['max_tokens']==32768
    assert 'temperature' not in preview and preview['stream'] is False
    immutable(p.RUN/'Teacher_Template_Preview.json',dict(wire=preview,synthetic_revision_fixture=True,
        current_real_source='Selected only after all12 C5 episodes, before the first Teacher. No paid Teacher preview is sent.',
        base_wire_upper=60000,previous_projection_upper=49152,actual_feedback_upper=16384,total_input_upper=131072))
    # Upper-bound phases cannot borrow each other's executions.
    class FakeBudget:
        path=Path('/unused')
        def tool(self,**kwargs):raise AssertionError('SHOULD_BE_REJECTED_BEFORE_EXECUTION')
    fake_rows=[dict(kind='RESERVED',payload=dict(kind='tool',request_id=f'{p.RUN.name}/train/test/tool{i}')) for i in range(24)]
    with patch.object(r,'rows',lambda _:fake_rows):
        try:r.PhaseBudget(FakeBudget(),'train',24).tool(request_id=p.RUN.name+'/train/next/tool0')
        except r.PilotStop as exc:assert str(exc)=='PHASE_WORKER_CAP_NO_TRANSFER'
        else:raise AssertionError('TRAIN_TOOL_CAP')
    try:r.check_authorization({},None)
    except PermissionError as exc:assert str(exc)=='NEW_AUTHORIZATION_REQUIRED'
    else:raise AssertionError('AUTH_MISSING_ALLOWED')
    result=dict(passed=True,checks=['frozen36natural_inputs_and_actualC5_identity',
        'real_Actor_wire_no_gold_four_round_configuration','all36_worst_case_two_new_entry_capacity',
        'reuse_actual3Worker_receipts_sameC5_and_observation_protocol',
        'TRAIN_failure_selection_ranking_and_empty_gate','strict_TRAIN_projection_and_JSON_root_in_final_Teacher_wire',
        'Teacher_reasoning_wire_config','phase_cap_and_missing_authorization_rejection'],
        real_model_requests=0,new_worker_calls=0,reused_historical_worker_receipts=3,fixture_refs=receipt_refs,
        max_input_upper=max(x['maximum_two_entry_input_upper'] for x in capacities),
        old_algorithms_and_transport_unchanged=True,no_new_task_used_to_tune_interface=True)
    immutable(p.RUN/'Acceptance.json',result)
    return result


if __name__=='__main__':print(canonical(check()))
