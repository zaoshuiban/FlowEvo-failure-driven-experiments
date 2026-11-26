"""Read-only postlock analysis; no learning, model calls or private rescoring."""
import collections
import json
import random
import time
from pathlib import Path
import prepare_natural_failure_acquisition as p
from failure_evo.contracts import fingerprint,canonical
from failure_evo.pilot_runtime import write_json

LIVE=p.RUN/'real_01'
def read_if(path,default):return p.read(path) if Path(path).exists() else default
def records(path):return [json.loads(l) for l in Path(path).read_text().splitlines() if l.strip()] if Path(path).exists() else []

def paired_statistics(pairs,*,samples=10000):
    names={('PASS','PASS'):'both_correct',('FAIL','FAIL'):'both_wrong',('FAIL','PASS'):'confirmed_gain',('PASS','FAIL'):'confirmed_loss'}
    counts=collections.Counter(names.get((r['B'],r['B+F']),'unverified_or_incomplete') for r in pairs)
    for name in list(names.values())+['unverified_or_incomplete']:counts.setdefault(name,0)
    n=len(pairs)
    if not n:return dict(pairs=0,counts=dict(counts),effect=None)
    changes=[int(r['B+F']=='PASS')-int(r['B']=='PASS') for r in pairs]
    clusters=collections.defaultdict(list)
    for r,delta in zip(pairs,changes):clusters[r['family_id']].append(delta)
    groups=list(clusters.values());rng=random.Random(2026112205);boot=[]
    for _ in range(samples):
        chosen=[groups[rng.randrange(len(groups))] for _ in groups]
        boot.append(sum(map(sum,chosen))/sum(map(len,chosen)))
    boot.sort()
    lower=sum(int(r['B+F']=='PASS')-(1 if r['B']=='UNVERIFIED' else int(r['B']=='PASS')) for r in pairs)/n
    upper=sum((1 if r['B+F']=='UNVERIFIED' else int(r['B+F']=='PASS'))-int(r['B']=='PASS') for r in pairs)/n
    return dict(pairs=n,counts=dict(counts),B_verified_complete=sum(r['B']=='PASS' for r in pairs),
        BF_verified_complete=sum(r['B+F']=='PASS' for r in pairs),verified_completion_rate_difference=sum(changes)/n,
        cluster_bootstrap_95pct=[boot[int(.025*samples)],boot[min(samples-1,int(.975*samples))]],
        mathematical_correctness_bounds_with_unverified=[lower,upper],
        unverified_B_correct_F=sum(r['B']=='UNVERIFIED' and r['B+F']=='PASS' for r in pairs),
        correct_B_unverified_F=sum(r['B']=='PASS' and r['B+F']=='UNVERIFIED' for r in pairs),
        unit='predeclared natural task, clustered by known text/source family; residual original-lineage uncertainty remains')

