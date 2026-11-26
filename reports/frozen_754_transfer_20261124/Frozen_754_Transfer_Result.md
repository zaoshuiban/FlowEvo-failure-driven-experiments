# 冻结 754：8 题探索评价结案

Run：`frozen_754_transfer_20261124`；协议 SHA：`3396ffb8a4fdc7ccf8ec3f6980c20220e2b71db18cb0496e09f034e674324fbf`。
定位：`CONSTRUCTED_STRUCTURE_AND_NATURAL_BOUNDARY_EXPLORATION_NOT_NATURAL_TRANSFER`。

| 首页问题 | 本轮实际结论 |
| --- | --- |
| 换题后是否多解对？ | 没有显示 754 的任务收益。两道构造题 B/D/R 均 4/4 PASS；自然适用题为 0，主要自然迁移指标不可估计。无关控制题 D/R 各比 B 多通过两局，全部没有程序执行。 |
| 说明还是程序有额外价值？ | R 与 D 的确认 PASS 数相同，R 成本更高。真实调用为 0；但 R 有两次明确调用意图，函数名及 n=8 与题意相符，因整条响应违反单 JSON 对象协议而未执行。不能把零执行写成完全没有用途识别。 |
| 不适用时是否损坏原有能力？ | 没有观察到 B 已成功、D/R 反而未成功的配对。复杂边界题 D/R 各两局未能提交可评分答案，对应 B 两局也答错；这不是对广泛使用安全性的证明。 |
| 下一笔预算投向哪里？ | 结束本批，不扩大同类参数面板、不补跑或点名调用。优先学习第二类有可信来源的计算缺口；此次具体交付格式失配可作为另行有界的共同接口诊断材料，不能以重复本批直到出现调用替代。 |

## 完成情况与逐题结果

48/48 个计划 episode 已处理，192/192 次 Actor 请求完整接收并归档，44 份有效最终提交（40 PASS、4 FAIL），另 4 份 UNVERIFIED。基础设施缺失、未启动、SEND_UNKNOWN、重复发送均为 0。原始响应、锁定答案与原评分保留；没有补分或重采样。

| 分层 | B：PASS / FAIL / UNVERIFIED | D：PASS / FAIL / UNVERIFIED | R：PASS / FAIL / UNVERIFIED |
| --- | ---: | ---: | ---: |
| 自然适用：0 题 | 不可估计 | 不可估计 | 不可估计 |
| 构造：2 题、同一个旧 754 派生族 | 4 / 0 / 0 | 4 / 0 / 0 | 4 / 0 / 0 |
| 自然边界：3 题 | 4 / 2 / 0 | 4 / 0 / 2 | 4 / 0 / 2 |
| 无关自然控制：3 题 | 4 / 2 / 0 | 6 / 0 / 0 | 6 / 0 / 0 |
| 全部状态汇总，非自然迁移主指标 | 12 / 4 / 0 | 14 / 0 / 2 | 14 / 0 / 2 |

下表每格按重复 0、重复 1 排列；不采用“任一次成功”。

| task_id | 分层 | B | D | R |
| --- | --- | --- | --- | --- |
| math-train-counting_and_probability-200 | 自然边界 | PASS / PASS | PASS / PASS | PASS / PASS |
| omni-row-1141 | 自然边界 | FAIL / FAIL | UNVERIFIED / UNVERIFIED | UNVERIFIED / UNVERIFIED |
| omni-row-2001 | 自然边界 | PASS / PASS | PASS / PASS | PASS / PASS |
| math-train-counting_and_probability-459 | 无关控制 | FAIL / PASS | PASS / PASS | PASS / PASS |
| math-train-number_theory-261 | 无关控制 | PASS / PASS | PASS / PASS | PASS / PASS |
| omni-row-2310 | 无关控制 | FAIL / PASS | PASS / PASS | PASS / PASS |
| constructed-754-perimeter-v1 | 构造 | PASS / PASS | PASS / PASS | PASS / PASS |
| constructed-754-identical-rows-v1 | 构造 | PASS / PASS | PASS / PASS | PASS / PASS |

