"""Joined panel denominators, missing outcomes, accounting and actual call chain."""
from collections import Counter, defaultdict
import json
from pathlib import Path
import random
import continue_frozen_package_transfer as c
from failure_evo.contracts import fingerprint, canonical
from failure_evo.pilot_runtime import write_json
from report_multimechanism_natural import call_chain


def get(path, default=None):return c.p.read(path) if Path(path).exists() else default


def summarize(pairs, all_processed=False):
    n=len(pairs);known={'PASS','FAIL'}
    counts={g:dict(Counter(x[g] for x in pairs)) for g in ('B','R')}
    p={g:counts[g].get('PASS',0) for g in ('B','R')}
    missing={g:sum(x[g] not in known for x in pairs) for g in ('B','R')}
    lower=(p['R']-p['B']-missing['B'])/n if n else None
    upper=(p['R']+missing['R']-p['B'])/n if n else None
    bytask=defaultdict(list)
    for row in pairs:bytask[row['task_id']].append(row)
    taskmeans=[]
    for tid,rs in bytask.items():
        k=len(rs);lo=sum(int(r['R']=='PASS')-int(r['B']!='FAIL') for r in rs)/k
        hi=sum(int(r['R']!='FAIL')-int(r['B']=='PASS') for r in rs)/k
        taskmeans.append(dict(task_id=tid,family_id=rs[0]['family_id'],
            B_confirmed_pass_fraction=sum(x['B']=='PASS' for x in rs)/k,
            R_confirmed_pass_fraction=sum(x['R']=='PASS' for x in rs)/k,
            effect_missing_bounds=[lo,hi],both_repeats_fully_scored=all(r[g] in known for r in rs for g in ('B','R'))))
    complete=[r for r in pairs if all(r[g] in known for g in ('B','R'))]
    quadrant=Counter(('both_pass' if r['B']=='PASS' and r['R']=='PASS' else
                      'R_only' if r['R']=='PASS' else 'B_only' if r['B']=='PASS' else 'both_fail') for r in complete)
    ci=None
    # Never use an interrupted one-pair [0,0] as an effect interval. Once the
    # panel is processed, resample known families of task means, not episodes.
    if all_processed and len(taskmeans)>=8 and sum(t['both_repeats_fully_scored'] for t in taskmeans)>=5:
        families=defaultdict(list)
        for t in taskmeans:families[t['family_id']].append(t)
        fs=list(families.values());rng=random.Random(20261124);ls=[];us=[]
        for _ in range(5000):
            draw=[t for _ in range(len(fs)) for t in rng.choice(fs)]
            ls.append(sum(t['effect_missing_bounds'][0] for t in draw)/len(draw))
            us.append(sum(t['effect_missing_bounds'][1] for t in draw)/len(draw))
        ci=[sorted(ls)[124],sorted(us)[4874]]
    return dict(tasks=len(bytask),runs_per_group=n,verdict_counts=counts,
        confirmed_pass_difference=(p['R']-p['B'])/n if n else None,
        missing_outcome_difference_bounds=[lower,upper],missing_or_unverified_per_group=missing,
        supplementary_complete_pair_count=len(complete),supplementary_complete_pair_outcomes=dict(quadrant),
        task_means=taskmeans,family_bootstrap_95_with_missing_bounds=ci,
        interval_status='EXPLORATORY_FAMILY_BOOTSTRAP' if ci is not None else 'NOT_ESTIMABLE_PENDING_PANEL_OR_TOO_FEW_TASKS',
        repeated_runs_not_independent=True)


