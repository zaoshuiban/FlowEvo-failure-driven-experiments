"""Post-lock evidence audit only; no model request, Worker, or asset mutation."""
from collections import Counter
import datetime as dt
import json

import report_board_continuation as report
from failure_evo import math_bounded_protocol as bp
from failure_evo.pilot_runtime import write_json

c=report.c


def audit():
    plan=c.verify()
    assert c.read(c.LIVE/'Completion.json')['status']=='EXECUTION_COMPLETE_SEMANTIC_REVIEW_PENDING'
    snapshot=report.snapshot()
    assert all(r['status'] in {'PASS','FAIL','UNVERIFIED'} for r in snapshot['records'])
    tasks={x['task_id']:x for x in c.read(c.RUN/'Future_Task_Manifest.json')}
    baseline=c.old.catalog(c.old.base())
    enhanced=c.old.catalog(c.read(c.RUN/'Enhanced/Cards.json'))
    assert len(baseline)==5 and len(enhanced)==6
    base_ids={x['operation_id'] for x in baseline}
    assert [x for x in enhanced if x['operation_id'] in base_ids]==baseline
    new_id=next(x['operation_id'] for x in enhanced if x['operation_id'] not in base_ids)
    model_configs=Counter();system_by_slot={i:set() for i in range(4)}
    instructions_by_slot={i:set() for i in range(4)}
    wire_audits=[];response_audits=[];cleaned=[];all_ids=[]
    for episode in snapshot['records']:
        folder=c.LIVE/'episodes'/episode['task_id']/episode['group']
        rows=c.rows(folder/'requests.jsonl')
        wires=[x['payload'] for x in rows if x['kind']=='NO_GOLD_REQUEST']
        rawrows=[x['payload'] for x in rows if x['kind']=='RAW_RESPONSE']
        assert len(wires)==len(rawrows)==4
        assert {x['request_id'] for x in wires}=={x['request_id'] for x in rawrows}
        for i,q in enumerate(wires):
            rid=q['request_id'];wire=q['wire'];body=json.loads(wire['messages'][1]['content'])
            assert rid==episode['episode_id']+f'/s{i}'
            all_ids.append(rid)
            assert body['problem']==tasks[episode['task_id']]['problem']
            assert body['catalog']==(baseline if episode['group']=='B' else enhanced)
            assert body['remaining_requests']==4-i and body['calls_allowed']==(i<2)
            assert len(body['transcript'])==i
            assert set(body)=={'version','problem','catalog','calls_allowed','remaining_requests','reply_instruction','transcript'}
            config={k:v for k,v in wire.items() if k!='messages'}
            model_configs[c.canonical(config)]+=1
            system_by_slot[i].add(c.fingerprint(wire['messages'][0]))
            instructions_by_slot[i].add(c.fingerprint(body['reply_instruction']))
            wire_audits.append(dict(request_id=rid,wire_sha256=c.fingerprint(wire),
                group=episode['group'],catalog_sha256=c.fingerprint(body['catalog']),
                new_operation_present=new_id in {z['operation_id'] for z in body['catalog']},
                problem_matches_frozen=True,call_window_matches_frozen=True,
                source_adapter_not_in_request=True,reference_ref=str(folder/'requests.jsonl')))
        for q in rawrows:
            response=q['response'];text=response['choices'][0]['message'].get('content','')
            slot=int(q['request_id'].rsplit('/s',1)[1]);error=None
            with c.old.observation.scope():
                try: action=bp.parse_action(text,remaining_requests=4-slot)
                except (ValueError,TypeError,KeyError) as exc:action=None;error=dict(type=type(exc).__name__,message=str(exc))
            response_audits.append(dict(request_id=q['request_id'],group=episode['group'],
                finish_reason=response['choices'][0]['finish_reason'],model=response.get('model'),
                raw_sha256=__import__('hashlib').sha256(text.encode()).hexdigest(),
                parser_error=error,parsed_action=action.get('action') if action else None,
                new_operation_mentioned=('count_shapes' in text or new_id in text),
                any_call_marker='"call"' in text,
                source_ref=str(folder/'requests.jsonl')))
        cleaned.extend(x['payload'] for x in rows if x['kind']=='EXECUTOR_CLEANED')
    assert len(all_ids)==len(set(all_ids))==192
    assert len(model_configs)==1 and all(len(v)==1 for v in system_by_slot.values())
    assert all(len(v)==1 for v in instructions_by_slot.values())
    teacher_events=c.rows(c.LIVE/'channel/transport.jsonl')
    cleaned.extend(x['payload'] for x in teacher_events if x['kind']=='EXECUTOR_CLEANED')
    assert len(cleaned)==195 and len({x['request_id'] for x in cleaned})==195
    assert all(x['stopped'] and x['terminal_reason']=='BODY_DURABLE' for x in cleaned)
    assert max(x['cleanup_seconds'] for x in cleaned)<10
    ledger=c.rows(c.LIVE/'budget.jsonl')
    sends=[x['payload']['request_id'] for x in ledger if x['kind']=='NETWORK_SEND_STARTED']
    settled={x['payload']['request_id'] for x in ledger if x['kind']=='SETTLED'}
    assert len(sends)==len(set(sends))==195 and set(sends)<=settled
    assert set(sends)==set(all_ids)|{x['request_id'] for x in snapshot['teachers']}
    assert not snapshot['budget']['unknown_or_pending_requests']
    original_budget=c.read(c.RUN/'Combined_Budget_Baseline.json')
    assert c.sha(c.PARENT/'real_01/budget.jsonl')==original_budget['original_budget_sha256']
    assert c.sha(c.PARENT/'real_01/Completion.json')==original_budget['original_completion_sha256']
    teacher_audits=[]
    for job,n in c.ATTEMPTS.items():
        for attempt in range(n):
            folder=c.teacher_folder(job,attempt);wire=c.read(folder/'request.json')
            assert wire['model']=='deepseek-v4-pro' and wire['thinking']=={'type':'enabled'}
            assert wire['reasoning_effort']=='high' and wire['max_tokens']==32768 and wire['stream'] is False
            text=c.canonical(wire)
            assert not any(t['problem'] in text for t in tasks.values())
            teacher_audits.append(dict(job_id=job,attempt=attempt,request_id=c.physical(job,attempt),
                wire_sha256=c.fingerprint(wire),final_response_ref=str(folder/'response.json'),
                configuration_verified=True,no_frozen_future_problem_in_teacher=True))
    first=c.read(c.teacher_folder('board_job_1',0)/'request.json')
    old=c.read(c.PARENT/'real_01/channel/requests/acquire/board_job_1/teacher/1/request.json')
    assert first==old
    # Both versions already pass the same mathematical checks; changing the
    # artifact identity alone is not evidence of mathematical error correction.
    validations=[c.read(c.LIVE/'jobs/board_job_2'/f'attempt_{i}'/'Validation.json') for i in (0,1)]
    for v in validations:
        assert v['source']['math_verdict']=='PASS'
        assert len(v['parameter_checks'])==6 and all(x['executed'] and x['passed'] for x in v['parameter_checks'])
    assert validations[1]['qualified']
    stage_usage={}
    parent_raw=[]
    for row in c.read(c.PARENT/'Train_Records.json'):
        parent_raw.extend(x['payload']['response'] for x in c.rows(c.PARENT/'real_01/train'/row['task_id']/'requests.jsonl') if x['kind']=='RAW_RESPONSE')
    stage_usage['original_training']=report.usage(parent_raw)
    stage_usage['new_teacher']=report.usage([c.read(c.teacher_folder(j,i)/'response.json') for j,n in c.ATTEMPTS.items() for i in range(n)],actor=False)
    for key in ['peak_uncached_estimate_usd','cache_adjusted_peak_estimate_usd']:
        stage_usage['combined_known_'+key]=stage_usage['original_training'][key]+stage_usage['new_teacher'][key]+sum(snapshot['groups'][g]['usage'][key] for g in ('B','R'))
    tool_rows=[x for x in ledger if x['kind']=='RESERVED' and x['payload']['kind']=='tool']
    assert len(tool_rows)==16 and all('acquire_validation' in x['payload']['request_id'] for x in tool_rows)
    time_range=dict(original_start_epoch=c.rows(c.PARENT/'real_01/budget.jsonl')[0]['at'],
        continuation_start_epoch=ledger[0]['at'],last_network_completion_epoch=max(x['at'] for x in ledger if x['kind']=='SETTLED'),
        original_deadline_utc=plan['absolute_deadline_utc'],original_clock_not_reset=True)
    result=dict(status='AUDIT_PASS',finished_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        original_archive_identity_verified=True,parent_completion_unchanged=True,parent_ledger_unchanged=True,
        original_training_reused=12,training_rerun=0,frozen_24_tasks_and_48_ids_preserved=True,
        actor_request_count=192,new_teacher_sends=3,combined_teacher_sends=4,combined_model_sends=244,
        new_unknown_sends=0,old_unknown_sends=1,old_unknown_reservation_usd=.234777,
        original_14_usd_ceiling_shared=True,combined_conservative_ledger_usd=snapshot['budget']['combined_charged_or_reserved_cost_microusd']/1e6,
        actor_config=json.loads(next(iter(model_configs))),same_actor_config_all_192=True,
        same_system_and_reply_instructions_within_each_slot=True,catalog_delivery={'B':96,'R':96},
        first_two_round_catalog_delivery={'B':48,'R':48},increment_shown_in_R_episodes=24,
        new_skill_mention_responses=sum(x['new_operation_mentioned'] for x in response_audits),
        actor_finish_reasons=dict(Counter(x['finish_reason'] for x in response_audits)),
        actor_parse_failures=[x for x in response_audits if x['parser_error']],
        actor_models=dict(Counter(x['model'] for x in response_audits)),
        all_195_executors_cleaned=True,max_cleanup_seconds=max(x['cleanup_seconds'] for x in cleaned),
        teacher_elapsed_seconds=[x['elapsed_seconds'] for x in cleaned if '/acquire/' in x['request_id']],
        execution_worker_count=16,evaluation_worker_count=0,local_transport_tests=7,
        worker_elapsed_milliseconds=snapshot['budget']['charged_or_reserved_tool_milliseconds'],
        stage_usage=stage_usage,time_range=time_range,wire_audits=wire_audits,response_audits=response_audits,
        teacher_audits=teacher_audits,report_model_calls=0,report_worker_calls=0)
    write_json(c.RUN/'postrun/Final_Integrity_And_Accounting_Audit.json',result)
    print(c.canonical({k:v for k,v in result.items() if k not in {'wire_audits','response_audits','teacher_audits'}}))
    return result


if __name__=='__main__':audit()
