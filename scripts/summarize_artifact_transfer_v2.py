#!/usr/bin/env python3
"""Read-only reconstruction from existing locks, scores and ledgers. Never scores."""
import argparse
import json
import random
import sys
from collections import Counter,defaultdict
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(REPO/'FlowEvo/src'))
from failure_evo.contracts import canonical,fingerprint

STATES=('PASS','FAIL','UNVERIFIED')
def records(path):
    if not path.exists():return []
    raw=path.read_text()
    if raw and not raw.endswith('\n'):raise ValueError('PARTIAL_RECEIPT')
    rows=[];prev='0'*64
    for line in raw.splitlines():
        r=json.loads(line)
        if r['previous_hash']!=prev or fingerprint({k:v for k,v in r.items() if k!='record_hash'})!=r['record_hash']:
            raise ValueError('RECEIPT_CHAIN_DRIFT')
        rows.append(r);prev=r['record_hash']
    return rows

def pair(g,r):
    if g not in STATES or r not in STATES:raise ValueError('UNKNOWN_MATH_STATUS')
    return g+'/'+r

def legacy_regression(root):
    """Original 24 scores only; preserve missing separately from explicit None."""
    tasks=json.loads((root/'Stage2_Public_Tasks.json').read_text());rows=[]
    for t in tasks:
        scores={};missing={}
        for group in ('G','R'):
            rr=[r['payload'] for r in records(root/'real_01'/group/t['task_id']/'scores.jsonl') if r['kind']=='MATH_PRIVATE_SCORE']
            if len(rr)>1:raise ValueError('MULTIPLE_SCORE')
            missing[group]=not rr;v=rr[0]['correct'] if rr else None
            scores[group]='PASS' if v is True else 'FAIL' if v is False else 'UNVERIFIED'
        rows.append(dict(task_id=t['task_id'],**scores,missing=missing,pair=pair(scores['G'],scores['R'])))
    return dict(tasks=rows,pair_matrix=dict(Counter(x['pair'] for x in rows)),new_model_requests=0,new_scores=0,new_workers=0)

def clustered_effect(tasks,*,samples=10000,seed=2026112102):
    if not tasks:return dict(tasks=0,families=0,effect=None,ci95=None)
    families=defaultdict(list)
    for t in tasks:families[t['family_id']].append(t['completion_delta'])
    clusters=list(families.values());rng=random.Random(seed);values=[]
    for _ in range(samples):
        draws=[clusters[rng.randrange(len(clusters))] for _ in clusters]
        values.append(sum(sum(d) for d in draws)/sum(map(len,draws)))
    values.sort();n=len(values)
    return dict(tasks=len(tasks),families=len(clusters),effect=sum(t['completion_delta'] for t in tasks)/len(tasks),
        ci95=[values[int(.025*(n-1))],values[int(.975*(n-1))]],method='paired task means, original/template-family cluster percentile bootstrap',
        interpretability='One family: no between-family uncertainty estimated' if len(clusters)==1 else 'Exploratory panel-specific interval')

