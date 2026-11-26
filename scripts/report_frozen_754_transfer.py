"""All planned units retained; no model/scorer calls or algorithm execution."""
from collections import Counter,defaultdict
import json
import random
import prepare_frozen_754_transfer as p
from failure_evo.contracts import fingerprint
from failure_evo.math_bounded_protocol import parse_action
from run_frozen_754_transfer import folder_for


def comparison(items,labels,left,right):
    by={(r['task_id'],r['repeat'],r['group']):r for r in items}
    task_differences=[];bounds=[];pairs=Counter()
    for label in labels:
        tid=label['task_id'];values=[];lower=upper=0
        for repeat in (0,1):
            a=by[(tid,repeat,left)]['verdict'];b=by[(tid,repeat,right)]['verdict']
            known_a=a in {'PASS','FAIL'};known_b=b in {'PASS','FAIL'}
            a_lo=int(a=='PASS');a_hi=a_lo if known_a else 1
            b_lo=int(b=='PASS');b_hi=b_lo if known_b else 1
            lower+=(a_lo-b_hi)/2;upper+=(a_hi-b_lo)/2
            if not (known_a and known_b):pairs['UNVERIFIED_OR_MISSING']+=1
            else:
                pairs['BOTH_PASS' if a==b=='PASS' else 'BOTH_FAIL' if a==b=='FAIL' else 'ONLY_'+left if a=='PASS' else 'ONLY_'+right]+=1
                values.append((int(a=='PASS')-int(b=='PASS'))/2)
        bounds.append((lower,upper))
        task_differences.append(dict(task_id=tid,family_id=label['family_id'],
            difference=sum(values) if len(values)==2 else None,missing_bounds=[lower,upper]))
    n=len(labels)
    complete=all(x['difference'] is not None for x in task_differences)
    families=defaultdict(list)
    for row in task_differences:
        if row['difference'] is not None:families[row['family_id']].append(row['difference'])
    interval=None
    if n and complete and len(families)>=2:
        rng=random.Random(75420261124);clusters=list(families.values());replicates=[]
        for _ in range(10000):
            draws=[x for cluster in rng.choices(clusters,k=len(clusters)) for x in cluster]
            replicates.append(sum(draws)/len(draws))
        replicates.sort();interval=[replicates[249],replicates[9749]]
    return dict(comparison=left+'-'+right,task_count=n,family_count=len(families),paired_repeats=dict(pairs),
        paired_task_mean_difference=sum(x['difference'] for x in task_differences)/n if n and complete else None,
        missing_result_difference_bounds=[sum(x[0] for x in bounds)/n,sum(x[1] for x in bounds)/n] if n else None,
        family_bootstrap_95_interval=interval,interval_status='AVAILABLE_EXPLORATORY' if interval else 'NOT_ESTIMABLE',
        tasks=task_differences,all_planned_units_retained=True)


