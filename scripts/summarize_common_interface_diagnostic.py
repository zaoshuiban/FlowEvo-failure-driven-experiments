"""Read existing locks, receipts and ledger. No model, Worker or grading."""
import json
from collections import Counter
from pathlib import Path
from summarize_artifact_transfer_v2 import records, episode, pair, clustered_effect
from failure_evo.contracts import fingerprint, canonical
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.math_diagnostic_protocol import validate_actor_messages

def read(path):
    return json.loads(Path(path).read_text())

def summarize(root):
    plan=read(root/'Freeze.json');metadata=read(root/'Task_Metadata.json')
    states,_=PersistentBudget._state(records(root/'real_01/budget.jsonl'))
    imports=read(root/'Import_Results.json')
    catalog=sorted([dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
        contract_sha256=fingerprint(c['operation_contracts'][c['helper_name']]),
        contract=c['operation_contracts'][c['helper_name']])
        for x in imports for c in x['compiled_operations']],key=lambda x:x['operation_id'])
    public={t['task_id']:t['problem'] for t in read(root/'Public_Tasks.json')}
    episodes=[];tasks=[];pairs=[];wire_count=0;score_barriers=0
    for task in metadata:
        by={};lock_times=[];score_times=[]
        for arm in ('G','R'):
            e=episode(root,task,arm,1,states);folder=root/'real_01/episodes'/task['task_id']/'r1'/arm
            locks=[r for r in records(folder/'controller.jsonl') if r['kind']=='MATH_ANSWER_LOCKED']
            lock=locks[0]['payload'] if locks else None
            if locks:lock_times.append(locks[0]['at'])
            sc=read(folder/'score.json') if (folder/'score.json').exists() else None
            if sc:score_times.append(sc['scored_at'])
            e.update(diagnostic_stratum=task['diagnostic_stratum'],mechanism_stratum=task['mechanism_stratum'],
                draft_answer=lock.get('draft_answer') if lock else None,
                draft_math_verdict=sc['draft_math_verdict'] if sc else 'UNVERIFIED',
                final_explanation=lock.get('explanation') if lock else None,
                scheduled_requests_completed=bool(lock and lock['model_calls']==4),
                final_check_received=bool(lock and len(lock['responses'])==4))
            e['draft_final_pair']=pair(e['draft_math_verdict'],e['math_verdict'])
            transcript=lock['public_transcript'] if lock else None
            for row in records(folder/'requests.jsonl'):
                if row['kind']!='NO_GOLD_REQUEST':continue
                q=row['payload'];body=validate_actor_messages(q['wire']['messages'])
                step=int(q['request_id'].rsplit('/s',1)[1])
                if (body['problem']!=public[task['task_id']] or body['catalog']!=(catalog if arm=='R' else [])
                    or body['remaining_requests']!=4-step or transcript is not None and body['transcript']!=transcript[:step]):
                    raise ValueError('ACTUAL_PUBLIC_WIRE_DRIFT')
                wire_count+=1
            e['actual_wire_projection_verified']=True
            episodes.append(e);by[arm]=e
        if score_times:
            if len(lock_times)!=2 or min(score_times)<max(lock_times):
                raise ValueError('SCORE_BEFORE_BOTH_FINAL_LOCKS')
            score_barriers+=1
        delta=int(by['R']['verified_complete'])-int(by['G']['verified_complete'])
        pairs.append(dict(task_id=task['task_id'],pair=pair(by['G']['math_verdict'],by['R']['math_verdict']),
            completion_delta=delta,missing_scores={a:by[a]['score_receipt_missing'] for a in ('G','R')}))
        old={a:sum(h['math_verdict']=='PASS' for h in task['historical_episodes'] if h['group']==a)/2 for a in ('G','R')}
        tasks.append(dict(task,completion_mean={a:int(by[a]['verified_complete']) for a in ('G','R')},
            completion_delta=delta,historical_completion_mean=old,
            historical_gap=old['R']-old['G']))
    strata={}
    for field in ('diagnostic_stratum','mechanism_stratum','direct_or_compositional'):
        for value in sorted({t[field] for t in tasks}):
            tt=[t for t in tasks if t[field]==value];ids={t['task_id'] for t in tt}
            effects=clustered_effect(tt,samples=plan['analysis']['bootstrap_samples'],seed=plan['analysis']['bootstrap_seed'])
            effects.update(G_success=sum(t['completion_mean']['G'] for t in tt),
                R_success=sum(t['completion_mean']['R'] for t in tt),
                old_G_rate=sum(t['historical_completion_mean']['G'] for t in tt)/len(tt),
                old_R_rate=sum(t['historical_completion_mean']['R'] for t in tt)/len(tt),
                pair_matrix=dict(Counter(p['pair'] for p in pairs if p['task_id'] in ids)))
            strata[field+':'+value]=effects
    groups={}
    for arm in ('G','R'):
        ee=[e for e in episodes if e['group']==arm];calls=[c for e in ee for c in e['calls']]
        groups[arm]=dict(episodes=len(ee),successes=sum(e['verified_complete'] for e in ee),
            math=dict(Counter(e['math_verdict'] for e in ee)),delivery=dict(Counter(e['delivery_status'] for e in ee)),
            execution=dict(Counter(e['execution_status'] for e in ee)),missing_scores=sum(e['score_receipt_missing'] for e in ee),
            actor_requests=sum(e['actor_requests'] for e in ee),fixed_four_completed=sum(e['scheduled_requests_completed'] for e in ee),
            final_checks_received=sum(e['final_check_received'] for e in ee),
            usage={k:sum(e['usage'].get(k,0) for e in ee) for k in ('prompt_tokens','completion_tokens','total_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens')},
            tool_selected=len(calls),worker_started=sum(c['started'] for c in calls),
            result_followed=sum(c['result_delivered_to_actor'] for c in calls),
            worker_status=dict(Counter(c['worker_status'] for c in calls)),
            worker_seconds=sum(c['worker_seconds'] for c in calls),host_seconds=sum(c['host_seconds'] for c in calls),
            draft_final_matrix=dict(Counter(e['draft_final_pair'] for e in ee)),
            peak_rate_estimate_usd=sum(e['peak_rate_estimate_usd'] for e in ee),
            ledger_reservation_usd=sum(e['ledger_reservation_usd'] or 0 for e in ee),supplier_actual_billed_usd=None,
            old_selected_panel_success_rate=sum(t['historical_completion_mean'][arm] for t in tasks)/len(tasks))
    bounds={}
    for arm in ('G','R'):
        ee=[e for e in episodes if e['group']==arm];p=sum(e['verified_complete'] for e in ee)
        u=sum(e['math_verdict']=='UNVERIFIED' and (e['delivery_status']=='VALID_FINAL' or not e['locked']) for e in ee)
        bounds[arm]=[p/len(ee),(p+u)/len(ee)]
    complete=all(e['locked'] and not e['score_receipt_missing'] for e in episodes)
    return dict(status='COMPLETE' if complete else 'INCOMPLETE',protocol_sha256=fingerprint(plan),
        run_id=plan['run_id'],scope=plan['scope'],
        summary=dict(tasks=len(tasks),families=len({t['family_id'] for t in tasks}),groups=groups,
            pair_matrix=dict(Counter(p['pair'] for p in pairs)),actual_public_wires_verified=wire_count,
            both_final_lock_score_barriers=score_barriers,
            unknown_requests=[rid for rid,s in states.items() if s['status'] not in ('settled','not_sent')],
            completion_bounds=bounds,
            R_minus_G_bounds=[bounds['R'][0]-bounds['G'][1],bounds['R'][1]-bounds['G'][0]],
            new_summary_model_calls=0,new_summary_worker_calls=0,new_summary_grades=0,
            catalog_refusal_semantic_review='REQUIRES_POSTLOCK_READING_NOT_KEYWORD_SCORING',
            natural_generalization_claim=False,additional_experiment_started=False),
        strata=strata,tasks=tasks,pairs=pairs,episodes=episodes)

