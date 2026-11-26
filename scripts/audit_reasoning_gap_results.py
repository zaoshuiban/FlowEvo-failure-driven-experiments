"""Read-only evidence audit and derived result data; no model, Worker or scoring."""
from collections import Counter
import hashlib
import json
from pathlib import Path

import prepare_reasoning_gap_acquisition as p
import run_reasoning_gap_acquisition as r
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.pilot_runtime import write_json
from report_error_step_acquisition import http_check


def metrics(raw, input_rate, output_rate):
    u=raw['usage']
    assert u['prompt_tokens']+u['completion_tokens']==u['total_tokens']
    return dict(input_tokens=u['prompt_tokens'],output_tokens=u['completion_tokens'],
        total_tokens=u['total_tokens'],reasoning_tokens=u.get('completion_tokens_details',{}).get('reasoning_tokens'),
        cache_hit_tokens=u.get('prompt_cache_hit_tokens'),
        peak_uncached_usd=(u['prompt_tokens']*input_rate+u['completion_tokens']*output_rate)/1000000)


def build():
    plan=p.verify()
    budget=r.account(plan)
    ledger=p.c.rows(p.LIVE/'budget.jsonl')
    sent=[x['payload']['request_id'] for x in ledger if x['kind']=='NETWORK_SEND_STARTED']
    assert len(sent)==len(set(sent))
    reserved={x['payload']['request_id']:x['payload'] for x in ledger if x['kind']=='RESERVED'}
    assert len(reserved)==sum(x['kind']=='RESERVED' for x in ledger)
    teachers=[];deliveries=[];episodes=[];wire_proofs=[];feedback_proofs=[]
    for job,tid in p.SOURCES.items():
        for folder in sorted((p.LIVE/'jobs'/job).glob('attempt_*')):
            rawpath=folder/'Full_Provider_Response.json'
            if not rawpath.exists():continue
            attempt=int(folder.name.split('_')[-1])
            raw=p.read(rawpath);checked=p.read(folder/'Checks.json')
            logical=f'acquire/{job}/teacher/{attempt+1}'
            ch=p.LIVE/'channel/requests'/logical
            wire=p.read(ch/'request.json');receipt=p.read(ch/'receipt.json')
            physical=receipt.get('physical_request_id',logical)
            assert raw==p.read(ch/'response.json')
            assert wire==p.read(folder/'Teacher_Wire_Preview.json')
            assert wire['thinking']=={'type':'enabled'} and wire['reasoning_effort']=='high'
            assert wire['max_tokens']==32768 and 'temperature' not in wire
            assert raw['model']=='deepseek-v4-pro'
            wire_proofs.append(http_check(p.LIVE/'channel',physical,wire,raw))
            teachers.append(dict(job_id=job,attempt=attempt,logical_request_id=logical,
                physical_request_id=physical,provider_id=raw.get('id'),model=raw.get('model'),
                fingerprint=raw.get('system_fingerprint'),finish_reason=raw['choices'][0]['finish_reason'],
                usage=metrics(raw,1.32,3.96),raw_response_ref=str(rawpath),wire_ref=str(ch/'request.json')))
            if attempt:
                prior=p.read(folder.parent/f'attempt_{attempt-1}'/'Validation.json')['public_feedback']
                body=json.loads(wire['messages'][1]['content'])
                assert body['revision']['actual_feedback']==prior
                assert 'reasoning_content' not in body['revision']['previous_delivery']
                feedback_proofs.append(dict(job_id=job,attempt=attempt,actual_prior_feedback_delivered=True,
                    feedback_sha256=fingerprint(prior),wire_ref=str(ch/'request.json'),
                    original_final_content_unchanged=p.read(folder/'Revision_Identity.json')['final_content_unchanged']))
            row=dict(job_id=job,attempt=attempt,parse=checked['parse'],checks=checked['checks'],
                     identity=checked.get('identity'),validation_status='NOT_COMPLETED')
            if (folder/'Validation.json').exists():
                v=p.read(folder/'Validation.json');s=v['source']
                row.update(validation_status=v['status'],qualified=v['qualified'],
                    source_executed=bool(s.get('execution')),source_answer=s.get('source_answer'),
                    source_verdict=s.get('math_verdict',s.get('status')),
                    source_argument_mapping=s.get('source_argument_mapping_verified'),
                    parameter_results=[dict(label=x['case']['label'],arguments=x['case']['arguments'],
                        expected=x['case'].get('expected'),expected_error=x['case'].get('expected_error'),
                        expected_guard_error=x['case'].get('expected_guard_error'),
                        actual=x.get('output'),status=x['status'],executed=x['executed'],passed=x['passed'])
                        for x in v['parameter_checks']],
                    semantic_review=v['semantic_review'],error_coverage=v['error_coverage'],
                    return_dependency=(v['return_ablation']['math_verdict']!='PASS') if v['return_ablation'] else 'NOT_EXECUTED',
                    compiled_call=v['compiled']['passed'] if v['compiled'] else 'NOT_EXECUTED',
                    validation_ref=str(folder/'Validation.json'))
            cand=checked.get('candidate')
            if cand and checked.get('identity'):
                directory=folder/'original_program'
                directory.mkdir(parents=True,exist_ok=True)
                for name,key in [('candidate.py','code'),('source_adapter.py','source_adapter_code')]:
                    file=directory/name
                    data=cand[key].encode()
                    if file.exists():assert file.read_bytes()==data
                    else:file.write_bytes(data)
                assert hashlib.sha256((directory/'candidate.py').read_bytes()).hexdigest()==checked['identity']['source_sha256']
                immutable(directory/'Contract.json',cand['operations'])
                immutable(directory/'Usage_Guide.json',cand.get('usage_guide'))
                row['original_program_ref']=str(directory/'candidate.py')
            deliveries.append(row)
        handoffpath=p.RUN/'actor_handoffs'/f'{job}.json'
        if not handoffpath.exists():continue
        handoff=p.read(handoffpath)
        assert fingerprint(handoff)==p.read(p.RUN/'actor_handoffs'/f'{job}_Freeze.json')['sha256']
        for item in handoff['schedule']:
            folder=p.LIVE/'actors'/tid/f'repeat_{item["repeat"]}'/item['group']
            row=dict(item,status='NOT_STARTED',usage=[])
            if (folder/'Locked.json').exists():
                lock=p.read(folder/'Locked.json');require_lock(lock,folder/'controller.jsonl')
                row.update(status='LOCKED',answer=lock.get('final_answer'),lock_sha256=lock['locked_sha256'],
                    final_delivery_status=lock.get('delivery_status'),
                    public_transcript=lock.get('public_transcript',[]),
                    unparseable_slots=[i for i,x in enumerate(lock.get('public_transcript',[]))
                                       if x.get('action')=='unparseable'])
                if (folder/'score.json').exists():row['score']=p.read(folder/'score.json')['math_verdict']
            if (folder/'requests.jsonl').exists():
                journal=p.c.rows(folder/'requests.jsonl')
                reqs=[x['payload'] for x in journal if x['kind']=='NO_GOLD_REQUEST']
                responses=[x['payload'] for x in journal if x['kind']=='RAW_RESPONSE']
                row['actual_requests']=len(reqs)
                row['usage']=[metrics(x['response'],.3,1.2) for x in responses]
                bodies=[json.loads(x['wire']['messages'][1]['content']) for x in reqs]
                cards=handoff['baseline_cards'] if item['group']=='B' else handoff['enhanced_cards']
                assert all(x['catalog']==p.p.prior.catalog(cards) for x in bodies)
                row['catalog_delivered_slots']=len(bodies)
                row['call_chain']=[]
                for req,resp in zip(reqs,responses):
                    wire_proofs.append(http_check(folder,req['request_id'],req['wire'],resp['response'],consumed=True))
                if (folder/'tools.jsonl').exists():
                    logs=p.c.rows(folder/'tools.jsonl')
                    starts=[x['payload'] for x in logs if x['kind']=='FROZEN_CALL_STARTED']
                    finishes={x['payload']['call_id']:x['payload'] for x in logs if x['kind']=='FROZEN_CALL_FINISHED'}
                    for start in starts:
                        end=finishes.get(start['call_id'],{})
                        public=end.get('public_result')
                        delivered=[reqs[i]['request_id'] for i,b in enumerate(bodies)
                            if any(t.get('feedback')==public and public is not None for t in b.get('transcript',[]))]
                        row['call_chain'].append(dict(operation_id=start['operation_id'],
                            source_sha256=start['source_sha256'],contract_sha256=start['contract_sha256'],
                            arguments=start['arguments'],worker_status=end.get('worker_status'),
                            public_result=public,followup_request_ids=delivered,
                            seconds=end.get('seconds'),worker_seconds=end.get('worker_seconds')))
            row['folder']=str(folder);episodes.append(row)
    # Audit sent revision feedback even when no final response was recovered.
    for job in p.SOURCES:
        ch=p.LIVE/'channel/requests/acquire'/job/'teacher/2'
        if not (ch/'request.json').exists():continue
        wire=p.read(ch/'request.json');body=json.loads(wire['messages'][1]['content'])
        previous=p.read(p.LIVE/'jobs'/job/'attempt_0/Validation.json')['public_feedback']
        assert body['revision']['actual_feedback']==previous
        if not any(x['job_id']==job and x['attempt']==1 for x in feedback_proofs):
            feedback_proofs.append(dict(job_id=job,attempt=1,
                actual_prior_feedback_in_sent_wire=True,
                provider_receipt_unconfirmed=not (ch/'response.json').exists(),
                feedback_sha256=fingerprint(previous),wire_ref=str(ch/'request.json')))
    settles={x['payload']['request_id']:x['payload'] for x in ledger if x['kind']=='SETTLED'}
    request_states={key:budget.request_state(key) for key,value in reserved.items() if value['kind']=='model'}
    worker_rows=[]
    for key,value in reserved.items():
        if value['kind']!='tool':continue
        worker_rows.append(dict(request_id=key,job_id=value['job_id'],
            settlement=settles.get(key),reserved_milliseconds=value['tool_milliseconds_upper']))
    pairs=[]
    for job,tid in p.SOURCES.items():
        for rep in (0,1):
            es={x['group']:x for x in episodes if x['task_id']==tid and x['repeat']==rep}
            if not es:continue
            if not all(g in es and 'score' in es[g] for g in ('B','R')):status='INCOMPLETE_PAIR'
            elif all(es[g]['score']=='PASS' for g in ('B','R')):status='BOTH_PASS'
            elif es['R']['score']=='PASS':status='R_ONLY_PASS'
            elif es['B']['score']=='PASS':status='B_ONLY_PASS'
            else:status='BOTH_NOT_PASS'
            pairs.append(dict(job_id=job,task_id=tid,repeat=rep,status=status,
                              B=es.get('B',{}).get('score'),R=es.get('R',{}).get('score')))
    costs={}
    for group in ('teacher','B','R'):
        rows=[x['usage'] for x in teachers] if group=='teacher' else [
            u for e in episodes if e['group']==group for u in e['usage']]
        costs[group]=dict(requests=len(rows),input_tokens=sum(x['input_tokens'] for x in rows),
            output_tokens=sum(x['output_tokens'] for x in rows),total_tokens=sum(x['total_tokens'] for x in rows),
            peak_uncached_usd=sum(x['peak_uncached_usd'] for x in rows),
            reasoning_tokens_reported=sum(x['reasoning_tokens'] or 0 for x in rows),
            reasoning_usage_missing=sum(x['reasoning_tokens'] is None for x in rows))
    result=dict(run_id=p.RUN.name,original_protocol_sha256=fingerprint(plan),
        role='EXPOSED_TRAINING_DEVELOPMENT',teachers=teachers,deliveries=deliveries,
        episodes=episodes,pairs=pairs,costs=costs,budget=budget.snapshot(),
        wire_proofs=wire_proofs,feedback_proofs=feedback_proofs,
        request_states=request_states,worker_accounting=worker_rows,
        actual_network_sends=sent,network_send_unique=True,
        no_new_model_or_worker_calls_by_audit=True,independent_natural_evaluation=0,
        no_1216_or_754_reruns=True,old_frozen_evidence_verified=True)
    write_json(p.RUN/'postrun/Actual_Evidence_Audit.json',result)
    return result


if __name__=='__main__':
    value=build()
    print(canonical({k:value[k] for k in ('run_id','costs','budget','pairs')}))
