# 自然训练需求获取与固定包评价：结案结果

**取得3个通过来源及必要验证的受限程序，但没有观察到新程序在未来任务中的实际使用。** 80条项目内未曝光自然题记录中，B为76/80（95%），R为77/80（96.25%）；R新增成功4题、损失成功3题，净增1题。两组都没有合法工具调用或真实程序执行，因此这些变化均不能归因为执行新代码。

R较B多374,627 tokens（+37.08%），推理费用按冻结峰值价估算多USD0.121074（+36.42%）。任务成功率差为+1.25个百分点；事前36簇的1000次描述性bootstrap区间约 **−4.48至+6.59个百分点**，跨过零。**本轮未建立稳定的学习包收益，也未建立可执行技能自主复用收益；停止扩大相同设计，不追加提示、题目、重复或获取。**

正式Run：`natural_training_demand_transfer_20261125`。根协议`e7c8dbf19cf0db5c0f65660db4a7ce571d792439845b6be4b08da69be2747398`；联合包`bb4b3309690c89590eb25fdb582fb183f6988fdb171ddc65a083c199045b6a1a`。160/160局完整，未验证、基础设施缺失、未启动均0。80条为自然数据集记录、80个不同文本家族；原竞赛谱系未完整核定，不能声称已证明80个独立竞赛来源，也不保证模型预训练未见。

## 从哪些真实失败取得了什么

| 来源／原Actor错误 | 冻结入口与实际职责 | 获取及验证 |
|---|---|---|
| 1176：把未归约期望相加，359/2超出余数范围 | `mod_rem_expectation(weights, upper, modulus)`：精确余数卷积与整体期望 | 首稿来源63/2及6参数正确，目录2082>2048；唯一修订缩短入口／说明，保持卷积方法；最终目录1305字节，验证及编译通过 |
| 1083：未经执行的网格枚举声称12 | `count_valid_grids(size, total)`：在程序内同时处理行列和与非零不重复 | 首稿来源216、6参数、返回依赖、编译调用全部通过；无修订 |
| 1326：猜测96个例外，得到624 | `count_permutation_polynomials(degree, size)`：程序内枚举置换并确定准确插值次数 | 首稿来源714、6参数、返回依赖、编译调用全部通过；无修订 |

三个原错误职责都进入模型程序；来源适配器只映射公开参数并格式化返回，没有宿主补算法或预先填写正确分类。候选源码与最终Provider交付逐字节绑定，编译后保持同SHA。返回置空后，三份适配器均不能提交有效答案（UNVERIFIED），证明来源依赖程序返回，不能把这个消融状态混成程序数学失败。

共4份完整交付、4次Teacher；24次固定参数执行比较全部通过，包含模余同组6项在修订后再次验证；最终三个版本各6项。没有观察到需要通过修订纠正的数学错误，模余修订修复的是目录容量。这不构成“反馈纠正数学错误”的新证据。合格范围不是全域证明。

原模型源码：[mod_rem_expectation](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Increment/library/cc97b5d6fec942e95a8204d5e84debb7b18452e9afce2f33e3b72f0a55d0b0f5.py>)；[count_valid_grids](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Increment/library/8aadea2b1cbdb13fe79d1a04bae8638b14a40802afe66c366e19023b5d122c52.py>)；[count_permutation_polynomials](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Increment/library/d493db9952a989e424a0d9487af1d0fb564b93e3b3829eccfd22e1d28301d860.py>)。

声明范围分别为：模余权重列表1–10项、各项±1000000、upper与modulus为1–1000；网格size为1–3、total为0–10；多项式size为1–8、0≤degree<size。具体已执行输入与限制见验证回执。多项式说明中的训练例ID是模型自起别名，实际来源仍为1326，不增加来源数量。三个产物仍为本Run受限draft，未全局激活。

选题由Codex辅助研究者离线完成，盘点最多且实际200条旧训练记录，未重新求解。历史失败来自当时两工具L0；本轮B为实际五工具C5，未冒称C5获取前重新失败。每个选中职责只有一个确认的同操作来源。原排名4的锦标赛职责因既有八工具目录容量在生成前延期，不按成绩换来源。数对、吸收、754、1216及旧20题成绩和权限未改。

