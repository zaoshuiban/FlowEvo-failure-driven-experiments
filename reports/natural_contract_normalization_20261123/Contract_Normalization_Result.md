# 归档候选契约规范化与真实验证结果

**完成：7 份完整交付均可仅封装契约层级，源码与来源适配代码逐字节未改；去重后 4 个候选中，3 个进入真实执行，1 个通过来源与必要参数检查并保存为受限 draft。新增模型调用为 0，未来 200 题未使用、未运行。**

独立 Run：`natural_contract_normalization_20261123`。原 Run `natural_failure_acquisition_and_transfer_v1` 的全部记录与 `NO_EVALUABLE_ACQUIRED_TREATMENT` 结案状态保持原样。本结果是对归档候选的后续适配验证，不回填旧实验成绩。

## 数量与明确结果

| 指标 | 结果 |
| --- | ---: |
| 核对的原始响应 | 8 |
| 完整交付 | 7 |
| 可无损规范化 | 7 |
| 拒绝恢复的截断响应 | 1（job_4 初稿，供应商 finish_reason=length） |
| 按完整验证身份去重后的候选 | 4 |
| 真正进入隔离执行的不同候选 | 3 |
| 来源完整答案验证通过 | 1 |
| 必要参数检查通过 | 2 |
| 来源与参数均通过、编译后调用也通过的受限 draft | 1 |
| 实际 Worker 执行 | 22 |
| 新模型请求／模型费用 | 0／$0 |

7 份完整交付对应前三个候选各两份响应和第四个候选的一份修订。重复响应仍保留各自请求、原始返回、源码、契约、来源与转换回执。去重键同时绑定源码、入口、规范化契约、来源参数、依赖、来源适配程序、题目与评分身份，不仅比较源码。两次交付不计作两条独立训练来源。

## 四个候选分别发生了什么

| 候选 | 来源执行与完整答案 | 参数检查 | 结论 |
| --- | --- | --- | --- |
| `count_no_zero_digit_pairs` | 已执行；原来源 n=1000 返回 0，独立枚举和原评分确认应为 738 | 7 项中 3 项通过；4 个真实错误反例 | 数学正确性失败，不准入 |
| `count_hamiltonian_paths` | 原归档参数与来源适配程序已执行，答案 0 通过原评分；独立 gcd 图及 9! 排列枚举也得到 0 | 8/8 通过；另有编译后真实调用返回 2 | 保存为受限 draft |
| `sum_ints` | 原适配程序已执行，返回 16；原评分为 FAIL，但公开题面不足以确定唯一初始数量 | 7/7 通过 | 函数小参数检查通过；来源材料不足，不准入 |
| `count_tournaments_with_outdegree_sequence` | 未执行 | 未执行 | 层级可规范化，但仍被现有目录预留容量和 length_relations 格式检查拒绝 |

数对计数的简明反例：`n=10` 时，合法有序对是 (1,9) 至 (9,1)，应为 9；原程序实际返回 0。其他实际反例为 n=11：0 对 8；n=100：0 对 90；n=1,000,000：0 对 379,170。全部反例使用独立逐一枚举得到参考值，候选算法没有被改写。

葡萄干题只说明送出、吃掉一些后剩 16，没有给出送出或吃掉的数量。送出 1、吃掉 1 时初始为 18；送出 2、吃掉 1 时初始为 19，两者均符合公开文字。归档适配程序自行假设移除量为 0，这不是题面提供的条件。本轮保留旧评分 FAIL，同时将新来源验证标记为 `SOURCE_MATERIAL_INSUFFICIENT`；不把这一点归因于求和算法，也不补写解题条件。旧 Run 的 23 个 FAIL 是其固定评分标签，本轮没有追溯修改。

竞赛图契约的所有字段均保留。原 `length_relations` 含额外 `relation` 字段，并把整数参数 `n` 放在现有接口预期序列长度的目标位置；同时完整目录条目未通过旧容量预留检查。记录 `STATIC_OR_CONTRACT_REJECTED / NOT_EXECUTED`，没有删除字段、缩短说明或猜测新含义以强行执行，不能称其算法已经验证失败。

## 唯一受限 draft 的范围与证据

入口：`count_hamiltonian_paths(n, adj)`。它按顶点序列计数，反向序列分别计数；原契约范围为 2—12 个顶点、布尔邻接矩阵，用于无向图时应提供对称矩阵。

源码 SHA：`0a51df5952c2fa81c5e86c04a207d58a0cf99eb20303abff388ee047322074e2`。模块依赖保持原样，仅使用 Python 标准库。[原样保存的可执行模块](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_contract_normalization_20261123/draft_library/modules/primitive_math_normalized_346aff6e33bf_count_hamiltonian_paths_0a51df5952.py)；[受限 draft 清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_contract_normalization_20261123/Draft_Manifest.json)。

