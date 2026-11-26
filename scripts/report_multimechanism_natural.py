"""Result aggregation only: immutable locks, actual delivery receipts, strata."""
import collections
import json
import random
from pathlib import Path
import prepare_multimechanism_natural as p
from run_multimechanism_natural import records,episode_folder
from failure_evo.contracts import canonical,fingerprint
from failure_evo.pilot_runtime import write_json
from report_natural_failure_acquisition import actor_usage


def optional(path,default):return p.read(path) if Path(path).exists() else default


def statistics(rows,*,source_cluster=False):
    if not rows:return dict(paired_repeats=0,independent_tasks=0)
    labels={('PASS','PASS'):'both_pass',('FAIL','PASS'):'R_only_pass',
            ('PASS','FAIL'):'B_only_pass',('FAIL','FAIL'):'both_fail'}
    counts=collections.Counter(labels.get((r['B'],r['R']),'at_least_one_unverified') for r in rows)
    groups=collections.defaultdict(list)
    for r in rows:
        key=(r['dataset']+'/'+str(r.get('source_collection') or r['domain'])) if source_cluster else r['family_id']
        groups[key].append(int(r['R']=='PASS')-int(r['B']=='PASS'))
    rng=random.Random(2026112301);clusters=list(groups.values());boot=[]
    for _ in range(10000):
        selected=[clusters[rng.randrange(len(clusters))] for __ in clusters]
        boot.append(sum(map(sum,selected))/sum(map(len,selected)))
    boot.sort();n=len(rows)
    lower=sum(int(r['R']=='PASS')-(r['B'] in {'PASS','UNVERIFIED'}) for r in rows)/n
    upper=sum((r['R'] in {'PASS','UNVERIFIED'})-int(r['B']=='PASS') for r in rows)/n
    return dict(paired_repeats=n,independent_tasks=len({r['task_id'] for r in rows}),clusters=len(groups),
        counts={k:counts[k] for k in [*labels.values(),'at_least_one_unverified']},
        B_pass=sum(r['B']=='PASS' for r in rows),R_pass=sum(r['R']=='PASS' for r in rows),
        denominator_per_group=n,pass_rate_difference=sum(sum(v) for v in groups.values())/n,
        clustered_95pct_interval=[boot[250],boot[9750]],unverified_effect_bounds=[lower,upper],
        interpretation='Repeats are paired observations in the same task cluster, not independent natural problems.')


def call_chain(folder):
    cached={r['payload']['request_id']:r['payload'] for r in records(folder/'response_cache.jsonl')}
    sent=[r['payload'] for r in records(folder/'requests.jsonl')
          if r['kind']=='NO_GOLD_REQUEST' and r['payload']['request_id'] in cached]
    shown=json.loads(sent[0]['wire']['messages'][1]['content'])['catalog'] if sent else []
    tool=records(folder/'tools.jsonl')
    starts={r['payload']['call_id']:r['payload'] for r in tool if r['kind']=='FROZEN_CALL_STARTED'}
    calls=[]
    for r in tool:
        if r['kind']!='FROZEN_CALL_FINISHED':continue
        done=r['payload'];start=starts[done['call_id']];value=done['public_result'];delivered=[]
        for req in sent:
            transcript=json.loads(req['wire']['messages'][1]['content'])['transcript']
            if any(t.get('feedback')==value for t in transcript):delivered.append(req['request_id'])
        calls.append(dict(call_id=done['call_id'],operation_id=start['operation_id'],
            source_sha256=start['source_sha256'],contract_sha256=start['contract_sha256'],
            arguments=start['arguments'],parameter_schema_accepted=True,worker_executed=True,
            worker_status=done['worker_status'],returned_value=value.get('value'),public_error=value.get('error'),
            returned_value_delivered_to_actor=bool(delivered) and 'value' in value,
            followup_request_ids=delivered,worker_seconds=done['worker_seconds'],host_seconds=done['seconds'],
            returned_mathematical_correctness='REQUIRES_INDEPENDENT_CALL_REVIEW',
            task_parameter_mapping='REQUIRES_PUBLIC_PROBLEM_REVIEW',
            reasoning_use='NOT_PROVEN_BY_DELIVERY',execution_receipt=str(folder/'tools.jsonl')))
    return shown,calls


