"""Read-only result interpretation for the completed frozen pair panel."""
import datetime as dt
import json
from collections import Counter
from pathlib import Path

import audit_zero_free_execution as audit
import prepare_zero_free_transfer as p
import zero_free_transfer_panel as reference
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import write_json


NOTES = {
 'pair-direct-2025': ('DIRECT_RETURN_MATCH', True,
     's0调用total=2025返回1152；后续提交1152。没有额外换算。B也正确，不能计为新增挽救。'),
 'pair-conditional-137': ('EXPLICIT_CORRECT_POSTPROCESSING', True,
     's0自行计成96，s1调用返回94；s2明确写94/136=47/68。真实返回后的公开续解纠正了局部计数，但B最终也正确。'),
 'pair-unordered-246': ('ANSWER_CHANGE_CONSISTENT_WITH_RETURN', True,
     's0自行得到171并拟答85；s1返回165；s2/s3改答82，与(165-1)/2一致。后续没有解释，不能声称观察到内部推理或代码的单独因果效果。'),
 'pair-independent-345': ('VERIFICATION_OF_ALREADY_CORRECT_WORK', True,
     's0已经自行算得228及57/29584；s1调用返回228，随后维持正确答案。因此这一R对B的成功差不能单独归因于该次计算。'),
 'pair-two-stages': ('INCOMPLETE_COMPOSITION', False,
     's0明确需要203与507两项计数后相乘，但只剩s1一个调用窗口；实际仅调用203得到144，未取得507的354。最终20736错误，恰等于144平方；平方复用是数值关系观察，不是模型明确说明的原因。'),
 'pair-alternative-totals': ('INCOMPLETE_COMPOSITION', False,
     's0交付格式错误，s1仅调用309得到216；未取得411的288。最终432错误，恰为216的两倍；不能将此数值关系当作已证实的内部推理。'),
}


