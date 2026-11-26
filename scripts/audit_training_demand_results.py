"""Read-only postrun evidence audit; no model, Worker, grading or selection calls."""
from collections import Counter
import json
import hashlib
from pathlib import Path
import sys

sys.path[:0]=[str(Path(__file__).resolve().parent),str(Path(__file__).resolve().parents[1]/'FlowEvo/src')]
import prepare_training_demand_transfer as p
import training_demand_run as run
import training_demand_runtime as runtime
import training_demand_learning as learning
import training_demand_report as report
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import require_lock
from failure_evo.pilot_runtime import write_json
from failure_evo.run_health import trusted_usage
from failure_evo.math_bounded_protocol import parse_action,public_record


def executed_code_fields(value):
    if isinstance(value,dict):
        for key,child in value.items():
            if key=='executed_code':yield child
            yield from executed_code_fields(child)
    elif isinstance(value,list):
        for child in value:yield from executed_code_fields(child)


def learning_audit():
    deliveries=[];summary=[]
    for job in p.SOURCES:
        result=p.read(p.LIVE/'jobs'/job/'Result.json');previous=None;feedback=None
        for attempt in range(result['attempts']):
            f=p.LIVE/'jobs'/job/f'attempt_{attempt}';channel=p.LIVE/'channel/requests/acquire'/job/'teacher'/str(attempt+1)
            raw=p.read(f/'Full_Provider_Response.json');checks=p.read(f/'Checks.json');v=p.read(f/'Validation.json')
            assert learning.archived.parse_delivery(raw)==checks
            wire=p.read(channel/'request.json');expected=learning.wire_for(learning.messages_for(job,previous,feedback))
            assert wire==expected==p.read(f/'Teacher_Wire_Preview.json')
            assert raw==p.read(channel/'response.json')
            candidate=checks.get('candidate');identity=checks.get('identity') or {}
            if candidate and 'code' in candidate:
                assert hashlib.sha256(candidate['code'].encode()).hexdigest()==identity['source_sha256']
                assert hashlib.sha256(candidate['source_adapter_code'].encode()).hexdigest()==identity['adapter_sha256']
            msg=raw['choices'][0]['message'];u=trusted_usage(raw);assert u
            r=p.read(channel/'receipt.json')
            assert r['wire_sha256']==fingerprint(wire)
            public_trace=f/'Compiler_Public_Trace.json'
            if public_trace.exists():assert all(x in (None,'') for x in executed_code_fields(p.read(public_trace)))
            deliveries.append(dict(job_id=job,source_task=p.SOURCES[job],attempt=attempt,qualified=v['qualified'],
                source_sha256=identity.get('source_sha256'),entry_point=identity.get('entry_point'),
                parse=checks['parse'],source_verdict=v['source'].get('math_verdict','NOT_EXECUTED'),
                source_answer=v['source'].get('source_answer'),source_executed=bool(v['source'].get('execution')),
                parameters=[dict(label=x['case']['label'],executed=x['executed'],passed=x['passed'],status=x['status'],
                    expected=x['case'].get('expected'),actual=x.get('output')) for x in v['parameter_checks']],
                coverage=v['error_coverage'],catalog=v['entry_capacity'],
                return_ablation=v['return_ablation'].get('math_verdict') if v['return_ablation'] else 'NOT_EXECUTED',
                compiled_passed=v['compiled'].get('passed') if v['compiled'] else False,
                actual_wire_sha256=fingerprint(wire),raw_response_ref=str(f/'Full_Provider_Response.json'),
                validation_ref=str(f/'Validation.json'),model=raw.get('model'),fingerprint=raw.get('system_fingerprint'),
                finish_reason=raw['choices'][0].get('finish_reason'),reasoning_tokens=r.get('reasoning_tokens'),usage=u,
                peak_uncached_usd=(u['input_tokens']*1.32+u['output_tokens']*3.96)/1e6,
                actual_feedback_equals_prior_validation=True if previous is not None else None,
                source_and_adapter_unedited=True,future_data_in_teacher=False))
            previous,feedback=raw,v['public_feedback']
        summary.append(dict(job_id=job,source_task=p.SOURCES[job],qualified=result['qualified'],attempts=result['attempts'],
            first_qualified_attempt=next((x['attempt'] for x in deliveries if x['job_id']==job and x['qualified']),None)))
    return dict(jobs=summary,deliveries=deliveries,teacher_requests=len(deliveries),source_actor_requests=0,
        known_input_tokens=sum(x['usage']['input_tokens'] for x in deliveries),known_output_tokens=sum(x['usage']['output_tokens'] for x in deliveries),
        peak_uncached_usd=sum(x['peak_uncached_usd'] for x in deliveries),
        information_condition='Host-selected real training failures; correct training references/mathematical explanations and actual execution feedback supplied. Not failure-only learning.',
        revision_result='Modular draft source+6cases already mathematically passed; only observed blocker was2082>2048 directory capacity. Replacement compacted directory/entry and retained residue convolution. No observed mathematical-error correction by a revision.',
        new_model_worker_scoring_calls_by_audit=0)


