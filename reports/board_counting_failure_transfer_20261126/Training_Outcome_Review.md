# 当前C5训练结果与学习来源冻结

12道固定自然训练记录已各完成一次：8 PASS、4 FAIL。48次Actor，0次Worker；6份响应被输出上限截断。所有最终提交均完整，按原锁定答案评分，没有模型重跑。

本次失败确实来自当前五工具C5。历史L0、旧评价及其评分不变。选题和错误归类由Codex辅助完成，不称为Agent自主选择学习目标。

| 题目 | 训练职责 | 最终答案 | 评分 | 截断响应数 |
|---|---|---:|---|---:|
| omni-row-1563 | binary_margin_probability | 25517 | PASS | 0 |
| omni-row-2853 | modular_array_constraints | 73 | PASS | 0 |
| omni-row-839 | connected_shape_orbits | 5 | FAIL | 0 |
| omni-row-2250 | rank_saddle_probability | 3/10 | PASS | 0 |
| math-train-counting_and_probability-565 | domino_endpoint_paths | 35 | PASS | 1 |
| omni-row-453 | nonattacking_placements | 0 | FAIL | 1 |
| omni-row-1292 | row_or_column_occupancy | 962 | PASS | 1 |
| omni-row-1683 | nonattacking_placements | 22 | PASS | 0 |
| omni-row-1804 | switch_image_count | 2048 | FAIL | 0 |
| omni-row-2553 | mutual_visibility_placements | 864 | PASS | 1 |
| omni-row-1844 | local_pattern_avoidance | 634 | PASS | 0 |
| omni-row-2312 | nonattacking_placements | 0 | FAIL | 2 |

按事前规则，优先同职责在12题内的出现次数，再按首个失败顺序。冻结两项：非攻击放置计数（来源453，训练支持1683和2312）；连通形状去重计数（来源839）。1804的AND/XOR建模错误保留，但排名第三，不追加第三个作业。

## 失败位置与结论限制

**omni-row-453**：C5 failed to count independent placements in the actual (6,5) leaper attack graph. After a truncated graph analysis it guessed a matching of at least14, concluded fewer than51 pieces fit, and submitted0. Independent enumeration gives68 placements; maximum size52.

s0 is truncated; s1 is complete but the claimed matching is not established. This is a real final mathematical error plus computational-budget pressure, not an observed Worker failure.

**omni-row-2312**：C5 did not complete exact independent-placement enumeration for31 knights on8x8. It recognized monochromatic constructions and discussed mixed-corner cases, but both work responses truncated; final s2/s3 submitted0 although positive constructions had already been described.

Final mathematical error with truncation and unresolved case counting. Some reasoning approached68; do not claim all intermediate reasoning was wrong. Support within the same raw-geometry responsibility; not a third job.

**omni-row-839**：C5 initially classified T as spanning3x2 and omitted it, counting5 shape orbits rather than6. It corrected this in s1 but emitted an illegal work+answer object; valid final s2/s3 reverted to5.

Mixed enumeration, delivery and final-selection failure. The complete s1 explicitly gives the correct6, so this is not evidence that C5 cannot reason to6. Program coverage targets enumeration/connectivity/bounding-box/symmetry; final selection remains Actor responsibility.

**omni-row-1804**：C5 treated AND-controlled row/column lights as an XOR symmetry, claiming simultaneous switch complementation leaves the configuration unchanged, and returned2^11=2048 instead of3970.

Complete mathematical modeling error. Eligible but ranked below the two selected responsibilities by the preregistered repetition and first-failure ordering.

每个职责的六项输入和独立标准已在第一份Teacher请求前冻结。放置计数检查覆盖无攻击、小棋盘、实际相邻排斥规则、最大／不可能数量及第二道骑士训练来源；形状计数覆盖连通、完整跨度、旋转和反射是否等同。源码与算法由Teacher生成，宿主参考代码不发送。

主机冻结入口出现一次漏导入既有scalar校验器的NameError。以一次显式导入补齐同一检查的调用环境；冻结源码、提示和协议SHA均未改，详见Host_Freeze_Import_Repair.json。

训练usage：输入157272、输出37462 tokens。按峰值未缓存分类价估计USD 0.092136；这不是供应商账单，也不是账本的保守预留。

本文件是训练与选题记录，不预告获取或未来评价成功。后续结果另见结案报告。