def build():
    a = audit.build()
    completion = p.read(p.LIVE / 'Completion.json')
    assert len(a['records']) == 30 and len(a['wire_proofs']) == 120
    assert not a['budget']['unknown_or_pending_requests']
    assert all(x['status'] in {'PASS', 'FAIL'} and len(x['usage']) == 4 for x in a['records'])
    panel = p.read(p.RUN / 'Panel.private.json')
    tasks = {t['task_id']: t for t in panel['tasks']}
    ledger = p.origin.c.rows(p.LIVE / 'budget.jsonl')
    reserves = {x['payload']['request_id']: x['payload'] for x in ledger if x['kind'] == 'RESERVED'}
    settlements = {x['payload']['request_id']: x['payload'] for x in ledger if x['kind'] == 'SETTLED'}
    assert len(reserves) == len(settlements) == 126
    semantic, formatting = [], []
    for e in a['records']:
        f = Path(e['folder'])
        logs = p.origin.c.rows(f / 'requests.jsonl')
        reqs = [x['payload'] for x in logs if x['kind'] == 'NO_GOLD_REQUEST']
        raws = [x['payload'] for x in logs if x['kind'] == 'RAW_RESPONSE']
        lock = p.read(f / 'Locked.json')
        for slot, (q, r) in enumerate(zip(reqs, raws)):
            body = json.loads(q['wire']['messages'][1]['content'])
            assert q['request_id'] == r['request_id'] == e['episode_id'] + f'/s{slot}'
            assert body['transcript'] == lock['public_transcript'][:slot]
            assert body['remaining_requests'] == 4 - slot and body['calls_allowed'] == (slot < 2)
        formatting.append(dict(task_id=e['task_id'], group=e['group'],
            invalid_intermediate_rounds=[i for i, t in enumerate(lock['public_transcript']) if t['action'] == 'unparseable'],
            finish_reasons=[x['response']['choices'][0]['finish_reason'] for x in raws],
            final_answer_contract=lock.get('delivery_status'), requests_ref=str(f / 'requests.jsonl')))
        for call in e['calls']:
            c = dict(call, task_id=e['task_id'], group=e['group'])
            if e['group'] == 'D':
                assert not call['executed'] and call['contract_status'] == 'DENIED'
                c.update(classification='UNREGISTERED_OPERATION_ATTEMPT', parameter_meaning_valid=True,
                    return_correctness='NOT_EXECUTED', return_use='NO_RETURN_AVAILABLE',
                    note='D只有说明；新函数未注册，真实拒绝为UNKNOWN_OPERATION，没有模拟返回，也没有Worker执行。')
            else:
                assert e['group'] == 'R' and call['source_sha256'] == p.CODE_SHA
                total = call['arguments']['total']
                expected = len(reference.pairs(total))
                assert call['worker_status'] == 'OK' and call['returned']['value'] == expected
                assert call['followup_request_ids']
                tag, used, note = NOTES[e['task_id']]
                c.update(classification=tag, parameter_meaning_valid=True, independently_expected_return=expected,
                    return_correctness='PASS', return_reference=str(p.REPO / 'scripts/zero_free_transfer_panel.py'),
                    reference_source_sha256=p.sha(p.REPO / 'scripts/zero_free_transfer_panel.py'),
                    correct_full_target_use=used, note=note,
                    source_code_causal_effect='NOT_IDENTIFIED_BY_THIS_TRAJECTORY')
            c['raw_response_archive'] = str(f / 'requests.jsonl')
            semantic.append(c)
        e['semantic_review_ref'] = str(p.RUN / 'postrun/Semantic_Call_Review.json')
        e['episode_seconds'] = lock['seconds']
        e['ledger_reserved_or_charged_usd'] = sum(
            settlements[q['request_id']].get('cost_microusd', reserves[q['request_id']]['cost_upper_microusd'])
            for q in reqs) / 1e6
    assert sum(c['executed'] for c in semantic) == 6
    prep = []
    for f in sorted(p.RUN.glob('preparation*/**/tools.jsonl')):
        prep.extend(dict(x['payload'], journal_ref=str(f)) for x in p.origin.c.rows(f) if x['kind'] == 'FROZEN_CALL_FINISHED')
    assert len(prep) == 4
    strata = {}
    for kind in ('CONTROLLED_STRUCTURE', 'PARAMETER_VARIANT', 'CONTROLLED_BOUNDARY'):
        strata[kind] = {g: dict(Counter(e['status'] for e in a['records'] if e['group'] == g and e['kind'] == kind)) for g in ('B', 'D', 'R')}
    comparisons = {name: dict(Counter(x['outcome'] for x in a['pairs'] if x['comparison'] == name)) for name in ('R-B', 'D-B', 'R-D')}
    for g, v in a['groups'].items():
        v['total_tokens'] = v['input_tokens'] + v['output_tokens']
        v['episode_seconds'] = sum(e['episode_seconds'] for e in a['records'] if e['group'] == g)
        v['ledger_reserved_or_charged_usd'] = sum(e['ledger_reserved_or_charged_usd'] for e in a['records'] if e['group'] == g)
        v['intermediate_format_errors'] = sum(len(x['invalid_intermediate_rounds']) for x in formatting if x['group'] == g)
    deltas = {name: {k: a['groups'][name[0]][k] - a['groups'][name[-1]][k] for k in
        ('requests', 'input_tokens', 'output_tokens', 'total_tokens', 'peak_uncached_usd', 'executed_calls', 'tool_wrapper_seconds', 'worker_inner_seconds', 'episode_seconds')}
        for name in comparisons}
    controls = dict(call_attempts=0, executed_calls=0, R_vs_B_loss=0,
        D_vs_B_loss=['control-forbid-seven'],
        interpretation='R四个控制题均正确且未调用新函数；D在额外禁止7时答42而B/R均40，无工具执行，不能归为错误程序返回。',
        octal_refusal='R的首轮原文明确辨认新函数是十进制而题目是八进制，因此不调用；其余无调用不推测选择心理。')
    costs = dict(groups=a['groups'], differences=deltas,
        formal_model_sends=120, formal_workers=6, formal_host_scores=30,
        preparation_model_sends=0, preparation_workers=4, preparation_fixture_scores=4,
        preparation_tool_wrapper_seconds=sum(x['seconds'] for x in prep),
        preparation_worker_inner_seconds=sum(x['worker_seconds'] for x in prep),
        formal_start_utc=dt.datetime.fromtimestamp(ledger[0]['at'], dt.timezone.utc).isoformat(),
        last_settlement_utc=dt.datetime.fromtimestamp(ledger[-1]['at'], dt.timezone.utc).isoformat(),
        elapsed_to_last_settlement_seconds=ledger[-1]['at'] - ledger[0]['at'],
        peak_uncached_usage_usd=sum(x['peak_uncached_usd'] for x in a['groups'].values()),
        ledger_reserved_or_charged_usd=a['budget']['charged_or_reserved_cost_microusd'] / 1e6,
        cap_usd=6, provider_invoice=False, unknown_reserve_usd=0,
        note='Usage prices use frozen uncached peak rates .30/1.20 USD per million. Ledger conservatively keeps per-wire cost reservation even after tokens settle; neither is a provider invoice. All30episodes have4complete responses, so costs do not exploit missing requests.',
        historical_ref=str(p.RUN / 'Historical_Costs.json'))
    result = dict(a, strata=strata, comparisons=comparisons, semantic_calls=semantic,
        control_review=controls, formatting=formatting, resource_costs=costs,
        semantic_review_required=False, classification='CONTROLLED_STRUCTURE_COMPOSITION_AND_BOUNDARY_TRANSFER',
        all_planned_units_processed=True, all_episodes_complete=True, missing=0, unverified=0,
        no_natural_transfer_estimate=True, new_teacher_sends=0, new_skill_versions=0,
        inference='Observed R-B net+1 and R-D net+3 on ten constructed probes from one known source ancestor; no population-generalization or pure-code causal claim.')
    write_json(p.RUN / 'postrun/Semantic_Call_Review.json', dict(calls=semantic, controls=controls, no_new_execution=True))
    write_json(p.RUN / 'postrun/Resource_Accounting.json', costs)
    write_json(p.RUN / 'postrun/Final_Result.json', result)
    write_json(p.OUT / 'Zero_Free_Transfer_Result.json', result)
    closure = dict(run_id=p.RUN.name, protocol_sha256=a['protocol_sha256'], status='COMPLETE',
        model_sends=120, worker_calls=10, formal_workers=6, preparation_workers=4,
        episodes=30, all_planned_units_processed=True, all_episodes_complete=True, unknown_sends=0,
        teacher_requests=0, natural_applicable=0, result_ref=str(p.RUN / 'postrun/Final_Result.json'),
        frozen_assets_verified_unchanged=True, source_code_sha256=p.CODE_SHA)
    immutable(p.RUN / 'postrun/Closure.json', closure)
    table = ['|任务（类型）|B答案|D答案|R答案|独立参考|', '|---|---|---|---|---|']
    labels = {'CONTROLLED_STRUCTURE': '结构', 'PARAMETER_VARIANT': '参数', 'CONTROLLED_BOUNDARY': '控制'}
    for tid, t in tasks.items():
        es = {e['group']: e for e in a['records'] if e['task_id'] == tid}
        cells = [f"{es[g]['answer']}（{es[g]['status']}）" for g in ('B', 'D', 'R')]
        table.append(f"|{tid}（{labels[t['kind']]}）|" + '|'.join(cells) + f"|{t['gold_answer']}|")
    money = ['|组别|请求|输入tokens|输出tokens|Worker|Worker内部秒 / 调用总秒|usage费用估算USD|', '|---|---:|---:|---:|---:|---:|---:|']
    for g, v in a['groups'].items():
        money.append(f"|{g}|{v['requests']}|{v['input_tokens']}|{v['output_tokens']}|{v['executed_calls']}|{v['worker_inner_seconds']:.4f} / {v['tool_wrapper_seconds']:.4f}|{v['peak_uncached_usd']:.6f}|")
    calltable = ['|R任务|真实参数→返回|整题衔接证据|', '|---|---|---|']
    for c in semantic:
        if c['group'] == 'R': calltable.append(f"|{c['task_id']}|{c['arguments']} → {c['returned']['value']}|{c['note']}|")
    text = f"""# 数对冻结学习包：新任务小面板结果

已完成10题×B/D/R共30局、120次Actor请求，全部答案完整锁定和评分，无未验证、基础设施缺失或未启动单元。R自主调用数对程序6次，6次参数合法、真实执行、独立核对返回正确，并进入后续实际请求；其中4题最终正确，2题组合未完成。

**B 7/10，D 5/10，R 8/10。** R对B新增成功2题、损失成功1题，净+1；R对D新增成功4题、损失1题，净+3。四道控制题R全部正确、零调用，没有观察到R对B的控制题负迁移。D在禁止0和7的控制题失败，未执行任何程序。

自然适用题为0，**自然迁移不可估计**。本面板只有5道受控结构题、1道纯参数题和4道构造边界题，全部保留与来源392的派生谱系。支持受控结构／组合迁移的探索性观察，不代表自然分布总体收益。

## 冻结条件与证据边界

Run `{p.RUN.name}`，协议 `{a['protocol_sha256']}`。数对源码 `{p.CODE_SHA}`，说明、契约、范围2..1000000、编译绑定均保持不变。基线为原定当前五工具。D/R收到逐值相同的说明与训练用法，D没有新操作注册或模拟返回，R多一个真实调用入口；额外目录tokens全部计费。三个条件均4轮，前两轮可调用，每局最多2次，无点名、无代填参数、无免费续解。

有限自然筛选查看9107条，排除已知曝光／近族后完整审查22条，未找到该精确操作的适用题，按预定规则结束筛选。构造题与参考在Actor前冻结，参考来自独立枚举和数字集合交叉核验，没有运行候选来生成标准答案。10个结构子家族共享一个已知来源祖先，不能视为10个独立自然题族。

## 全部逐题结果

{chr(10).join(table)}

5道结构题：B2/5、D2/5、R3/5；1道参数题：B1/1、D0/1、R1/1；4道控制题：B4/4、D3/4、R4/4。

|比较|双方成功|仅前组成功|仅后组成功|双方失败|净成功差|
|---|---:|---:|---:|---:|---:|
|R−B|6|2|1|1|+1|
|D−B|3|2|4|1|−2|
|R−D|4|4|1|1|+3|

R对B的新增成功是`pair-unordered-246`、`pair-independent-345`，损失成功是`pair-two-stages`。全部冻结题均进入主比较；缺失影响为0，但每条件只有一次样本且共享祖先，不据此给出虚假的精确置信区间或稳定总体效应。

## 调用与整题结果分别核查

{chr(10).join(calltable)}

D在`pair-unordered-246`与`pair-two-stages`各尝试一次未注册的新函数，均正常拒绝`UNKNOWN_OPERATION`，真实Worker为0；拒绝反馈确实进入续轮。不能把D的尝试算成执行，也不能把这个按设计的不可调用条件称为调度故障。

两道需要两项计数的题均先消耗了s0，只在最后一个调用窗口s1计算第一项，随后整题失败。这是已有四轮／两窗口协议下的组合安排与续解问题，不是本次返回值算错；本轮不增加调用窗口或补跑。独立抽样概率题在调用前已经算对，说明该题的配对增益不能直接归于代码执行。R−D还包含可调用目录、行为及随机响应差异，不能机械解释为纯计算因果效应。

控制题均无真实调用。八进制题R明确指出该工具只处理十进制；其余未说明选择理由时不推测心理。格式问题原样保留：B/D/R中间轮格式拒绝分别为{a['groups']['B']['intermediate_format_errors']}/{a['groups']['D']['intermediate_format_errors']}/{a['groups']['R']['intermediate_format_errors']}次，仍消耗原固定轮数，没有宿主选答案、重试或修改旧成绩。

## 成本与身份

{chr(10).join(money)}

R相对B：输入+{deltas['R-B']['input_tokens']}，输出{deltas['R-B']['output_tokens']}，总tokens{deltas['R-B']['total_tokens']:+}，usage费用估算{deltas['R-B']['peak_uncached_usd']:.6f}美元；相对D：输入+{deltas['R-D']['input_tokens']}，输出{deltas['R-D']['output_tokens']}，总tokens{deltas['R-D']['total_tokens']:+}，费用估算{deltas['R-D']['peak_uncached_usd']:.6f}美元。请求均40次，未减少；成本下降主要来自更短输出，不能只计程序运行时间。

本线完整usage按冻结未缓存峰值价格估算合计${costs['peak_uncached_usage_usd']:.6f}，不是供应商账单；保守账本仍占用${costs['ledger_reserved_or_charged_usd']:.6f}，在$6内，未知费用0。正式Worker6次，另有准备4次，总10/64；正式评分30、夹具评分4。正式计时到最后结算{costs['elapsed_to_last_settlement_seconds']:.1f}秒，所有成本比较均使用完整4轮，未将少发请求当效率收益。

历史两来源Run实际发送19次、完整18次，已知usage费用估算$0.14274816，另保留旧未知$0.345811；数对选中初稿$0.03856908只是其中一笔，不称为从零获取全部技能的成本。本线准备、评价、历史获取及吸收补充分账，均不借用旧余额。

## 结案

数对产物已在条件概率、无序去重等新构造结构中接入，观察到小面板整题净收益和较短输出，但两项组合计算仍有明显衔接失败。保持现有受限产物，不改源码或说明，不追加重复、学习或更难题。自然任务价值仍待单独有可信材料的评价，不能用本面板替代。

协议与清单：[协议]({p.OUT / 'Zero_Free_Transfer_Protocol.md'})、[任务/家族/参考]({p.RUN / 'Panel.private.json'})。完整证据：[逐题结果与成本]({p.RUN / 'postrun/Final_Result.json'})、[调用语义核查]({p.RUN / 'postrun/Semantic_Call_Review.json'})、[120份实际wire与原响应绑定]({p.RUN / 'postrun/Execution_Audit.json'})、[资源账本]({p.RUN / 'postrun/Resource_Accounting.json'})、[结案]({p.RUN / 'postrun/Closure.json'})。
"""
    (p.OUT / 'Zero_Free_Transfer_Result.md').write_text(text)
    return dict(groups={g: v['outcomes'] for g, v in a['groups'].items()}, comparisons=comparisons, costs=costs['peak_uncached_usage_usd'])


if __name__ == '__main__':
    print(json.dumps(build(), ensure_ascii=False))
