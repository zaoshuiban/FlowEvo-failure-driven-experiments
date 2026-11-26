# 自然失败获取与未来任务增量：实际结案结果

**结案状态：`NO_EVALUABLE_ACQUIRED_TREATMENT`。完成 200 道自然训练题，发现 23 道确认最终错误；4 个学习作业、8 次学习请求未形成合格新增产物，未来 200 题依协议保持未运行。失败停在交付与契约校验，尚未到算法执行和迁移检验。**

真实在线执行：北京时间 2026-11-23 10:19:31—11:11:28，约 51 分 57 秒。协议 SHA：`7f292306c47ce1f097defc4561f9357e670c8002e271cd5f25d2fb32ea60d017`。本轮已结束，不追加请求、修订、换来源或打开未来池。

## 直接回答研究问题

| 问题 | 实际结果 |
| --- | --- |
| 自然训练与未来题数量 | 训练 200/200；未来 0/200。另有 8 道旧题 × 两目录的接通检查，不计正式效果样本。 |
| 真实失败与可信恢复 | 197 题可评分：174 PASS、23 FAIL；3 题未验证交付。第三轮 FAIL、最终 PASS 的恢复事件为 0。所有 200 题保留在分母中。 |
| 学习启动与产物 | 4 个作业，各初稿及一次修订，共 8 次；提出 4 个参数化运算方向，合格可调用产物 0。 |
| 复用、新生成、修订 | 本轮没有已验证恢复程序可直接复用。4 个作业均调用 Teacher 生成，均使用一次修订。7 份完整交付包含程序源码，1 份输出长度耗尽；来源与参数执行均为 0。 |
| 未来使用机会、调用和完整任务改善 | 未评价，不能填作“无机会”或“零收益”。没有增强库处理，因此没有 B/B＋F 配对效果。 |
| 确定损害和未验证配对 | 未运行配对，均不可估计；训练的 3 题未验证交付单列，不当作算法错误。 |
| 获取与执行成本 | 864 次 Actor＋8 次学习，共 872 次。按 usage 和冻结峰时无缓存单价估算约 **$1.01581**；账本保守记账 **$13.507373**。实付账单未核验。 |
| 下一步定位 | 优先解决获取交付契约；本轮不能支持关于未来调用、净收益或失败选题优越性的结论。 |

## 模型实际提出了什么

下列源码按模型响应逐字节归档，保留原 SHA。它们没有进入可执行目录；“有源码”不等于已获得可靠技能。

| 真实训练来源 | 模型提出的运算与原始源码 | 请求数 | 交付问题 | 验证／准入 |
| --- | --- | ---: | --- | --- |
| [math-train-counting_and_probability-392](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_1/source_event.json) | 无零数字的有序数对计数；[count_no_zero_digit_pairs](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_1/attempt_1/Model_Candidate.py) | 2 | 两版均为平铺契约 | 未执行、未准入 |
| [omni-row-2536](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_2/source_event.json) | 无向图 Hamilton 路径计数；[count_hamiltonian_paths](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_2/attempt_1/Model_Candidate.py) | 2 | 两版均为平铺契约 | 未执行、未准入 |
| [omni-row-3020](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_3/source_event.json) | 整数列表求和；[sum_ints](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_3/attempt_1/Model_Candidate.py) | 2 | 两版均为平铺契约 | 未执行、未准入 |
| [omni-row-1069](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_4/source_event.json) | 给定出度序列的标号竞赛图计数；[count_tournaments_with_outdegree_sequence](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/learning_jobs/job_4/attempt_1/Model_Candidate.py) | 2 | 初稿输出不完整；修订为平铺契约 | 未执行、未准入 |

前三个作业的初稿与修订模块 SHA 完全相同，修订也没有修正契约层级。第四个作业初稿的供应商 `finish_reason=length`，完整原始文本仍在响应档案；修订交付了完整 JSON，但同样未满足契约结构。不能把不完整响应当作完整程序，也没有从中人工恢复可执行版本。

全部 7 份完整交付采用：

```json
{"entry_point": "function_name", "operations": {"purpose": "...", "parameters": {}}}
```

冻结接口要求：

```json
{"entry_point": "function_name", "operations": {"function_name": {"purpose": "...", "parameters": {}}}}
```

真实检查返回 `ONE_EXPLICIT_OPERATION_REQUIRED`、`contract:OPERATION_CONTRACT_REQUIRED`，执行状态明确为 `NOT_EXECUTED`。唯一一次反馈修订包含这些错误码。系统提示要求契约按 helper 名称组织；获取说明中的“operations contains exactly its contract”可能仍有表达歧义，这是接口层面的解释，不能据此断定模型算法是否正确。仅修正层级是否足以得到正确程序，本轮没有检验。

