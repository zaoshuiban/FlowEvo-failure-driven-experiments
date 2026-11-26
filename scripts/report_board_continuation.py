"""Read-only extraction of the frozen panel; never calls a model or Worker."""
from collections import Counter
import json
from pathlib import Path

import continue_board_counting_transfer as c
from failure_evo.math_acquisition import require_lock
from failure_evo.run_health import trusted_usage
from failure_evo.pilot_runtime import write_json


def usage(responses,actor=True):
    values=[trusted_usage(x) for x in responses]
    known=[x for x in values if x]
    result=dict(complete_responses=len(responses),known_usage_responses=len(known),
        input_tokens=sum(x['input_tokens'] for x in known),output_tokens=sum(x['output_tokens'] for x in known),
        unknown_usage_responses=len(responses)-len(known))
    rates=(.30,1.20,.006) if actor else (1.32,3.96,.044)
    result['peak_uncached_estimate_usd']=(result['input_tokens']*rates[0]+result['output_tokens']*rates[1])/1e6
    result['cache_adjusted_peak_estimate_usd']=sum(
        (x['usage'].get('prompt_cache_hit_tokens',0)*rates[2]+
         x['usage'].get('prompt_cache_miss_tokens',x['usage'].get('prompt_tokens',0))*rates[0]+
         x['usage'].get('completion_tokens',0)*rates[1])/1e6 for x in responses if trusted_usage(x))
    return result


def pair_summary(pairs):
    def interval(s):return (1,1) if s=='PASS' else (0,0) if s=='FAIL' else (0,1)
    lower=upper=0
    for row in pairs:
        a,b=interval(row['R']),interval(row['B']);lower+=a[0]-b[1];upper+=a[1]-b[0]
    return dict(tasks=len(pairs),paired=dict(Counter(x['outcome'] for x in pairs)),
        statuses={g:dict(Counter(x[g] for x in pairs)) for g in ('B','R')},
        success_difference_bounds=[lower,upper],
        complete_pairs=sum(x['outcome']!='UNVERIFIED_OR_MISSING' for x in pairs),
        no_population_precision_claim=True)


