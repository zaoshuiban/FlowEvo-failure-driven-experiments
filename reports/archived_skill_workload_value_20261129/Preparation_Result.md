# 归档技能工作负载价值实验：准备结案

**结论：`NO_GO_TASK_COVERAGE`。找到一个不同的现成计算职责，但固定的120道新题审查只确认1条合法的相关使用机会，未达到至少12条相关题的启动要求。本轮没有运行B/R，新增成功、损失成功和增量均为“未估计”，不是0成功或零调用实验。**

新Run：`archived_skill_workload_value_20261129`。Teacher、Actor、其他模型、Worker及正式评分全部为0；新增API费用为$0。旧13/24、14/24及全部历史结论保持原样。

## 选中了什么

在读取新题前，完成六个机制的有限核验，并只选择E的历史F版本：`solve(parameters)`，源码SHA `df0530d3623fc537b0087e44e4e8020f1766a404c80008ec23c206eda1ebb0e8`。它接收互异整数节点及{−1,0,1}符号值，计算使整数系数多项式能够取这些共同幅值的**最小正整数比例**。职责和参数本来就在模型代码中；没有手改算法、增加支持范围或把Task-only版本改称失败产物。

| 机制 | 核验结论 | 本轮选择 |
|---|---|---|
| A 特定行列和网格计数 | 已有来源、六例、返回依赖和编译回执；范围很具体，旧144条需求审查无主要适用题 | 未选；不重开旧搜索 |
| B 置换插值多项式次数计数 | 同样已有完整验证；限定连续整数集合、实系数、精确次数 | 未选；不为凑两个机制加入 |
| C 十进制数字和＝二进制popcount的最大值 | 原来源正确，入口参数化；不是“二进制位数”，当前绑定/参数证据有限 | 未选 |
| D 得分可辨识性枚举 | 来源正确，但广义扣分权重存在把离散得分当连续区间的静态问题 | 未选，未把静态问题说成新执行失败 |
| E 整数系数多项式最小比例 | F源码与原正式响应一致，原Actor提交105错误，F的真实来源执行返回315且评分正确；明确字典入口 | **选定，当前补验尚未执行** |
| F 无重复数字素数枚举 | 旧来源正确，文本入口在允许重复时有真实误接受；局部函数存在不等于现入口已合格 | 未选 |

E原实验没有单一胜出版本。本次事前规则是：在F/FC失败信息条件内，选最早具有完整身份且来源执行通过的版本。T正确但属于Task-only；FC实际返回39690错误，全部保留。E由当时`deepseek-flash`生成，实际输入含公开题面和真实错误轨迹，没有官方正确训练参考；不能与A/B收到正确训练参考的条件混淆。历史Hard140的账本门控偏差也保留。

E有历史来源执行证据，但没有被本轮升级为已完全验证的当前技能。8项缺项检查在新题阅读前冻结；其中3个小参数来自旧来源条件的子集，明确是新开发检查，不冒称旧回执。独立Newton参考确认315、1、3、7；没有执行候选。按照事前顺序，任务覆盖失败后不再做无用途的Worker补验、注册或权限发放。

## 有多少真实新任务机会

先冻结候选、职责及检查，再冻结数据池和词法排序，最后审题。8份固定数据文件共11928条：MATH train七科7500条、Omni-MATH4428条。机械索引排除1544条已曝光/保留ID、109条已曝光精确文本和14条池内精确重复；这不是11928次人工全文审阅。

固定队列为100条多项式题和20条普通题。多项式队列包含全部65条通过索引隔离的“polynomial＋integer＋coefficient”优先匹配，再取35条次级匹配；没有在结果不理想后换查询或扩池。132次带日志访问对应**120道唯一题**，重复访问没有扩大样本数。

| 全文审查判断 | 数量 | 含义 |
|---|---:|---|
| 有合法相关子计算 | 1 | 已核对原解；还不是正式评价准入 |
| 潜在边界题 | 39 | 所需规则或目标不同；参考、谱系未全部验收 |
| 潜在普通控制题 | 22 | 没有本操作需求；参考、谱系未全部验收 |
| 范围外或不适合现协议 | 58 | 包括证明、集合/函数/向量答案，及题面混入完整解答等 |

唯一相关线索为`math-train-intermediate_algebra-125`：整系数四次式有三个整数根和一个有理根，求最小正常数项。程序可承担整数根对应的最小正比例子计算；Actor仍需证明额外有理根和四次约束可兼容。原解与独立因式分解依据给出90。这个计算较简单，未证明有显著负担或基线会失败；没有因为“可能太容易”而删除，也没有在此新题上执行候选。

其余题不能只因涉及多项式便算相关：例如求指定多项式的值、根或系数，处理整数值而非整数系数多项式，或分类满足全域条件的函数，都不等于最小符号比例运算。逐题具体差异已记录。

即使所有待核验边界/普通题都可用，相关题数仍有`a≤1`，故`m≤floor(1/2)=0<6`。这一上界已足够决定NO-GO，无需把39和22误报为最终可用b/c，也无需为未成立的面板完成全部评分和谱系工作。最终N=0、调度表为空。原竞赛谱系未全面确定；同源形式幂题、共轭根模板及7条历史身份歧义均保留记录，不宣称120条是120个独立自然家族。

## 实现、成本与保全

完整C5、旧非攻击/余数期望产物、共同提示、四轮协议、最终答案接口均未改动。已定位最新真实链：共享Solver→DeadlineSolver→Actor工具控制器→冻结Worker→锁定后评分；未恢复旧`first_applied_operator`自动锁答案路径。4096是单条escaped wire bytes；32768是完整请求UTF-8代理上限，不是实测tokens；Worker仍为5秒。

唯一新增脚本`prepare_archived_skill_workload.py`只做固定池索引、身份验证和带写前日志的全文读取，没有模型、Worker、评分器或候选执行入口。8项零API验收通过，包括读取上限、冻结漂移拒绝、幂等索引及3054个受保护历史文件哈希不变。正式B/R驱动、当前候选接线及金额报价因覆盖门槛未过而未启动，不把拟发送或历史wire当本轮真实调用证据。

本轮无新增模型tokens/API费用，但人工/Codex建集、哈希、参考核查与本地计算不是零工作成本。E的历史F版本有2次生成请求，输入8166、输出3131 tokens；同时保留未选T、错误FC等6次同来源请求和更早来源获取/账本偏差引用，未将它们隐藏或按当前价格冒算完整历史成本。旧未知发送与预留未释放，旧余额未转入。没有请求一笔无法执行的新预算。

**本计划到此结束。** 结论仅是：该选定归档职责在本轮固定数据池和有限查询中，尚不足以支撑预定自然工作负载对照；不是技能学习失败，也不是证明所有归档技能都没有价值。不自动换候选、生成替代题、追加Teacher或修改提示。

## 可追溯交付

- [准备结果与资源状态](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Preparation_Result.json)；[协议及预算状态](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Protocol_And_Budget.json)。
- [六机制产物与C5引用清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Artifact_Manifest.json)；[选定产物](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Selected_Artifacts.json)；[事前职责与检查冻结](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Selection_Freeze.json)。
- [任务覆盖与空正式面板](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Workload_And_Task_Manifest.json)；[120条私有审查记录](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/private/Full_Review_Records.json)；[唯一相关线索的独立参考](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/private/Related_Reference_Review.json)。
- [实际运行链定位](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Implementation_Map.md)；[零API验收](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Acceptance.json)；[历史成本引用](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/archived_skill_workload_value_20261129/Historical_Cost_References.json)。