本轮实际来源执行 0、独立参数执行 0、编译调用 0、自然候选的宿主参数审查 0。准备阶段的工程样例曾验证中间值与整题答案的调用链，但不计为本轮自然来源的获取成果。

## 已完成的证据链与尚未完成的部分

阶段 A 的 16 局共有 64 次真实响应，原始归档和四轮接线检查通过，5 次旧工具调用的反馈进入后续请求。15 局形成合格最终交付，1 局未形成；A 未使用数学准确率作为阶段门槛，也未进行私有数学评分。

阶段 B 以共同 L0 固定运行 200 题，没有在线更新。最终通过率为 174/200＝87.0%；最终错误 23、未验证交付 3。第三轮与最终状态均保存，400 次锁定后的宿主标量检查没有返回给 Actor。另有 1 题第三轮 PASS、最终 FAIL，以及 2 题第三轮未验证、最终 PASS，均保留两层状态；它们不记作规定的错误后恢复。训练期间两项旧操作的实际 Worker 调用为 0，这只描述使用记录，不推断所有题都没有适用机会。

阶段 C 按冻结顺序和公开学科分散规则，从 23 个确认错误中选取 4 个来源；没有因 Teacher 表现而更换。模型提出程序方向不等于已经证明其可程序化价值或复用价值。

阶段 D 因新增合格产物为 0 未启动。[最终库清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/Frozen_Enhanced_Library.json) 保留共同 L0，新增卡片为空；原有两项历史程序的收益不算本轮学习增量。未来公开题及私有评分文件哈希保持冻结身份，不产生评价 episode、模型请求或评分。

## 费用、执行与边界核验

| 阶段 | 模型请求 | 输入 tokens | 输出 tokens | 峰时无缓存用量估算 |
| --- | ---: | ---: | ---: | ---: |
| 旧题接通 | 64 | 83,071 | 29,736 | $0.060604 |
| 自然训练 | 800 | 1,358,155 | 362,653 | $0.842630 |
| 学习获取 | 8 | 24,997 | 20,096 | $0.112576 |
| 合计 | 872 | 1,466,223 | 412,485 | $1.015811 |

费用计算沿用冻结时核对的[DeepSeek 官方单价](https://api-docs.deepseek.com/quick_start/pricing/)，没有假定缓存或低峰折扣。按每请求微美元向上取整的学习回执合计与未取整总式相差约 $0.000003。账本 $13.507373 保留现有通道的保守记账语义，不是供应商实付金额；$114 是授权上限。旧 L0 获取与版本选择成本仍见原实验档案，未包装成本轮新获取成本，也未声称其历史成本为零。

正式运行 Worker 共 5 次，全部在 A；调用总宿主耗时约 2.195 秒、Worker 内执行时间约 0.044 秒。准备阶段实际 7 次，因此含准备实际隔离执行共 12 次；另有 1 次准备预留在 Docker 启动前被拒绝，单列保留。宿主标量评分正式 400 次、准备 6 次，共 406 次。没有新增自然候选参数参考计算。静态契约检查、实现准备和结案分析的宿主耗时未单独计时；“隔离验证耗时为 0”不代表没有宿主工作。

结案只读核验逐一检查 864 份 Actor 请求和 8 份学习请求：题面与目录符合白名单；Teacher 来源严格等于已选训练公开投影；反馈仅为允许的锁定后状态与公开结构错误。872 次请求均有回执，连接尝试 872，无未知／在途请求、无重发。没有自然候选编译轨迹，也没有私有评分执行代码进入技能材料。

冻结协议、源码、任务、L0 和旧实验保护链再次核验通过。原算法和旧成绩未修改。结案审计只读取既有证据并归档模型源码，额外模型请求、Worker 执行和重评分均为 0。

## 结论与后续判断

这次运行已经得到一批可追溯的自然训练错误，并完成一次有界的真实模型获取尝试；尚未建立“合格学习产物 → 未来任务收益”的后半段证据。当前直接观察到的是获取交付契约未通过，不能写成算法经验证无效、技能迁移无收益，或失败学习不如 Task-only／成功经验。

后续优先做范围明确的契约交付兼容性修复，并使用已归档响应做离线验收；是否再获取或评价，应另行冻结，不继承本轮剩余额度。本轮到此结案，不围绕当前结果继续调提示或补交候选。自然题原始竞赛／转载谱系仍有不确定性；本轮也未接通完整原生成功经验累积学习。

集中证据：[完整机器可读结果（含 200 题状态、8 份候选审计与成本）](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_failure_acquisition_and_transfer_v1/Natural_Failure_Transfer_Result.json)；[训练来源总记录](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/real_01/Training_Source_Events.json)；[实验协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_failure_acquisition_and_transfer_v1/Natural_Failure_Protocol.md)；[授权与预算](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_failure_acquisition_and_transfer_v1/Authorization.json)。