Teacher实际为deepseek-v4-pro，thinking enabled/high、32768生成上限；4份最终交付finish_reason均stop。使用了正确训练答案、数学说明和真实反馈，原始参数案例在生成前已固定并向Teacher给出原始输入；这些是训练验证，不能称为隐藏未来测试或纯失败信息学习。模型输出与编译公开记录没有包含私有评分执行代码。

## 全部冻结自然任务结果

| 学科 | 任务数 | B PASS / FAIL | R PASS / FAIL | 仅R成功 | 仅B成功 | 双方成功 | 双方失败 |
|---|---:|---:|---:|---:|---:|---:|---:|
| 数论 | 32 | 31 / 1 | 31 / 1 | 1 | 1 | 30 | 0 |
| 组合概率 | 32 | 32 / 0 | 31 / 1 | 0 | 1 | 31 | 0 |
| 中级代数 | 16 | 13 / 3 | 15 / 1 | 3 | 1 | 12 | 0 |
| 总计 | 80 | 76 / 4 | 77 / 3 | 4 | 3 | 73 | 0 |

全部80题与160个计划单元进入主分母，完整配对子集等于全体，没有排除局。缺失导致的净差界限为[1,1]，只表示没有缺失，不是总体效应的置信区间。簇级描述区间基于冻结粗粒度相关性分组；谱系不全、小样本和单次随机运行限制仍在。不得把160局或640请求当成160/640道独立任务。

| 任务 | 内容 | B | R |
|---|---|---|---|
| math-train-intermediate_algebra-869 | 互异整数积2001的最大和 | 55（FAIL） | 671（PASS） |
| math-train-intermediate_algebra-1284 | 三条直线下包络的最大值 | 62/11（FAIL） | 17/5（PASS） |
| math-train-number_theory-570 | 阶乘末尾零数的遗漏计数 | 396（PASS） | 197（FAIL） |
| math-train-intermediate_algebra-91 | 整数积100的最小和 | -101（PASS） | -20（FAIL） |
| math-train-intermediate_algebra-1181 | 复根构成直角三角形 | 500（FAIL） | 375（PASS） |
| math-train-number_theory-610 | 互异数字循环小数求和 | 39520/111（FAIL） | 360（PASS） |
| math-train-counting_and_probability-387 | 受相邻限制的方块塔计数 | 458（PASS） | 744（FAIL） |

七个错误分别涉及漏掉合法因数组合、错误选择下包络、用10代替5计算阶乘零数、负数极值方向、把重心当垂心、错误禁止循环节首位0、未完成可靠的受限排列计数。新增三项不直接承担这些错误。没有程序返回，故不能记录为程序算错或返回后处理失败。细节与原响应引用见Semantic_Review。

## 自主使用与交付

每项新技能在80个R局中展示，进入320份实际请求（其中160份处于调用窗口）；名称、参数、返回说明与冻结目录一致。三项新增程序的调用意图、合法调用、Worker执行、返回送达、调用后整题成功均为0。共同五工具也没有实际执行。

**另有1条共同Hamilton调用意图，不能丢失。** CP387的R第二轮在未闭合且含非法控制字符的work文本末尾附加调用对象；整体JSON在第624列已失败。原响应后半段构造了8顶点有向邻接矩阵，静态上对应塔题约束；但没有形成合法协议消息，参数守卫与Worker均未执行。旧目录对“无向图”和“有向扩展”的表述也有歧义，本轮不扩张其适用权限、不补执行、不推导一个实际返回。此项是交付失败证据，不是调度漏掉合法调用，也不是新技能复用。

全批有13份早期格式错误，分布在9局，其中5份finish_reason=length；各自按剩余原预算继续，最终160份答案均合法可评分。它们没有触发新轮次或补跑，错误保留为系统成本。其余未调用响应没有明确说明原因，不推测模型心理。

对80份公开题面的**事后开发审查**未发现承担主要计算负担的明确新增职责需求；这不改原分层或成绩。例如普通掷骰均值可退化为“不发生模回绕”的期望，确定性余数可设upper=1，但都是简单辅助运算。网格着色／铺砖并不等于行列和约束计数，普通多项式题也不等于置换插值次数计数。不能说绝无巧妙分解，但当前面板的实质使用机会不足，与选择机制的作用也不能仅凭零调用完全分离。