def episode(root,t,arm,rep,states=None):
    folder=root/'real_01/episodes'/t['task_id']/f'r{rep}'/arm
    locks=[r['payload'] for r in records(folder/'controller.jsonl') if r['kind']=='MATH_ANSWER_LOCKED']
    if len(locks)>1:raise ValueError('MULTIPLE_LOCKS')
    lock=locks[0] if locks else None;scorefile=folder/'score.json'
    score=json.loads(scorefile.read_text()) if scorefile.exists() else None
    if lock and fingerprint({k:v for k,v in lock.items() if k!='locked_sha256'})!=lock['locked_sha256']:raise ValueError('LOCK_DRIFT')
    if score and (not lock or score['locked_sha256']!=lock['locked_sha256']):raise ValueError('UNBOUND_SCORE')
    requests=records(folder/'requests.jsonl');tools=records(folder/'tools.jsonl')
    req={r['payload']['request_id']:r['payload'] for r in requests if r['kind']=='NO_GOLD_REQUEST'}
    raw={r['payload']['request_id']:r['payload']['response'] for r in requests if r['kind']=='RAW_RESPONSE'}
    starts={r['payload']['call_id']:r['payload'] for r in tools if r['kind']=='FROZEN_CALL_STARTED'}
    ends={r['payload']['call_id']:r['payload'] for r in tools if r['kind']=='FROZEN_CALL_FINISHED'}
    usage=Counter();calls=[];shown=set()
    for rid,q in req.items():
        body=json.loads(q['wire']['messages'][1]['content']);shown.update(c['operation_id'] for c in body['catalog'])
        rr=raw.get(rid)
        if not rr:continue
        for k in ('prompt_tokens','completion_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens','total_tokens'):
            usage[k]+=rr.get('usage',{}).get(k,0)
        try:a=json.loads(rr['choices'][0]['message']['content'])
        except (ValueError,KeyError,TypeError):continue
        if not isinstance(a,dict) or a.get('action')!='call':continue
        i=int(rid.rsplit('/s',1)[1]);prefix=rid.rsplit('/s',1)[0];cid=prefix+f'/tool{i}';nextid=prefix+f'/s{i+1}'
        start=starts.get(cid);end=ends.get(cid);follow=req.get(nextid)
        transcript=json.loads(follow['wire']['messages'][1]['content'])['transcript'] if follow else []
        feedback=transcript[-1]['feedback'] if transcript else None
        delivered=bool(end and follow and feedback==end['public_result'] and nextid in raw)
        calls.append(dict(call_id=cid,operation_id=a.get('operation_id'),arguments=a.get('arguments'),
            source_sha256=start.get('source_sha256') if start else None,contract_sha256=start.get('contract_sha256') if start else None,
            selected=True,started=start is not None,returned=end is not None,worker_status=end.get('worker_status') if end else 'NOT_EXECUTED_OR_UNKNOWN',
            returned_value=end['public_result'].get('value') if end else None,public_feedback=feedback,
            result_delivered_to_actor=delivered,followup_request_id=nextid if follow else None,
            worker_seconds=end.get('worker_seconds',0) if end else 0,host_seconds=end.get('seconds',0) if end else 0,
            parameter_semantics='PENDING_POSTRUN_PUBLIC_SEMANTIC_AUDIT',return_interpretation='PENDING_POSTRUN_PUBLIC_SEMANTIC_AUDIT',
            control_call_not_automatically_wrong=True,tool_receipt=str(folder/'tools.jsonl')))
    missing=not score;verdict=score.get('math_verdict','UNVERIFIED') if score else 'UNVERIFIED'
    delivery=lock.get('delivery_status') if lock else 'NO_FINAL'
    stopfile=folder/'interruption.json'
    stop=json.loads(stopfile.read_text()) if stopfile.exists() else {}
    execution=lock.get('execution_status') if lock else stop.get('execution_status','NOT_RUN')
    hit=usage['prompt_cache_hit_tokens'];miss=usage['prompt_tokens']-hit
    consumed=[rid for rid in req if states is not None and states.get(rid,{}).get('kind')=='model' and states[rid]['status']!='not_sent']
    return dict(task_id=t['task_id'],group=arm,repeat=rep,delivery_status=delivery,math_verdict=verdict,
        execution_status=execution,score_receipt_missing=missing,locked=lock is not None,
        verified_complete=delivery=='VALID_FINAL' and verdict=='PASS',
        final_answer=lock.get('final_answer') if lock else None,
        actor_requests=len(consumed) if states is not None else len(req),request_intents=len(req),received_responses=len(raw),usage=dict(usage),
        ledger_reservation_usd=sum(states[rid]['cost_upper_microusd'] for rid in consumed)/1e6 if states is not None else None,
        unknown_requests=[rid for rid in consumed if states[rid]['status']!='settled'] if states is not None else [],
        peak_rate_estimate_usd=(hit*.006+miss*.3+usage['completion_tokens']*1.2)/1e6,
        provider_billed_usd=None,tools_shown=sorted(shown),calls=calls,
        lock_reference=str(folder/'controller.jsonl'),score_reference=str(scorefile))

