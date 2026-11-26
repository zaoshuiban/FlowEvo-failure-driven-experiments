# 零调用开发诊断

标记：`EXPOSED_DEVELOPMENT_DIAGNOSTIC`。13 道题已曝光，旧评分和续跑结案均不变。

现有题目有少量可由程序承担的非平凡计算，但多数相关标签只表示数学上可映射，并不表示高收益机会。三个较明确的分解需求是 159137、101101101101、150280；旧轨迹已完成它们。
没有找到零调用的具体接口阻断：104 份前两轮实际 wire 与冻结模板和目录一致；208 份原始响应没有合法、嵌入式或原生通道调用被遗漏。52 局均未明确讨论工具，选择原因记 UNKNOWN，不能代写为“拒绝工具”或“认为不适用”。
给出函数名称后能否自行构造参数和使用返回，目前尚未测试。选择路径 C，准备一次四题诊断；这不是新的独立迁移结果，也不用于估计稳定准确率提升。新调用需单独授权，当前新增模型 0、Worker 0。
下一步先分辨工具选择与参数建模；之后按训练流中的真实计算错误、计算负担和重复需求安排学习投入。重复需求用于排序，不是“先有两个来源才准学习”的门槛。

## 任务需求与实际行为（13 行）

| 任务 | 需要的量、程序边界与题面供给 | Actor 实际处理及开发判断 | B 两次 | R 两次 |
|---|---|---|---|---|
| [math-train-number_theory-49](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-number_theory-49/repeat_0/B/Locked.json) | 10 的乘法分拆及指数模式；比较 2^9 与 2^4·3。 factorize 可分解 10，不能枚举全部指数模式或选择最小整数。 题面仅给约数数目 10；未显式给分解，但 10=2·5 很简单。 | 四局均自行列 10=10 或 5·2，对比 512 和 48。 未见该局部分解错误；程序不能替代最小化推理。 | PASS / PASS | PASS / PASS |
| [math-train-intermediate_algebra-920](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-intermediate_algebra-920/repeat_0/B/Locked.json) | 模 x²−x−1 的幂系数 F15、F16、F17。 由 D_n=F_(n+1)，2×n 匹配可给系数；多项式到递推的映射仍由 Actor 完成。 题面给多项式除式，未给 Fibonacci 系数或匹配模型。 | 四局均由根的二次关系得到 Fibonacci，再解两个系数方程。 系数计算可委托；未观察到系数错。关键建模及消元不由函数包办。 | PASS / PASS | PASS / PASS |
| [math-train-number_theory-501](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-number_theory-501/repeat_0/B/Locked.json) | b≤15 的质因数指数，及 τ(b^n)=∏(ne+1)。 factorize 可给候选底数的质指数；不能搜索最优底数或代算约数公式。 题面给 b,n 的范围，不给分解；底数很小。 | 四局选择 12=2²·3、n=15，答案 496。部分最终解释对其他底数的约数数目有错，主答案仍正确。 附带解释问题在约数公式/代入，不是 12 的分解；旧 PASS 不改。 | PASS / PASS | PASS / PASS |
| [math-train-number_theory-215](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-number_theory-215/repeat_0/B/Locked.json) | 729=3^6，以及约数乘积对应的指数方程。 分解 729；仍需推导 a(a+1)/2=6。 只给 729，未给 3^6。 | 四局均立即识别 729=3^6，推得 n=27。 未见局部分解失误。 | PASS / PASS | PASS / PASS |
| [math-train-number_theory-360](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-number_theory-360/repeat_0/B/Locked.json) | 159137 的不同质因子，尤其最大两个。 完整分解 11·17·23·37；Actor 还需排序取差。 未提供任何分解结构。 | 四局均试除得到 11,17,23,37，再得差 14；首次输出约 236–315 tokens。 有明确可计算量，已有轨迹可靠完成；尚无执行带来净收益的证据。 | PASS / PASS | PASS / PASS |
| [math-train-number_theory-86](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-number_theory-86/repeat_0/B/Locked.json) | 15=3·5 与 n=15t² 的上界。 可分解 15，不能推导平方条件/整数根上界。 给乘数 15，未写 3·5；分解很简单。 | 四局推导 t≤8，答案 8。 未见需要该工具修复的局部分解。 | PASS / PASS | PASS / PASS |
| [math-train-number_theory-744](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-number_theory-744/repeat_0/B/Locked.json) | 靠近 87/2 的数是否为合数。 可检查 43、42、45 的素因子；候选数须由 Actor 自己选择。 给总和 87，未给候选或分解。 | 排除 43/44，使用 42/45，差 3；个别轨迹多列了一批合数。 未见素性判断错；寻找最小差仍是后续逻辑。 | PASS / PASS | PASS / PASS |
| [omni-row-754](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/omni-row-754/repeat_0/B/Locked.json) | 一行长度 10 的单格/水平二格铺法数；两行独立组合。 一行铺法与 2×10 完美匹配双射，局部数为 89；原题两行需相乘。 给 2×10 和两类砖，未给计数或独立组合公式。 | B/r1 首轮复杂状态建模耗尽 4096 tokens；后续错误地强制两行对齐，得到 89。其余三局 7921。 B 失败的单向递推 89 正确；直接拿函数的 89 仍会错，必须独立组合为 89²。 | PASS / FAIL | PASS / PASS |
| [omni-row-1790](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/omni-row-1790/repeat_0/B/Locked.json) | 101101101101 的完整质因数与最大质因数。 可算 7·11·13·101²·9901；在允许 bound 足够时覆盖这段计算。 给整数和最大质因子是四位数的提示；未给分解结构。 | B/r0/s0 反复误算 101×9901=999901，4096 tokens 后 length；s1 恢复，最终 9901。其他三局正确。 可用分解程序承担实际出错的计算，但该局最终恢复；未证明调用能节省成本或导致 R 优势。 | PASS / PASS | PASS / PASS |
| [math-train-algebra-568](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-algebra-568/repeat_0/B/Locked.json) | ab=2(a+b) 化为 (a−2)(b−2)=4 后枚举因子对。 可给 4=2²，不能推导方程、因子对与排除正方形。 题面连中间量 4 都未直接给出。 | 四局自行枚举 (1,4),(2,2)，取 3×6，周长 18。 主要是代数建模；分解 4 无明显计算负担。 | PASS / PASS | PASS / PASS |
| [omni-row-2087](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/omni-row-2087/repeat_0/B/Locked.json) | gcd(42,72)=6、达到差 6 的倍数及严格三角不等式。 分别分解 42、72 可辅助 gcd；不能构造整数倍数或推导第三边。 给 42、72，未给 gcd；可用欧几里得法而不分解。 | 四局最终用差 6 与第三边 7；B/r0 在首响应中改进了较差候选。 搜索见证的过程不是因数分解错误；现有函数只提供可替代的辅助量。 | PASS / PASS | PASS / PASS |
| [math-train-number_theory-123](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/math-train-number_theory-123/repeat_0/B/Locked.json) | 150280 的不同质因子。 完整分解 2³·5·13·17²，Actor 再按不同素数求和。 题面未给分解结构。 | 四局自行试除得到 2,5,13,17，求和 37；首响应约 173–212 tokens。 存在真实计算量，已有轨迹均正确且较短；收益机会有限但不是不适用。 | PASS / PASS | PASS / PASS |
| [omni-row-1216](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_frozen_package_continuation_20261124/real_01/episodes/omni-row-1216/repeat_0/B/Locked.json) | n=3^a s²，按 a=0,1,2,4,6 分别限制 s。 factorize 只给 9=3²；不计算依指数变化的上界和计数。 给 9，未写 3²，但平方结构很简单。 | B/r1 各轮表达的答案 31→43→52→52；R/r0 也从 31 恢复到 43；其他两局正确。 B/r1 错把 a=1 的上界当 a=0，21+21 而非 21+12；已知道 9=3²，分解函数不能消除该错误。 | PASS / FAIL | PASS / PASS |

