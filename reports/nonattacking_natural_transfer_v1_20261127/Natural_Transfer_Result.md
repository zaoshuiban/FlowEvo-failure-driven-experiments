# 非攻击技能自然任务准备结果

**本轮按预设m=0规则结案：112条自然记录已完整审阅，可进入正式B/R的主要适用题为0。** 没有启动Actor评价；实际调用、完整任务改善和效率均为**未测量**，不是0%成功率或“Actor零调用失败”。已准入IMPLEMENT保持受限draft，未修改程序或旧成绩。

| 首页问题 | 本轮答案 |
| --- | --- |
| 找到多少合格自然主要适用题？ | 0；另有1条在额外独立性假设下有实质用途，但题面不足以唯一评分 |
| 实际调用多少、能否算对？ | 本轮未执行程序，无法评价新任务正确性 |
| 是否改善完整任务？ | 未运行B/R，NOT_ESTIMABLE |
| 成本？ | 新模型0、Worker0、供应商模型费用$0；本地索引与人工/Codex审阅耗时未货币化 |

## 固定范围和审阅结果

先冻结8个既有来源文件的版本、哈希、关键词、排序和108＋12的审阅上限，再扫描11928条公开题面记录。1691条命中检索条件，曝光/保留身份及已知改写排除后有100条机会候选、1069条普通候选；按规则完整审阅全部100条机会候选及固定前12条普通候选，合计112/120。未继续扩池或用生成题补足。

| 静态语义分类 | 数量 | 含义 |
| --- | ---: | --- |
| 合格主要适用 | 0 | 没有同时满足实质用途与可靠完整任务评分 |
| 相近边界 | 61 | 移动规则、棋盘、目标量或额外约束不同；并不意味着任何辅助调用都必然错误 |
| 无关 | 46 | 未确认有实质新增操作需求，包含“king/queen”等关键词误命中 |
| 合法轻辅助 | 2 | 保留合法用法，未当作误用负例或主要增益机会 |
| 材料或评分不确定 | 3 | 1题缺独立性；2题缺必要图示 |

112是审阅的自然数据记录和文本家族数，不是112道已证实独立竞赛原题，更不是正式任务数。完整竞赛年份/原题谱系未全部核定。逐题目标量、合法职责、剩余Actor工作、条件与参考状态见[Applicability_And_Reference_Audit.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/private/Applicability_And_Reference_Audit.json)及[112行审阅表](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/nonattacking_natural_transfer_v1_20261127/Natural_Review_Table.md)。未入选且没有潜在主要用途的题，没有声称全部参考答案已复算。

## 最接近主要用途的题为何没有入选

`omni-row-2557`问3×3棋盘中每格以1/2概率有骑士时，至少有一对互相攻击的概率。其旧档案仅为自动候选队列（rank92），不在旧80条人工审阅、24题冻结未来或模型请求中，因此**没有因自动索引而错误排除**。

新程序确实可承担标准骑士规则的固定数量计数；例如两次合法调用可计算k=3、4的重要分支，Actor仍需合并其余分类、换成概率并取补事件。我们没有因需要后处理而将它降为辅助。

问题出在评分前提：公开题面只给每格的边缘概率，未给联合分布。原解法采用独立占据；独立枚举确认该模型的答案为209/256。但“以1/2概率全盘有骑士、以1/2概率全盘没有”也满足每格概率1/2，此时攻击概率为1/2。两者不同，因此不把原解法隐含条件擅自补入题面。

这条记录为`UNCERTAIN / REFERENCE_REQUIRES_UNSTATED_INDEPENDENCE`，**条件性主要用途存在，但当前公开材料不能唯一评分**。原题、解法、独立参考代码和反例均保留。没有用待测程序计算或定义参考，也没有改写为新构造题。

两条轻辅助分别为：`omni-row-1659`（五张牌只移动至邻位，等价于四个相邻交换位置上选互不相邻集合，计数1+4+3=8）；`math-train-prealgebra-414`（2×2选3格再给三格标号，4×3!=24）。独立枚举与原参考一致，但计算量很轻，按事前“实质计算”要求不当主要机会。它们的合法调用不应被当成语义误用。

## 曝光与身份

旧大并集把自动候选/全文索引也混入曝光。本次据真实请求输入、实际人工审阅及明确保留身份分类：确认排除2668身份、2662规范化文本；925条已有人工审阅记录有具体凭据。6121条继承的模糊身份只标记，不统一视为学习曝光。原board来源与支持、24题保留面板均排除。

超大旧sealed文件仅补查身份，未使用其题干/答案；未覆盖差额属于代码任务，不在8个数学源。重点记录的定点来源核验见[Exposure_Selected_Reconciliation.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Exposure_Selected_Reconciliation.json)。这些证据不保证底座预训练未见，也不声称历史聊天的所有人工阅读都可完整恢复。

IMPLEMENT源码、适配器、契约、完整C5和依赖均核验一致。旧夹具B/R静态请求预览分别为26112/32768、28258/32768；新增目录2145/4096。B5项、R6项，唯一差异是选中程序，系统提示相同。新题清单为空，因此没有新评价许可、正式调度或派发检查；未把静态预览冒称真实Worker调用。旧准入4次执行证据只引用，不重做。

## 资源与结案

| 历史阶段（保留原账本） | 模型 | Worker | 记录金额/性质 |
| --- | ---: | ---: | --- |
| 原12题训练＋中断获取 | 49次尝试，其中1次未知 | 0 | $1.341554为已知费用加预留；含未知$0.234777 |
| 分阶段PLAN/IMPLEMENT/REVISE | 3 | 0 | $0.095413已记录使用估算 |
| 归档无损补验 | 0 | 14 | 本地计账5.644秒 |
| 新版目录准入 | 0 | 4 | 本地计账1.753秒 |
| **本轮准备与评价** | **0** | **0** | **新增供应商费用$0；正式评价未启动** |

这不是从零建立C5和完成全部研究的总成本；原12题训练成本也不强行全分摊给这一函数。旧未知预留未释放，旧余额未转入。没有新复用观测，未作摊销估计。

正式任务/家族/episode数均为0；调用率、B/R新增或损失成功、成本差均NOT_ESTIMABLE。没有生成误导的0效应区间，也没有删掉不利运行——本轮没有正式运行。

**本结论限于该固定技能与该固定题池：没有形成可靠的主要适用自然评价面板。** 保留已通过准入的能力，结束此次搜索，不撤销学习成果，不扩充同类参数题或随机题来追求调用。下一项研究应另行选择自然需求中的其他明确计算缺口。

交付：[Artifact_And_C5_Freeze.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Artifact_And_C5_Freeze.json)；[Natural_Task_Manifest.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Natural_Task_Manifest.json)；[Exposure_Audit.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Exposure_Audit.json)；[Evaluation_Scope_Manifest.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Evaluation_Scope_Manifest.json)；[Zero_Model_Acceptance.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Zero_Model_Acceptance.json)；[Budget_Plan.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Budget_Plan.json)；[Natural_Transfer_Result.json](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_natural_transfer_v1_20261127/Natural_Transfer_Result.json)；[协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/nonattacking_natural_transfer_v1_20261127/Natural_Transfer_Protocol.md)。
