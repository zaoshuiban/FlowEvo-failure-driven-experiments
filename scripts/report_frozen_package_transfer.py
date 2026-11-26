"""All scheduled outcomes, task-level paired statistics, auditable usage chain."""
import collections
import json
from pathlib import Path
import prepare_frozen_package_transfer as p
from failure_evo.contracts import fingerprint,canonical
from failure_evo.pilot_runtime import write_json
from run_multimechanism_natural import episode_folder,records
from report_multimechanism_natural import statistics,call_chain
from report_natural_failure_acquisition import actor_usage

def optional(path,default):return p.read(path) if Path(path).exists() else default

def summarize(pairs):
    # Missing execution/score is retained in uncertainty, never silently dropped.
    normalized=[dict(r,**{g:r[g] if r[g] in {'PASS','FAIL'} else 'UNVERIFIED' for g in ('B','R')}) for r in pairs]
    result=statistics(normalized)
    bytask=collections.defaultdict(list)
    for row in pairs:bytask[row['task_id']].append(row)
    result['task_means']=[dict(task_id=tid,B=sum(x['B']=='PASS' for x in rs)/len(rs),
        R=sum(x['R']=='PASS' for x in rs)/len(rs),difference=sum((x['R']=='PASS')-(x['B']=='PASS') for x in rs)/len(rs))
        for tid,rs in bytask.items()]
    result['task_mean_difference']=sum(x['difference'] for x in result['task_means'])/len(bytask) if bytask else None
    result['verdict_counts']={g:dict(collections.Counter(x[g] for x in pairs)) for g in ('B','R')}
    result['source_collection_sensitivity']=statistics(normalized,source_cluster=True)
    return result