def snapshot():
    plan=c.verify();schedule=c.read(c.RUN/'Schedule.json');records=[]
    meta={x['task_id']:x for x in c.read(c.RUN/'Future_Task_Manifest.json')}
    baseline_ids={x['primitive_id'] for x in c.old.base()}
    enhanced=c.read(c.RUN/'Enhanced/Cards.json') if (c.RUN/'Enhanced/Cards.json').exists() else []
    semantic_path=c.RUN/'postrun/Call_Semantic_Review.json'
    semantic=c.read(semantic_path) if semantic_path.exists() else {}
    for item in schedule:
        folder=c.LIVE/'episodes'/item['task_id']/item['group']
        requests=c.rows(folder/'requests.jsonl');events=c.rows(folder/'tools.jsonl');obs=c.rows(folder/'invocation_stages.jsonl')
        wires={x['payload']['request_id']:x['payload']['wire'] for x in requests if x['kind']=='NO_GOLD_REQUEST'}
        raws={x['payload']['request_id']:x['payload']['response'] for x in requests if x['kind']=='RAW_RESPONSE'}
        status='NOT_STARTED' if not wires else 'INFRASTRUCTURE_MISSING_OR_RUNNING';answer=None
        if (folder/'Locked.json').exists():
            lock=c.read(folder/'Locked.json');require_lock(lock,folder/'controller.jsonl');answer=lock['final_answer'];status='LOCKED_UNSCORED'
            if (folder/'score.json').exists():status=c.read(folder/'score.json')['math_verdict']
        calls=[];catalog=c.old.catalog(c.old.base() if item['group']=='B' else enhanced)
        for i in range(2):
            rid=item['episode_id']+f'/s{i}';following=item['episode_id']+f'/s{i+1}'
            if rid not in raws or rid not in wires:continue
            raw=raws[rid]['choices'][0]['message'].get('content','');body=json.loads(wires[rid]['messages'][1]['content'])
            follow=None
            if following in wires:
                transcript=json.loads(wires[following]['messages'][1]['content'])['transcript']
                if len(transcript)>i:follow=transcript[i]['feedback']
            call_id=item['episode_id']+f'/tool{i}'
            with c.old.observation.scope():
                stages=c.old.observation.call_stages(raw,remaining=4-i,catalog=catalog,tool_events=events,
                    observations=obs,call_id=call_id,followup_feedback=follow,baseline_ids=baseline_ids,
                    semantic_review=semantic.get(call_id),delivered_catalog=body['catalog'])
            if stages['legal_call_message'] or stages['call_intent']['recognizable_call_intent']:
                try:action=json.loads(raw)
                except ValueError:action=None
                calls.append(dict(call_id=call_id,request_id=rid,action=action,stages=stages,
                    source_wire_ref=str(folder/'requests.jsonl'),worker_ref=str(folder/'invocation_stages.jsonl')))
        totals=usage(list(raws.values()))
        totals['request_records']=len(wires)
        totals['worker_calls']=sum(x['kind']=='FROZEN_CALL_STARTED' for x in events)
        totals['worker_host_seconds']=sum(x['payload'].get('seconds',0) for x in events if x['kind']=='FROZEN_CALL_FINISHED')
        totals['worker_seconds']=sum(x['payload'].get('worker_seconds',0) for x in events if x['kind']=='FROZEN_CALL_FINISHED')
        records.append(dict(item,status=status,answer=answer,usage=totals,calls=calls,
            locked_ref=str(folder/'Locked.json'),score_ref=str(folder/'score.json'),
            family_group=meta[item['task_id']]['family_group']))
    pairs=[]
    for tid,m in meta.items():
        by={x['group']:x for x in records if x['task_id']==tid};a,b=by['R']['status'],by['B']['status']
        outcome=('BOTH_PASS' if a==b=='PASS' else 'BOTH_FAIL' if a==b=='FAIL' else 'ONLY_R' if a=='PASS' else 'ONLY_B') if a in {'PASS','FAIL'} and b in {'PASS','FAIL'} else 'UNVERIFIED_OR_MISSING'
        pairs.append(dict(task_id=tid,stratum=m['stratum'],family_id=m['family_id'],family_group=m['family_group'],
            B=b,R=a,B_answer=by['B']['answer'],R_answer=by['R']['answer'],outcome=outcome,
            cost_comparable=all(by[g]['usage']['complete_responses']==by[g]['usage']['known_usage_responses']==4 for g in ('B','R'))))
    groups={}
    for g in ('B','R'):
        rs=[x for x in records if x['group']==g]
        groups[g]=dict(statuses=dict(Counter(x['status'] for x in rs)),
            usage={key:sum(x['usage'][key] for x in rs) for key in rs[0]['usage']},
            legal_calls=sum(call['stages']['legal_call_message'] for x in rs for call in x['calls']),
            increment_executions=sum(call['stages']['worker_call_entered'] and call['stages']['tool_origin']=='INCREMENT' for x in rs for call in x['calls']))
    teachers=[]
    for job,n in c.ATTEMPTS.items():
        for i in range(n):
            f=c.teacher_folder(job,i)
            if not (f/'request.json').exists():continue
            raw=c.read(f/'response.json') if (f/'response.json').exists() else None
            teachers.append(dict(request_id=c.physical(job,i),job_id=job,attempt=i,complete=raw is not None,
                finish_reason=raw['choices'][0]['finish_reason'] if raw else None,
                usage=usage([raw],actor=False) if raw else None,
                reasoning_tokens=raw.get('usage',{}).get('completion_tokens_details',{}).get('reasoning_tokens') if raw else None))
    result=dict(run_id=c.RUN.name,parent_run=c.PARENT.name,records=records,pairs=pairs,groups=groups,
        full_panel=pair_summary(pairs),strata={s:pair_summary([x for x in pairs if x['stratum']==s]) for s in ('related','controls')},
        task_count=24,text_family_count=len({x['family_id'] for x in pairs}),
        known_family_groups=len({x['family_group'] for x in pairs}),original_contest_lineage_not_fully_verified=True,
        planned_episodes=48,teachers=teachers,budget=c.account(plan).snapshot(),
        current_training_reused=12,training_rerun=0,report_model_requests=0,report_worker_calls=0)
    write_json(c.RUN/'postrun/Result_Snapshot.json',result)
    print(c.canonical(dict(groups={g:groups[g]['statuses'] for g in groups},
        paired=result['full_panel']['paired'],calls={g:(groups[g]['legal_calls'],groups[g]['increment_executions']) for g in groups},
        budget_calls=result['budget']['calls'])))
    return result


if __name__=='__main__':snapshot()