def summarize(root):
    plan=json.loads((root/'Freeze.json').read_text());metadata=json.loads((root/'Task_Metadata.json').read_text())
    from failure_evo.persistent_budget import PersistentBudget
    budget_rows=records(root/'real_01/budget.jsonl');states,_=PersistentBudget._state(budget_rows)
    episodes=[];pairs=[];tasks=[]
    for t in metadata:
        by={}
        for rep in (1,2):
            for arm in ('G','R'):
                e=episode(root,t,arm,rep,states);episodes.append(e);by[arm,rep]=e
            g,r=by['G',rep],by['R',rep]
            pairs.append(dict(task_id=t['task_id'],repeat=rep,G=g['math_verdict'],R=r['math_verdict'],
                pair=pair(g['math_verdict'],r['math_verdict']),score_receipt_missing={a:by[a,rep]['score_receipt_missing'] for a in ('G','R')},
                completion_delta=int(r['verified_complete'])-int(g['verified_complete']),
                format_improved=g['delivery_status']!='VALID_FINAL' and r['delivery_status']=='VALID_FINAL',
                format_degraded=g['delivery_status']=='VALID_FINAL' and r['delivery_status']!='VALID_FINAL',
                infrastructure_incomplete=any(by[a,rep]['execution_status'] in {'NOT_RUN','MODEL_UNKNOWN','SYSTEM_ERROR','RUN_BUDGET_STOP'} for a in ('G','R'))))
        means={a:sum(by[a,r]['verified_complete'] for r in (1,2))/2 for a in ('G','R')}
        tasks.append(dict(t,completion_mean=means,completion_delta=means['R']-means['G']))
    strata={}
    for field in ('panel','mechanism_stratum','direct_or_compositional'):
        for value in sorted({t[field] for t in tasks}):
            selected=[t for t in tasks if t[field]==value]
            effect=clustered_effect(selected,samples=plan['analysis']['bootstrap_samples'],seed=plan['analysis']['bootstrap_seed'])
            effect['G_completion_rate']=sum(t['completion_mean']['G'] for t in selected)/len(selected)
            effect['R_completion_rate']=sum(t['completion_mean']['R'] for t in selected)/len(selected)
            strata[field+':'+value]=effect
    for panel in sorted({t['panel'] for t in tasks}):
        for mechanism in sorted({t['mechanism_stratum'] for t in tasks if t['panel']==panel}):
            selected=[t for t in tasks if t['panel']==panel and t['mechanism_stratum']==mechanism]
            strata[panel+'/'+mechanism]=clustered_effect(selected,samples=plan['analysis']['bootstrap_samples'],seed=plan['analysis']['bootstrap_seed'])
    totals={}
    for arm in ('G','R'):
        ee=[e for e in episodes if e['group']==arm];calls=[c for e in ee for c in e['calls']]
        totals[arm]=dict(episodes=len(ee),verified_complete=sum(e['verified_complete'] for e in ee),
            completion_rate=sum(e['verified_complete'] for e in ee)/len(ee),
            math=dict(Counter(e['math_verdict'] for e in ee)),delivery=dict(Counter(e['delivery_status'] for e in ee)),execution=dict(Counter(e['execution_status'] for e in ee)),
            missing_scores=sum(e['score_receipt_missing'] for e in ee),actor_requests=sum(e['actor_requests'] for e in ee),
            usage={k:sum(e['usage'].get(k,0) for e in ee) for k in ('prompt_tokens','completion_tokens','total_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens')},
            tool_selected=len(calls),worker_started=sum(c['started'] for c in calls),worker_returned=sum(c['returned'] for c in calls),
            result_followed=sum(c['result_delivered_to_actor'] for c in calls),worker_seconds=sum(c['worker_seconds'] for c in calls),
            host_seconds=sum(c['host_seconds'] for c in calls),peak_rate_estimate_usd=sum(e['peak_rate_estimate_usd'] for e in ee),
            ledger_reservation_usd=sum(e['ledger_reservation_usd'] or 0 for e in ee),unknown_requests=sum(len(e['unknown_requests']) for e in ee))
    bounds={}
    for panel in sorted({t['panel'] for t in tasks}):
        ids={t['task_id'] for t in tasks if t['panel']==panel};ee=[e for e in episodes if e['task_id'] in ids];gb={}
        for arm in ('G','R'):
            rows=[e for e in ee if e['group']==arm];n=len(rows);p=sum(e['verified_complete'] for e in rows)
            u=sum(e['math_verdict']=='UNVERIFIED' and (e['delivery_status']=='VALID_FINAL' or not e['locked']) for e in rows)
            gb[arm]=[p/n,(p+u)/n]
        bounds[panel]=dict(group_completion_bounds=gb,R_minus_G=[gb['R'][0]-gb['G'][1],gb['R'][1]-gb['G'][0]])
    repeat={str(r):dict(Counter(p['pair'] for p in pairs if p['repeat']==r)) for r in (1,2)}
    complete=all(e['locked'] and not e['score_receipt_missing'] for e in episodes)
    return dict(status='COMPLETE' if complete else 'INCOMPLETE',run_id=plan['run_id'],protocol_sha256=fingerprint(plan),
        summary=dict(tasks=len(tasks),panels=dict(Counter(t['panel'] for t in tasks)),families=len({t['family_id'] for t in tasks}),groups=totals,
            pair_matrix=dict(Counter(p['pair'] for p in pairs)),format_improvements=sum(p['format_improved'] for p in pairs),
            format_degradations=sum(p['format_degraded'] for p in pairs),repeat_pair_matrix=repeat,uncertainty_bounds=bounds,
            budget_entries=len(states),unknown_or_pending=[rid for rid,s in states.items() if s['status'] not in ('settled','not_sent')],
            fixed_panel_only=True,no_evaluation_learning=True),strata=strata,tasks=tasks,pairs=pairs,episodes=episodes)

def main():
    p=argparse.ArgumentParser();p.add_argument('--run',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    result=summarize(a.run);a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(canonical(result)+'\n')
    print(canonical({'status':result['status'],'tasks':result['summary']['tasks']}))
if __name__=='__main__':main()
