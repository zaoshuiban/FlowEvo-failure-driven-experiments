"""Persist the completed, post-lock review; no experimental requests or edits."""
import difflib
import json
from pathlib import Path

import finalize_board_continuation as final

c=final.c


def main():
    call_id='board_counting_failure_transfer_20261126/future/omni-row-2388/R/tool1'
    review={call_id:dict(
        parameters_match_problem='GRID_ADJACENCY_MATCHES_BUT_N16_EXCEEDS_N12_AND_PATH_COUNT_IS_NOT_ROOTED_CYCLE_COUNT',
        return_mathematically_correct='NOT_EXECUTED',remaining_task_completed=True,final_verdict='PASS',
        guard_error='ARGUMENT_RANGE',guard_denial_delivered=True,
        evidence='R/s1 contains a valid call with n=16 and the 4x4 nearest-neighbour matrix. PUBLIC_RETURN_PREPARED records ARGUMENT_RANGE; R/s2 transcript contains that denial. There is no WORKER_CALL_ENTERED or returned numerical value. R/s2 and s3 submit12, already proposed in R/s0.',
        reference='The frozen tool accepts n=2..12 and counts all vertex-covering paths, not cycles rooted at a prescribed vertex. No extra numerical computation was run.',
        source_ref=str(c.LIVE/'episodes/omni-row-2388/R/requests.jsonl'),
        receipt_ref=str(c.LIVE/'episodes/omni-row-2388/R/invocation_stages.jsonl'))}
    folder=c.LIVE/'episodes/omni-row-2388/R'
    raw=c.rows(folder/'requests.jsonl')
    q=next(x['payload']['wire'] for x in raw if x['kind']=='NO_GOLD_REQUEST' and x['payload']['request_id'].endswith('/s2'))
    assert json.loads(q['messages'][1]['content'])['transcript'][1]['feedback']['error']=='ARGUMENT_RANGE'
    c.write_json(c.RUN/'postrun/Call_Semantic_Review.json',review)
    audit=final.audit();snapshot=c.read(c.RUN/'postrun/Result_Snapshot.json')
    jobs={j:c.read(c.LIVE/'jobs'/j/'Result.json') for j in c.ATTEMPTS}
    validations=[c.read(c.LIVE/'jobs/board_job_2'/f'attempt_{i}'/'Validation.json') for i in (0,1)]
    candidates=[c.read(c.LIVE/'jobs/board_job_2'/f'attempt_{i}'/'Checks.json')['candidate'] for i in (0,1)]
    delta=''.join(difflib.unified_diff(candidates[0]['code'].splitlines(True),candidates[1]['code'].splitlines(True),fromfile='initial_model_code',tofile='revision_model_code'))
    (c.RUN/'postrun/Shape_Revision_Code.diff').write_text(delta)
    failure_review=[
        dict(task_id='omni-row-2315',outcome='BOTH_FAIL',B='23',R='23',reference='44',
            failure_step='Both responses quotient lit subsets by rectangle rotations/reflections. The frozen problem/reference requires translation-only indistinguishability; subsets need not be connected. The acquired operation always identifies rotations and requires connectivity, so it cannot directly supply the entire requested count.',
            new_program_used=False,classification='NATIVE_REASONING_EQUIVALENCE_RELATION_ERROR',
            evidence=[str(c.LIVE/'episodes/omni-row-2315'/g/'requests.jsonl') for g in ('B','R')]),
        dict(task_id='omni-row-800',outcome='ONLY_B',B='250',R='70',reference='250',
            failure_step='R/s0 raw text already derives250, but is invalid JSON. R/s1 (also invalid JSON) replaces the order-ideal boundary count C(10,5)-2 with C(8,4)=70; s2/s3 validly submit70. B has invalid work deliveries too but finally submits250. No program return caused either result.',
            new_program_used=False,classification='BOUNDARY_COUNT_AND_INVALID_WORK_DELIVERY_AND_FINAL_SELECTION',
            evidence=[str(c.LIVE/'episodes/omni-row-800'/g/'requests.jsonl') for g in ('B','R')]),
        dict(task_id='omni-row-2113',outcome='ONLY_B',B='42',R='2',reference='42',
            failure_step='R initially suggests an impossible right-token leap, then corrects the transition list. During accumulation it adds1 per incoming edge rather than each predecessor path count, leaving2 at the target. B raw work computes weighted DP42 and finally submits42. Shape-class counting does not implement this state-path multiplicity.',
            new_program_used=False,classification='NATIVE_REASONING_TRANSITION_AND_DP_MULTIPLICITY_ERROR',
            evidence=[str(c.LIVE/'episodes/omni-row-2113'/g/'requests.jsonl') for g in ('B','R')])]
    for item in failure_review:
        assert next(x for x in snapshot['pairs'] if x['task_id']==item['task_id'])['outcome']==item['outcome']
    c.write_json(c.RUN/'postrun/Failure_Trace_Review.json',failure_review)
    final_result=dict(snapshot,
        status='COMPLETED_FROZEN_PANEL_NO_OBSERVED_TRANSFER_BENEFIT',
        all_planned_future_units_processed=True,all_future_episodes_complete=True,
        future_infrastructure_missing=0,future_not_started=0,future_unverified=0,
        qualified_new_artifacts=1,new_skill_future_calls=0,new_skill_future_executions=0,
        paired_added_successes=0,paired_lost_successes=2,net_success_change=-2,
        causal_code_effect_established=False,skill_learning_information='REAL_CURRENT_C5_FAILURE_PLUS_DECLARED_CORRECT_TRAINING_REFERENCE_AND_EXECUTION_FEEDBACK',
        transfer_claim='One source-verified restricted draft was acquired; this frozen24-record workload shows no task gain and no execution of the new skill.',
        delivery_job1='COMPLETE_HTTP_RESPONSE_WITH_TOKEN_TRUNCATED_FINAL_JSON_NOT_EXECUTABLE',
        mathematical_status_job1='NOT_EVALUATED',
        revision_job2='CATALOG_CAPACITY_REPAIR_NOT_MATHEMATICAL_CORRECTION',
        failure_trace_review=failure_review,integrity_audit_ref=str(c.RUN/'postrun/Final_Integrity_And_Accounting_Audit.json'),
        original_completion_preserved=True,old_unknown_billing_not_resolved=True,
        acquired_manifest_ref=str(c.RUN/'Qualified_Draft_Manifest.json'),
        report_model_calls=0,report_worker_calls=0)
    c.write_json(c.RUN/'postrun/Continuation_Final_Result.json',final_result)
    c.write_json(c.OUT/'Continuation_Final_Result.json',final_result)
    parameter_rows='\n'.join(f"| {x['case']['label']} | `{json.dumps(x['case']['arguments'],separators=(',',':'))}` | {x['case']['expected']} | {x['output']['returned']} |" for x in validations[1]['parameter_checks'])
    task_rows='\n'.join(f"| {x['task_id']} | {'相关' if x['stratum']=='related' else '控制'} | {x['B_answer']} / {x['B']} | {x['R_answer']} / {x['R']} | {x['outcome']} |" for x in snapshot['pairs'])
    text=f'''# 原棋盘计数实验续跑结案

本轮完成了通信修复、原获取作业和原24题／48局未来评价。取得1个来源与必要参数验证通过的受限新程序`count_shapes`；它在未来题中自主调用0次。B为23/24，R为21/24：R新增成功0题、损失成功2题、双方成功21题、双方失败1题。两组8道控制题全对。没有新增未知发送、未完成或UNVERIFIED的未来结果。

这支持“从当前C5真实失败及正确训练参考中获得了一个经过验证的程序”；本面板没有显示其未来任务价值。不能把两题差异归因于未执行的代码，也不能据此否定所有失败学习。保留产物的受限draft权限，本轮到此结案，不追加请求、改题、修订或点名提示。

原Run `board_counting_failure_transfer_20261126`，原协议`35a0312d9d0d63a753e95ac01d3cda2accefe17a3fb4b839ac8495191aac59d5`。续跑`board_counting_continuation_20261126`，补充协议`7779e4e12c8fb508153c480aa27b6edc7912693c266083f7b384111aeba71f1c`。[补充协议]({c.OUT/'Continuation_Protocol.md'})记载恢复规则、传输差异和原额度／时钟的联合限制。

## 已保全的研究内容

原12题C5训练的8PASS、4FAIL、48次Actor请求只读复用，未重跑或重新评分。保留两项职责和顺序、每项六个案例、C5、24题及私有参考、原48局顺序。原Completion、费用账本、所有原归档文件的SHA已再次核对，没有回填或覆盖。1216与754没有运行。

非攻击放置在训练中出现3次，包括1次成功；获取来源为omni-row-453，并保留2312及1683的同职责材料。第二职责来自omni-row-839：连通形状枚举及对称去重。839曾在中间原文得到6、发生非法交付、最终提交5，所以它同时涉及枚举、交付和最终选择；没有把它改写成“基线从未得到正确数值”。职责由已冻结研究者规则选择，不声称是在线Agent自行选题。

## 通信修复与新发送

实际路径是Python标准库HTTPSConnection直连，不经过SDK或环境代理。旧120秒读取限制可先于600秒总限触发；旧240.462秒只支持读取超时事实，远端精确原因仍未完全确定。非流式空行可能是保活，不能推断模型推理时长，见[官方说明](https://api-docs.deepseek.com/quick_start/rate_limit/)。

一次有界只读核对没有找回旧完整响应；只有两字节部分正文，没有可绑定的供应商响应ID或可用正文查询回执。旧`SEND_UNKNOWN`及USD0.234777预留继续保留，未伪造完成或重新发送旧ID。

修复仅对本续跑Teacher取消独立空闲读取截断，改由原600秒单调总截止约束连接、发送、响应头及正文；10秒清理不变，心跳不续期。API、非流式、deepseek-v4-pro、thinking enabled/high、32768生成上限不变；Actor传输与模型配置不变。连接后不隐式重发。7项本地真实HTTP故障注入通过，覆盖慢响应头／正文、持续保活、发送后断连、截断正文、取消清理及持久完整响应重放，新增模型及Worker为0。

本轮只新发3次Teacher，加旧未知共4次；没有增加第5次。3次HTTP正文均完整归档，分别耗时598.829、374.291、108.872秒，全部执行器已清理。第一份虽交付完整HTTP响应，最终内容仍因token用尽被截断；通信完成与候选完整性分开判断。全195个新增模型请求清理耗时均小于0.011秒，未出现新增SEND_UNKNOWN。实际原时钟未重置，原截止仍为北京时间2026-11-26 23:50:08。

## 获取与验证的实际结果

| 作业／版本 | 完整候选 | 来源 | 六项参数 | 返回依赖／编译 | 结论 |
| --- | --- | --- | --- | --- | --- |
| 非攻击放置替代发送 | 否，finish_reason=length | 未执行 | 未执行 | 未执行 | 生成预算内最终JSON截断，算法正确性未知 |
| 形状计数初稿 | 是 | 6，PASS | 6/6 | 未执行 | 目录2194字节超过2048，未准入 |
| 形状计数反馈修订 | 是 | 6，PASS | 6/6 | 均通过 | 目录1449字节，受限draft |

非攻击请求输出32768 tokens，其中推理32362，最终交付只剩406 tokens并在源码中截断。未从推理正文抽程序，也未人工拼接。该作业旧未知＋新替代已占两次机会，按原总上限停止；这不是数学算法失败。

形状初稿收到真实来源和六项参数结果后，Teacher将入口改名为`count_shapes`，压缩契约、注释和错误文字。逐行diff表明核心枚举／连通／对称归一算法未改变；修订解决的是目录容量，不是数学反例。完整修订由模型输出，宿主没有手工改写源码或适配器。[代码差异]({c.RUN/'postrun/Shape_Revision_Code.diff'})。

最终入口：`count_shapes(height, width, cells, full_span, identify_rotations, identify_reflections)`。输入矩形边长1..5、格数1..7且不超过面积，布尔标记，必须按旋转去重，可选择是否把反射视为相同；只计算边连通格子形状。full_span决定是否要求包围盒等于完整矩形。不支持把旋转保留为不同方案、任意断开子集或一般棋盘状态计数。声明范围不等于已穷尽验证全部合法输入；保留原执行资源限制，较大合法输入的全域正确性与运行时间没有在本轮另行证明。

源码SHA：`ff814dc30cca68c132f10ac8f7135c0fe1490da1a9570312eb7adda8a5a0f868`；契约SHA：`0852ee68c5c630400ce1fd1945ae73ce6e01700483cb0458f45541565183df42`；适配器SHA：`ad50e793157bbe373affd0ffbefc5662a964c79e7d213d22f3e87a4557330947`。完整身份、依赖、编译库绑定和权限见[合格产物清单]({c.RUN/'Qualified_Draft_Manifest.json'})。

来源适配仅将公开的3×3、5格、跨满矩形、旋转／反射等价条件传入函数并转成字符串；连通筛选和对称去重由模型程序计算。来源返回6；将返回置空后来源不能提交可评分答案（UNVERIFIED），支持来源依赖返回。编译保存后，原SHA经真实库绑定在单格案例返回1。初稿7次、修订9次，共16次真实隔离执行；未来评价没有任何Worker执行。

| 冻结参数案例 | 原始参数 | 独立参考 | 最终程序返回 |
| --- | --- | ---: | ---: |
{parameter_rows}

训练参考来自冻结独立枚举，非候选自报答案。修订实际请求同时包含来源／六项真实返回和目录容量问题。静态检查快照中的`source_and_parameters=NOT_EXECUTED`仍保留其检查阶段含义；同一反馈后续`source.executed`和逐项`parameter_checks.executed`才记录真实执行，不将静态快照当成最终验证状态。所有该类原始反馈完整保留。

## 原24题未来评价

共24条项目内未曝光自然记录、24个规范化题面家族；原竞赛谱系未全部核定，不能把不同ID等同于已证实独立原题。相关层16题按预先定义的棋盘计数范围冻结，并不保证每题都适合最终只取得的形状程序；控制8题。没有按新函数的成败或参数范围换题。

B为原C5；R为同一C5＋唯一合格形状程序，非攻击程序未加入。共同五工具内容和相对次序一致，新增目录按既有operation_id排序。所有192份实际wire的Actor配置均为deepseek-flash、thinking disabled、reasoning_effort none、max_tokens4096、非流式、temperature0；同槽位系统提示／答题规则一致。四轮、前两轮调用窗口和每局最多两次工具均不变。题面、目录、48个episode ID和顺序与冻结一致，没有私有适用标签或宿主代填参数。

| 层 | 题数 | B PASS | R PASS | 仅R成功 | 仅B成功 | 双方成功 | 双方失败 | 未验证／缺失 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 相关 | 16 | 15 | 13 | 0 | 2 | 13 | 1 | 0 |
| 控制 | 8 | 8 | 8 | 0 | 0 | 8 | 0 | 0 |
| 合计 | 24 | 23 | 21 | 0 | 2 | 21 | 1 | 0 |

完整成功率为95.83%与87.50%，本面板配对净差−2题（−8.33个百分点）。每题每组仅一次，只有两对不一致；这是固定小面板的观察，不能证明稳定总体下降。任务是配对单位，48局和192请求不是独立样本。无缺失造成的识别范围是[-2,-2]题，这不是置信区间。全部冻结任务纳入主分母，没有排除不利结果。

新目录实际送达全部24个R episode、96份R请求，其中48份位于调用窗口。新程序显式提及、尝试调用、实际执行均0；没有新程序返回送达或使用证据。共同C5工具B调用0，R合法调用1，但因Hamilton n=16超过上限12而被拒绝，Worker0；拒绝反馈进入下一轮，最终答案12通过。路径计数也不是该题要求的固定起点回路计数。没有把拒绝算成执行或因最终答对声称工具救回任务。

192份Actor响应finish_reason均stop；前两轮共有14份非法交付（B8、R6），均按原规则消耗轮次，最终48份答案全部合法锁定。没有证据表明新增目录漏发或合法新函数调用被丢弃。未说明不用新函数的原因，保留未知，不代写Actor的选择动机。

两题损失都没有调用新函数：800的原始首轮含正确250，但两轮工作输出均JSON非法，后来提交错误70；2113在DP传播时把每条边贡献写成1而未传播前态路径数，提交2而非42。2315双方将按钮图案错误地按旋转／反射去重而得23，参考为44；当前程序又要求连通且旋转等价，不能直接承担该整题计算。详见[失败轨迹审查]({c.RUN/'postrun/Failure_Trace_Review.json'})。这些事实定位实际失误，但没有隔离“新增说明、上下文变化、随机性或代码”各自作用；本轮没有D组。

| 任务ID | 冻结层 | B答案／状态 | R答案／状态 | 配对结果 |
| --- | --- | --- | --- | --- |
{task_rows}

## 资源与计账

| 阶段 | 模型请求 | 输入tokens | 输出tokens | 峰时未折缓存估算USD | 按已报缓存估算USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| 原训练，复用不重发 | 48 | 157272 | 37462 | 0.092136 | 0.056611 |
| 新Teacher（三份，含截断交付） | 3 | 23524 | 62858 | 0.279969 | 0.271476 |
| 未来B | 96 | 303255 | 21598 | 0.116894 | 0.045280 |
| 未来R | 96 | 340099 | 19689 | 0.125657 | 0.044748 |
| 已知usage合计 | 243 | 824150 | 141607 | 0.614656 | 0.418116 |

另有原未知Teacher发送1次，无usage，USD0.234777预留未释放；总发送244，Teacher共4、Actor共240（原训练48＋未来192）。新Teacher推理tokens共57364，已包含在62858输出tokens中，不能再重复加价。以上均为按冻结价格和供应商usage计算的估算，不是最终账单，不包含原未知请求的实际费用，也不表示从零取得C5的全部历史成本。

R相对B输入多36844、输出少1909，合计多34935 tokens；请求同为96，Worker同为0。未折缓存估算多USD0.008762，按缓存估算少USD0.000533；缓存命中不同且R准确率更低，不能称为同质量效率收益。16次验证Worker账本累计耗时6.603秒，无额外报告Worker；本地HTTP测试7项另计。

联合保守费用账本占用USD6.106966／原USD14：原USD1.341554保持原样，新占用USD4.765412。Actor旧计账方式在usage返回后仍保留请求上界费用，故明显高于usage估算；没有通过下调旧账释放额度。原未知独立保留，不能把USD0.418116当成全部支出。续跑无独立新USD14额度，原时钟及发送前余量检查保持生效。

## 结案判断与证据

通信闭环已完成；获得1个来源及有限参数、返回依赖、编译调用均通过的产物。非攻击职责仍未取得可执行交付，不能评价其算法或迁移。形状程序已按原工作负载接受完整评价，结果是零自主调用、零新增成功、两题配对损失；当前效益假设未获支持。本轮不追加修订、点名提示、参数题或重复。不将这些未来失败立即转入当前学习输入，不据单例宣称推理Teacher普遍优于旧配置或失败信息优于成功信息。

保留正确的受限draft及完整负结果。如后续另行研究，应区分“合格产物是否覆盖未来实际计算”与“Actor是否选择”，而非继续扩大同一设计来等待调用；本报告不自动启动该工作。

机器逐题结果：[Continuation_Final_Result.json]({c.RUN/'postrun/Continuation_Final_Result.json'})。实际wire、唯一发送、清理、费用及原归档身份审计：[Final_Integrity_And_Accounting_Audit.json]({c.RUN/'postrun/Final_Integrity_And_Accounting_Audit.json'})。调用链：[Call_Semantic_Review.json]({c.RUN/'postrun/Call_Semantic_Review.json'})。原运行Completion保持中断；续跑运行Completion保留原始执行完成状态，本结案和postrun记录补充最终语义审查，不改写旧记录。
'''
    (c.OUT/'Continuation_Final_Result.md').write_text(text)
    c.verify()
    c.write_json(c.RUN/'postrun/Closeout.json',dict(
        status=final_result['status'],all_planned_units_processed=True,
        all_future_episodes_complete=True,original_run_unchanged=True,
        report_path=str(c.OUT/'Continuation_Final_Result.md'),report_sha256=c.sha(c.OUT/'Continuation_Final_Result.md'),
        result_sha256=c.sha(c.RUN/'postrun/Continuation_Final_Result.json'),
        unknown_billing_requests=1,remaining_work_in_this_protocol=0,
        no_additional_learning_or_evaluation_started=True))
    print(c.canonical(dict(report=str(c.OUT/'Continuation_Final_Result.md'),status=final_result['status'])))


if __name__=='__main__':main()