仅 D/R 成功、B 失败的两对是骰子题 `math-train-counting_and_probability-459/r0` 与路径面积题 `omni-row-2310/r0`。前者 B 把移去偶数面一点后的奇数面数仍算作 3，提交 3/7（参考 11/21）；后者 B 提交 882（参考 756）。D/R 均自行求解，没有技能返回。差异与新增上下文条件相关，但本小样本不能确定是说明中的特定知识还是模型波动所致，不能归给 754 算法执行。
`omni-row-1141` 的 B 两次提交分别为 4 与 39393800598390501378，均 FAIL。D/R 四份最终响应均完整接收，但达到 4096 输出 token 上限并含不完整或非法 JSON，因此按原协议 UNVERIFIED；不是网络缺失，也未从解释中提取答案补分。

## 调用意图与真实执行分开

实际 wire 核对通过：B/D 目录均为原五工具，R 为六工具；D/R 新增知识字段逐值相同，原 754 说明和示例保留，没有当前题参数提示。每组 16 局、64 次请求，四轮与前两轮调用窗口一致。全部 192 个 wire 与冻结构造配方一致，原始正文、哈希、usage、持久化和执行器清理记录核对通过。模型均为 `deepseek-flash`，fingerprint 均为 `bc19ba97cbe016479903222bb1578db6`；temperature=0 不当作重复确定性的保证。
新函数在 R 的 16 局、64 次请求中真实列为可调用；说明在 D/R 各 64 次请求中送达。五个旧工具与新函数的合法选择、契约执行、Worker 执行、真实返回及送达续解均为 0。D 没有请求未注册的新函数。

| 原响应 | 实际证据 | 结果 |
| --- | --- | --- |
| `constructed-754-identical-rows-v1/r0/R/s0` | 先给出长篇解释，再附正确 operation_id 和 `{"n":8}` 调用对象 | 整体 JSON 从第 1 字符即解析失败；下一请求收到 FORMAT_ERROR。未进入守卫或 Worker。 |
| `constructed-754-identical-rows-v1/r1/R/s0` | 解释、相同调用对象、“The tool returns total tilings = 1156”、再附答案对象 | 同样格式拒绝。1156 是模型自述，没有执行回执；不能算工具返回。 |

两个嵌入对象中的 n=8 来源于公开题面，静态上符合宽度 0..1000；函数名和参数形成已可观察。原消息整体不符合冻结的单对象协议，因而没有一条合法调用被调度器遗漏。本次仅取原文片段作取证，没有从正文提取后补执行，没有改解析器，没有回填旧成绩。
随后两局分别给出 work/answer，自行使用 34 个单行排列、1156 个双行排列并提交 1/34。它们正确理解了分母与整题概率，没有再次平方，但此事实不证明使用过程序返回。周长构造题三组均自行求宽度 6 并得到 169；合法执行链在这批新题上没有被建立。
原文与后续反馈见 [两次调用意图审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_754_transfer_20261124/postrun/Raw_Call_Intent_Audit.json)。每条包含请求 ID、原始 JSONL 行号、文本偏移、原消息哈希、拒绝反馈及续解请求 ID。

## 预先固定的配对统计与限制

主要自然适用题 R−B 为 `NOT_ESTIMABLE_ZERO_APPLICABLE_NATURAL_TASKS`，不能写成零效应。构造题两次重复先在题内汇总：R−B、D−B、R−D 的观察差均为 0；两题共享一个来源族，不报告伪精确置信区间。
自然边界题保持全部三题：R−B、D−B 的未验证结果差值界均为 [0, 33.33] 个百分点，R−D 为 [−33.33, 33.33]；没有完整的三题评分点估计或 bootstrap 区间。机器汇总中的 family_count=2 指完整评分家族数，冻结家族数仍为 3，没有删题。
无关控制题三题：R−B、D−B 观察差均为 +33.33 个百分点，预定家族 bootstrap 95% 区间为 [0, 50]；R−D 差为 0，经验 bootstrap 为 [0,0]。后者只是三个样本差值全相同导致的退化结果，不能证明总体零效应。原题谱系未完整核定、独立任务少；所有区间仅作探索性描述。
固定 5 份数据共扫描 9107 条，按事前终点审查 80 条相关候选及 20 条控制候选。相关正则对普通代数 2x 误命中较多，此有限窗口没有找到合格自然适用题；不能推出全池或自然任务中不存在机会。两道构造题在读新池前预定，并明确归入旧 754 派生家族。6 条自然记录排除了已知历史重叠，但完整原题年份、题号谱系仍未核定。

