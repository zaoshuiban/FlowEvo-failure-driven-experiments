"""Post-run, read-only audit of the two ledgers and original fixed panel.

Writes new derived reports only. Never imported by the running evaluator.
"""
from collections import Counter
import hashlib
import json
from pathlib import Path
import statistics
import continue_frozen_package_transfer as c
from failure_evo.contracts import fingerprint,canonical
from failure_evo.deadline_transport import receipt_at
from failure_evo.pilot_runtime import write_json
from report_frozen_package_continuation import summarize


def audit():
    plan=c.verify();result=c.p.read(c.OUT/'Joint_Evaluation_Result.json')
    entries=[];cleanup=[];seen=set();new_ids=set();old_ids=set()
    for item in c.p.read(c.RUN/'Recovery_Mapping.json'):
        old=item['action']!='RUN_ORIGINAL_EPISODE'
        folder=c.episode_folder(c.p.LIVE,item['task_id'],item['repeat'],item['group']) if old else c.selected_folder(item)
        journal=c.rows(folder/'requests.jsonl')
        requests=[r['payload'] for r in journal if r['kind']=='NO_GOLD_REQUEST']
        for req in requests:
            rid=req['request_id'];assert rid not in seen;seen.add(rid)
            (old_ids if old else new_ids).add(rid)
            assert rid.startswith(item['original_episode_id']+'/s')
            assert req['wire_sha256']==fingerprint(req['wire'])
            wire=req['wire'];assert wire['stream'] is False and wire['model']=='deepseek-flash' and wire['max_tokens']==4096
            body=json.loads(wire['messages'][1]['content'])
            cards=c.p.base() if item['group']=='B' else c.p.enhanced()
            assert body['catalog']==c.p.prior.catalog(cards)
            relevant=[r for r in journal if r['payload'].get('request_id')==rid]
            sent=sum(r['kind']=='SEND_STARTED' for r in relevant);assert sent<=1
            complete=[r for r in relevant if r['kind']=='RAW_RESPONSE'];assert len(complete)<=1
            details=dict(request_id=rid,original=old,task_id=item['task_id'],group=item['group'],repeat=item['repeat'],
                wire_sha256=req['wire_sha256'],send_count=sent,raw_response_count=len(complete),
                send_unknown=any(r['kind']=='SEND_UNKNOWN' for r in relevant),journal=str(folder/'requests.jsonl'))
            if complete:
                raw=complete[0]['payload']['response']
                details.update(provider_model=raw.get('model'),provider_response_id=raw.get('id'),
                               system_fingerprint=raw.get('system_fingerprint'))
            if not old:
                http=folder/'http'/fingerprint(rid)
                receipt=receipt_at(http,rid,req['wire_sha256'])
                if complete:
                    assert receipt is not None and json.loads(receipt[1])==complete[0]['payload']['response']
                if (http/'Executor_Cleanup.json').exists():
                    cleaned=c.p.read(http/'Executor_Cleanup.json');cleanup.append(cleaned)
                    assert cleaned['stopped'] and cleaned['cleanup_seconds']<=10
                    assert cleaned['elapsed_seconds']<=610
                    details.update(executor_stopped=True,elapsed_seconds=cleaned['elapsed_seconds'],
                                   cleanup_seconds=cleaned['cleanup_seconds'])
            entries.append(details)
        assert len(requests)<=4
    assert len(old_ids)==9 and c.UNKNOWN in old_ids and c.UNKNOWN not in new_ids
    assert len(new_ids)<=580 and len(seen)<=589
    ledger=result['cost'];assert ledger['combined_charged_or_reserved_usd']<=27
    assert c.p.sha(c.p.LIVE/'budget.jsonl')==c.p.read(c.p.RUN/'postrun/Interruption_Audit.json')['ledger_sha256']
    corrected={s:summarize([r for r in result['pairs'] if r['stratum']==s],result['all_planned_units_processed'])
               for s in sorted({r['stratum'] for r in result['pairs']})}
    matched_cost={g:Counter() for g in ('B','R')};matched_count=0
    for sequence in {e['sequence'] for e in result['episodes']}:
        pair=[e for e in result['episodes'] if e['sequence']==sequence]
        if len(pair)==2 and all(e['execution_state']=='COMPLETED_SCORED' for e in pair):
            matched_count+=1
            for e in pair:matched_cost[e['group']].update(e['cost'])
    result['cost']['complete_episode_pairs_only']=dict(pair_count=matched_count,
        by_group={g:dict(v) for g,v in matched_cost.items()},
        R_minus_B={k:matched_cost['R'][k]-matched_cost['B'][k] for k in set(matched_cost['R'])|set(matched_cost['B'])},
        interpretation='Supplementary equal-completion cost comparison. Primary all-slot totals retain the missing R episode; its three unissued rounds are not request savings.')
    result['frozen_reporter_optional_strata']=result['per_mechanism']
    result['per_mechanism']={k:v for k,v in corrected.items() if k!='control'}
    result['per_mechanism_exact_frozen_strata']=corrected
    result['aggregation_note']='The frozen reporter optional per_mechanism keys were abbreviated; this derived audit uses exact frozen primary_stratum values. Main panel scores/counts and all underlying outcomes are unchanged.'
    assert sum(x['autonomous_selections'] for x in result['operation_usage'])==0
    result['research_conclusion']=dict(
        autonomous_computation_reuse_established=False,all_five_operations_selected=0,all_five_operations_executed=0,
        parameter_construction_and_return_use='NOT_ENTERED: no autonomous selections, not contract/Worker rejection',
        related_observed_pass_gain=2,related_observed_pass_loss=0,
        related_gain_tasks=['omni-row-754/repeat_1','omni-row-1216/repeat_1'],
        causal_interpretation='No code execution occurred. Related paired improvements cannot be attributed to executed programs; directory/context and model variability are not separated.',
        overall_confirmed_pass_difference=0,
        next_decision='Close this fixed batch. No demonstrated executable skill reuse or request savings; do not revise skills, prompts, or tasks in this run.')
    result['delivery_failure_review']=dict(task_id='omni-row-1259',repeat=1,group='R',verdict='UNVERIFIED',
        reason='Complete received final message contains prose before the JSON object; the unchanged strict parser does not accept it.',
        all_four_finish_reasons='stop',network_incomplete=False,host_answer_extraction=False,
        lock_ref=str(c.LIVE/'episodes/omni-row-1259/repeat_1/R/Locked.json'),
        no_rescore=True,not_a_confirmed_math_failure=True)
    result['transport_audit']=dict(unique_original_requests=len(old_ids),unique_new_requests=len(new_ids),
        unique_combined_requests=len(seen),old_unknown_not_resent=True,all_original_artifacts_preserved=True,
        completed_executors=len(cleanup),all_completed_executors_stopped=all(x['stopped'] for x in cleanup),
        max_request_seconds=max((x['elapsed_seconds'] for x in cleanup),default=None),
        median_request_seconds=statistics.median(x['elapsed_seconds'] for x in cleanup) if cleanup else None,
        max_cleanup_seconds=max((x['cleanup_seconds'] for x in cleanup),default=None),
        new_send_unknown=sum(x['send_unknown'] for x in entries if not x['original']),
        observed_models=dict(Counter(x['provider_model'] for x in entries if 'provider_model' in x)),
        observed_system_fingerprints=dict(Counter(x['system_fingerprint'] for x in entries if 'system_fingerprint' in x)),
        api_type_stream_model_output_unchanged=True,unchanged_catalogs_verified=True,
        independent_subprocess_retries=0,request_audit_ref=str(c.RUN/'postrun/Joined_Request_Audit.json'))
    write_json(c.RUN/'postrun/Joined_Request_Audit.json',entries)
    write_json(c.RUN/'postrun/Joint_Completion.json',dict(
        all_planned_units_processed=result['all_planned_units_processed'],
        all_episodes_have_complete_results=result['all_episodes_have_complete_results'],
        execution_counts=result['execution_counts'],original_completion_preserved=True,
        unresolved_original_request=c.UNKNOWN,original_request_status='SEND_UNKNOWN',
        original_unknown_reservation_microusd=19779,
        total_unique_requests=len(seen),new_unique_requests=len(new_ids),
        shared_max_cost_usd=27,combined_charged_or_reserved_usd=ledger['combined_charged_or_reserved_usd']))
    write_json(c.OUT/'Continuation_Final_Result.json',result)
    related=result['related'];control=result['controls'];overall=result['overall']
    counts=result['execution_counts'];co=result['cost'];ta=result['transport_audit']
    ronly=[r for r in result['pairs'] if r['B']=='FAIL' and r['R']=='PASS']
    bonly=[r for r in result['pairs'] if r['B']=='PASS' and r['R']=='FAIL']
    lines=['# 原冻结自然任务面板：续跑结案','',
        f'**完整结果 {counts.get("COMPLETED_SCORED",0)} 局；基础设施缺失 {counts.get("INFRASTRUCTURE_MISSING",0)} 局；未启动 {counts.get("NOT_STARTED",0)} 局。** 全部 37 题、148 个计划 episode 保留。',
        f'全部计划单元已处理：{result["all_planned_units_processed"]}；全部 episode 获得完整结果：{result["all_episodes_have_complete_results"]}。',
        f'原未知请求未找回、未重发，仍为 SEND_UNKNOWN。此次新增 {ta["unique_new_requests"]} 次请求，合计 {ta["unique_combined_requests"]} 次；新增 SEND_UNKNOWN 为 {ta["new_send_unknown"]}。Teacher、获取、修订、编译模型请求均为 0。',
        '',
        '**本批没有建立程序自主复用：三个新增技能与两个共同旧工具均为零选择、零执行。** 参数构造、契约调用、程序返回和返回后的续解均未进入，不能记作参数失败或 Worker 拒绝。',
        '相关题中 R 比 B 多通过两局，分别为第二次重复的 omni-row-754（两行独立计数的组合）和 omni-row-1216（不同指数下的数量上界）。原响应显示 R 自行推理得到答案；没有任何程序返回，因此不能将差异归因于程序执行。目录上下文与模型波动尚未分离。',
        '全清单 B/R 均确认通过 70/74。完整 episode 配对中请求数相同，R 的已知 usage 峰值估算反而高约 $0.0882。本批按冻结结果结束，不改技能、提示或题目，不追加比较。',
        '','| 分层 | B PASS / 冻结运行数 | R PASS / 冻结运行数 | 仅 R 成功 | 仅 B 成功 | 缺失结果下 R−B 范围 |','|---|---:|---:|---:|---:|---:|']
    for name,s in [('相关题 13 道',related),('控制题 24 道',control),('全部 37 道',overall)]:
        q=s['supplementary_complete_pair_outcomes'];den=s['runs_per_group'];bounds=[round(x*100,3) for x in s['missing_outcome_difference_bounds']]
        lines.append(f'| {name} | {s["verdict_counts"]["B"].get("PASS",0)}/{den} | {s["verdict_counts"]["R"].get("PASS",0)}/{den} | {q.get("R_only",0)} | {q.get("B_only",0)} | {bounds} 个百分点 |')
    lines+=['','各类状态单列（FAIL 为已评分错误；UNVERIFIED 不当作数学 FAIL）：']
    for name,s in [('相关题',related),('控制题',control)]:
        lines.append(f'- {name}：B {canonical(s["verdict_counts"]["B"])}；R {canonical(s["verdict_counts"]["R"])}。')
    lines+=['','R 的 UNVERIFIED 是 omni-row-1259 第二次重复：四次响应均完整接收、finish_reason=stop，但末次含 JSON 前置解释，原严格解析器没有接受最终提交。保留原评分，没有从解释中提取答案补分，也不将它算作网络缺失或已确认的数学错误。']
    lines+=['','仅 R 成功的配对：'+canonical([dict(task_id=r['task_id'],repeat=r['repeat']) for r in ronly]),
            '仅 B 成功的配对：'+canonical([dict(task_id=r['task_id'],repeat=r['repeat']) for r in bonly]),
            '以上新增/损失来自完整配对；缺失局及其 B 对照仍保留在主面板。两次重复先在题内求均值，不用“任一次成功”放大结果。',
            '按已知题族进行任务层重采样，并包容缺失结果的探索性 95% 区间：'+canonical({name:result[name]['family_bootstrap_95_with_missing_bounds'] for name in ('related','controls','overall')}),
            '','| 技能 | 自主选择 | 实际执行 | 正常返回 | 送达续解 | 执行且整题 PASS |','|---|---:|---:|---:|---:|---:|']
    for op in result['operation_usage']:
        lines.append(f'| {op["entry_point"]} | {op["autonomous_selections"]} | {op["executions"]} | {op["normal_returns"]} | {op["returns_delivered"]} | {op["pass_with_execution"]} |')
    lines+=['','实际调用记录 calls 为空，没有待核查参数或程序返回。所有原 Agent 响应、完整提交、评分和目录送达证据仍逐局保留。',
        f'已知 usage 峰值未缓存估算：${co["known_usage_peak_uncached_estimate_usd"]:.8f}；两账合并收费或预留 ${co["combined_charged_or_reserved_usd"]:.6f}，仍未知的原请求预留 $0.019779。实际供应商账单未知，前者不能代表全部支出。',
        'B/R 成本差（R−B）：'+canonical(co['R_minus_B']),
        '完整 episode 配对的成本差（补充）：'+canonical(co['complete_episode_pairs_only']['R_minus_B']),
        '全清单请求差中的缺失局未发轮次不算技能节省；完整配对成本对照与全清单合并账务分别保留。',
        '历史获取及选择成本引用原 Historical_Costs.json；离线修复与故障进程成本见 Engineering_Preparation_Record.json；正式推理与 Worker 成本见本报告机器记录。',
        '',f'新传输最长请求 {ta["max_request_seconds"]:.3f} 秒，最长清理 {ta["max_cleanup_seconds"]:.4f} 秒；全部已结束执行器均确认退出。原 120 秒是读取超时，新版另有 600 秒总时限和 10 秒清理上限。旧约 50 分钟的具体原因未完全确定。',
        '原 149 个文件及冻结资产核验未变，原 Completion 保留中断状态。新补充协议及独立续跑账本没有给本批增加第二份 $27。',
        '','结论范围：此处衡量真实失败、执行反馈和训练正确参考支持下取得的整个技能包。面板有意增加相关题，原题谱系未全部核定，不能等同于独立自然分布总体收益。调用后答对也不能单独归因于代码执行。']
    (c.OUT/'Continuation_Final_Result.md').write_text('\n'.join(lines)+'\n')
    write_json(c.RUN/'postrun/Final_Audit_Receipt.json',dict(audit_source_sha256=c.p.sha(__file__),
        base_result_sha256=c.p.sha(c.OUT/'Joint_Evaluation_Result.json'),
        final_result_sha256=c.p.sha(c.OUT/'Continuation_Final_Result.json'),
        final_report_sha256=c.p.sha(c.OUT/'Continuation_Final_Result.md'),
        no_model_or_worker_calls=True,all_original_files_unchanged=True))
    return dict(status=result['status'],counts=counts,transport=ta)


if __name__=='__main__':print(canonical(audit()))
