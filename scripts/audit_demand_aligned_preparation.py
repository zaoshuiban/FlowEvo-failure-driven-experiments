"""Read-only evidence derivation; never starts a model, Worker or scorer."""
import json
from pathlib import Path

import prepare_demand_aligned_diagnostic as p
import demand_aligned_observation as obs
from check_demand_aligned_diagnostic import rows
from failure_evo.math_acquisition import immutable


def audit():
    p.verify()
    offline=p.read(p.RUN/'preparation/Offline_Regression.json')
    connected=p.read(p.RUN/'preparation/Connection_Check.json')
    base=obs.clarify_common_cards(p.read(p.PRIOR/'Baseline/Cards.json'))
    base_ids=[c['primitive_id'] for c in base]
    final=[];historical=[];systems=set();all_receipts=[]
    with obs.scope():
        for old in offline['cases']:
            f=Path(old['raw_ref']).parent;lock=p.read(f/'Locked.json');slot=old['slot']
            wire=[r['payload']['wire'] for r in rows(f/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST'][slot]
            body=json.loads(wire['messages'][1]['content'])
            stage=obs.call_stages(lock['responses'][slot]['text'],remaining=4-slot,
                catalog=body['catalog'],delivered_catalog=body['catalog'],tool_events=[],observations=[],
                call_id='old-invalid-not-dispatched',baseline_ids=base_ids)
            assert stage['catalog_delivered'] and stage['parser_error'] and not stage['worker_call_entered']
            historical.append(dict(task_id=old['task_id'],group=old['group'],slot=slot,
                finish_reason=old['finish_reason'],original_request_ref=str(f/'requests.jsonl'),stages=stage))
        for item in connected['checks']:
            group=item['group'];f=Path(item['raw_receipts_ref']).parent;lock=p.read(f/'Locked.json')
            wires=[r['payload']['wire'] for r in rows(f/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
            bodies=[json.loads(w['messages'][1]['content']) for w in wires]
            te=rows(f/'tools.jsonl');oe=rows(f/'invocation_stages.jsonl')
            for r in oe:
                if r['kind']=='RAW_WORKER_RECEIPT':all_receipts.append(r['payload'])
            for i in range(4):
                systems.add(wires[i]['messages'][0]['content'])
                stage=obs.call_stages(lock['responses'][i]['text'],remaining=4-i,
                    catalog=bodies[0]['catalog'],delivered_catalog=bodies[i]['catalog'],
                    tool_events=te,observations=oe,call_id=f'engineering/{group}/tool{i}',
                    followup_feedback=bodies[i+1]['transcript'][i]['feedback'] if i<3 else None,
                    baseline_ids=base_ids)
                assert stage['catalog_delivered']
                if stage['complete_raw_worker_receipt']:
                    assert stage['result_delivered_to_actor']
                final.append(dict(group=group,slot=i,stages=stage,
                    request_ref=str(f/'requests.jsonl'),raw_receipts_ref=str(f/'invocation_stages.jsonl')))
            invalid=obs.call_stages(json.dumps(dict(action='call',operation_id=base_ids[2],arguments=dict(n=1,adj=[[False]]))),
                remaining=4,catalog=bodies[0]['catalog'],delivered_catalog=bodies[0]['catalog'],
                tool_events=te,observations=oe,call_id=f'engineering/{group}/invalid-range',baseline_ids=base_ids)
            assert invalid['parameter_guard']=='REJECTED_OR_PERMISSION_DENIED' and not invalid['worker_call_entered']
        # A supplied/expected catalog alone is never proof it was sent.
        no_wire=obs.call_stages('{"action":"answer","answer":"1"}',remaining=1,catalog=[],
            tool_events=[],observations=[],call_id='no-wire')
        assert no_wire['catalog_delivered'] is None
    assert len(systems)==1 and len(all_receipts)==3
    assert len({x['call_id'] for x in all_receipts})==3
    assert [x['receipt']['value'] for x in all_receipts]==[1,'14/9',2]
    assert not any(x['stages']['worker_call_entered'] for x in historical)
    assert sum(x['stages']['worker_call_entered'] for x in final)==3
    assert sum(x['stages']['call_intent']['recognizable_call_intent'] and not x['stages']['legal_call_message'] for x in final)==1
    immutable(p.RUN/'preparation/Verified_Call_Stages.json',dict(
        status='PASS',historical_response_audit=historical,local_fixture_stages=final,
        final_observation_code_sha256=p.sha(Path(obs.__file__)),
        earlier_derived_stage_files_preserved=True,
        supersedes='Initial derived Call_Stages/Offline_Regression stage field catalog_delivered assumed receipt; final derivation binds it to actual serialized wire and explicitly marks unknown without a wire.',
        no_new_fixture_send_worker_or_scorer=True,actual_worker_receipts=3,
        worker_reported_seconds=sum(x['receipt'].get('seconds',0) for x in all_receipts),
        semantic_task_completion='NOT_EVALUATED_FAKE_ACTOR_FIXTURE',
        raw_semantics_and_return_values_preserved=True,guard_rejections_did_not_execute=True,
        original_directed_case_not_reconstructed_or_executed=True,
        historical_hamilton_intent_only=True))
    return dict(status='PASS',historical_response_checks=13,synthetic_fixture_slots=8,
                real_worker_evidence=3,new_model_calls=0,new_worker_calls=0)


if __name__=='__main__':
    print(audit())