## 关键证据与边界

两处 B 终局失败不能归为局部函数算错：754/r1 正确得到单向 89，却漏掉两行独立组合；1216/r1 已知道 9=3²，但 a=1 错沿用 a=0 的计数上界。后者各轮表达的答案 31→43→52→52，保存中途修复后退步的事实，旧终局仍 FAIL。
1790/B/r0/s0 把 101×9901 算成 999901 并重复纠结，provider 明确记 finish_reason=length、completion_tokens=4096；s1 自行恢复，终局仍 PASS。其全局输出 5103 tokens，其他三局为 794、950、1111。这是计算负担证据，不证明 R 的较短响应由未调用的代码造成。754/B/r1/s0 也耗尽 4096 tokens，问题是整题状态建模。
题面没有直接给出这些目标数的完整质因数分解；10、15、9、4 等是很容易识别的结构，不能混写为“题面已给分解”。三个非平凡目标不能被这一简化说法抹去。
严格解析分布：{"PARSE_REJECTED":33,"answer":143,"work":32}。33 份格式拒绝中未发现调用丢失；6 份 work 响应附带 DSML 关闭标签，并无函数/参数调用。此处保留为交付格式观察，不据此改解析器或补算旧执行。
前两轮 system 明确允许自身计算，calls_allowed=true，给出 action:call / operation_id / arguments；reply_instruction 允许调用。仅后两轮要求数值提交并关闭外部调用，与冻结四轮一致。R 五项完整契约、B 两项共同契约的身份、参数和返回说明逐次核对；目录没有在公开投影中丢失。
固定四题为 math-train-number_theory-49、math-train-intermediate_algebra-920、math-train-number_theory-501、omni-row-754。按原顺序取两道质因子题，另取全部两道匹配题，不因 1790 的计算错误替换题目。两道因子题很简单，所测主要是调用衔接，不能视为充分增益机会。
条件 A 为原 R；条件 B 仅增加统一的函数名指示，参数由 Actor 形成。两组保持原目录、四轮、前两轮调用窗口和两次调用上限。B 提供选择信息，不能称为原设置自主复用。最多 8 局、32 请求、16 Worker，Teacher 0，授权后一次完成，不改提示、不补题、不追加重复。

## 可追溯附件

- [逐题完整审查与私有适用依据](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_zero_call_development_20261124/private/Task_Review.json)（仅宿主分析，禁止送 Actor）。
- [104 份实际 wire 逐条校验](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_zero_call_development_20261124/Wire_Audit.json)。
- [208 份完整响应的解析、原文位置和哈希](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_zero_call_development_20261124/Response_Audit.json)。
- [截断与 DSML 的原始证据索引](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_zero_call_development_20261124/Key_Evidence.json)。
- [旧记录保护清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_zero_call_development_20261124/Preservation.json)。

所有源码、旧请求和原始响应保持原字节；新审查只生成派生文件。没有新候选、算法修订、未来题筛选、传输改造或真实 Actor smoke。
