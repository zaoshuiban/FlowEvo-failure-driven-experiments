"""Postrun audit for the single authorized replacement; never sends or executes."""
import datetime as dt
import hashlib
import json
from collections import Counter

import prepare_absorption_supplement as p
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.math_transport import validate_solver_messages
from failure_evo.pilot_runtime import write_json
from report_error_step_acquisition import http_check, usage


def build():
    plan = p.verify()
    completion = p.read(p.LIVE / 'Completion.json')
    folder = p.LIVE / 'jobs/absorption/attempt_0'
    checked = p.read(folder / 'Checks.json')
    candidate = checked['candidate']
    v = p.read(folder / 'Validation.json')
    raw = p.read(folder / 'Full_Provider_Response.json')
    wire = p.read(p.LIVE / 'channel/requests' / p.NEW_ID / 'request.json')
    assert wire == p.read(p.RUN / 'Teacher_Request_Preview.json')
    assert raw == p.read(p.LIVE / 'channel/requests' / p.NEW_ID / 'response.json')
    oldfolder = p.origin.LIVE / 'jobs/absorption/attempt_0'
    old = p.read(oldfolder / 'Validation.json')
    oldcheck = p.read(oldfolder / 'Checks.json')
    sent_feedback = json.loads(wire['messages'][1]['content'])['revision']['actual_feedback']
    assert sent_feedback == old['public_feedback']
    assert wire['thinking'] == {'type': 'enabled'} and wire['reasoning_effort'] == 'high'
    assert wire['max_tokens'] == 32768 and wire['stream'] is False and 'temperature' not in wire
    assert raw['choices'][0]['finish_reason'] == 'stop' and raw['model'] == 'deepseek-v4-pro'
    assert v['qualified'] and v['source']['passed'] and len(v['parameter_checks']) == 8
    assert all(x['executed'] and x['passed'] for x in v['parameter_checks'])
    assert v['return_ablation']['math_verdict'] != 'PASS' and v['compiled']['passed']
    assert candidate['code'].encode() == __import__('pathlib').Path(v['card']['code_path']).read_bytes()
    assert hashlib.sha256(candidate['code'].encode()).hexdigest() == checked['identity']['source_sha256']
    assert v['compiled']['source_sha256'] == checked['identity']['source_sha256']
    assert v['card']['status'] == 'draft' and v['card']['support_count'] == 1
    proofs = [http_check(p.LIVE / 'channel', p.NEW_ID, wire, raw)]
    ledger = p.c.rows(p.LIVE / 'budget.jsonl')
    sends = [x for x in ledger if x['kind'] == 'NETWORK_SEND_STARTED']
    assert len(sends) == len({x['payload']['request_id'] for x in sends}) == 17
    assert sum(x['payload']['request_id'] == p.NEW_ID for x in sends) == 1
    assert all(x['payload']['request_id'] != p.OLD_ID for x in sends)
    assert not completion['budget']['unknown_or_pending_requests']
    reserves = {x['payload']['request_id']: x['payload'] for x in ledger if x['kind'] == 'RESERVED'}
    settles = {x['payload']['request_id']: x['payload'] for x in ledger if x['kind'] == 'SETTLED'}
    assert len(reserves) == len(settles) == 30
    teacher = dict(usage(raw, (1.32, 3.96)), requests=1,
        reasoning_tokens=raw['usage']['completion_tokens_details']['reasoning_tokens'],
        generation_tokens_include_reasoning=True, model=raw['model'], fingerprint=raw.get('system_fingerprint'),
        response_id=raw['id'], finish_reason=raw['choices'][0]['finish_reason'],
        request_id=p.NEW_ID, final_content_only_parsed=True,
        raw_response_ref=str(folder / 'Full_Provider_Response.json'),
        actual_wire_ref=str(p.LIVE / 'channel/requests' / p.NEW_ID / 'request.json'))
    handoff = p.read(p.RUN / 'actor_handoffs/absorption.json')
    assert fingerprint(handoff) == p.read(p.RUN / 'actor_handoffs/absorption_Freeze.json')['sha256']
    task = p.read(p.RUN / 'Actor_Public_Tasks.json')[0]
    episodes, costs = [], {g: Counter() for g in ('B', 'R')}
    for item in handoff['schedule']:
        f = p.LIVE / 'actors' / item['task_id'] / f'repeat_{item["repeat"]}' / item['group']
        lock, score = p.read(f / 'Locked.json'), p.read(f / 'score.json')
        require_lock(lock, f / 'controller.jsonl')
        assert score['locked_sha256'] == lock['locked_sha256']
        journal = p.c.rows(f / 'requests.jsonl')
        qs = [x['payload'] for x in journal if x['kind'] == 'NO_GOLD_REQUEST']
        rs = [x['payload'] for x in journal if x['kind'] == 'RAW_RESPONSE']
        assert len(qs) == len(rs) == 4
        cards = handoff['baseline_cards'] if item['group'] == 'B' else handoff['enhanced_cards']
        expected_catalog = p.p.prior.catalog(cards)
        eusage = Counter(requests=4)
        for slot, (q, r) in enumerate(zip(qs, rs)):
            w, response = q['wire'], r['response']
            with delivery_scope(p.example()): validate_solver_messages(w['messages'], p.p.POLICY)
            body = json.loads(w['messages'][1]['content'])
            assert body['problem'] == task['problem'] and body['catalog'] == expected_catalog
            assert body['transcript'] == lock['public_transcript'][:slot]
            assert body['calls_allowed'] == (slot < 2) and body['remaining_requests'] == 4 - slot
            assert q['request_id'] == r['request_id'] == item['episode_id'] + f'/s{slot}'
            assert w['model'] == response['model'] == 'deepseek-flash'
            assert w['thinking'] == {'type': 'disabled'} and w['max_tokens'] == 4096 and w['temperature'] == 0
            proofs.append(http_check(f, q['request_id'], w, response, consumed=True))
            eusage.update(usage(response, (.3, 1.2)))
        toolrows = p.c.rows(f / 'tools.jsonl') if (f / 'tools.jsonl').exists() else []
        started = [x['payload'] for x in toolrows if x['kind'] == 'FROZEN_CALL_STARTED']
        finished = {x['payload']['call_id']: x['payload'] for x in toolrows if x['kind'] == 'FROZEN_CALL_FINISHED'}
        calls = []
        for s in started:
            end = finished[s['call_id']]
            assert s['arguments'] == candidate['source_arguments']
            assert s['source_sha256'] == checked['identity']['source_sha256']
            assert s['contract_sha256'] == checked['identity']['contract_sha256']
            assert end['worker_status'] == 'OK' and end['public_result']['value'] == '20/31'
            assert lock['public_transcript'][0]['action'] == 'call'
            next_body = json.loads(qs[1]['wire']['messages'][1]['content'])
            assert next_body['transcript'][0]['feedback'] == end['public_result']
            assert json.loads(rs[1]['response']['choices'][0]['message']['content'])['answer'] == '20/31'
            calls.append(dict({**s, **end}, arguments_correct=True, independent_return_correct=True,
                result_delivered_to_actor=True, followup_request_id=qs[1]['request_id'],
                complete_answer_matches_full_probability=True,
                use_evidence='Immediate followup submits the exact full probability returned. No explanation of internal reasoning is claimed.',
                source_example_exposed=True, new_task_transfer=False, journal_ref=str(f / 'tools.jsonl')))
        assert len(calls) == (1 if item['group'] == 'R' else 0)
        eusage.update(worker_calls=len(calls), tool_wrapper_seconds=sum(x['seconds'] for x in calls),
            worker_inner_seconds=sum(x['worker_seconds'] for x in calls))
        eusage['ledger_reserved_or_charged_usd'] = sum(settles[q['request_id']].get('cost_microusd', reserves[q['request_id']]['cost_upper_microusd']) for q in qs) / 1e6
        costs[item['group']].update(eusage)
        episodes.append(dict(**item, final_answer=lock['final_answer'], verdict=score['math_verdict'],
            calls=calls, usage=dict(eusage), public_transcript=lock['public_transcript'],
            lock_ref=str(f / 'Locked.json'), score_ref=str(f / 'score.json'), requests_ref=str(f / 'requests.jsonl'),
            role='EXPOSED_SOURCE_DEVELOPMENT_NOT_TRANSFER'))
    workers = [dict(path=str(f), receipt=p.read(f)) for f in sorted((p.LIVE / 'execution/executions').rglob('result.json'))]
    assert len(workers) == 11 and len(proofs) == 17
    assert completion['budget']['tool_calls'] == 13
    pairs = [dict(repeat=r, B=next(e['verdict'] for e in episodes if e['group'] == 'B' and e['repeat'] == r),
        R=next(e['verdict'] for e in episodes if e['group'] == 'R' and e['repeat'] == r)) for r in (0, 1)]
    assert all(x['B'] == x['R'] == 'PASS' for x in pairs)
    regressions = []
    for row in v['parameter_checks']:
        prev = next(x for x in old['parameter_checks'] if x['case']['label'] == row['case']['label'])
        assert prev['case'] == row['case']
        regressions.append(dict(case=row['case'], old_status=prev['status'], old_output=prev['output'],
            new_status=row['status'], new_output=row['output'], old_executed=prev['executed'], new_executed=row['executed'],
            old_pass=prev['passed'], new_pass=row['passed'], receipt_ref=str(folder / 'parameters' / (row['case']['label'] + '.json'))))
    assert sum(not x['old_pass'] and x['new_pass'] for x in regressions) == 2
    oldunknown = p.check_old_response()
    assert oldunknown['status'] == 'NO_TRUSTED_COMPLETE_OLD_RESPONSE'
    oldclosure = p.read(p.origin.RUN / 'postrun/Closure.json')
    assert oldclosure['unknown_reserve_usd'] == .345811
    deadline = ledger[0]['payload']['deadline']
    timechecks = [dict(request_id=s['payload']['request_id'], remaining_at_send=deadline-s['at'],
        required_full_allowance=790 if s['payload']['request_id'] == p.NEW_ID else 640) for s in sends]
    assert all(x['remaining_at_send'] >= x['required_full_allowance'] for x in timechecks)
    known_cost = teacher['peak_uncached_usage_estimate_usd'] + sum(x['peak_uncached_usage_estimate_usd'] for x in costs.values())
    token_total = teacher['total_tokens'] + sum(x['total_tokens'] for x in costs.values())
    assert token_total == completion['budget']['charged_or_reserved_tokens']
    result = dict(run_id=p.RUN.name, protocol_sha256=fingerprint(plan), status='COMPLETE',
        primary=p.read(p.LIVE / 'Primary_Response_Selection.json'), old_unknown_unchanged=True,
        original_unknown_id=p.OLD_ID, old_unknown_reserve_usd=.345811,
        old_response_audit=str(p.RUN / 'Unknown_Response_Audit.json'),
        original_response_not_recovered=True, new_teacher_sends=1, candidate=checked['identity'],
        previous_candidate=oldcheck['identity'], semantic_review=v['semantic_review'], error_coverage=v['error_coverage'],
        actual_feedback_sha256=fingerprint(sent_feedback), feedback_exactly_matches_old_real_checks=True,
        teacher=teacher, source=dict(answer=v['source']['source_answer'], verdict=v['source']['math_verdict'], execution=v['source']['execution']['identity']),
        regression_checks=regressions, ablation_verdict=v['return_ablation']['math_verdict'], compiled=v['compiled'],
        qualified_count=1, catalog_status=checked['checks']['actor_catalog'], source_ref=str(folder / 'Validation.json'),
        episodes=episodes, pairs=pairs, costs={g: dict(x) for g, x in costs.items()}, wire_proofs=proofs,
        learning_workers=workers, presend_time_evidence=timechecks, budget=completion['budget'],
        model_sends=17, actor_sends=16, worker_calls=13, learning_worker_calls=11, actor_worker_calls=2,
        source_scores=2, actor_scores=4, preparation_workers=0, compiler_model_requests=0,
        known_tokens=token_total, peak_uncached_usage_usd=known_cost, new_unknown_reserve_usd=0,
        ledger_reserved_or_charged_usd=completion['budget']['charged_or_reserved_cost_microusd']/1e6,
        cost_is_invoice=False, old_costs_not_transferred=True, all_authorized_normal_stages_complete=True,
        original_program_bytes_preserved=True, no_pair_panel_access=True,
        formal_start_utc=dt.datetime.fromtimestamp(ledger[0]['at'], dt.timezone.utc).isoformat(),
        elapsed_to_last_settlement_seconds=ledger[-1]['at']-ledger[0]['at'],
        inference='A new complete replacement fixed the two observed boundary exceptions and passed all eight frozen cases. Source B/R both2/2; R autonomous calls2/2; no source accuracy increment and no new-task transfer claim.')
    write_json(p.RUN / 'postrun/Actual_Evidence_Audit.json', result)
    write_json(p.OUT / 'Absorption_Supplement_Result.json', result)
    immutable(p.RUN / 'postrun/Host_Review_Resolution.json', dict(status='COMPLETE', plan_ref=str(folder / 'Host_Validation_Plan.json'),
        validation_ref=str(folder / 'Validation.json'), note='Original driver pending-marker and completion-template text retained; independent review is now complete.'))
    immutable(p.RUN / 'postrun/Closure.json', dict(run_id=p.RUN.name, status='COMPLETE', protocol_sha256=fingerprint(plan),
        new_teacher_sends=1, actor_sends=16, worker_calls=13, qualified_count=1, all_episodes_complete=True,
        source_actor_pass={'B':2,'R':2}, source_actor_calls={'B':0,'R':2},
        old_unknown_preserved=True, old_unknown_reserve_usd=.345811, new_unknown=0,
        usage_cost_estimate_usd=known_cost, ledger_reserved_or_charged_usd=result['ledger_reserved_or_charged_usd'],
        cap_usd=2, no_automatic_further_revision=True, new_natural_evaluation=0,
        result_ref=str(p.RUN / 'postrun/Actual_Evidence_Audit.json')))
    immutable(p.RUN / 'Next_Evaluation_Handoff.json', dict(status='NOT_STARTED_OR_AUTHORIZED',
        qualified_manifest_ref=str(p.RUN / 'Qualified_Draft_Manifest.json'), global_activation=False,
        role='SINGLE_EXPOSED_SOURCE_RESTRICTED_DRAFT', validated_parameter_cases=8,
        instruction='Future natural use requires a separately frozen task list, permission and budget. No further revision in this supplement; pair panel remains independent.',
        source_score_increment_observed=False))
    return result


