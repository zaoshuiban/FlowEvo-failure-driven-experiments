"""Close this bounded run from saved evidence, without sending or executing."""
import datetime as dt
from pathlib import Path

import audit_reasoning_gap_results as audit
import prepare_reasoning_gap_acquisition as p
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import write_json


def main():
    result=audit.build()
    assert len(result['teachers'])==2 and len(result['episodes'])==4
    assert len(result['actual_network_sends'])==19
    unknown_id='acquire/absorption/teacher/2'
    unknown=result['request_states'][unknown_id]
    assert unknown['status']=='unknown' and unknown['connection_attempts']==1
    http=p.LIVE/'channel/http'/fingerprint(unknown_id)
    cleanup=p.read(http/'Executor_Cleanup.json')
    assert cleanup['stopped'] and cleanup['terminal_reason']=='TOTAL_DEADLINE'
    assert not (http/'Response_Complete.json').exists()
    assert not (p.LIVE/'channel/requests'/unknown_id/'response.json').exists()
    partial=http/'response.partial.bin'
    try:
        import json
        json.loads(partial.read_bytes())
    except (ValueError, UnicodeError):
        pass
    else:
        raise AssertionError('Unexpected parseable partial response requires evidence review')
    digits=p.read(p.LIVE/'jobs/digits/Result.json')
    dv=p.read(p.LIVE/'jobs/digits/attempt_0/Validation.json')
    av=p.read(p.LIVE/'jobs/absorption/attempt_0/Validation.json')
    assert digits['qualified'] and not av['qualified']
    assert sum(x['passed'] for x in av['parameter_checks'])==6
    assert all(x['executed'] for x in av['parameter_checks'])
    ledger=p.c.rows(p.LIVE/'budget.jsonl')
    opened=ledger[0]
    deadline=opened['payload']['deadline']
    assert dt.datetime.now(dt.timezone.utc).timestamp()>deadline
    network_sends=[x for x in ledger if x['kind']=='NETWORK_SEND_STARTED']
    assert max(x['at'] for x in network_sends)<deadline
    worker_ms=sum(x['settlement']['tool_milliseconds'] for x in result['worker_accounting'])
    assert len(result['worker_accounting'])==21 and worker_ms==8515
    known_cost=sum(x['peak_uncached_usd'] for x in result['costs'].values())
    known_tokens=sum(x['total_tokens'] for x in result['costs'].values())
    assert known_tokens==97806
    closure=dict(run_id=p.RUN.name,status='CLOSED_TIME_LIMIT_SEND_UNKNOWN',
        protocol_sha256=result['original_protocol_sha256'],
        supplement_sha256=fingerprint(p.read(p.RUN/'presend_recovery/Supplement.json')),
        all_normal_stages_completed=False,qualified_count=1,
        jobs=dict(digits=dict(status='QUALIFIED_AND_SOURCE_ACTOR_COMPLETE',teacher_sends=1,
            actor_episodes=4,actor_requests=16),
            absorption=dict(status='FIRST_DRAFT_NOT_QUALIFIED_REVISION_SEND_UNKNOWN',
                teacher_sends=2,complete_deliveries=1,actor_episodes=0,
                source_pass=True,parameters_passed=6,parameters_executed=8,
                revision_correctness='UNKNOWN_NO_COMPLETE_RESPONSE')),
        model_network_sends=19,complete_model_responses=18,teacher_sends=3,actor_sends=16,
        worker_calls=21,preparation_workers=0,worker_ledger_milliseconds=worker_ms,
        source_host_scores=3,actor_host_scores=4,known_usage_tokens=known_tokens,
        known_usage_peak_uncached_usd=known_cost,
        unknown_reserve_usd=unknown['cost_upper_microusd']/1000000,
        known_usage_estimate_plus_unknown_reserve_usd=known_cost+unknown['cost_upper_microusd']/1000000,
        shared_ledger_charged_or_reserved_usd=result['budget']['charged_or_reserved_cost_microusd']/1000000,
        cost_is_provider_invoice=False,original_limit_usd=5,
        original_clock_started_utc=dt.datetime.fromtimestamp(opened['at'],dt.timezone.utc).isoformat(),
        original_clock_deadline_utc=dt.datetime.fromtimestamp(deadline,dt.timezone.utc).isoformat(),
        clock_extended=False,unknown_request_id=unknown_id,
        unknown_wire_sha256=unknown['request_hash'],unknown_response_bytes=partial.stat().st_size,
        unknown_response_sha256=p.sha(partial),cleanup=cleanup,
        unknown_resent=False,unknown_reservation_released=False,
        revision_feedback_in_actual_sent_wire=True,provider_processing_unconfirmed=True,
        future_tasks=0,rerun_1216_or_754=0,compiler_model_requests=0,
        old_evidence_preserved=True,original_interruption_records_preserved=True,
        prior_host_review_pending_resolved=True,
        stage_note='Host review completed for both first drafts. No complete revision delivery exists. No claim of complete normal execution; closure is derived separately from immutable interruptions.',
        audit_ref=str(p.RUN/'postrun/Actual_Evidence_Audit.json'))
    immutable(p.RUN/'postrun/Closure.json',closure)
    manifest=dict(run_id=p.RUN.name,status='RESTRICTED_DRAFT_ONLY',artifacts=[digits],
        identities=[p.read(p.LIVE/'jobs/digits/attempt_0/Checks.json')['identity']],
        permission_ref=str(p.RUN/'actor_handoffs/digits.json'),
        validated_scope='Integer total2..1000000; ordered positive zero-free decimal pairs; one source and frozen finite checks only.',
        independent_natural_validation=0,global_activation=False,
        excluded=[dict(job_id='absorption',reason='Parameter execution exceptions and Actor catalog capacity rejection; revision response unavailable.')],
        closure_ref=str(p.RUN/'postrun/Closure.json'))
    immutable(p.RUN/'Qualified_Draft_Manifest.json',manifest)
    immutable(p.RUN/'Next_Evaluation_Handoff.json',dict(run_id=p.RUN.name,
        status='FUTURE_EVALUATION_NOT_STARTED_OR_AUTHORIZED',
        eligible_artifact_manifest=str(p.RUN/'Qualified_Draft_Manifest.json'),
        confirmed_independent_natural_opportunities=0,
        prerequisite='Separately select and freeze legitimate natural uses, evaluation panel, permissions and budget. Do not reuse exposed sources as independent confirmation.',
        other_validated_historical_artifacts_unchanged=True,
        unknown_request_must_not_be_resent=unknown_id,
        no_automatic_revision_or_additional_acquisition=True))
    reports=p.RUN.parent.parent/'reports'/p.RUN.name
    reports.mkdir(parents=True,exist_ok=True)
    result['closure']=closure
    result['qualified_manifest_ref']=str(p.RUN/'Qualified_Draft_Manifest.json')
    write_json(reports/'Reasoning_Gap_Final_Result.json',result)
    def link(label,path):return f'[{label}](<{Path(path).resolve()}>)'
    teacher_rows='\n'.join(f"| {t['job_id']} 初稿 | {t['usage']['input_tokens']:,} | {t['usage']['output_tokens']:,} | {t['usage']['reasoning_tokens']:,} | `{t['finish_reason']}` | ${t['usage']['peak_uncached_usd']:.8f} |" for t in result['teachers'])
    cases='\n'.join(f"| `{x['case']['label']}` | `{x['case']['arguments']}` | `{x['case']['expected']}` | `{x['output'].get('returned',x['output'].get('error_type'))}` | {x['status']} |" for x in av['parameter_checks'])
    markdown=f'''# 推理 Teacher 两类计算缺口：实际结果与限时结案

本轮取得 **1 个经过来源、必要参数、返回依赖及编译调用验证的受限新技能**。无零数字数对计数的来源端检查中，增强组自主调用 2/2 次、完整答案通过 2/2；当前五工具基线通过 1/2，配对新增成功 1、损失 0。这是一个已曝光来源的开发结果，不是新任务迁移。

吸收概率首稿已经承担来源建模，来源返回 `20/31`，但必要参数检查为 6/8；另两例真实执行抛出异常，目录也超过冻结容量。准确反馈进入了唯一修订请求的实际发送载荷。该请求在原四小时总时限到达时没有完整响应，保留 `SEND_UNKNOWN`，**无法判断修订是否纠错**。本轮按限时规则结束，不能写成两个来源的正常阶段全部完成。

| 首页问题 | 实际回答 |
| --- | --- |
| 两个来源取得什么？ | 数对：`count_ordered_zero_free_sum_pairs(total)` 合格 draft；吸收：`stop_on_dime_probability(...)` 首稿不合格，修订交付未知。 |
| 原错误是否进入程序？ | 两个首稿均由原始公开数量驱动完整目标计算；数对包含短位数，吸收包含硬币事件状态与空起点处理。 |
| 初稿与修订如何？ | 数对首稿通过即冻结；吸收首稿来源通过、两项边界异常；修订无完整响应。 |
| 反馈是否消除了错误？ | 本轮没有可用的修订后证据；不能判为有效纠错，也不能判为模型收到反馈后仍不改。 |
| Actor 自主使用了吗？ | 数对 R 的两局均自主形成参数并真实执行、收到返回后提交正确答案。吸收 Actor 未启动。 |
| 花费多少？ | 3 次 Teacher 发送（2 完整、1 未知）＋16 次 Actor；21 次 Worker。已知 usage 估算 $0.14274816；未知请求另保留 $0.345811。账本保守占用合计 $0.828728，小于原 $5。 |
| 新任务机会是否确认？ | 尚未确认独立自然题的同操作使用机会；仅保存已曝光材料的相邻需求线索，不扩大成已证实迁移。 |

角色：`EXPOSED_TRAINING_DEVELOPMENT`。本轮信息条件是“从真实失败出发，在正确训练参考、数学解释及执行反馈支持下获取程序”。不是纯失败反馈实验，也不是推理模式优于旧模式的比较。

原协议 `{result['original_protocol_sha256']}`；获用户“再次尝试一下”授权的发送前恢复补充协议 `{closure['supplement_sha256']}`。旧 1216、754、Hamilton 及其他历史产物的源码、成绩与权限保留。没有新自然题、1216 或 754 补跑。

## 来源和职责

两个来源在请求前固定，真实历史失败均来自原两工具 L0；未冒称当前五工具已经在获取前重新失败。本轮条件性 Actor 基线使用冻结的实际五工具快照，R 只加本来源取得的程序。

数对题公开要求：正整数有序对 `(a,b)`、`a+b=1000`、十进制表示均无 0。历史 Actor 提交 `576`，正确训练参考为 `738`，历史旧候选还曾实际返回 `0`。新程序枚举全部正数 `a`，计算 `b=total-a`，按不补前导零的实际十进制串判断，覆盖原来遗漏短位数的错误。来源适配器只做 `learned_op(1000)` 与字符串转换，没有预先分类或嵌入答案。

吸收题公开要求：从空的 0 出发，以 `2/3` 概率跳 3、`1/3` 概率跳 7；落在正的 5 倍数停止，10 倍数对应目标硬币。历史最终 `70/93` 错，较早草稿曾为正确的 `20/31`。首稿自行建立模 10 的硬币事件状态、精确线性方程与第一跳混合，适配器仅传入 `(3,7,2,3,5,10)`。这是建模职责进入程序的证据，不等于全部合法输入都已正确处理。

## 无零数对：受限 draft 和来源接入

入口 `count_ordered_zero_free_sum_pairs(total)`，范围为整数 `2..1000000`，拒绝布尔、非整数和范围外输入。返回有序正整数对数量；不承诺任意数字集、多个加数或更大的输入。原源码、适配器和契约均未手工修改，契约原本已是 keyed 结构。

| 证据 | 实际结果 |
| --- | --- |
| 完整来源 | `total=1000` 返回 `738`，PASS |
| 7 项实际参数执行 | `2→1, 3→2, 10→9, 11→8, 100→90, 1000000→379170, 101→80`，全部通过 |
| 第 8 项边界 | `total=1` 按候选原声明范围拒绝，未占 Worker；冻结规则事先允许真实范围拒绝 |
| 返回依赖 | 把程序返回置空后，原适配器不能提交有效完整答案 |
| 编译与绑定 | 现有确定性编译路径保存后真实调用通过，源码 SHA 一致；编译模型请求 0 |
| 原错误覆盖 | 程序内部处理正数、实际位数及有序计数；Actor 只需识别谓词并提供公开总和 |

源码 SHA：`7b7db5e3f126584398dcb372242258b489a4e9ab882a8037b939ac49c4b53cbf`。身份、契约、库绑定、验证引用见 {link('受限产物清单',p.RUN/'Qualified_Draft_Manifest.json')}；原模型代码见 {link('candidate.py',p.LIVE/'jobs/digits/attempt_0/original_program/candidate.py')}。参数参考来自生成前冻结的独立宿主枚举及位数分类；参考不导入候选，也不采用候选自报 expected。独立实现不表示算法类型不同。

| 重复 | B 最终答案 | R 自主调用 | R 最终答案 | 配对结果 |
| --- | --- | --- | --- | --- |
| 0 | `738` PASS | `{{"total":1000}}` → `738`，真实执行 | `738` PASS | BOTH_PASS |
| 1 | `576` FAIL | `{{"total":1000}}` → `738`，真实执行 | `738` PASS | R_ONLY_PASS |

两组各 8 请求、每局固定 4 轮，B/R/R/B 顺序；没有逐题函数点名提示或宿主代填参数。Actor 均保持 `deepseek-flash`、thinking disabled、reasoning_effort none、temperature 0、每轮最多 4096 输出 tokens。R 的目录实际进入请求，两次调用的源码/契约身份吻合，返回 `738` 实际进入下一轮 wire，随后完整答案为 `738`。B 无工具调用。调用与完整答案分别有记录，见 {link('实际证据审计',p.RUN/'postrun/Actual_Evidence_Audit.json')}。

B 第二次的首轮原文曾计算 `648`，但在 JSON 后附加 DSML 文本，严格解析为 `unparseable`；原协议反馈指出 JSON 后存在文本，该轮照常消耗预算。后续合法最终提交为 `576`，仍遗漏短位数。报告同时保留交付异常与完整数学失败；不能将这一配对增益解释成已经隔离了格式因素的纯计算改进。没有为此修接口、给 B 补轮或重跑。

这里只有 **1 道来源题、2 次重复**，不能算成两道独立任务。没有做去说明或替换返回的 Actor 消融，观察到的是包含目录和训练用法的学习包效果，不能把全部差异单独归因于执行代码。受限 draft 不自动升级为全局 active。

## 吸收概率：来源成功，边界异常，修订未知

首稿可严格解析，安全、入口、契约与来源映射检查通过，允许真实诊断执行。源码 SHA `90aa90136fd91466fcd0ed9f4d035832fc7d94025a6085dfcfdf08f77268ffa5`。模型声明两个正跳长 `1..1000`、有界整数概率分子分母、硬币周期 `2..12` 且大周期为小周期的严格倍数；内部使用精确有理数。

来源 Worker 返回 `20/31`，完整答案 PASS。8 个预先固定案例全部实际进入 Worker，未删题或改变标准：

| 案例 | 实际参数 | 独立参考 | 实际返回/异常 | 状态 |
| --- | --- | --- | --- | --- |
{cases}

两个异常案例分别令每次跳长都为 10 或都为 5，所以第一跳已结束，目标概率应分别为 1 和 0。实际均抛出 `ValueError: No unique first-hit probability; the supplied walk may not reach a coin`，不是返回了一个错误数值。源码审查与回执共同支持：程序为全部非终止剩余类建方程，其中包含从实际起点到不了的闭合状态；这些状态使整套方程奇异，却不代表所问起点的概率不唯一。候选虽声明奇异时会拒绝，仍未满足这两项固定必要检查，不能将拒绝计为计算成功。

另有 `ACTOR_CATALOG_CAP_2048` 容量拒绝。它不阻止安全的来源和参数执行，但阻止此版本进入 Actor 技能包。未截短说明、改框架上限、改数学代码或私自缩小待检范围。因为未合格，返回依赖、编译准入及吸收来源 Actor 均未启动。

唯一修订请求包含来源返回、8 项实际结果、独立正确参考、上述静态定位及目录问题。逐字段核对表明 `revision.actual_feedback` 与真实验证产生的公开反馈完全相同。这里只能确认完整反馈进入实际已发送 wire；无供应商完整响应，不能确认模型实际处理到哪一步。见 {link('修订请求',p.LIVE/'channel/requests/acquire/absorption/teacher/2/request.json')} 与 {link('首稿完整验证',p.LIVE/'jobs/absorption/attempt_0/Validation.json')}。

## 推理配置、成本与停止事实

实际 Teacher wire 均为 `deepseek-v4-pro`、`thinking.type=enabled`、`reasoning_effort=high`、`max_tokens=32768`、非流式 JSON。没有 `temperature=0`，不作确定性承诺。完整原响应包含 reasoning 与最终 content，源码只从最终 content 严格解析；没有拼接推理片段。两个完整响应 model 均为 `deepseek-v4-pro`，fingerprint 均为 `d400d062347a13495558bb956f2a0a0c`。输出 token 已包含推理 token，不能重复计费。

| Teacher 完整响应 | 输入 tokens | 生成 tokens（含推理） | 其中已报告推理 tokens | finish_reason | usage 峰时未缓存估算 |
| --- | ---: | ---: | ---: | --- | ---: |
{teacher_rows}
| absorption 修订 | 未知 | 未知 | 未知 | 无完整响应 | 保留 $0.345811 请求预留 |

| 来源 Actor 成本 | B | R | R−B |
| --- | ---: | ---: | ---: |
| 请求 | 8 | 8 | 0 |
| 输入 tokens | 25,112 | 26,420 | +1,308 |
| 输出 tokens | 3,760 | 148 | −3,612 |
| 总 tokens | 28,872 | 26,568 | −2,304 |
| usage 峰时未缓存估算 | $0.01204560 | $0.00810360 | −$0.00394200 |
| Worker 调用 | 0 | 2 | +2 |
| 调用包装耗时 | 0 | 0.657173 秒 | +0.657173 秒 |

新模型实际发送共 19 次，完整响应 18 份；其中 Teacher 3 次发送、Actor 16 次。原始 DNS 失败的 3 次连接为 `NOT_SENT`，不冒充模型生成，也没有抹去原记录。已知完整响应共 97,806 tokens，另一次修订 usage 未知。编译、评分和检索没有隐藏模型请求。

Worker 共 21 次：数对学习验证 10 次，数对 Actor 2 次，吸收首稿来源/参数 9 次；账本累计执行时间 8.515 秒，含现有执行包装的计时口径，不是 CPU 计费。准备阶段复用旧证据，新 Worker 0。宿主标量评分 7 次：来源 2、返回置空 1、Actor 4；没有重复评分改结果。

已知响应按冻结峰时未缓存费率估算合计 **$0.14274816**；加未知请求完整预留为 **$0.48855916**。现有账本仍保守保留部分 Actor 请求费用上界，其合计占用 **$0.828728**，全部在原 **$5** 内。这些都不是供应商已出账总额；未知请求不按零费用计，不释放预留。价格依据与口径已冻结在 Provider 配置和预算文件；历史获取/选择成本没有并入本轮数字，不能把本轮数对初稿费用称为整个项目从零获取成本。

原账本于北京时间 **2026-11-25 12:01:31** 开始计四小时；获授权的发送前重试于 **15:47:46** 发出，补充协议明确不重置时钟。吸收修订于 **15:59:27** 发送，只剩约 124.7 秒，故 **16:01:31** 触发原总截止。执行器清理约 0.0084 秒，有 `stopped=true` 记录。它只留下 2 字节部分正文，无完整标记，不能拼成候选；不将这一中断归因于数学能力或认定供应商已经取消计算。

后续没有重发、延时、清零账本、补 Actor 或额外 Worker。旧 `NOT_SENT` 及本次 `SEND_UNKNOWN` 均保留。{link('独立结案记录',p.RUN/'postrun/Closure.json')} 明确正常阶段未全部完成，不伪造原驱动的正常 Completion。

## 判断与下一步边界

统一获取设置已经在无零数对这一职责上产生合格、可自主调用的程序，并出现一个来源端配对新增成功；吸收首稿也完成了完整来源计算，但边界和接入容量仍有问题。本轮 **尚未完成对反馈能否有效纠错的判断**，原因是修订响应缺失，不能与历史“原样返回”的失败混为一类。也不能通过本轮与旧非推理 Run 的比较，宣布推理模式稳定更优。

保留已合格 draft、真实失败和未知修订状态，本轮结束，不追加第三次请求或更换来源。未来评价需要另行固定自然使用机会、任务、权限与预算，本轮不启动。当前已曝光的数字奇偶约束题及一般吸收链夹具只是相邻需求；未证明它们能被此处特定函数直接承担，不能为了凑题扩大技能说明。1216 分支保持结案，754、Hamilton 等既有成功证据保持原状。

审计脚本重核了冻结协议、原始响应完整性、实际 wire、源码身份、返回送达、锁定评分及账本。7 项零 API 预检的原记录保留；本轮事后审计没有再调用模型、Worker 或评分器。交付：{link('机器可读最终结果',reports/'Reasoning_Gap_Final_Result.json')}、{link('完整证据审计',p.RUN/'postrun/Actual_Evidence_Audit.json')}、{link('受限产物清单',p.RUN/'Qualified_Draft_Manifest.json')}、{link('未来衔接边界',p.RUN/'Next_Evaluation_Handoff.json')}。
'''
    (reports/'Reasoning_Gap_Final_Result.md').write_text(markdown,encoding='utf-8')
    p.verify()
    print(str(reports/'Reasoning_Gap_Final_Result.md'))
    print('CLOSED_TIME_LIMIT_SEND_UNKNOWN; qualified=1; Teacher sends=3; Actor=16; Worker=21')


if __name__=='__main__':
    main()