def report():
    plan=c.verify();mapping=c.p.read(c.RUN/'Recovery_Mapping.json')
    meta={r['task_id']:r for r in c.p.read(c.p.RUN/'Evaluation_Metadata.json')}
    episodes=[];cost={g:Counter() for g in ('B','R')};calls=[]
    review=get(c.RUN/'postrun/Call_Interpretation_Review.json',{})
    ops={card['primitive_id']:dict(operation_id=card['primitive_id'],entry_point=card['helper_name'],
         source_sha256=card['source_sha256'],delivered_episodes=0,autonomous_selections=0,
         executions=0,normal_returns=0,returns_delivered=0,pass_with_execution=0)
         for card in c.p.enhanced()}
    for item in mapping:
        folder=c.selected_folder(item);group=item['group'];m=meta[item['task_id']]
        lock=get(folder/'Locked.json',{});score=get(folder/'score.json',{});missing=get(folder/'Missing.json',{})
        rawfolder=(c.episode_folder(c.p.LIVE,item['task_id'],item['repeat'],group)
                   if item['action']=='SEAL_INFRASTRUCTURE_MISSING' else folder)
        req=c.rows(rawfolder/'requests.jsonl');cache=c.rows(rawfolder/'response_cache.jsonl')
        state=('COMPLETED_SCORED' if lock and score else 'LOCKED_UNSCORED' if lock else
               'INFRASTRUCTURE_MISSING' if missing else 'STARTED_INCOMPLETE' if req else 'NOT_STARTED')
        verdict=score.get('math_verdict',state)
        sends=sum(r['kind']=='SEND_STARTED' for r in req)
        known=Counter();unknown_usage=0
        for row in cache:
            response=row['payload']['response']
            if response.get('usage_accounting','PROVIDER_OBSERVED')!='PROVIDER_OBSERVED':unknown_usage+=1;continue
            u=response['usage'];known.update(input_tokens=u['prompt_tokens'],output_tokens=u['completion_tokens'],
                                           total_tokens=u['total_tokens'],received_responses=1)
        known['attempted_requests']=sends
        known['known_usage_peak_uncached_usd']=(known['input_tokens']*.30+known['output_tokens']*1.20)/1e6
        known['response_usage_unknown']=unknown_usage
        known['send_unknown']=sum(r['kind']=='SEND_UNKNOWN' for r in req)
        shown,executed=call_chain(rawfolder)
        for s in shown:ops[s['operation_id']]['delivered_episodes']+=1
        selections=[]
        for row in cache:
            try:action=json.loads(row['payload']['response']['text'])
            except (ValueError,TypeError):continue
            if isinstance(action,dict) and action.get('action')=='call':
                selections.append(dict(request_id=row['payload']['request_id'],action=action))
                if action.get('operation_id') in ops:ops[action['operation_id']]['autonomous_selections']+=1
        for call in executed:
            op=ops[call['operation_id']];op['executions']+=1
            op['normal_returns']+=int(call['worker_status']=='OK')
            op['returns_delivered']+=int(call['returned_value_delivered_to_actor'])
            op['pass_with_execution']+=int(verdict=='PASS')
            call.update(task_id=item['task_id'],group=group,repeat=item['repeat'],stratum=m['primary_stratum'],
                        full_task_verdict=verdict,final_answer=lock.get('final_answer'),
                        lock_ref=str(folder/'Locked.json'),score_ref=str(folder/'score.json'),
                        host_interpretation_review=review.get(call['call_id']))
            calls.append(call)
        known['worker_calls']=len(executed);known['worker_seconds']=sum(x['worker_seconds'] for x in executed)
        known['worker_host_seconds']=sum(x['host_seconds'] for x in executed)
        cost[group].update(known)
        episodes.append(dict(item,execution_state=state,full_task_verdict=verdict,
            stratum=m['primary_stratum'],family_id=m['family_id'],final_answer=lock.get('final_answer'),
            final_lock_ref=str(folder/'Locked.json') if lock else None,
            final_score_ref=str(folder/'score.json') if score else None,missing_seal=missing or None,
            request_log=str(rawfolder/'requests.jsonl'),selections=selections,calls=executed,cost=dict(known)))
    pairs=[]
    for pair in c.p.read(c.p.RUN/'Schedule.json'):
        rs=[e for e in episodes if e['sequence']==pair['sequence']]
        pairs.append(dict(task_id=pair['task_id'],repeat=pair['repeat'],family_id=rs[0]['family_id'],
            stratum=rs[0]['stratum'],**{r['group']:r['full_task_verdict'] for r in rs}))
    states=Counter(e['execution_state'] for e in episodes)
    all_processed=not any(states[s] for s in ('NOT_STARTED','STARTED_INCOMPLETE','LOCKED_UNSCORED'))
    old=c.p.read(c.p.RUN/'postrun/Interruption_Audit.json')['ledger_snapshot']
    new=c.account(plan).snapshot() if (c.LIVE/'budget.jsonl').exists() else None
    charged=old['charged_or_reserved_cost_microusd']+(new['charged_or_reserved_cost_microusd'] if new else 0)
    estimates=sum(v['known_usage_peak_uncached_usd'] for v in cost.values())
    result=dict(continuation_id=c.RUN.name,parent_run=c.p.RUN.name,parent_protocol_sha256=c.ORIGINAL_PH,
        continuation_protocol_sha256=fingerprint(plan),transport_version=c.TRANSPORT,
        status='ALL_PLANNED_UNITS_PROCESSED' if all_processed else 'PAUSED_OR_INCOMPLETE',
        all_planned_units_processed=all_processed,all_episodes_have_complete_results=states['COMPLETED_SCORED']==148,
        execution_counts=dict(states),planned_tasks=37,planned_episodes=148,
        related=summarize([r for r in pairs if r['stratum']!='control'],all_processed),
        controls=summarize([r for r in pairs if r['stratum']=='control'],all_processed),
        overall=summarize(pairs,all_processed),
        per_mechanism={s:summarize([r for r in pairs if r['stratum']==s],all_processed) for s in ('factorization','grid_2xn')},
        pairs=pairs,episodes=episodes,operation_usage=list(ops.values()),calls=calls,
        pending_call_reviews=[x['call_id'] for x in calls if not x['host_interpretation_review']],
        cost=dict(by_group={g:dict(v) for g,v in cost.items()},
            R_minus_B={k:cost['R'][k]-cost['B'][k] for k in set(cost['R'])|set(cost['B'])},
            original_ledger=old,continuation_ledger=new,combined_charged_or_reserved_usd=charged/1e6,
            remaining_shared_usd=(27000000-charged)/1e6,original_unknown_reservation_usd=.019779,
            known_usage_peak_uncached_estimate_usd=estimates,actual_supplier_bill_usd=None,
            known_usage_is_not_total_spend=True,historical_costs_ref=str(c.p.RUN/'Historical_Costs.json'),
            preparation_original_ref=str(c.p.RUN/'Acceptance.json'),continuation_preparation_api=0,continuation_preparation_workers=0),
        old_completion_preserved=True,old_scores_unchanged=True,teacher_requests=0,
        interpretation='From real failures with execution feedback and training correct references; enriched natural panel with incomplete original-problem lineage; whole frozen package increment, not isolated code causality or broad-distribution gain.')
    write_json(c.RUN/'postrun/Joint_Run_States.json',episodes)
    write_json(c.OUT/'Joint_Evaluation_Result.json',result)
    lines=['# 原冻结面板续跑联合结果','',
        f'状态：{result["status"]}。37 道题、148 个计划 episode 全部保留。',
        f'完整评分 {states["COMPLETED_SCORED"]} 局，基础设施缺失 {states["INFRASTRUCTURE_MISSING"]} 局，未启动 {states["NOT_STARTED"]} 局。',
        f'全部计划单元已处理：{all_processed}；全部 episode 有完整结果：{result["all_episodes_have_complete_results"]}。',
        '原两局锁定答案和评分直接引用；原 Completion 保留中断结论。第九次请求没有找回，保留 SEND_UNKNOWN 与 $0.019779 预留，未重发。',
        '采用本次新增续跑补充协议；不能将隔离缺失后继续描述为原协议已有行为。','',
        '| 面板 | B PASS / 计划局数 | R PASS / 计划局数 | 完整配对新增 / 损失 | 缺失结果下 R−B 范围 |','|---|---:|---:|---:|---:|']
    for name,key in [('相关题','related'),('控制题','controls'),('全部','overall')]:
        s=result[key];q=s['supplementary_complete_pair_outcomes'];den=s['runs_per_group']
        lines.append(f'| {name} | {s["verdict_counts"]["B"].get("PASS",0)}/{den} | {s["verdict_counts"]["R"].get("PASS",0)}/{den} | {q.get("R_only",0)} / {q.get("B_only",0)} | {s["missing_outcome_difference_bounds"]} |')
    lines+=['','两次重复先在题内汇总，完整配对子集只是补充。未启动、基础设施缺失、UNVERIFIED 和数学 FAIL 分开；不使用中断时单个配对的 [0,0] 作为效应区间。',
        '按已知题族抽样、并包容缺失结果边界的探索性 95% 区间：'+canonical({k:result[k]['family_bootstrap_95_with_missing_bounds'] for k in ('related','controls','overall')}),
        '','| 操作 | 自主选择 | 实际执行 | 正常返回 | 返回送达续解 | 调用且整题 PASS |','|---|---:|---:|---:|---:|---:|']
    for op in ops.values():lines.append(f'| {op["entry_point"]} | {op["autonomous_selections"]} | {op["executions"]} | {op["normal_returns"]} | {op["returns_delivered"]} | {op["pass_with_execution"]} |')
    lines+=['',f'调用语义审查待完成 {len(result["pending_call_reviews"])} 项；送达不等于正确使用，也不等于整题收益。',
        f'已知 usage 的峰值未缓存估算 ${estimates:.8f}；合并账本收费或预留 ${charged/1e6:.6f}，共享 $27 剩余 ${(27000000-charged)/1e6:.6f}。供应商实付未知，不能把已知 usage 估算当作全部费用。',
        'B/R 请求、tokens、Worker 时间及费用估算差：'+canonical(result['cost']['R_minus_B']),
        '历史获取及选择费用沿用原 Historical_Costs.json；本次工程准备新增 API 0、Worker 0。无 Teacher 或技能修订。',
        '','本轮评价整个冻结技能包，包含程序、契约、说明和训练用法。自然记录已排除已知曝光，但完整原题谱系仍未核定；定向相关面板不能代表广泛自然任务总体增益。']
    c.OUT.mkdir(parents=True,exist_ok=True)
    (c.OUT/'Joint_Evaluation_Result.md').write_text('\n'.join(lines)+'\n')
    return {k:result[k] for k in ('status','execution_counts','all_planned_units_processed','all_episodes_have_complete_results','pending_call_reviews')}