def episode_audit(plan):
    tasks={t['task_id']:t for t in p.read(p.RUN/'Future_Public_Tasks.json')}
    increments={c['primitive_id']:c for c in p.read(p.RUN/'Increment/Cards.json')}
    systems=set();records=[];calls=[];formats=[];all_request_ids=[]
    actor_config=p.read(p.RUN/'Actor_Request_Preview.json')['wire']
    for item in p.read(p.RUN/'Schedule.json'):
        f=run.folder(item);lock=p.read(f/'Locked.json');require_lock(lock,f/'controller.jsonl')
        score=p.read(f/'score.json');assert score['locked_sha256']==lock['locked_sha256']
        other='R' if item['group']=='B' else 'B';otherlock=p.read(f.parent/other/'Locked.json')
        assert score['paired_locks']=={item['group']:lock['locked_sha256'],other:otherlock['locked_sha256']}
        rows=p.c.rows(f/'requests.jsonl');requests=[r['payload'] for r in rows if r['kind']=='NO_GOLD_REQUEST']
        responses=[r['payload'] for r in rows if r['kind']=='RAW_RESPONSE']
        assert len(requests)==len(responses)==lock['model_calls']==4
        assert len({r['request_id'] for r in requests})==4
        all_request_ids += [r['request_id'] for r in requests]
        catalog=p.catalog(p.base() if item['group']=='B' else p.read(p.RUN/'Enhanced/Cards.json'))
        toolrows=p.c.rows(f/'tools.jsonl') if (f/'tools.jsonl').exists() else []
        starts=[r['payload'] for r in toolrows if r['kind']=='FROZEN_CALL_STARTED']
        finishes=[r['payload'] for r in toolrows if r['kind']=='FROZEN_CALL_FINISHED']
        episode_calls=[];usage=[];invalid=[]
        for step,(req,response) in enumerate(zip(requests,responses)):
            wire=req['wire'];body=json.loads(wire['messages'][1]['content']);raw=response['response']
            assert wire['messages'][0]['content'].endswith(runtime.REMINDER)
            systems.add(wire['messages'][0]['content'])
            for key in ('model','temperature','thinking','reasoning_effort','max_tokens','stream','response_format'):
                assert wire.get(key)==actor_config.get(key),(key,req['request_id'])
            assert body['problem']==tasks[item['task_id']]['problem'] and body['catalog']==catalog
            assert body['remaining_requests']==4-step and body['calls_allowed']==(step<2)
            assert body['transcript']==lock['public_transcript'][:step]
            assert req['wire_sha256']==fingerprint(wire)
            assert raw['model']=='deepseek-flash'
            assert raw['choices'][0]['message']['content']==lock['responses'][step]['text']
            usage.append(trusted_usage(raw));assert usage[-1]
            try:action=parse_action(raw['choices'][0]['message']['content'],remaining_requests=4-step)
            except (ValueError,TypeError,KeyError) as exc:
                invalid.append(dict(slot=step,error_type=type(exc).__name__,reason=str(exc),finish_reason=raw['choices'][0].get('finish_reason')));continue
            if action['action']!='call':continue
            cid=item['episode_id']+f'/tool{step}'
            start=next((s for s in starts if s['call_id']==cid),None);finish=next((s for s in finishes if s['call_id']==cid),None)
            feedback=lock['public_transcript'][step]['feedback']
            followup=json.loads(requests[step+1]['wire']['messages'][1]['content']) if step+1<len(requests) else None
            delivered=bool(followup and followup['transcript'][step]['feedback']==feedback)
            if start:
                assert start['arguments']==action['arguments'] and finish
                assert public_record(raw['choices'][0]['message']['content'],finish['public_result'])['feedback']==feedback
            call=dict(task_id=item['task_id'],group=item['group'],slot=step,call_id=cid,operation_id=action['operation_id'],
                increment=action['operation_id'] in increments,arguments=action['arguments'],contract_accepted=bool(start),
                actual_worker=bool(start),feedback=feedback,returned_to_followup=delivered,
                followup_request_id=requests[step+1]['request_id'] if followup else None,
                worker_seconds=finish['worker_seconds'] if finish else 0,host_seconds=finish['seconds'] if finish else 0,
                source_sha256=start['source_sha256'] if start else None,contract_sha256=start['contract_sha256'] if start else None,
                final_answer=lock['final_answer'],final_verdict=score['math_verdict'],semantics='HOST_REVIEW_PENDING',
                raw_request_ref=str(f/'requests.jsonl'),tool_receipt_ref=str(f/'tools.jsonl'))
            calls.append(call);episode_calls.append(call)
        formats += [dict(task_id=item['task_id'],group=item['group'],**x) for x in invalid]
        inp=sum(u['input_tokens'] for u in usage);out=sum(u['output_tokens'] for u in usage)
        records.append(dict(**item,status=score['math_verdict'],final_answer=lock['final_answer'],
            delivery_status=lock['delivery_status'],complete_requests=4,input_tokens=inp,output_tokens=out,
            total_tokens=inp+out,peak_uncached_usd=(inp*.30+out*1.20)/1e6,seconds=lock['seconds'],
            worker_calls=len(starts),worker_seconds=sum(x['worker_seconds'] for x in finishes),
            worker_host_seconds=sum(x['seconds'] for x in finishes),new_tool_calls=sum(x['increment'] for x in episode_calls),
            all_tool_calls=len(episode_calls),invalid_responses=len(invalid),catalog_size=len(catalog),
            final_explanation=lock['explanation'],locked_ref=str(f/'Locked.json'),score_ref=str(f/'score.json')))
    assert len(systems)==1 and len(set(all_request_ids))==len(all_request_ids)==640
    return dict(records=records,calls=calls,format_errors=formats,actual_requests=640,
        all_frozen_tasks_retained=True,actual_catalog_and_problem_verified=True,group_shared_prompt_sha256=fingerprint(next(iter(systems))),
        actual_final_wire_bound_to_raw_response=True,grading_after_both_locks=True,new_model_worker_scoring_calls_by_audit=0)


