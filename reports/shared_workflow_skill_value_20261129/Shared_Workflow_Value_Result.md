# 新公共流程下的固定学习包价值验证：结案

Run：`shared_workflow_skill_value_20261129`；协议 SHA `80fdef7d8241596046df18f4835dc81f7f09512a35932527e51388a0c4743bdd`。2026-11-29。

**新24题：B1 13/24，R1 14/24；新增成功5题、损失成功4题，净增1题（4.17个百分点）。16道相关组合题两组同为9/16，总体净增来自边界题差异。** 这是很小的观察增量，不能据此认定公共流程已让正确局部计算可靠地服务整题。

R1在14道新题中真实执行16次：非攻击6次、余数期望10次，均经独立核对符合实际参数下的契约，并进入后续实际请求。但这14题只有6题整题通过，8题仍失败。5项新增成功中仅2项伴随真实执行，其余3项无执行；没有D组，不能分离说明、执行和生成波动的贡献。

新评价两组各96次请求。按冻结未缓存高峰价格和实际usage估算，B1 $0.2494044、R1 $0.1879884，R1低$0.061416（24.63%），但输入与总tokens增加、Worker也增加，不能仅凭较短输出宣称总体效率已稳定提高。

自然原题为0，24题属于21个事前声明的构造家族；自然迁移为`NOT_ESTIMABLE`。本轮按计划结案，不补题、不追加重复、不调提示、不追加Teacher。

## 1. 完整任务结果

| 分层 | 题数 | B1 PASS | R1 PASS | 新增成功 | 损失成功 |
|---|---:|---:|---:|---:|---:|
| 非攻击：相关组合 | 8 | 2 | 4 | 3 | 1 |
| 余数期望：相关组合 | 8 | 7 | 5 | 0 | 2 |
| 非攻击：边界 | 4 | 0 | 2 | 2 | 0 |
| 余数期望：边界 | 4 | 4 | 3 | 0 | 1 |
| 全部新题 | 24 | 13 | 14 | 5 | 4 |

双方通过9题、双方失败6题；新评价UNVERIFIED、基础设施缺失、未启动均为0。全部24题保留在分母中。相关组合合计9/16对9/16；边界合计4/8对5/8，但仍有一项边界负迁移。非攻击12题从2通过变为6通过，余数期望12题从11通过变为8通过。

新增：`na1, na3, na5, nb1, nb4`。损失：`mr3, mr7, na8, mb2`。这些是完整任务配对结果，不是Worker通过数。增益5题分布于5个构造家族，损失4题分布于4个家族；`na3/na8`同属有界重复试验家族，净相抵。按声明家族求和为4个正、3个负、14个零，不能把家族、episode或调用数当成更多独立自然题。样本小、每条件仅一次且生成家族有共同结构，本报告不制造精确总体效应区间。

## 2. 真实执行与仍未解决的步骤

| 操作 | 展示的R1任务 / 请求 | 真实执行 | 涉及任务 | 调用任务整题通过 / 失败 |
|---|---:|---:|---:|---:|
| 非攻击放置 | 24 / 96 | 6 | 6 | 2 / 4 |
| 加权和余数期望 | 24 / 96 | 10 | 8 | 4 / 4 |
| C5共同工具 | 两组均完整展示 | 0 | 0 | 不适用 |

新评价16次实际执行均有原始Worker回执和后续wire送达证据，数值由冻结独立参考或另行原始样本空间穷举核对，未采用候选自报答案。参数合法不等于题意正确。新评价没有守卫拒绝；`na7/mr8`各有一次多JSON形式的调用意图被原解析器拒绝，不能追溯算作执行。

- **伴执行的新增成功：** `na1`正确取得1968，再取补事件；s2的answer与解释不一致，原s3自行提交正确的282/323，宿主没有从解释代选。`na3`正确取得1416，再组合三次独立事件。
- **无执行的新增成功：** `na5`的贝叶斯组合、`nb1`的国王放置、`nb4`的象放置。只能计为学习包条件下的差异，不能叫程序执行挽救，也不能无D组就归因说明文字。
- **返回后仍算错：** `na6`收到340且说出应乘10，却提交2040；`mr3`两个实际返回均正确，最终加权标量仍错。
- **公开输入建模错：** `mr7`漏掉等距支持的重编码系数3；`mb2`将两个不同支持范围错误统一为1..7。两次程序计算各自参数下的结果都正确，完整题答案失败。
- **没有完成全部子计算：** `na7/mr8`非法首轮交付后只执行了一项；`nb2`合法取得全板辅助计数，但缺口修正未完成；`nb3`取得正确全板数后，将删列后的几何距离错误压缩。
- **无调用损失：** `na8`已得到102及正确期望表达式，提交阶段改用91；不能归为Worker失败。