def render(result):
    s=result['summary'];g=s['groups']['G'];r=s['groups']['R']
    rows=[]
    for key,value in result['strata'].items():
        if key.startswith('diagnostic_stratum:'):
            rows.append(f"|{key.split(':')[1]}|{value['tasks']}|{value['G_success']}|{value['R_success']}|{value['effect']:+.3f}|")
    return f"""# 共同接口诊断：锁定结果

状态：{result['status']}。这是已曝光开发材料的接口诊断，不是独立泛化评价。

G 完整成功 {g['successes']}/32；R {r['successes']}/32。配对：{canonical(s['pair_matrix'])}。
两组固定四次请求完成局数：G {g['fixed_four_completed']}，R {r['fixed_four_completed']}。
Actor 请求：G {g['actor_requests']}，R {r['actor_requests']}；Worker：G {g['worker_started']}，R {r['worker_started']}。
草稿→最终变化：G {canonical(g['draft_final_matrix'])}；R {canonical(r['draft_final_matrix'])}。

|诊断层|题数|G 成功|R 成功|R−G 完成率|
|---|---:|---:|---:|---:|
{chr(10).join(rows)}

模型请求数相同仍不等于计算资源或上下文 tokens 相同。两组只有第四轮最终提交被锁定；
草稿评分发生在双方锁定之后，不反馈给求解。宿主不从解释抽取答案。旧成绩未改。

同题旧版两次平均成绩、分机制差异、家族区间、用量和所有调用回执见同名 JSON。
是否仍因空目录拒算、解释与答案是否一致，需要在全批结束后核读原文；自动汇总不冒充语义判断。
单次结案后不按结果改提示或追加重跑。后续优先研究真实任务流中反复出现的计算需求，
这属于投入优先级，不是学习前必须证明迁移的资格门槛。两原程序继续保留，暂不启动 G／G＋F／G＋U。
"""
