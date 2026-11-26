"""Post-lock paired results; no model calls, new reference answers or library updates."""
import collections
import json
from pathlib import Path

import prepare_natural_hamilton_evaluation as p
from failure_evo.contracts import canonical, fingerprint
from failure_evo.pilot_runtime import write_json
from report_natural_failure_acquisition import paired_statistics, tool_evidence, actor_usage


def optional(path,default):
    return p.read(path) if Path(path).exists() else default


def report():
    plan=p.verify()
    completion=optional(p.LIVE/'Completion.json',{})
    metadata=p.read(p.RUN/'FutureEval_Metadata.json')
    pairs=[];episodes=[];usage={a:collections.Counter() for a in p.ARMS}
    operations={c['primitive_id']:dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
        new=c['source_sha256']==p.SOURCE_SHA,shown_episodes=0,selected=0,executed=0,returned=0,
        value_delivered=0,followup_final_submitted=0,complete_task_pass=0) for c in p.cards('B+F')}
    for meta in metadata:
        tid=meta['task_id']
        pair=dict(task_id=tid,family_id=meta['family_id'],dataset=meta['dataset_stratum'],domain=meta['domain'],
            source_collection=meta['source_collection'],lineage_status=meta['lineage_status'],natural=True)
        for arm in p.ARMS:
            folder=p.LIVE/'episodes'/tid/arm
            lock=optional(folder/'Locked.json',{})
            score=optional(folder/'score.json',{})
            pair[arm]=score.get('math_verdict','UNVERIFIED')
            pair[arm+'_delivery']=lock.get('delivery_status','NOT_RUN')
            requests=[r['payload'] for r in p.records(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
            if not lock and not requests:
                continue
            calls=tool_evidence(folder,{p.SOURCE_SHA})
            selections=[]
            for i,response in enumerate(lock.get('responses',[])):
                try:action=json.loads(response['text'])
                except (ValueError,TypeError):continue
                if isinstance(action,dict) and action.get('action')=='call':
                    oid=action.get('operation_id')
                    selections.append(dict(slot=i,operation_id=oid,arguments=action.get('arguments'),
                        feedback=lock['public_transcript'][i]['feedback'] if i<len(lock.get('public_transcript',[])) else None))
                    if oid in operations:operations[oid]['selected']+=1
            for call in calls:
                op=operations[call['operation_id']]
                op['executed']+=1
                returned=call['worker_status']=='OK' and 'value' in call['public_result']
                op['returned']+=int(returned)
                op['value_delivered']+=int(call['returned_value_delivered'])
                final=bool(call['returned_value_delivered'] and lock.get('delivery_status')=='VALID_FINAL')
                op['followup_final_submitted']+=int(final)
                op['complete_task_pass']+=int(final and pair[arm]=='PASS')
                card=next(c for c in p.cards(arm) if c['primitive_id']==call['operation_id'])
                call.update(dependency_sha256=fingerprint(card['executable_dependencies']),
                    permission_sha256=fingerprint(p.permission(arm)),execution_receipt=str(folder/'tools.jsonl'),
                    budget_receipt=str(p.LIVE/'budget.jsonl'),final_lock=str(folder/'Locked.json'),
                    full_task_verdict=pair[arm],argument_modeling_status='NOT_INFERRED_FROM_RUNTIME_SUCCESS')
            displayed=[]
            if requests:
                displayed=json.loads(requests[0]['wire']['messages'][1]['content'])['catalog']
                if displayed!=p.prior.catalog(p.cards(arm)):raise ValueError('DISPLAYED_CATALOG_DRIFT')
                for op in displayed:operations[op['operation_id']]['shown_episodes']+=1
            use=actor_usage(folder)
            use.update(actor_tool_selections=len(selections),worker_calls=len(calls),
                worker_seconds=sum(c['worker_seconds'] for c in calls),
                worker_host_seconds=sum(c['seconds'] for c in calls),
                host_scalar_checks=score.get('host_scalar_checks',0),host_scalar_seconds=score.get('host_seconds',0))
            usage[arm].update(use)
            episodes.append(dict(task_id=tid,group=arm,lock_reference=str(folder/'Locked.json') if lock else None,
                score_reference=str(folder/'score.json') if score else None,math_verdict=pair[arm],
                final_answer=lock.get('final_answer'),delivery_status=lock.get('delivery_status','INCOMPLETE'),
                model_response_versions=sorted({r['response'].get('model','') for r in
                    [x['payload'] for x in p.records(folder/'response_cache.jsonl')]}),
                usage=use,displayed_operations=[c['operation_id'] for c in displayed],
                selections=selections,actual_tool_calls=calls))
        pairs.append(pair)
    stats=paired_statistics(pairs)
    sensitivity=paired_statistics([dict(x,family_id=x['dataset']+'/'+str(x['source_collection'] or x['domain'])) for x in pairs])
    old=optional(p.prior.OUT/'Natural_Failure_Transfer_Result.json',{})
    normalized=optional(p.REPO/'reports'/p.NORMAL.name/'Contract_Normalization_Result.json',{})
    costs=dict(evaluation_by_group={a:dict(v) for a,v in usage.items()},
        difference={k:usage['B+F'][k]-usage['B'][k] for k in set(usage['B'])|set(usage['B+F'])},
        ledger=p.account(plan).snapshot() if (p.LIVE/'budget.jsonl').exists() else None,
        prior_acquisition_and_selection=dict(report=str(p.prior.OUT/'Natural_Failure_Transfer_Result.json'),
            report_sha256=p.sha(p.prior.OUT/'Natural_Failure_Transfer_Result.json'),all_costs=old.get('costs'),
            interpretation='Includes original training, every attempted candidate and revision; not only successful final code.'),
        normalization=dict(report=str(p.REPO/'reports'/p.NORMAL.name/'Contract_Normalization_Result.json'),
            worker_executions=normalized.get('closeout_audit',{}).get('worker_executions_total'),
            model_requests=0),preparation=p.read(p.RUN/'Acceptance.json'),
        actual_supplier_bill_usd=None,cost_kind='usage-derived peak uncached upper, not invoice; ledger reserve separate')
    complete=completion.get('status')=='MODEL_EXECUTION_COMPLETE'
    new=next(o for o in operations.values() if o['new'])
    if not complete:decision='尚未完成；所有 200 题保留在分母中，不据部分成绩修改流程。'
    elif not new['selected']:decision='目录正常展示但未建立自主调用；不能仅凭未调用断言自然题没有使用机会。'
    elif stats['counts']['confirmed_gain']>stats['counts']['confirmed_loss']:
        decision='观察到配对净收益；结合调用、参数建模、成本和区间判断后续研究，不宣称失败选题优越。'
    else:decision='当前面板未显示确定配对净收益；根据选择、参数、返回续解和额外上下文成本分析，停止本批评价。'
    result=dict(status=completion.get('status','NOT_COMPLETE'),run_id=p.RUN.name,protocol_sha256=fingerprint(plan),
        tasks_planned=200,episodes_planned=400,recorded_episodes=len(episodes),teacher_requests=0,
        operation_usage=list(operations.values()),paired=stats,pairs=pairs,episodes=episodes,
        source_collection_cluster_sensitivity=sensitivity,
        domain_statistics={domain:paired_statistics([x for x in pairs if x['domain']==domain]) for domain in sorted({x['domain'] for x in pairs})},
        costs=costs,decision=decision,opportunity=dict(status='UNANNOTATED',
            note='Actual autonomous calls measured. No use-opportunity absence or mathematical modeling accuracy inferred from nonuse/Worker OK.'),
        old_results_changed=False,algorithm_and_contract_unchanged=True,
        interpretation='Natural failure acquisition plus deterministic archived-contract normalization, then frozen-library future evaluation. Not failure-vs-success or task-only learning comparison.',
        lineage='Versioned natural tasks; original contest lineage residual uncertainty retained.',
        source_quality='Old FAIL labels are fixed-scorer labels; omni-row-3020 separately recorded as insufficient source material.')
    p.OUT.mkdir(parents=True,exist_ok=True)
    write_json(p.OUT/'Future_Evaluation_Result.json',result)
    lines=['# Hamilton 受限技能的未来自然任务配对评价','',
        f"状态：`{result['status']}`；记录 {len(episodes)}/400 局，主分母固定为 200 道题。",'',
        f"新增技能被选择 {new['selected']} 次，实际执行 {new['executed']} 次，正常返回 {new['returned']} 次；返回值进入后续请求 {new['value_delivered']} 次。",
        f"B 完整通过 {stats['B_verified_complete']}/200，B＋F 完整通过 {stats['BF_verified_complete']}/200；确定新增成功 {stats['counts']['confirmed_gain']}，确定损失成功 {stats['counts']['confirmed_loss']}。",
        f"未验证或未完成配对 {stats['counts']['unverified_or_incomplete']}；完整通过率差 {stats['verified_completion_rate_difference']:.3%}，按已知来源家族 bootstrap 的 95% 区间 {stats['cluster_bootstrap_95pct']}。",'',
        decision,'',
        '真实调用与整题评分分开留证。Worker 正常返回不证明参数建模正确，返回进入后续请求也不单独证明推理使用。',
        '使用机会尚未进行独立公开题面标注；未调用不能等同于没有机会。来源谱系的不确定性保留。',
        '',f"两组成本及差值：`{canonical(costs['evaluation_by_group'])}`；`{canonical(costs['difference'])}`。",
        '费用按 usage 和峰时无缓存价格给出上界估算，不填充无法核验的实付费用。历史全部候选获取、规范化及本轮准备成本另列于 JSON。',
        '', '程序、契约、题目、提示、评分与预算不根据评价结果修订；本轮不证明失败学习优于成功经验或 Task-only。']
    (p.OUT/'Future_Evaluation_Result.md').write_text('\n'.join(lines)+'\n')
    return dict(status=result['status'],paired=stats,new_operation_usage=new,cost_difference=costs['difference'])