`nb2/nb3`是合法辅助使用，不能仅凭边界标签判为误用。`mb2`则是实际概率模型不一致。没有说明为何不用工具的轨迹保留原因未明确，不替模型编写选择动机。返回进入请求不等于观测到模型内部确实依赖它；整题后续文本和答案作为外部证据单列。

详细证据：[非攻击语义与原始引用](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/postrun/Nonattacking_Semantic_Review.json)；[余数期望语义与独立穷举](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/postrun/Modular_Semantic_Review.json)。

## 3. 旧12题仅作开发检查

B1为6 PASS、6 FAIL；R1为6 PASS、3 FAIL、3 UNVERIFIED。9个有完整二元评分的配对中，仅R1成功3、仅B1成功2、双方成功3、双方失败1；另3个配对含R1未验证状态，不丢弃。全12题可能净差范围为0到3，不是置信区间，不能将完整配对子集的+1当成全开发面板的确定效应。

未验证为`fixed-value-na3, na4, mr4`，涉及截断/非法最终标量；不补抽答案、不重算旧评分、不改成数学FAIL。开发96次请求、7次真实Worker。开发结束后仅检查身份、请求和锁定完整、wire与账本，不用分数、调用次数或数学返回控制是否进入新评价。新流程、新24题及顺序在开发前共同冻结。

旧Run原成绩保持；本次开发不并入新24题，不用跨Run前后分数证明公共流程的因果效果。详见[开发完整结果](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/postrun/Development_Result.json)及[阶段门控证据](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/real_01/Development_Protocol_Gate.json)。

## 4. 请求、tokens、Worker与费用

| 阶段 / 组 | Actor | 输入tokens | 输出tokens | Worker | 估算模型费USD |
|---|---:|---:|---:|---:|---:|
| 开发 B1 | 48 | 165950 | 64082 | 0 | 0.1266834 |
| 开发 R1 | 48 | 206075 | 49298 | 7 | 0.1209801 |
| 新评价 B1 | 96 | 333536 | 124453 | 0 | 0.2494044 |
| 新评价 R1 | 96 | 413000 | 53407 | 16 | 0.1879884 |

新评价R1相对B1：请求差0、输入+79464、输出−71046、总tokens+8418（457989→466407），Worker+16。Worker内计算约0.157秒、派发全程约8.138秒；计账预留不是实际计算时间。模型价格估算下降24.63%，没有减少模型请求，也未证明统一质量下的总资源优势：成功题集合变化且4项损失仍在。

全轮288次Actor、Teacher/其他模型0；正式23次Worker，加准备2次共25次（上限146）；正式宿主评分72，加夹具评分2共74。所有288份HTTP响应均完整落盘并有可信usage，共1409801 tokens；其中53次模型输出的finish_reason为length（开发B1/R1为13/11，新评价为23/6），保留截断原文并消耗原轮次，没有拼接或免费补发。HTTP完整不代表每一轮交付格式有效。模型费高峰未缓存估算合计 **$0.6850563**（开发$0.2476635、新评价$0.4373928）。准备2次Worker：计算0.019020秒、派发0.927380秒；全轮含准备Worker计算约0.247435秒、派发约13.372205秒。没有把本地时间计为零成本。

账本保守占额 **$7.512875**，低于$14授权上限；账本仅结算tokens、仍保留模型费用上界，不能把此数称为实际费用。供应商实际账单未独立核销。新Run无未知发送/未发送/重试，288次连接对应288次实际发送；历史未知发送及$0.234777预留未动。

历史获取与版本选择单列：两操作直接历史归属含7次Teacher发送（6完整、1未知），已知141109 tokens、已知usage费用约$0.355545，未知预留$0.234777，34次Worker；包含失败/截断和未选版本，不只算最后成功请求。原训练、C5、共享选题、人工作业等没有完整分摊，不能称为从零获取全成本。沿用[已有历史费用追加审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/fixed_skill_value_20261127/postrun/Historical_Cost_Audit.json)，本轮未重复审计历史、未挪用余额。