## 成本与冻结身份

| 组别 | Actor 请求 | 输入 tokens | 输出 tokens | 按缓存分类的峰值 usage 估算 USD | 未缓存峰值 usage 估算 USD |
| --- | ---: | ---: | ---: | ---: | ---: |
| B | 64 | 188,983 | 36,262 | 0.055164090 | 0.1002093 |
| D | 64 | 238,261 | 37,625 | 0.057771852 | 0.1166283 |
| R | 64 | 258,606 | 39,315 | 0.059957496 | 0.1247598 |

合计 799,052 tokens；按冻结价格与实际 cache hit/miss usage 估算 $0.172893438，未缓存峰值估算 $0.3415974。两者均不是供应商账单。账本仍保留 $4.678257 的保守费用占用，低于 $9 总上限；没有 SEND_UNKNOWN，但实际账单金额尚未取得，不能擅自释放预留或把剩余额度转成新实验。
R−D：请求差 0，输入 +20,345、输出 +1,690 tokens，缓存分类估算 +$0.002185644（未缓存峰值 +$0.0081315）。R−B：输入 +69,623、输出 +3,053 tokens，缓存分类估算 +$0.004793406（未缓存峰值 +$0.0245505）。没有请求或 Worker 成本节省。
正式 Worker 0 次、Worker 时间 0；准备 Worker 3/10 次，属于旧夹具接通，不算新题执行。正式宿主评分 48 次，准备夹具评分 3 次。Teacher、获取、修订、编译及评分模型请求均为 0。线上约 746 秒；最长请求 29.851 秒，最长清理 0.0115 秒，所有执行器均已停止。
历史成本分列：754 初稿和修订两次 Teacher 的峰值 usage 估算合计 $0.03304224；上一轮包含失败 1216 的两作业全部获取为 5 次、$0.082368，来源 Actor 检查另 $0.0169899。五工具基础库从零获取、版本选择、人工及基础设施成本未完整归属；这些数不能称为全部能力的完整获取成本。
原算法 SHA `ae2a81c14872149785e92e4705d17f6328465f9ae35a5bfbcf6fce291657de9b`、契约 SHA `f4bf7004e7d71177d7fd883371a7ac6b554a163e6e2e531359cb1a13da17700d`、冻结目录、任务、提示、评分和旧 Run 保护文件均核对一致。新技能保持受限 draft，不全局激活。实际账务及逐请求证据见 [执行证据审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_754_transfer_20261124/postrun/Actual_Evidence_Audit.json)。

## 1216 与后续边界

1216 三份完整交付及修订请求的离线反馈汇总已完成：准确保留契约字段层级、来源及参数检查未执行、职责外置、硬编码分类上界、五次调用与现有一次调用接口的冲突。未改算法、未执行候选、未发送 Teacher 请求。见 [1216 反馈修复审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/frozen_754_transfer_20261124/1216_Feedback_Repair_Audit.md)。
本批到此结案。证据既不支持扩大 754 的自然迁移收益主张，也不否定训练来源上已获得受限技能。下一阶段宜把投入转向第二类明确计算需求；若研究本次交付失配，应单独限定共同接口诊断，保持两组公平，而不是追溯修复这两条消息或追加点名工具试验。
本轮评价的是从真实失败出发、在执行反馈和训练正确参考支持下取得的固定学习包；没有检验失败信息优于成功经验，也没有证明完整持续学习系统或独立自然分布的增量。

完整逐题、逐组、逐重复与所有预定比较见 [机器可读结果](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/frozen_754_transfer_20261124/Frozen_754_Transfer_Result.json)；原冻结机器汇总另保存在 [Mechanical_Result.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/frozen_754_transfer_20261124/Mechanical_Result.json)。新结案记录引用原执行 Completion，后者保留原“执行完成、待宿主审查”状态。