def report():
    plan=p.verify();panel=p.read(p.RUN/'Frozen_754_Panel.private.json');schedule=p.read(p.RUN/'Schedule.json')
    items=[];costs={g:Counter() for g in ('B','D','R')}
    for item in schedule:
        folder=folder_for(item)
        lock=p.read(folder/'Locked.json') if (folder/'Locked.json').exists() else None
        score=p.read(folder/'score.json') if (folder/'score.json').exists() else None
        journal=p.origin.c.rows(folder/'requests.jsonl') if (folder/'requests.jsonl').exists() else []
        requests=[x['payload'] for x in journal if x['kind']=='NO_GOLD_REQUEST']
        responses=[x['payload'] for x in journal if x['kind']=='RAW_RESPONSE']
        tools=p.origin.c.rows(folder/'tools.jsonl') if (folder/'tools.jsonl').exists() else []
        used=Counter(requests=len(requests),responses=len(responses),worker_calls=0,worker_seconds=0,tool_wall_seconds=0)
        actions=[]
        for i,row in enumerate(responses):
            response=row['response'];u=response.get('usage')
            if isinstance(u,dict) and all(type(u.get(k)) is int for k in ('prompt_tokens','completion_tokens')):
                used['input_tokens']+=u['prompt_tokens'];used['output_tokens']+=u['completion_tokens']
            else:used['unknown_usage']+=1
            try:action=parse_action(response['choices'][0]['message']['content'],remaining_requests=4-i)
            except (ValueError,TypeError,KeyError) as exc:action={'status':'PARSE_REJECTED','reason':str(exc)}
            actions.append(dict(slot=i,request_id=row['request_id'],model=response.get('model'),
                system_fingerprint=response.get('system_fingerprint'),action=action))
        calls=[]
        starts={r['payload']['call_id']:r['payload'] for r in tools if r['kind']=='FROZEN_CALL_STARTED'}
        for r in tools:
            if r['kind']!='FROZEN_CALL_FINISHED':continue
            end=r['payload'];start=starts[end['call_id']]
            used['worker_calls']+=1;used['worker_seconds']+=end.get('worker_seconds',0);used['tool_wall_seconds']+=end.get('seconds',0)
            delivered=[q['request_id'] for q in requests if any(t.get('feedback')==end['public_result'] for t in json.loads(q['wire']['messages'][1]['content'])['transcript'])]
            calls.append(dict(start,**end,result_delivered_to_followups=delivered,
                correct_parameters_and_return_use='HOST_REVIEW_REQUIRED',tool_success_is_not_task_success=True))
        used['known_usage_peak_uncached_estimate_usd']=(used['input_tokens']*.30+used['output_tokens']*1.20)/1e6
        costs[item['group']].update(used)
        status='COMPLETE' if lock else 'INFRASTRUCTURE_MISSING' if requests else 'NOT_STARTED'
        items.append(dict(item,status=status,verdict=score['math_verdict'] if score else status,
            final_answer=lock.get('final_answer') if lock else None,actions=actions,calls=calls,cost=dict(used),
            lock_ref=str(folder/'Locked.json'),score_ref=str(folder/'score.json'),raw_journal=str(folder/'requests.jsonl')))
    strata={s:[x for x in panel['tasks'] if x['stratum']==s] for s in ('applicable_natural','constructed_applicable','boundary','unrelated')}
    stats={s:[comparison(items,ls,a,b) for a,b in [('R','B'),('D','B'),('R','D')]] for s,ls in strata.items()}
    result=dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),role=panel['scope'],
        status='EXECUTED_HOST_USE_REVIEW_REQUIRED' if (p.LIVE/'Completion.json').exists() else 'PREPARED_NOT_EXECUTED',
        primary_natural_transfer_endpoint='NOT_ESTIMABLE_ZERO_APPLICABLE_NATURAL_TASKS',
        task_counts=panel['counts'],episodes=items,comparisons=stats,costs={g:dict(v) for g,v in costs.items()},
        cost_differences={a+'-'+b:{k:costs[a][k]-costs[b][k] for k in costs[a].keys()|costs[b].keys()}
                          for a,b in [('R','B'),('D','B'),('R','D')]},
        actual_supplier_bill_usd=None,teacher_calls=0,report_uses_no_model_or_rescoring=True,
        source_754_is_not_independent_confirmation=True,all_planned_episode_records=len(items))
    p.OUT.mkdir(parents=True,exist_ok=True)
    (p.OUT/'Frozen_754_Transfer_Result.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    states=Counter(x['status'] for x in items)
    observed=any(x['cost']['requests'] for x in items)
    stage='已存在正式请求，调用与结果仍需宿主逐条核验' if observed else '尚未发送正式请求'
    counts=[]
    for s,labels in strata.items():
        ids={x['task_id'] for x in labels}
        for g in ('B','D','R'):
            counts.append('| '+s+' | '+g+' | '+str(dict(Counter(x['verdict'] for x in items if x['task_id'] in ids and x['group']==g)))+' |')
    tally='\n'.join(counts)
    (p.OUT/'Frozen_754_Transfer_Result.md').write_text(f'''当前状态：{result['status']}。新Run `{p.RUN.name}`，协议SHA `{fingerprint(plan)}`。

| 首页问题 | 当前可回答内容 |
| --- | --- |
| 新任务中是否多解对？ | {stage}；没有合格自然适用题，主要自然迁移指标不可估计。其他分层的全部记录见下表，构造题不得填入自然主分母。 |
| 说明还是程序有帮助？ | 已冻结B/D/R对照；D/R原有说明相同，只有R注册新函数。数值差和原始调用记录见机器结果；最终解释须核对参数/返回用途。 |
| 不适用时是否损害能力？ | 冻结3道自然边界题及3道无关自然控制题；未根据成绩筛选。 |
| 下一笔预算做什么？ | 本次只准备8题构造结构与自然边界探索。若授权，可回答这一有限范围的D/R衔接及干扰问题；不能承担自然适用题上的主问题。 |

固定5文件共扫描9107条；已曝光/封存身份、文本、数字掩码及近重复排除后，按预定顺序审查80条相关候选和20条控制候选，合格自然适用题0。筛选式对普通代数2x有大量误命中，80条窗口并未穷尽整个池的真实适用机会。本轮不扩池、换筛选顺序或把零发现写成普遍不存在。

最终准备8题：自然适用0、自然边界3、无关自然控制3、构造题2。两道构造题均明确属于旧754派生家族，分别检查公开尺寸建模和把返回用于概率分母；不算独立自然原题。6条自然记录排除了已知重叠，完整原题年份/题号谱系仍未核定。

各题B/D/R各2次、每局4轮，共48局/192次Actor上限。正式Worker最多96（其中新函数最多32，包含在96内），准备已用3/10。Teacher/获取/修订/编译/评分模型请求均0。费用上限USD9，不能沿用旧Run余额。实际状态计数：{dict(states)}。

零API验收使用旧754夹具和本地假响应，验证D目录只有5工具、请求新函数会真实收到UNKNOWN_OPERATION且消耗轮次；R实际执行原SHA并把7921送入后续请求，越界参数被守卫拒绝。D/R新增说明在实际序列化请求中完全相同；私有字段注入被拒绝。完整问题、说明和最坏3条回放均在32768输入上界内。无新题用于接线调试。

1216离线反馈汇总已完成，详见同目录`1216_Feedback_Repair_Audit.md`及Run内`1216_feedback/`。完整修订wire仅作未发送预览；原算法、旧评分、旧结案不变。

逐题逐组逐重复，包括未启动和缺失记录，保存在`Frozen_754_Transfer_Result.json`。正式执行后需进一步核对调用参数、返回使用和完整答案，不能把Worker成功等同整题正确。

| 分层 | 组别 | 全部计划记录状态 |
| --- | --- | --- |
{tally}
''')
    return dict(status=result['status'],planned_episodes=len(items),state_counts=dict(states),path=str(p.OUT/'Frozen_754_Transfer_Result.md'))


if __name__=='__main__':print(report())