def tool_evidence(folder,new_shas):
    toolrows=records(folder/'tools.jsonl');requests=[r['payload'] for r in records(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
    started={r['payload']['call_id']:r['payload'] for r in toolrows if r['kind']=='FROZEN_CALL_STARTED'}
    result=[]
    for r in toolrows:
        if r['kind']!='FROZEN_CALL_FINISHED':continue
        done=r['payload'];start=started[done['call_id']];public=done['public_result']
        delivered=[];value_delivered=[]
        for q in requests:
            transcript=json.loads(q['wire']['messages'][1]['content'])['transcript']
            if any(t['feedback']==public or t['feedback'].get('omitted') is True and t['feedback'].get('sha256')==fingerprint(public) for t in transcript):delivered.append(q['request_id'])
            if 'value' in public and any(t['feedback']==public for t in transcript):value_delivered.append(q['request_id'])
        result.append(dict(call_id=done['call_id'],operation_id=start['operation_id'],source_sha256=start['source_sha256'],
            contract_sha256=start['contract_sha256'],arguments=start['arguments'],worker_status=done['worker_status'],
            public_result=public,public_record_delivered=bool(delivered),returned_value_delivered=bool(value_delivered),
            followup_request_ids=delivered,seconds=done['seconds'],worker_seconds=done['worker_seconds'],
            new_learning_artifact=start['source_sha256'] in new_shas,
            interpretation='Delivery to a request is not proof of reasoning use or complete task correctness.'))
    return result

def actor_usage(folder):
    rows=[r['payload'] for r in records(folder/'response_cache.jsonl')]
    usage=collections.Counter()
    for row in rows:
        u=row['response']['usage'];usage['requests']+=1
        usage['input_tokens']+=u['prompt_tokens'];usage['output_tokens']+=u['completion_tokens']
    usage['peak_usage_cost_upper_usd']=(usage['input_tokens']*.30+usage['output_tokens']*1.20)/1e6
    return dict(usage)

def report():
    begin=time.monotonic();p.OUT.mkdir(parents=True,exist_ok=True)
    completion=read_if(LIVE/'Completion.json',{})
    events=read_if(LIVE/'Training_Source_Events.json',[]);results=read_if(LIVE/'Learning_Results.json',[])
    frozen=read_if(LIVE/'Frozen_Enhanced_Library.json',{})
    new=frozen.get('new_cards',[]);new_shas={c['source_sha256'] for c in new}
    episodes=[];pairs=[];usage_by_arm={a:collections.Counter() for a in ('B','B+F')}
    metadata=p.read(p.RUN/'FutureEval_Metadata.json')
    for meta in metadata:
        tid=meta['task_id'];pair=dict(task_id=tid,family_id=meta['family_id'],domain=meta['domain'],dataset=meta['dataset_stratum'],
            source_collection=meta.get('source_collection'),lineage_status=meta['lineage_status'])
        for arm in ('B','B+F'):
            folder=LIVE/'episodes/D'/tid/arm;score=read_if(folder/'score.json',{})
            pair[arm]=score.get('math_verdict','UNVERIFIED')
            lock=read_if(folder/'Locked.json',{})
            if lock:
                use=actor_usage(folder);calls=tool_evidence(folder,new_shas)
                selections=[]
                for index,response in enumerate(lock['responses']):
                    try:action=json.loads(response['text'])
                    except (ValueError,TypeError):continue
                    if isinstance(action,dict) and action.get('action')=='call':
                        feedback=lock['public_transcript'][index]['feedback'] if index<len(lock['public_transcript']) else None
                        selections.append(dict(request_slot=index,operation_id=action.get('operation_id'),arguments=action.get('arguments'),public_feedback=feedback))
                use['actor_tool_selections']=len(selections)
                use['worker_calls']=len(calls);use['worker_seconds']=sum(c['worker_seconds'] for c in calls)
                usage_by_arm[arm].update(use)
                episodes.append(dict(task_id=tid,group=arm,final_answer=lock.get('final_answer'),
                    delivery_status=lock['delivery_status'],math_verdict=pair[arm],
                    lock_reference=str(folder/'Locked.json'),score_reference=str(folder/'score.json') if score else None,
                    catalog_displayed_operations=len(read_if(folder/'Library_Identity.json',{}).get('catalog',[])),
                    usage=use,actor_tool_selections=selections,actual_tool_calls=calls))
        pairs.append(pair)
    has_evaluation=bool(episodes)
    stats=paired_statistics(pairs) if has_evaluation else dict(status='NOT_EVALUATED',planned_tasks=200)
    sensitivity=paired_statistics([dict(r,family_id=r['dataset']+'/'+str(r['source_collection'] or r['domain'])) for r in pairs]) if has_evaluation else None
    annotations=read_if(LIVE/'Future_Opportunity_Annotations.json',None)
    opportunity=dict(status='UNANNOTATED_NO_APPLICABILITY_INFERENCE_FROM_NONUSE')
    if annotations is not None:
        if annotations.get('frozen_library_sha256')!=fingerprint(frozen):raise ValueError('OPPORTUNITY_LIBRARY_BINDING')
        labels=annotations['labels']
        expected={(m['task_id'],c['primitive_id']) for m in metadata for c in new}
        if {(x['task_id'],x['operation_id']) for x in labels}!=expected or len(labels)!=len(expected):raise ValueError('COMPLETE_OPPORTUNITY_PANEL_REQUIRED')
        if any(x['label'] not in {'APPLICABLE','NOT_APPLICABLE','UNCERTAIN'} or not x.get('reason') for x in labels):raise ValueError('OPPORTUNITY_LABEL_CONTRACT')
        opportunity=dict(status='HOST_ANNOTATED_AFTER_LIBRARY_FREEZE',counts=dict(collections.Counter(x['label'] for x in labels)),
            reviewer=annotations['reviewer'],scope='public problem and frozen contract; no labels delivered to Actor or learning')
    funnel=dict(planned_training_tasks=200,training_tasks_recorded=len(events),
        scoreable=sum(e['final_math_verdict'] in {'PASS','FAIL'} for e in events),
        confirmed_final_errors=sum(e['final_math_verdict']=='FAIL' for e in events),
        confirmed_recoveries=sum(e['recovered_failure'] for e in events),
        unverified_or_engineering=sum(e['final_math_verdict']=='UNVERIFIED' for e in events),
        selected_jobs=len(read_if(LIVE/'Selected_Learning_Sources.json',[])),completed_jobs=len(results),
        validated_artifacts=len(new),
        model_proposed_programmable_jobs=sum(any(a.get('candidate',{}).get('code') for a in r.get('attempt_records',[])) for r in results),
        programmatic_opportunity_assessment='Model job decides candidate/decline; selected-source count is not evidence all selected sources are programmatically suitable.')
    selection_counts=collections.Counter(r.get('status') for r in results)
    teacher_receipts=[p.read(path) for path in (LIVE/'learning_channel/requests').glob('*/*/teacher/*/receipt.json')]
    teacher_raw=list((LIVE/'learning_channel/requests').glob('*/*/teacher/*/request.json'))
    actor_totals=collections.Counter()
    for path in (LIVE/'episodes').glob('*/*/*/response_cache.jsonl'):actor_totals.update(actor_usage(path.parent))
    execution_receipts=[p.read(path) for path in (LIVE/'learning_execution/executions').rglob('result.json')]
    costs=dict(actor_total=dict(actor_totals),teacher_requests_reserved=len(teacher_raw),teacher_requests_received=len(teacher_receipts),
        teacher_tokens=sum(r['usage']['total_tokens'] for r in teacher_receipts),
        teacher_peak_usage_cost_upper_usd=sum(r['price_bound_microusd'] for r in teacher_receipts)/1e6,
        evaluation_by_group={a:dict(v) for a,v in usage_by_arm.items()},
        evaluation_difference={k:usage_by_arm['B+F'][k]-usage_by_arm['B'][k] for k in set(usage_by_arm['B'])|set(usage_by_arm['B+F'])},
        learning_validation_worker_calls=len(execution_receipts),learning_validation_host_seconds=sum(r['seconds'] for r in execution_receipts),
        preparation_worker_calls=p.read(p.RUN/'Preparation_Receipt.json')['real_worker_calls'],
        actual_supplier_bill_usd=None,cost_kind='usage-derived peak uncached upper; ledger reservations and invoice are distinct',
        historical_L0_cost='Sunk acquisition/selection cost; prior reports retained, not claimed as this round learning cost.')
    if (LIVE/'budget.jsonl').exists():
        costs['ledger_reserved_or_charged']=p.account(LIVE/'budget.jsonl',p.read(p.RUN/'Freeze.json')).snapshot()
    if not new and completion.get('status')=='NO_EVALUABLE_ACQUIRED_TREATMENT':decision='获取阶段未形成可评价处理；保留未来池，按来源—生成—验证漏斗定位。'
    elif not completion:decision='实验尚未完整结束；不据部分结果调候选、换题或改提示。'
    elif stats.get('counts',{}).get('confirmed_gain',0)>stats.get('counts',{}).get('confirmed_loss',0):decision='观察到确定配对净收益；结合使用机会、来源差异与置信区间判断是否准备正式选题比较。'
    else:decision='当前面板未显示确定配对净收益；依据调用、参数、返回使用及成本定位，禁止制造参数变体替代主结果。'
    result=dict(status=completion.get('status','NOT_COMPLETE'),name=p.RUN.name,scope='自然任务失败获取与固定学习库的未来任务增量实验',
        formal_training_planned=200,formal_future_planned=200,future_tasks_with_episode=len({e['task_id'] for e in episodes}),
        full_future_denominator=200,training_funnel=funnel,learning_statuses=dict(selection_counts),learning_jobs=results,
        new_artifact_catalog=p.catalog(new),opportunity=opportunity,paired=stats,
        source_collection_cluster_sensitivity=sensitivity,pairs=pairs if has_evaluation else [],
        episodes=episodes,costs=costs,decision=decision,old_results_changed=False,
        original_lineage_independence='UNCONFIRMED; exact/number-masked/near-text exclusions and versioned dataset identities recorded.',
        native_success_learning='NOT_CONNECTED; no ordinary-success updates in training/evaluation',
        no_claims=['failure selection superior to task-only/success learning','program superior to text experience','complete cumulative native FlowEvo advantage'],
        reporting_host_seconds=time.monotonic()-begin)
    write_json(p.OUT/'Natural_Failure_Transfer_Result.json',result)
    lines=['# 自然失败获取与未来任务增量结果','',f"状态：`{result['status']}`。",'',
        f"自然训练计划 200 题，已记录 {len(events)} 题；未来评价计划 200 题，已实际运行 {result['future_tasks_with_episode']} 题。",
        f"确认最终错误 {funnel['confirmed_final_errors']}，可信候选错误后恢复 {funnel['confirmed_recoveries']}；启动 {funnel['selected_jobs']} 个学习作业，形成 {len(new)} 个受限可调用产物。",
        f"使用机会标注：{opportunity['status']}。完整配对：`{canonical(stats)}`。",
        f"本轮 Actor 请求 {actor_totals['requests']}，学习请求已记录 {len(teacher_raw)}；实际账单不可核验时不填写实付金额。",
        '',decision,'',
        '两个旧程序属于两组共同 L0，其收益不计作本轮新增学习。阶段 A 不进入正式效果样本；格式或未完成交付不当作已确认数学错误。',
        '来源验证与参数参考包含已记录的宿主审查；不称为全自动学习。自然题的原始竞赛谱系仍有不确定性。',
        '逐题锁定、评分、真实调用、模型生成与修订、成本及未验证边界见同目录机器可读结果。']
    (p.OUT/'Natural_Failure_Transfer_Result.md').write_text('\n'.join(lines)+'\n')
    return dict(status=result['status'],funnel=funnel,paired=stats,costs=costs)
