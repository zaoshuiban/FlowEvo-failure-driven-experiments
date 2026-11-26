"""Postrun extraction and identity checks; no model, Worker or grading calls."""
import json
from collections import Counter
from pathlib import Path
import prepare_zero_free_transfer as p
import zero_free_transfer_run as driver
import zero_free_transfer_runtime as runtime
import frozen_754_runtime as shared
from failure_evo.contracts import fingerprint,canonical
from failure_evo.math_acquisition import require_lock
from failure_evo.pilot_runtime import write_json
from failure_evo.run_health import trusted_usage
from report_error_step_acquisition import http_check

def build():
    plan=driver.verify();schedule=p.read(p.RUN/'Schedule.json')
    meta={x['task_id']:x for x in p.read(p.RUN/'Panel.private.json')['tasks']}
    records=[];proofs=[]
    for item in schedule:
        f=driver.folder(item);row=dict(item,kind=meta[item['task_id']]['kind'],stratum=meta[item['task_id']]['stratum'],
            source_family=meta[item['task_id']]['source_family'],structure_family=meta[item['task_id']]['structure_family'],
            status='NOT_STARTED',requests=0,usage=[],calls=[],folder=str(f))
        reqs=p.origin.c.rows(f/'requests.jsonl') if (f/'requests.jsonl').exists() else []
        requests=[x['payload'] for x in reqs if x['kind']=='NO_GOLD_REQUEST']
        responses={x['payload']['request_id']:x['payload']['response'] for x in reqs if x['kind']=='RAW_RESPONSE'}
        row['requests']=len(requests);bodies=[]
        for request in requests:
            wire=request['wire'];rid=request['request_id']
            with runtime.scope():shared.validate_projection(wire['messages'],p.POLICY,item['group'])
            body=json.loads(wire['messages'][1]['content']);bodies.append(body)
            assert body['problem']==meta[item['task_id']]['problem']
            assert wire['model']=='deepseek-flash' and wire['max_tokens']==4096 and wire['thinking']=={'type':'disabled'}
            if rid in responses:
                raw=responses[rid];proofs.append(http_check(f,rid,wire,raw,consumed=True))
                usage=trusted_usage(raw)
                row['usage'].append(dict(request_id=rid,provider_usage=raw.get('usage'),usage=usage,
                    peak_uncached_usd=(usage['input_tokens']*.30+usage['output_tokens']*1.20)/1e6 if usage else None,
                    model=raw.get('model'),fingerprint=raw.get('system_fingerprint'),finish_reason=raw['choices'][0].get('finish_reason')))
        row['catalog_delivered_requests']=len(bodies)
        if requests:row['status']='INFRASTRUCTURE_MISSING'
        if (f/'Locked.json').exists():
            lock=p.read(f/'Locked.json');require_lock(lock,f/'controller.jsonl')
            row.update(status='UNVERIFIED',answer=lock.get('final_answer'),locked_sha256=lock['locked_sha256'],
                final_delivery=lock.get('delivery_status'),model_calls=lock['model_calls'],
                public_transcript=lock['public_transcript'],actor_tool_seconds=lock.get('tool_seconds'))
            if (f/'score.json').exists():
                score=p.read(f/'score.json');assert score['locked_sha256']==lock['locked_sha256']
                row.update(status=score['math_verdict'],score_ref=str(f/'score.json'),scorer_version=score['scorer_version'])
            logs=p.origin.c.rows(f/'tools.jsonl') if (f/'tools.jsonl').exists() else []
            starts={x['payload']['call_id']:x['payload'] for x in logs if x['kind']=='FROZEN_CALL_STARTED'}
            ends={x['payload']['call_id']:x['payload'] for x in logs if x['kind']=='FROZEN_CALL_FINISHED'}
            for slot,t in enumerate(lock['public_transcript']):
                if t.get('action')!='call':continue
                call=t['call'];feedback=t['feedback'];rid=item['episode_id']+f'/tool{len(row["calls"])}'
                # Match durable call by actual operation/arguments, retaining complete logs.
                candidates=[(k,v) for k,v in starts.items() if v['operation_id']==call['operation_id'] and v['arguments']==call['arguments']]
                found=next(((k,v) for k,v in candidates if k==rid),candidates[0] if len(candidates)==1 else (None,None))
                key,start=found;end=ends.get(key,{})
                followups=[requests[i]['request_id'] for i,b in enumerate(bodies) if i>slot and any(x.get('feedback')==feedback for x in b.get('transcript',[]))]
                row['calls'].append(dict(slot=slot,operation_id=call['operation_id'],arguments=call['arguments'],
                    contract_status=feedback.get('status'),public_feedback=feedback,
                    executed=start is not None,source_sha256=start.get('source_sha256') if start else None,
                    contract_sha256=start.get('contract_sha256') if start else None,
                    worker_status=end.get('worker_status'),seconds=end.get('seconds'),worker_seconds=end.get('worker_seconds'),
                    returned=end.get('public_result'),followup_request_ids=followups,
                    semantic_review='PENDING_INDEPENDENT_HOST_REVIEW',tool_journal_ref=str(f/'tools.jsonl')))
        records.append(row)
    paired=[]
    for tid,t in meta.items():
        groups={r['group']:r for r in records if r['task_id']==tid}
        for a,b in [('R','B'),('D','B'),('R','D')]:
            aa,bb=groups[a]['status'],groups[b]['status']
            known=aa in {'PASS','FAIL'} and bb in {'PASS','FAIL'}
            outcome=('BOTH_PASS' if aa==bb=='PASS' else 'BOTH_FAIL' if aa==bb=='FAIL' else 'ONLY_'+a if aa=='PASS' else 'ONLY_'+b) if known else 'UNVERIFIED_OR_MISSING'
            interval=lambda x:(1,1) if x=='PASS' else (0,0) if x=='FAIL' else (0,1)
            al,au=interval(aa);bl,bu=interval(bb)
            complete=all(len(groups[g]['usage'])==4 and all(x['usage'] for x in groups[g]['usage']) for g in (a,b))
            paired.append(dict(task_id=tid,kind=t['kind'],stratum=t['stratum'],comparison=a+'-'+b,
                outcome=outcome,score_a=aa,score_b=bb,missing_bounds=[al-bu,au-bl],complete_cost_pair=complete))
    aggregate={}
    for group in ('B','D','R'):
        es=[x for x in records if x['group']==group];usage=[u for e in es for u in e['usage'] if u['usage']]
        calls=[x for e in es for x in e['calls']]
        aggregate[group]=dict(outcomes=dict(Counter(x['status'] for x in es)),planned=len(es),requests=sum(x['requests'] for x in es),
            complete_usage_responses=len(usage),input_tokens=sum(u['usage']['input_tokens'] for u in usage),
            output_tokens=sum(u['usage']['output_tokens'] for u in usage),peak_uncached_usd=sum(u['peak_uncached_usd'] for u in usage),
            selected_calls=len(calls),executed_calls=sum(x['executed'] for x in calls),
            denied_calls=sum(x['contract_status']=='DENIED' for x in calls),
            tool_wrapper_seconds=sum(x['seconds'] or 0 for x in calls),worker_inner_seconds=sum(x['worker_seconds'] or 0 for x in calls),
            with_followup=sum(bool(x['followup_request_ids']) for x in calls))
    ledger=p.origin.c.rows(p.LIVE/'budget.jsonl')
    sends=[x['payload']['request_id'] for x in ledger if x['kind']=='NETWORK_SEND_STARTED'];assert len(set(sends))==len(sends)
    result=dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),records=records,pairs=paired,groups=aggregate,
        wire_proofs=proofs,network_sends=sends,unknown_requests=[x['payload'] for x in ledger if x['kind']=='UNKNOWN'],
        budget=driver.account(plan).snapshot(),natural_transfer='NOT_ESTIMABLE',new_model_or_worker_or_scoring_calls=0,
        all_frozen_units_retained=True,source_family_count=1,semantic_review_required=True)
    write_json(p.RUN/'postrun/Execution_Audit.json',result)
    return result

if __name__=='__main__':
    r=build();print(canonical({'groups':r['groups'],'budget':r['budget']}))
