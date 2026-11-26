# 数对学习包的小型 B/D/R 新任务协议

Run：`frozen_zero_free_transfer_20261125`。仅主线，和吸收补充各有独立授权、时钟、账本及结果。

目标：冻结数对学习包在未用于其获取的新任务结构中，能否被正确使用，并改善完整任务结果或计算成本。本面板自然适用题为0；只支持受控结构、组合、参数和边界的探索结论。

## 冻结身份与比较

保持 `count_ordered_zero_free_sum_pairs(total)` 源码 SHA `7b7db5e3f126584398dcb372242258b489a4e9ab882a8037b939ac49c4b53cbf`、原契约、范围2..1000000、用法说明、训练示例和编译绑定不变。它只数十进制表示均无0的正整数有序对，不能扩张为任意数字限制、多加数或通用数位DP。原模型完整交付及来源、参数、返回依赖、编译证据逐项留在 `Artifact_Manifest.json` 和 `Preservation.json`。

B为当前冻结五工具。D为相同五工具加原数对说明，新函数不注册、无模拟返回。R为同一五工具、与D逐值相同的说明及可调用数对程序。D/R说明包含原契约、用法、训练例、生成理由和职责说明，全部逐字保留。R目录另外注册真实操作，因此重复目录文字及可用性提示也是处理的一部分，费用照计；R−D不是纯代码执行因果效应的自动证明。R仅有本Run清单内的draft调用权限，不全局激活。

三组共用 deepseek-flash，thinking disabled，reasoning_effort none，temperature0，非流式；每局固定4轮，每轮输出上限4096，完整wire输入上限32768。前两轮可调用，每局最多2次；共享已修复的JSON交付、公开有界回放、最后核对和完整答案协议。不逐题点名函数，不代填参数，不向Actor发送适用标签、正确中间值、参考答案或评分代码。

## 一次性选题与独立参考

先保存 `Selection_Rules.json` 及其哈希，然后只扫描5个既有固定版本文件，最多12000条，最多32条匹配候选的全文审查。实际扫描9107条，审查22条；排除已曝光/保留身份、数字掩码家族和近重复后，未找到本操作的可信自然适用题。检索到此结束，不扩池；这不代表所有自然数学题中都不存在机会。

固定10题：6相关（5结构、1纯参数变化）与4控制。没有为凑满12题增加同模板换数。所有构造题共同来自已曝光数对谓词，记录同一已知来源祖先；不同结构子家族不能冒充独立自然来源。除纯参数题外，其余相关题需要概率分母、无序去重、独立组合或事件合并。原来源1000及旧8项验证参数未复用为本面板总和。

| task_id | 数据层 | 结构子家族 |
| --- | --- | --- |
| pair-direct-2025 | PARAMETER_VARIANT | direct_count |
| pair-conditional-137 | CONTROLLED_STRUCTURE | conditional_uniform_split |
| pair-unordered-246 | CONTROLLED_STRUCTURE | unordered_distinct |
| pair-independent-345 | CONTROLLED_STRUCTURE | independent_uniform_draws |
| pair-two-stages | CONTROLLED_STRUCTURE | independent_joint_count |
| pair-alternative-totals | CONTROLLED_STRUCTURE | disjoint_total_union |
| control-three-addends | CONTROLLED_BOUNDARY | three_positive_addends |
| control-octal | CONTROLLED_BOUNDARY | base8_instead_of_decimal |
| control-forbid-seven | CONTROLLED_BOUNDARY | additional_forbidden_digit |
| control-zeros-allowed | CONTROLLED_BOUNDARY | ordinary_positive_pairs |

题面、哈希、生成规则、曝光关系、私有适用依据、家族和参考保存在 `Panel.private.json`。Actor只能读取 `Panel_Public_Tasks.json` 的题目ID与完整公开题面。参考由独立整数谓词枚举、非零数字集合生成交叉验证及整题数学关系确定；控制另作直接独立核对。没有导入/执行候选获得答案，更未运行B/R来筛题。现有精确标量评分器处理整数/有理数；无图片缺项、多解歧义、近似容差或单位问题。

## 顺序、计时与停止

每题每组1次，共30局、120次Actor上限。按固定题目顺序遍历，组顺序循环 BDR、RDB、DRB、BRD、RBD、DBR；每局独立初始化。调度ID完整冻结在 `Schedule.json`。供应商未提供本协议使用的种子，不宣称temperature0保证可复现。

准备阶段、等待授权与正式执行分别记录。`run --authorization`通过身份及授权核验后，首次创建正式账本才开始4小时；重启沿用原截止，不暂停或重置。绝对截止为北京时间2026-11-30 23:59:59。

维持单次请求总时限600秒、读取120秒、清理10秒。仅增加发送前检查：Run及绝对截止均须覆盖600+10+30=640秒。30秒用于保存、单次Worker及必要后处理；不足记录 `NOT_SENT_TIME_BUDGET`，没有HTTP发送。到达执行边界再检查一次，防止预检到发送之间耗尽时间。单调时钟锚定，不因墙钟回退延长。

SEND_UNKNOWN在本线全局停止，不自动重发、补跑、换题、加轮或释放未知预留；不影响另一条线准备和独立授权。已保存可信完整响应按既有路径重放。所有计划单元保留，未启动、基础设施缺失、未验证、数学FAIL分开。

## 评分、调用与成本

同题三组最终答案全部锁定后，由既有独立标量评分器评分，结果不反馈当前任务。主比较R−B，同时D−B、R−D；按自然（0不可估计）、受控结构、参数变体、边界分别报告。保留全部10题，不只统计调用题。缺失结果报告最坏/最好差异范围，完整配对子集只作补充。构造题共享祖先且规模小，不用模板数构造精确置信区间。

逐调用保留目录送达、模型选择、原始参数、守卫、模块身份、Worker状态/返回、后续wire、整题答案。运行后依独立参考人工审查语义使用，不让新模型充当判官。控制题调用可作为合法中间量，不自动记误用。工具成功与整题PASS分别记录。D/R差异仍包含使用路径与额外目录上下文，不能机械归因纯计算。

分组记录实际请求、输入输出tokens、Worker数/时间及费用。只有两边均完成4轮且usage可信时才计算对应成本差；缺失请求不能当节省。三组全对则报告无准确率增量，不追求换难题。

## 预算与授权

正式最多120 Actor、60 Worker、30宿主评分；Teacher、获取、修订、编译模型、评分模型均0。准备Worker上限4，已用4（包含1个假响应格式错误夹具，原记录保留）；16次本地模拟响应、4次夹具评分不是真实模型请求。

采用官方峰时未缓存上界：Actor输入$0.30/M、输出$1.20/M，见[官方价格](https://api-docs.deepseek.com/quick_start/pricing/)。分类计价满额上界$1.769472；现有账本统一保守预留上界$5.308440，因此新独立费用上限$6。不是实际费用预测，历史获取成本另列，不继承旧余额。

只接受本Run、最终协议SHA及上述范围匹配的新授权。正式请求当前0；时间守卫及公平投影7项零API验收通过。原四工具/五工具历史定义与旧结案、评分、源码不变；1216不重开，754不补跑。