def report():
    plan=p.verify();meta=p.read(p.RUN/'Evaluation_Metadata.json')
    completion=optional(p.LIVE/'Completion.json',{})
    operation={c['primitive_id']:dict(operation_id=c['primitive_id'],entry_point=c['helper_name'],
        source_sha256=c['source_sha256'],delivered_episodes=0,autonomous_selections=0,
        schema_rejections=0,executions=0,normal_returns=0,returns_delivered=0,task_pass_with_execution=0)
        for c in p.enhanced()}
    manual=optional(p.RUN/'postrun/Call_Interpretation_Review.json',{})
    pairs=[];episodes=[];calls=[];usage={g:collections.Counter() for g in ('B','R')}
    for m in meta:
        for repeat in range(2):
            pair=dict(task_id=m['task_id'],repeat=repeat,family_id=m['family_id'],
                dataset=m['dataset_stratum'],source_collection=m.get('source_collection'),
                domain=m['domain'],stratum=m['primary_stratum'])
            for group in ('B','R'):
                folder=episode_folder(p.LIVE,m['task_id'],repeat,group)
                lock=optional(folder/'Locked.json',{});score=optional(folder/'score.json',{})
                verdict=score.get('math_verdict','INCOMPLETE' if lock else 'NOT_RUN');pair[group]=verdict
                status='SCORED' if score else 'LOCKED_WITHOUT_SCORE' if lock else 'NOT_COMPLETED'
                shown,executed=call_chain(folder)
                for item in shown:operation[item['operation_id']]['delivered_episodes']+=1
                selections=[]
                for slot,response in enumerate(lock.get('responses',[])):
                    try:action=json.loads(response['text'])
                    except (ValueError,TypeError):continue
                    if not isinstance(action,dict) or action.get('action')!='call':continue
                    op=action.get('operation_id')
                    feedback=lock.get('public_transcript',[])[slot].get('feedback',{}) if slot<len(lock.get('public_transcript',[])) else {}
                    selections.append(dict(slot=slot,operation_id=op,arguments=action.get('arguments'),public_feedback=feedback))
                    if op in operation:
                        operation[op]['autonomous_selections']+=1
                        operation[op]['schema_rejections']+=int(feedback.get('status')=='DENIED')
                for call in executed:
                    op=operation[call['operation_id']]
                    op['executions']+=1;op['normal_returns']+=int(call['worker_status']=='OK' and call['returned_value'] is not None)
                    op['returns_delivered']+=int(call['returned_value_delivered_to_actor'])
                    op['task_pass_with_execution']+=int(verdict=='PASS')
                    call.update(task_id=m['task_id'],group=group,repeat=repeat,
                        dependency_sha256=fingerprint({}),full_task_verdict=verdict,
                        final_lock=str(folder/'Locked.json'),score_receipt=str(folder/'score.json'),
                        budget_receipt=str(p.LIVE/'budget.jsonl'))
                    if call['call_id'] in manual:call['host_interpretation_review']=manual[call['call_id']]
                    calls.append(call)
                cost=actor_usage(folder);cost.update(worker_calls=len(executed),
                    worker_seconds=sum(c['worker_seconds'] for c in executed),
                    worker_host_seconds=sum(c['host_seconds'] for c in executed))
                usage[group].update(cost)
                episodes.append(dict(task_id=m['task_id'],group=group,repeat=repeat,
                    stratum=m['primary_stratum'],status=status,full_task_verdict=verdict,
                    delivery_status=lock.get('delivery_status','NOT_RUN'),execution_status=lock.get('execution_status','NOT_RUN'),
                    confirmed_catalog=[c['operation_id'] for c in shown],selections=selections,
                    calls=executed,cost=cost,lock_ref=str(folder/'Locked.json'),score_ref=str(folder/'score.json')))
            pairs.append(pair)
    pending=[c for c in calls if c['call_id'] not in manual]
    status=completion.get('status','PREPARED_NOT_RUN')
    if status=='MODEL_EXECUTION_COMPLETE':
        status='CALL_INTERPRETATION_REVIEW_REQUIRED' if pending else 'CLOSED_FIXED_PACKAGE_EVALUATION'
    increment={c['primitive_id'] for c in p.enhanced()[2:]}
    used={c['task_id'] for c in calls if c['operation_id'] in increment}
    result=dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),status=status,
        opportunities=p.read(p.RUN/'Task_Manifest.json'),frozen_tasks=len(meta),scheduled_episodes=4*len(meta),
        counts=dict(collections.Counter(e['status'] for e in episodes)),
        related=summarize([r for r in pairs if r['stratum']!='control']),
        controls=summarize([r for r in pairs if r['stratum']=='control']),
        by_mechanism={s:summarize([r for r in pairs if r['stratum']==s]) for s in sorted({r['stratum'] for r in pairs})},
        overall_descriptive=summarize(pairs),pairs=pairs,episodes=episodes,calls=calls,
        operation_usage=list(operation.values()),tasks_with_increment_execution=len(used),
        call_reviews_pending=len(pending),
        costs=dict(by_group={g:dict(v) for g,v in usage.items()},
            difference={k:usage['R'][k]-usage['B'][k] for k in set(usage['R'])|set(usage['B'])},
            preparation=p.read(p.RUN/'Acceptance.json'),
            historical_ref=str(p.RUN/'Historical_Costs.json'),
            runtime_budget=p.account(plan).snapshot() if (p.LIVE/'budget.jsonl').exists() else None,
            actual_supplier_bill_usd=None,usage_estimate_not_invoice=True),
        interpretation=plan['interpretation'],no_old_result_edits=True,no_learning_calls=True,
        lineup_changed_after_outcomes=False,private_scoring_feedback_to_actor=False)
    if status=='PREPARED_NOT_RUN':decision='准备完成，等待本 Run 匹配预算授权；尚无自主调用或收益结果。'
    elif status!='CLOSED_FIXED_PACKAGE_EVALUATION':decision='保留全部冻结任务；完成调用解释或记录中断，不用部分成绩换题或修改技能。'
    elif not used:decision='可信相关题仍未建立自主复用；下一步研究用途识别与参数建模，不追加本批。'
    elif result['related']['task_mean_difference']>0:decision='观察到相关任务配对净改善；结合各机制调用、区间和控制题负迁移，判断更广自然分布评价。'
    else:decision='存在调用但当前相关面板未显示净改善；检查返回结果与完整求解的衔接，按当前版本结案。'
    result['next_decision']=decision
    write_json(p.OUT/'Frozen_Package_Transfer_Result.json',result)
    lines=['# 冻结技能包自然任务评价','',
        f'状态：{status}。{len(meta)} 道自然数据记录，按已知曝光和题族排除；完整比赛原题谱系仍未确认。',
        f'事前确认13道使用机会：质因子11、2×n匹配2；另有24道控制题。增量程序实际执行涉及{len(used)}道题。',
        decision,'',
        'B使用真实训练前L0；R增加未改的Hamilton、质因子及2×n匹配。两次重复先在题内汇总，不采用任意一次答对。',
        '目录、参数、执行、返回送达和完整答案分别记录。送达不等于证明使用，更不等于代码执行的独立因果收益。',
        '本轮评价的是从真实失败出发、在执行反馈和训练正确参考支持下取得的整个技能包；相关题富集面板不代表总体数学分布。',
        '',f'相关题：{canonical({k:v for k,v in result["related"].items() if k not in {"task_means","source_collection_sensitivity"}})}',
        f'控制题：{canonical({k:v for k,v in result["controls"].items() if k not in {"task_means","source_collection_sensitivity"}})}',
        f'B/R成本差：{canonical(result["costs"]["difference"])}。usage峰值估算与实际账单分开，历史全部尝试成本见Historical_Costs.json。']
    p.OUT.mkdir(parents=True,exist_ok=True);(p.OUT/'Frozen_Package_Transfer_Result.md').write_text('\n'.join(lines)+'\n')
    if pending:write_json(p.RUN/'postrun/Call_Review_Required.json',dict(
        calls=[dict(call_id=c['call_id'],task_id=c['task_id'],execution_receipt=c['execution_receipt']) for c in pending],
        questions=['Public problem to arguments valid?', 'Independent return correctness?', 'Followup reasoning uses return consistently?',
            'Control call reveals unanticipated legitimate applicability? Preserve original label and conduct separate public-only label review.'],
        no_new_model_or_worker_calls=True,no_library_changes=True))
    return dict(status=status,tasks=len(meta),tasks_with_increment_execution=len(used),pending_call_reviews=len(pending),next_decision=decision)