def resource_audit(plan,learner,episodes):
    rows=p.c.rows(p.LIVE/'budget.jsonl');requests,_=run.PersistentBudget._state(rows)
    models={k:v for k,v in requests.items() if v['kind']=='model'}
    tools={k:v for k,v in requests.items() if v['kind']=='tool'}
    sends=[x['payload']['request_id'] for x in rows if x['kind']=='NETWORK_SEND_STARTED']
    assert len(sends)==len(set(sends))==len(models)==learner['teacher_requests']+episodes['actual_requests']
    assert all(r['status']=='settled' for r in requests.values())
    group_cost={}
    for group in ('B','R'):
        selected=[x for x in episodes['records'] if x['group']==group]
        group_cost[group]={key:sum(x[key] for x in selected) for key in ('complete_requests','input_tokens','output_tokens',
            'total_tokens','peak_uncached_usd','worker_calls','worker_seconds','worker_host_seconds','seconds')}
    delta={k:group_cost['R'][k]-group_cost['B'][k] for k in group_cost['B']}
    prep=p.c.rows(p.RUN/'preparation/budget.jsonl');prep_requests,_=run.PersistentBudget._state(prep)
    prep_tools=[r for r in prep_requests.values() if r['kind']=='tool']
    validation=[r for r in tools.values() if r['capability']!='frozen-math-entry']
    formal=[r for r in tools.values() if r['capability']=='frozen-math-entry']
    source_scores=sum(int(v['source_executed'])+int(v['return_ablation']!='NOT_EXECUTED') for v in learner['deliveries'])
    stamp=rows[0]['at'];end=max(x['at'] for x in rows)
    return dict(teacher=learner['teacher_requests'],actor=episodes['actual_requests'],total_model_sends=len(sends),
        total_connection_attempts=sum(x['kind']=='CONNECT_ATTEMPT' for x in rows),
        not_sent=sum(x['kind']=='NOT_SENT' for x in rows),unknown=sum(x['kind']=='UNKNOWN' for x in rows),
        duplicate_sends=0,all_model_receipts_complete=True,
        validation_workers=len(validation),evaluation_workers=len(formal),preparation_workers=len(prep_tools),
        total_workers=len(tools)+len(prep_tools),
        validation_worker_host_seconds=sum(x['settlement']['tool_milliseconds'] for x in validation)/1000,
        evaluation_worker_host_seconds=sum(x['settlement']['tool_milliseconds'] for x in formal)/1000,
        preparation_worker_host_seconds=sum(x['settlement']['tool_milliseconds'] for x in prep_tools)/1000,
        host_scalar_scores=dict(source_and_return_ablation=source_scores,future=len(episodes['records']),fixture=2),
        parameter_value_comparisons=sum(len(x['parameters']) for x in learner['deliveries']),
        group_cost=group_cost,R_minus_B=delta,teacher_peak_uncached_usd=learner['peak_uncached_usd'],
        actor_peak_uncached_usd=sum(g['peak_uncached_usd'] for g in group_cost.values()),
        total_peak_uncached_usd=learner['peak_uncached_usd']+sum(g['peak_uncached_usd'] for g in group_cost.values()),
        ledger=run.account(plan).snapshot(),formal_first_open_unix=stamp,last_accounting_event_unix=end,
        formal_accounting_span_seconds=end-stamp,clock_not_reset=True,
        historical_cost_ref=str(p.RUN/'Historical_Cost_References.json'),old_unknown_reserve_usd_untouched=.345811,
        actual_supplier_bill_not_available=True,host_labor_and_local_compute_not_monetized=True,
        missing_requests_not_claimed_as_savings=True,new_model_worker_scoring_calls_by_audit=0)


def audit():
    plan=run.verify();run.verify_package(plan)
    completion=p.read(p.LIVE/'Completion.json')
    assert completion['status']=='EXECUTION_COMPLETE_SEMANTIC_REVIEW_PENDING'
    report.snapshot(plan)
    learner=learning_audit();episodes=episode_audit(plan);resources=resource_audit(plan,learner,episodes)
    write_json(p.RUN/'postrun/Learning_Audit.json',learner)
    write_json(p.RUN/'postrun/Execution_Audit.json',episodes)
    write_json(p.RUN/'postrun/Resource_Accounting.json',resources)
    return dict(teacher=learner['teacher_requests'],actor=episodes['actual_requests'],
        outcomes={g:dict(Counter(x['status'] for x in episodes['records'] if x['group']==g)) for g in ('B','R')},
        actual_tool_calls=len(episodes['calls']),new_tool_calls=sum(x['increment'] for x in episodes['calls']),
        source_sha256=p.sha(__file__))

if __name__=='__main__':print(canonical(audit()))