def render(r):
    folder = p.LIVE / 'jobs/absorption/attempt_0'
    rows = ['|固定案例|原首稿实际结果|新修订实际返回|独立参考|', '|---|---|---|---|']
    for x in r['regression_checks']:
        before = x['old_output'].get('returned', x['old_output'].get('error_type', x['old_status']))
        rows.append(f"|{x['case']['label']}|{before}|{x['new_output']['returned']}|{x['case']['expected']}|")
    costrows = ['|项目|B|R|R−B|', '|---|---:|---:|---:|']
    for label, key in [('Actor请求','requests'), ('输入tokens','input_tokens'), ('输出tokens','output_tokens'),
                       ('总tokens','total_tokens'), ('Worker','worker_calls')]:
        b, v = r['costs']['B'][key], r['costs']['R'][key]
        costrows.append(f'|{label}|{b}|{v}|{v-b:+}|')
    b, v = r['costs']['B']['peak_uncached_usage_estimate_usd'], r['costs']['R']['peak_uncached_usage_estimate_usd']
    costrows.append(f'|usage峰时未缓存费用估算USD|{b:.8f}|{v:.8f}|{v-b:+.8f}|')
    text = f"""# 吸收概率：唯一补充修订与来源接入结果

**取得1个新合格受限draft。** 新请求获得完整交付，来源返回`20/31`，原定八项参数检查全部通过，返回置空后无法提交有效答案，现有编译保存／库绑定后真实调用通过。原首稿失败的第一跳直接成功、第一跳直接失败两个案例分别正确返回`1`、`0`，其余六例回归保持正确；目录容量也通过。这是针对真实执行反馈取得的纠错证据，不只是契约变动。

条件性来源Actor检查完成4/4局：**B 2/2，R 2/2**。R自主选择并真实调用2/2次，原始参数正确，返回进入下一轮，随后提交20/31；B没有调用，也两次答对。因此没有观察到本来源的准确率增量，不能把调用等同于挽救。全部属于已曝光2363训练来源开发证据，不并入数对新任务成绩，不称为独立迁移。

## 原未知请求与新身份

补充Run `{p.RUN.name}`，协议 `{r['protocol_sha256']}`。旧`acquire/absorption/teacher/2`没有恢复可信完整正文：归档仍只有2字节部分正文，缺少供应商响应ID或已确认可用的请求级查询来源；没有拿账单推导内容，没有用生成接口查询，没有拼接候选。

用户单独授权后，以新ID`{p.NEW_ID}`发送一次额外修订。实际wire SHA `c80e20658fa0d4d344942b973400032a42ee938509df9a9b522f9a02d0ee9c07`，与原未知请求完全相同，首稿、八项实际检查、允许训练参考和容量反馈没有被换掉。发送前再次核对旧响应仍缺失，提前固定新发送为主结果；不是按候选成绩选择版本。

新响应ID`{r['teacher']['response_id']}`，HTTP完整正文和清理回执均绑定新请求。约499.10秒内取得完整正文，`finish_reason=stop`。原Run的`SEND_UNKNOWN`、中断结案、两次发送计数及**$0.345811**预留均保留，旧请求没有伪造结算或释放。新响应不回填成旧Run正常完成。

## 改变了什么，验证到哪里

入口仍为`stop_on_dime_probability(step_a, step_b, prob_a_num, prob_a_den, small_coin_period, large_coin_period)`。新源码 SHA `{r['candidate']['source_sha256']}`；旧首稿 SHA `{r['previous_candidate']['source_sha256']}`。保留原模型新交付的Python字节，编译模块逐字节吻合，没有宿主补算法。来源适配器仍只传公开`(3,7,2,3,5,10)`并做字符串转换，没有预先构造状态或藏入答案；两版适配器仅字节格式不同，分别保存身份。

原首稿为全部非终止剩余类解方程，在两个第一跳就终止的例子里，被与实际起点无关的闭合状态拖成奇异系统。新程序加入第一跳终止的直接混合，并从终止状态反向筛选能到达它们的非终止状态，再建立精确有理数方程。状态建模、目标硬币区分和空起点处理均在模型生成的模块内部。

{chr(10).join(rows)}

八例全都实际进入现有隔离Worker后端，未删除失败例、缩小支持范围或用异常作为这两例的成功标准。来源`20/31`另行执行通过。来源返回置空时状态为`UNVERIFIED`（无法得到有效完整答案），说明适配器依赖真实返回；它是干预检查，不是候选自然失败。编译后用`unbiased`案例再次调用返回`4/5`，源码SHA一致。

目录实际条目为1651字节，低于原2048字节限制，未修改框架容量。Python、参数及契约校验通过，说明不再阻止接入。程序声明两个正跳长1..1000、概率分子0..1000／分母1..1000且分子不大于分母、两周期2..12且大周期为小周期的严格倍数、初始0为空。这些有限检查支持来源和列出的边界，不证明声明范围内所有输入，也不把它扩展成任意吸收链求解器。

## 来源Actor的实际使用

|重复|B最终答案|R实际调用|R最终答案|配对|
|---|---|---|---|---|
|0|20/31 PASS|公开参数(3,7,2,3,5,10)→20/31|20/31 PASS|双方成功|
|1|20/31 PASS|公开参数(3,7,2,3,5,10)→20/31|20/31 PASS|双方成功|

同一五工具基线、同一deepseek-flash配置、四轮和前两轮工具窗口；执行顺序B/R/R/B，每局独立状态。R没有额外轮数、点名提示或宿主代填参数，新技能只按冻结目录展示。两次都是s0自主交付合法调用，s1立即提交完整返回值，后续维持答案；未观察到遗漏后处理或把局部量当整题答案。

来源已在训练中曝光；R实际目录的`output`字段还包含`20/31`例值，恰为此来源的正确答案。因此真实调用证明链路执行了，随后正确提交不能单独证明独立求解，也不证明Actor可在未来自然题独立建模。B的一次首轮有JSON尾随文本格式错误，消耗原轮次后最终正确，未额外修接口或补轮。没有新增自然题、1216或754补跑。

## 配置、时间和分账

实际Teacher为`deepseek-v4-pro`、`thinking.type=enabled`、`reasoning_effort=high`、生成上限32768，非流式JSON，无temperature确定性承诺。返回模型标识一致，fingerprint `{r['teacher']['fingerprint']}`。原始推理和最终字段完整归档，仅最终content用于解析；输入15673 tokens，生成21945，其中供应商标记的推理19217，推理已含在生成计量中，不重复相加。

本线实际**1次Teacher＋16次Actor＝17次模型发送**，每个请求都找到完整响应和清理回执，新SEND_UNKNOWN为0。Worker13/19：来源1、固定参数8、返回依赖1、编译1、Actor2；准备0。宿主评分来源及置空共2、Actor4；编译和评分模型0。验证Worker含包装耗时4.5211秒，Actor调用包装耗时0.6589秒、内部执行0.0224秒。

{chr(10).join(costrows)}

Teacher usage峰时未缓存估算$0.10759056，本补充全部已知usage估算**${r['peak_uncached_usage_usd']:.8f}**；保守账本占用**${r['ledger_reserved_or_charged_usd']:.6f}**，均在新$2上限内。这些不是供应商实际账单；缓存可能使真实费用不同。原未知$0.345811仍在原账本单列，不由新响应冲销，也不与数对$6预算混用。历史获取／版本选择成本保留在旧报告，不能把这次修订费当成从零取得技能的完整成本。

正式计时起点`{r['formal_start_utc']}`，到末次结算{r['elapsed_to_last_settlement_seconds']:.1f}秒，中间宿主核对占用原持续时钟，未重置。每次发送前保留完整请求600秒、清理10秒及必要后处理余量：Teacher共790秒，Actor640秒。17次实际发送均有足够剩余时间，零API验收已覆盖不足时`NOT_SENT_TIME_BUDGET`且不进入网络；未改原120秒读取、600秒请求总限时或隐式重发规则。

## 结案与权限

新程序保存为单来源受限draft，调用权限仅本来源开发Run，未全局激活。本线按一次额外修订封顶结束，不追加第二次Teacher，不将来源B/R全对包装成新任务收益。后续如评估多个产物的自然任务价值，需要另行冻结可信任务、范围权限和预算；本次不自动启动。

驱动原始`Completion.json`中的通用`HOST_REVIEW_PENDING`措辞以及历史核对标记均保留，新派生结案明确全部核对已完成，避免修改执行原件。证据：[补充协议]({p.OUT / 'Absorption_Supplement_Protocol.md'})、[旧响应有界核对]({p.RUN / 'Unknown_Response_Audit.json'})、[完整新交付]({folder / 'Full_Provider_Response.json'})、[真实验证]({folder / 'Validation.json'})、[逐请求/调用/分账审计]({p.RUN / 'postrun/Actual_Evidence_Audit.json'})、[受限产物清单]({p.RUN / 'Qualified_Draft_Manifest.json'})、[结案]({p.RUN / 'postrun/Closure.json'})。
"""
    (p.OUT / 'Absorption_Supplement_Result.md').write_text(text)


if __name__ == '__main__':
    r = build()
    render(r)
    print(json.dumps({k:r[k] for k in ['status','qualified_count','model_sends','worker_calls','known_tokens','peak_uncached_usage_usd','pairs','costs']},ensure_ascii=False))
