# 训练需求盘点与来源选择

盘点上限及实际数量均为200条旧训练轨迹；未重新求解。23条旧FAIL中18条已有可信数学审查，3条材料不足、1条评分不匹配、1条语义未确定；另3条UNVERIFIED仅记交付线索。旧评分不改。

按完整错误职责、公开输入、独立有限参考与计算负担作定性排序，再用训练相邻需求作投入参考。选题由Codex辅助研究者离线完成，不是在线Agent自主选择。

前三项固定为1176模余期望、1083整数网格计数、1326置换多项式次数计数。排名4的1069仅保留需求：实际入口最多8工具，C5最多加3项。这个缩减发生于新生成之前，原四候选准备记录保留。

三个职责各只有1个确认的同操作失败来源；相邻材料并不能证明未来适用频率。允许尝试，但不声称需求已广泛重复。数对与吸收历史产物、旧20题和未知预留保持不变，本轮不纳入增量包。

| 来源 | 处置 | 真实错误／仍需承担的工作 |
|---|---|---|
| math-train-counting_and_probability-392 | 历史合格，未纳入 | 无零数对已有完整实现；本池只确认同一来源，其他数字条件不等价。 |
| omni-row-1069 | 排名4，未生成 | 完整胜场约束计数；五工具基线加四项超过现有八工具上限，生成前缩为前三项。 |
| omni-row-1248 | 未选 | 2012车配置与最终并列选择，参考可审计但压缩状态/递推职责较复杂；本轮有限排序不纳入。 |
| omni-row-2419 | 排除：MATERIAL_INSUFFICIENT | Public statement says 4 beads but lists six; reference counts adjacent cases despite public prohibition. No silent repair. |
| omni-row-2399 | 排除：MATERIAL_INSUFFICIENT | Reference assumes 12 children in a circle, absent from public text. Linear one-per-child interpretation gives 126, the Actor answer; circular gives 105. Arrangement and distribution conventions not stated. |
| omni-row-2435 | 排除：COVERAGE_UNCERTAIN | Reference interprets arcs as the two routes from 1 to 7; public arc endpoints implicit. Conservative exclusion from acquisition. |
| omni-row-2325 | 未选，计算负担低 | 主要是均匀性与首个插入方向的概念处理；正确后仅1/7!。 |
| omni-row-2536 | 当前C5可复用 | Hamilton计算已验证；建图仍由Actor负责。 |
| omni-row-3020 | 排除：MATERIAL_INSUFFICIENT | Full archived public row itself omits quantities given/eaten; this is not a new public-projection omission. Different initial totals fit; no inferred missing numbers. |
| omni-row-1326 | 选中新增 | Correct interpolation/finite-difference setup, but an unexecuted claimed96 exceptional permutations produces624. From public set size and requested degree, count real polynomials of exactly that degree permuting {1,...,n}, within a declared finite degree range where interpolation determines the answer. Build and count the exact-degree conditions inside the module, not a supplied finite-difference coefficient list or exceptional permutation count. |
| omni-row-1968 | 未选，证明负担 | 有限枚举能给下界，完整最长区间仍需覆盖无界进位结构的上界证明。 |
| math-train-number_theory-30 | 未选，范围很小 | 五个约数的环邻接；C5分解仅辅助，Hamilton计数不直接返回邻数；完整操作未覆盖。 |
| omni-row-1743 | 排除：SCORING_MISMATCH | Original task awards graded points for an estimate. Exact-scalar FAIL is not the original score; no conversion to a confirmed mathematical-source failure. |
| omni-row-709 | 当前C5可复用 | 有界分解已通过来源；必须走已验证契约入口。 |
| omni-row-2418 | 未选 | 首位区间重叠计数可参数化，但训练相邻操作不足且需无限整数区间论证。 |
| omni-row-1083 | 选中新增 | Actor asserts an enumeration gives12 without executing it; the complete row-and-column constraints give more fillings. From public square dimensions and common row/column sum, count all nonnegative integer fillings with no repeated nonzero entry in any row or column. Generate possibilities and enforce all row/column constraints inside the module, including repeated zeros. Do not receive a host-solved list of allowed rows or final counts. |
| omni-row-941 | 未选 | 立方体标签差约束可枚举，单一几何编码；未发现相邻同操作，比前三项优先级低。 |
| omni-row-1496 | 未选，概念为主 | 投影事件与角概率关系；计算本身是3个期望相加，不宜提取简单乘法掩盖原错误。 |
| omni-row-2363 | 历史合格，未纳入 | 周期跳跃概率已有完整实现；两分领先比赛不是该入口的直接适用例。 |
| math-train-counting_and_probability-650 | 未选，概念为主 | 握手需双方同意；没有明显需要程序承担的大计算。 |
| omni-row-1176 | 选中新增 | Final response adds unreduced expected contributions and assumes nonuniform residues uniform, yielding359/2 outside[0,63]. Earlier long raw reasoning was not valid delivery. From public integer weights, an independent uniform positive integer range and a modulus, compute the exact expectation of the remainder of the entire weighted sum. Residue multiplicities, dependence through carries and final reduction belong inside the program; do not sum separate expected residues. |
| omni-row-457 | 当前C5部分覆盖 | 单向匹配数可调用；两方向组合仍需理解，不把局部34视为整题1156。 |
| omni-row-2481 | 未选 | 素数像与阶乘赋值类别证明；当前分解只承担辅助手段，不能冒充完整计数能力。 |

历史失败来自两工具L0；本轮B是实际五工具C5。没有把后取得的Hamilton、分解或匹配程序追溯加回历史L0，也没有宣称C5已经对这些来源再次失败。

新程序固定来源＋6项参数＋返回依赖＋原SHA编译调用；每个最多初稿及一次修订，不安排来源Actor重复。数学参考及边界在生成前锁定。完整原始Actor响应与请求绑定见sources目录。