本轮没有D组，估计对象是契约说明与程序构成的整个学习包。+4/−3差异全部出现在没有程序执行的任务中；不能将净增1题宣称为代码救回任务，也不能排除普通运行差异。B/R共享同一提醒、Actor、四轮及前两轮工具窗口。没有运行中改提示、补题或更新库。

## 成本与执行账本

| 项目 | B未来 | R未来 | R−B |
|---|---:|---:|---:|
| Actor请求 | 320 | 320 | 0 |
| 输入tokens | 977,633 | 1,342,609 | +364,976 |
| 输出tokens | 32,618 | 42,269 | +9,651 |
| 总tokens | 1,010,251 | 1,384,878 | +374,627 |
| 正式Worker／时间 | 0 / 0秒 | 0 / 0秒 | 0 |
| episode累计耗时 | 508.960秒 | 559.784秒 | +50.824秒 |
| 冻结峰值未缓存估算USD | 0.332432 | 0.453505 | +0.121074 |

本轮获取Teacher输入69,351、输出42,151tokens（含已报告推理35,852，不能重复计费），费用估算USD0.258461。未来两组费用估算USD0.785937；本轮所有已知模型usage估算合计 **USD1.044398**。这是按冻结[官方峰值未缓存单价](https://api-docs.deepseek.com/quick_start/pricing/)计算，不是供应商账单。既有账本保守费用占用 **USD15.909943**，低于新授权USD33；不能把保守记账或授权上限当成实际消费。

正式4Teacher＋640Actor＝644次发送，644次连接、644份完整响应和执行器清理记录；NOT_SENT、SEND_UNKNOWN、重发均0。新候选验证34Worker（来源4、参数24、返回置空3、编译3），正式评价0，准备3，合计37；验证与准备的账本宿主执行耗时分别13.269、1.208秒。宿主标量评分169次（来源／置空7、未来160、准备2），另有24项参数返回比较；不新增模型评分、模型检索、模型聚类或编译模型。正式单一账本窗口约34分06秒，没有重置时钟。

原200题训练800次Actor及其约USD0.842630估算、C5历史获取与版本选择、先前失败交付等按独立历史引用保留。本轮USD0.258461不是从零取得所有能力的成本；更早获取与人工审阅耗时未完整重新归属，不冒称为零。模型外本地执行及宿主分析未折算金额。旧未知修订及USD0.345811预留保持独立，没有用于抵扣新预算。剩余授权不转为新版本或追加实验。

## 结案与证据

获取阶段成功形成三个对症、可调用的受限程序；未来阶段没有建立自主执行复用。学习包有+1题的点估计，但有3题损失、费用上升且区间跨零，当前证据不足以支持稳定实际增量。保留产物，结束本轮；不再扩大同一设计，不追加点名提示或修订。若另行研究，应先改善真实计算需求与未来工作负载的联系，并保留已经观察到的交付限制，不能靠强制调用制造收益。

这是自然数据记录上的固定C5库评价，不是完整原生FlowEvo持续学习，也不检验失败选题是否优于成功经验或其他策略。已运行80题以后均为曝光材料，不能再次当作独立未来确认。

- [80题逐题答案表](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_training_demand_transfer_20261125/Task_Results.md>)；[逐局完整机器记录](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Task_Results.json>)
- [最终机器结果](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Final_Result.json>)；[实际请求及目录审计](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Execution_Audit.json>)
- [获取与完整验证审计](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Learning_Audit.json>)；[合格产物完整身份](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Qualified_Draft_Manifest.json>)
- [调用意图及七题错误审查](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Semantic_Review.json>)；[事后机会审查](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Posthoc_Opportunity_Review.json>)
- [分阶段资源账本](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Resource_Accounting.json>)；[历史成本引用](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Historical_Cost_References.json>)
- [原冻结协议](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_training_demand_transfer_20261125/Natural_Workload_Protocol.md>)；[任务与谱系记录](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Future_Metadata.json>)；[结案回执](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/postrun/Closure.json>)
