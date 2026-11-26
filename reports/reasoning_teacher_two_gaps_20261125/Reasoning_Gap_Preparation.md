# 推理Teacher两类计算缺口：准备完成

**两个来源均适合进入有界学习尝试，来源、当前五工具、真实失败轨迹、独立参考、请求配置、验证清单和预算已冻结。正式模型请求0，新增Worker0。尚未取得本Run匹配授权，未开始获取或Actor来源检查。**

Run：`reasoning_teacher_two_gaps_20261125`。协议SHA：`0c4e6ad4ff9008c59f20f9057d6105f3c635288b0168d075eb1d1c33b6001f65`。1216三个事实单独保留：自主职责选择出现成功、数学实现失败、该轮反馈未产生有效纠错；不再追加该分支请求。旧754、Hamilton等已验证产物身份与权限不变。

| 来源 | 可信旧错误 | 新操作需要承担的工作 | 独立来源参考 |
| --- | --- | --- | --- |
| math-train-counting_and_probability-392 | 原Actor576；后续旧候选实际返回0 | 正整数与真实位数、进位和有序计数，不能预先排除短位数 | 738；按位数组合为9+72+576+72+9 |
| omni-row-2363 | 原Actor中途20/31、最终70/93；旧通用helper没有正确建模空起点和币种事件 | 从公开步长、权重及币规则建立停止事件并计算概率，不能由宿主预建转移矩阵 | 20/31；精确方程与有限路径界一致 |

原失败均来自当时两工具L0；新的来源B/R检查共用当前真实五工具，不冒充已在五工具下重新失败。旧概率helper的局部成功保留，但不当作完整职责覆盖。有限步首次命中工具只返回m+n且要求均匀步进，与本次问题并不等价。复用线索来自已曝光训练/开发材料；已记录概念相近但操作不同的例子，没有读取未来题，也没有声称已找到独立自然迁移机会。

Teacher实际请求体使用`deepseek-v4-pro`、`thinking={"type":"enabled"}`、`reasoning_effort="high"`、`max_tokens=32768`，不发送temperature。旧客户端曾写死disabled，因此新Run用局部请求构造覆盖，未改旧运行入口或通用传输。32768包括推理与最终内容；原始响应完整保存，候选只取正式content，推理tokens有供应商字段才记录；不重复计费。[官方推理说明](https://api-docs.deepseek.com/guides/thinking_mode/)、[输出与usage字段](https://api-docs.deepseek.com/api/create-chat-completion/)。

零API验收通过7项：真实序列化请求拦截、准确反馈投影、推理字段隔离、截断/null最终交付拒绝、输出计账、固定独立参考与输入容量、局部正确性和完整职责区分、每来源独立Actor技能包及旧协议。实际null交付曾使旧检查器异常，新Run已独立处理为TEXT_CONTENT_REQUIRED，其余检查NOT_EVALUATED；不会取推理代码拼接。复用已有真实来源绑定Worker证据，本轮无需重新执行。静态的测试条目数7，不代表7次真实模型或Worker调用。

每来源初稿1+实际反馈修订1，合计Teacher≤4；首次通过就冻结。每份候选先真实验证再决定修订；8个逻辑参数案例在发送前固定，声明范围外单列，不删除失败项。通过来源、必要参数、职责、返回依赖及编译调用后，立即执行该来源B/R各2次（四轮、前两轮可调用、每局2次工具上限）。R只加入自己的合格产物，不混入另一个作业。无合格产物Actor0，一个合格Actor≤16，两个合格Actor≤32；不点名、不代填、不追加重复。来源检查属于开发证据。

| 项目 | 上限 |
| --- | ---: |
| Teacher（推理开启） | 4 |
| 条件性Actor（原配置） | 32 |
| 全部模型 | 36 |
| 获取验证Worker | 44 |
| 来源Actor Worker | 16 |
| 新增准备Worker | 0 |
| Worker总计 | 60 |
| 来源/置空宿主评分 | 8 |
| Actor宿主评分 | 8 |
| 编译/评分模型、新自然评价、1216/754补跑 | 0 |

[官方峰值价格](https://api-docs.deepseek.com/quick_start/pricing/)下，按完整输入输出上限分类核算为USD 1.68296448；既有账本的保守预留上界为USD 4.010812。申请新独立金额上限USD5，非实际费用预测。在线4小时，截止北京时间2026-11-29 23:59:59；请求总时限600秒、清理10秒，SEND_UNKNOWN保留预留并停止、不重发。旧余额不继承。

交付：[冻结协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/reasoning_teacher_two_gaps_20261125/Reasoning_Gap_Protocol.md)；[来源核查](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/Source_Audit.json)；[完整来源清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/Source_Manifest.json)；[数对初始请求](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/Teacher_digits_Request_Preview.json)；[概率初始请求](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/Teacher_absorption_Request_Preview.json)；[固定验证计划](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/Validation_Policy.json)；[预算](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/Budget_Preview.json)；[预检](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/Preflight.json)。

启动入口：scripts/prepare_reasoning_gap_acquisition.py run --authorization <本Run新授权文件>。现有授权核对未发现本Run/协议匹配项；依据本任务第八节，需一次新授权后连续完成正常阶段。所有原始材料及旧评分保持原样，不合并推理与非思考Run成绩。