[本轮完整请求账本审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/postrun/Accounting_Audit.json)保留各请求、实际usage、保守占额和组间差异。

## 5. 执行身份与结案边界

正式72局全部处理、全部有锁定及原评分；新24题48局全部有明确PASS/FAIL，开发3项UNVERIFIED如实保留。没有基础设施缺失、额外重复、临时换题或跨阶段额度挪用。

288份真实wire全部核对：两条原消息、7个原body字段、公开题面逐字一致、同一system和四轮提示、B1五工具/R1七工具目录正确、前两轮调用窗口、4096生成上限、各局独立历史、仅本局公开反馈。没有来源适配器、私有适用性或评分材料进入Actor。[实际wire与公开投影审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/postrun/Actual_Wire_Public_Projection_Audit.json)全部通过。

Actor实际配置保留deepseek-flash、thinking disabled、none、temperature0、非流式，未设供应商种子，不声称确定性。非攻击SHA `238d1871e7ef4d67cec73b9a705a35906182f414112a0b0d8e8184135b32b196`；余数期望SHA `cc97b5d6fec942e95a8204d5e84debb7b18452e9afce2f33e3b72f0a55d0b0f5`。契约、卡片、C5和旧证据均经最终verify保持原冻结身份；没有全局激活或新编译学习。

本轮仅增加共同流程入口、两阶段驱动/任务准备，以及只读分阶段汇总。准备验收已完成，两次旧夹具真实Worker接通；后续只读汇总静态与13项针对性检查通过。正式结束后的核对不新评分、不调用模型或Worker。

**结案判断：保留+1/24及较低模型费用估算这一有限信号，同时保留相关组合无净准确率增量、4题负迁移和正确返回后仍失败的结果。不能宣布可靠整题衔接或自然迁移已成立。按冻结范围到此结束，不用增加题量、重复或提示版本追求更大的正分。**

## 6. 新24题逐项结果

下表短ID均带`shared-value-`前缀。完整答案、锁定哈希、评分引用、调用参数/回执和成本见[机器可读新评价结果](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/postrun/Evaluation_Result.json)。这是24道受控题、21个声明家族、48个episode，不是48个独立任务。

| 题目 | 冻结层 | B1 | R1 | R1真实Worker |
|---|---|---|---|---:|
| na1 | 相关组合 | FAIL | PASS | 1 |
| mr1 | 相关组合 | PASS | PASS | 1 |
| na2 | 相关组合 | PASS | PASS | 0 |
| mr2 | 相关组合 | PASS | PASS | 0 |
| na3 | 相关组合 | FAIL | PASS | 1 |
| mr3 | 相关组合 | PASS | FAIL | 2 |
| na4 | 相关组合 | FAIL | FAIL | 0 |
| mr4 | 相关组合 | PASS | PASS | 2 |
| na5 | 相关组合 | FAIL | PASS | 0 |
| mr5 | 相关组合 | PASS | PASS | 1 |
| na6 | 相关组合 | FAIL | FAIL | 1 |
| mr6 | 相关组合 | PASS | PASS | 1 |
| na7 | 相关组合 | FAIL | FAIL | 1 |
| mr7 | 相关组合 | PASS | FAIL | 1 |
| na8 | 相关组合 | PASS | FAIL | 0 |
| mr8 | 相关组合 | FAIL | FAIL | 1 |
| nb1 | 边界 | FAIL | PASS | 0 |
| mb1 | 边界 | PASS | PASS | 0 |
| nb2 | 边界 | FAIL | FAIL | 1 |
| mb2 | 边界 | PASS | FAIL | 1 |
| nb3 | 边界 | FAIL | FAIL | 1 |
| mb3 | 边界 | PASS | PASS | 0 |
| nb4 | 边界 | FAIL | PASS | 0 |
| mb4 | 边界 | PASS | PASS | 0 |

协议和全清单：[冻结协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/Shared_Workflow_Value_Protocol.md)；[任务题面与家族](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/Evaluation_Task_Catalog.md)；[联合机器结案记录](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/shared_workflow_skill_value_20261129/postrun/Shared_Workflow_Value_Result.json)。