已验证：

- 原自然来源 `omni-row-2536` 的九个整数，用原模型提供的邻接矩阵和原 `recover_source()`，完整答案为 0。宿主独立从公开整数计算 gcd 图，确认映射一致，并枚举全部 9! 排列作参考。
- 将入口返回置空后，原适配程序不能再提交有效答案，保留了“确实调用并依赖返回”的证据。
- 两顶点有边图返回 2、无边图返回 0；四环图返回 8、四顶点星形图返回 0；K5 返回 120；上界 K12 返回 479,001,600＝12!。
- n=3 与 2×2 矩阵不一致时，原函数实际抛出预期 ValueError；n=13 在现有契约守卫处被拒绝，明确标为未执行。
- 经已有 PrimitiveCompiler／PrimitiveStore 路径编译后，原 SHA 不变；在真实隔离 Worker 中通过原生库绑定再次调用，两顶点有边图返回 2，调用日志包含 selected、started、returned。

共 8 项参数检查，其中 7 项发生 Worker 执行（包含一次预期参数异常），1 项由契约守卫拒绝。这里验证的是列出的来源、图样例和边界，不是对 2—12 节点所有图的全域证明。draft 的 support_count=1；权限仅在本 Run 的训练支持范围，未加入旧 L0、未授予未来任务评价权限。未来自然任务收益尚未测量。

## 无损转换与旧记录保全

转换器 `archived-math-contract-wrap-v1`，源码 SHA：`270b2cc65c8d8631b752bcb0660a564f0a998a198ed67c41a09dff418c0388e1`。[转换器源码](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/scripts/archived_math_contract_normalizer.py)；[逐份转换与来源清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_contract_normalization_20261123/Transformation_Manifest.json)。

每份完整响应均从原始供应商返回的 content 严格解析，检查嵌套重复键、完整 JSON、明确且唯一的实际入口、完整参数与契约字段、原有来源参数和适配代码。内部辅助函数允许存在，不以整个模块只含一个函数作为条件。缺项不补、未知字段不删。唯一变换是把完整原契约放入 `operations[entry_point]`；其余候选字段逐项相等，代码和来源适配代码的 UTF-8 字节／SHA 一致。

7 份规范化结果再次转换均保持不变。截断响应完整归档但不拼接、不解析成可执行候选。转换器 5 项针对性测试通过，覆盖幂等性、辅助函数、重复键、入口歧义、未知字段保留、缺项及截断拒绝。真实 7 份档案也逐份核对了字节与字段等价。

新计划 SHA：`59874800090a8846db0640be5d812e2436138ac87af86bd4a896758dc7eb5737`。[独立执行计划](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_contract_normalization_20261123/Plan.json) 绑定了转换器、验证驱动、参考生成器、原始副本及测试计划。2,296 个旧 Run／报告文件的哈希再次核验一致，旧协议保护链也通过。未来文件只做哈希保全，没有读入参考生成器、测试设计或执行流程。

## 验证方法与实际成本

沿用既有静态／依赖／契约检查、MathSourceValidator 的原适配程序执行与锁定后评分、IsolatedCodeSandbox／Docker Worker、PrimitiveCompiler 和 PrimitiveStore。未创建求解 Agent 或 Teacher。

参考计划在候选执行前固定：数位问题直接枚举整数；小图直接枚举顶点排列；完全图使用每个排列均为路径的恒等关系；整数求和用独立的精确加法。未用候选或 Teacher 提供的 expected 值作标准答案。来源失败后，仍对静态允许的候选执行必要参数检查，以区分核心函数与来源问题。

22 次真实隔离执行＝3 次来源流程＋1 次返回置空检查＋17 次参数执行＋1 次编译后入口调用。另有 5 项参数在契约守卫处拒绝，计作检查但不冒充 Worker 执行。无超时、无未知执行或未结算请求；预期 ValueError 是参数检查结果，不是基础设施故障。Worker 的通道状态 OK 不等于函数结果正确。

隔离作业的宿主总耗时约 7.107 秒；执行账本窗口约 7.233 秒；独立参考计算约 0.163 秒。代码审阅、准备和报告耗时未单独计时。模型请求 0、网络连接尝试 0、模型费用 $0；本轮使用独立零模型账本，没有继承旧付费余额。

本轮结论：确定性契约适配让一个归档程序通过了真实来源、有限参数和原生调用验证；同时揭示了一个数学错误、一个来源材料不足和一个剩余契约障碍。归档程序验证有效不等于未来迁移有效，本任务到此结束。

[完整机器可读结果与逐项回执](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_contract_normalization_20261123/Contract_Normalization_Result.json)。