def report():
    plan=p.verify()
    completion=optional(p.LIVE/'Completion.json',{})
    learning=optional(p.LIVE/'Learning_Results.json',[])
    artifacts=optional(p.LIVE/'Qualified_Artifacts.json',[])
    metadata=optional(p.RUN/'Evaluation_Metadata.json',[])
    pairs=[];episodes=[];usage={g:collections.Counter() for g in ('B','R')}
    operation={}
    cards=p.base()+optional(p.RUN/'Enhanced/Cards.json',[])
    for c in cards:
        operation.setdefault(c['primitive_id'],dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
            delivered_episodes=0,selected=0,executed=0,returned=0,value_delivered=0,final_pass_with_call=0))
    manual=optional(p.RUN/'postrun/Call_Interpretation_Review.json',{})
    actual_calls=[]
    for meta in metadata:
        for repeat in range(2):
            pair=dict(task_id=meta['task_id'],repeat=repeat,family_id=meta['family_id'],
                dataset=meta['dataset_stratum'],source_collection=meta.get('source_collection'),domain=meta['domain'],
                stratum=meta['primary_stratum'],mechanism_labels=meta['mechanism_labels'])
            for group in ('B','R'):
                folder=episode_folder(p.LIVE,meta['task_id'],repeat,group)
                lock=optional(folder/'Locked.json',{});score=optional(folder/'score.json',{})
                pair[group]=score.get('math_verdict','UNVERIFIED')
                shown,calls=call_chain(folder)
                for c in shown:operation[c['operation_id']]['delivered_episodes']+=1
                selections=[]
                for index,response in enumerate(lock.get('responses',[])):
                    try:action=json.loads(response['text'])
                    except (TypeError,ValueError):continue
                    if isinstance(action,dict) and action.get('action')=='call':
                        selections.append(dict(slot=index,operation_id=action.get('operation_id'),arguments=action.get('arguments'),
                            feedback=lock['public_transcript'][index]['feedback'] if index<len(lock.get('public_transcript',[])) else None))
                        if action.get('operation_id') in operation:operation[action['operation_id']]['selected']+=1
                for call in calls:
                    op=operation[call['operation_id']];op['executed']+=1
                    op['returned']+=int(call['worker_status']=='OK' and call['returned_value'] is not None)
                    op['value_delivered']+=int(call['returned_value_delivered_to_actor'])
                    op['final_pass_with_call']+=int(pair[group]=='PASS')
                    call.update(task_id=meta['task_id'],repeat=repeat,group=group,
                        full_task_verdict=pair[group],final_lock=str(folder/'Locked.json'),score_receipt=str(folder/'score.json'),
                        budget_receipt=str(p.LIVE/'budget.jsonl'),dependency_sha256=fingerprint({}))
                    if call['call_id'] in manual:call['host_interpretation_review']=manual[call['call_id']]
                    actual_calls.append(call)
                costs=actor_usage(folder);costs.update(worker_calls=len(calls),
                    worker_seconds=sum(c['worker_seconds'] for c in calls),worker_host_seconds=sum(c['host_seconds'] for c in calls))
                usage[group].update(costs)
                episodes.append(dict(task_id=meta['task_id'],repeat=repeat,group=group,full_task_verdict=pair[group],
                    lock_ref=str(folder/'Locked.json'),score_ref=str(folder/'score.json'),
                    delivery_status=lock.get('delivery_status','NOT_RUN'),final_answer=lock.get('final_answer'),
                    selections=selections,calls=calls,costs=costs,confirmed_received_catalog=[x['operation_id'] for x in shown]))
                pair[group+'_actual_calls']=len(calls)
            pairs.append(pair)
    teacher_receipts=[p.read(f) for f in (p.LIVE/'learning_channel').glob('requests/*/*/teacher/*/receipt.json')]
    historical=p.read(p.prior.OUT/'Natural_Failure_Transfer_Result.json')
    parent_receipts=[p.read(f) for f in (p.prior.RUN/'real_01/learning_channel').glob('requests/*/*/teacher/*/receipt.json')]
    new_ids={a['card']['primitive_id'] for a in artifacts}|{c['primitive_id'] for c in p.read(p.RUN/'Hamilton/Cards.json')}
    called_tasks={c['task_id'] for c in actual_calls if c['operation_id'] in new_ids}
    relative=[r for r in pairs if r['stratum']!='control'];control=[r for r in pairs if r['stratum']=='control']
    result=dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),status=completion.get('status','NOT_COMPLETE'),
        mechanisms_attempted=len(learning),new_mechanisms_qualified=len(artifacts),existing_Hamilton_retained=True,
        independent_natural_tasks=len(metadata),new_natural_tasks_with_increment_execution=len(called_tasks),
        related=statistics(relative),controls=statistics(control),overall_enriched_panel_descriptive=statistics(pairs),
        mechanism_statistics={a['mechanism_id']:statistics([r for r in pairs if a['mechanism_id'] in r['mechanism_labels']])
            for a in artifacts},
        source_family_sensitivity=statistics(pairs,source_cluster=True),
        pairs=pairs,episodes=episodes,operation_usage=list(operation.values()),calls=actual_calls,
        R_only_with_execution=[r for r in pairs if r['B']=='FAIL' and r['R']=='PASS' and r['R_actual_calls']>0],
        costs=dict(runtime_by_group={g:dict(v) for g,v in usage.items()},
            difference={k:usage['R'][k]-usage['B'][k] for k in set(usage['B'])|set(usage['R'])},
            new_learning_requests=len(teacher_receipts),new_learning_receipts=teacher_receipts,
            historical_Hamilton_acquisition_and_selection=dict(all_original_teacher_attempts=parent_receipts,
                original_training_and_acquisition_costs=historical.get('costs'),
                allocation='Includes all four original jobs and revisions, not just the final Hamilton generation; training cost shown separately in original report. No fabricated marginal cost attribution.'),
            normalization_ref=str(p.REPO/'reports/natural_contract_normalization_20261123/Contract_Normalization_Result.json'),
            this_run_preparation=p.read(p.RUN/'Acceptance.json'),single_diagnostic=p.read(p.RUN/'diagnostic/Result.json'),
            runtime_ledger=p.account(plan).snapshot() if (p.LIVE/'budget.jsonl').exists() else None,
            actual_supplier_bill_usd=None,usage_estimate_not_invoice=True),
        interpretation='Fixed failure-learning package increment on a deliberately relevant natural panel; not broad-distribution accuracy, not failure-vs-success or Task-only learning superiority.',
        no_library_updates=True,no_old_score_updates=True)
    if completion.get('status')=='NO_NEW_QUALIFIED_MECHANISM':decision='获取阶段无新合格机制，未启动未来评价。分析具体交付、正确性或验证缺口。'
    elif completion.get('status')!='MODEL_EXECUTION_COMPLETE':decision='阶段未完成；不得用部分成绩改变产物或选题。'
    elif not called_tasks:decision='可信相关题上仍未建立自主调用；后续重点是用途识别与题目到参数的建模。'
    elif result['related'].get('pass_rate_difference',0)>0:decision='存在自主执行及相关任务配对改善；结合区间、误用、控制题与调用审查判断是否值得更广泛评价。不能单凭调用后成功作因果归因。'
    else:decision='有执行，但当前面板未显示完整任务净收益；检查参数语义、返回续解和额外目录成本，按本版本结案。'
    result['next_decision']=decision
    write_json(p.OUT/'Multimechanism_Result.json',result)
    lines=['# 多机制失败学习与自然任务自主迁移','',
        f'状态：{result["status"]}。已尝试 {len(learning)} 种新机制，合格 {len(artifacts)} 种；Hamilton 原样保留。',
        f'在 {len(metadata)} 道新自然题中，{len(called_tasks)} 道有增量程序真实执行。',decision,'',
        '两次重复归属于同一道题。相关题、控制题和机制分层单列；合并分数不代表自然数学总体分布。',
        '实际目录送达依据收到响应的请求；工具执行与完整答案评分分开。参数和结果语义审查见逐调用证据，无法证明之处保持未知。',
        '',f'相关题：{canonical(result["related"])}',f'控制题：{canonical(result["controls"])}',
        f'费用差：{canonical(result["costs"]["difference"])}。供应商 usage 估算、保守账本预留和无法核验的实付金额分开。']
    (p.OUT/'Multimechanism_Result.md').write_text('\n'.join(lines)+'\n')
    if actual_calls:
        write_json(p.RUN/'postrun/Call_Review_Required.json',dict(
            calls=[dict(call_id=c['call_id'],task_id=c['task_id'],execution_receipt=c['execution_receipt']) for c in actual_calls],
            questions=['Does the public problem support these parameters?', 'Is the return independently correct?',
                       'Does the followup response use the return consistently?', 'Any misuse on a control task?'],
            no_additional_model_or_worker_calls=True,no_learning_updates=True))
    return dict(status=result['status'],mechanisms_attempted=len(learning),qualified=len(artifacts),
        tasks=len(metadata),tasks_with_execution=len(called_tasks),next_decision=decision)
