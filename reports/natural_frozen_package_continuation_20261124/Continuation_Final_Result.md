# 原冻结自然任务面板：续跑结案

**完整结果 147 局；基础设施缺失 1 局；未启动 0 局。** 全部 37 题、148 个计划 episode 保留。
全部计划单元已处理：True；全部 episode 获得完整结果：False。
原未知请求未找回、未重发，仍为 SEND_UNKNOWN。此次新增 580 次请求，合计 589 次；新增 SEND_UNKNOWN 为 0。Teacher、获取、修订、编译模型请求均为 0。

**本批没有建立程序自主复用：三个新增技能与两个共同旧工具均为零选择、零执行。** 参数构造、契约调用、程序返回和返回后的续解均未进入，不能记作参数失败或 Worker 拒绝。
相关题中 R 比 B 多通过两局，分别为第二次重复的 omni-row-754（两行独立计数的组合）和 omni-row-1216（不同指数下的数量上界）。原响应显示 R 自行推理得到答案；没有任何程序返回，因此不能将差异归因于程序执行。目录上下文与模型波动尚未分离。
全清单 B/R 均确认通过 70/74。完整 episode 配对中请求数相同，R 的已知 usage 峰值估算反而高约 $0.0882。本批按冻结结果结束，不改技能、提示或题目，不追加比较。

| 分层 | B PASS / 冻结运行数 | R PASS / 冻结运行数 | 仅 R 成功 | 仅 B 成功 | 缺失结果下 R−B 范围 |
|---|---:|---:|---:|---:|---:|
| 相关题 13 道 | 24/26 | 26/26 | 2 | 0 | [7.692, 7.692] 个百分点 |
| 控制题 24 道 | 46/48 | 44/48 | 2 | 2 | [-4.167, 0.0] 个百分点 |
| 全部 37 道 | 70/74 | 70/74 | 4 | 2 | [0.0, 2.703] 个百分点 |

各类状态单列（FAIL 为已评分错误；UNVERIFIED 不当作数学 FAIL）：
- 相关题：B {"FAIL":2,"PASS":24}；R {"PASS":26}。
- 控制题：B {"FAIL":2,"PASS":46}；R {"FAIL":2,"INFRASTRUCTURE_MISSING":1,"PASS":44,"UNVERIFIED":1}。

R 的 UNVERIFIED 是 omni-row-1259 第二次重复：四次响应均完整接收、finish_reason=stop，但末次含 JSON 前置解释，原严格解析器没有接受最终提交。保留原评分，没有从解释中提取答案补分，也不将它算作网络缺失或已确认的数学错误。

仅 R 成功的配对：[{"repeat":1,"task_id":"omni-row-2652"},{"repeat":1,"task_id":"omni-row-2095"},{"repeat":1,"task_id":"omni-row-754"},{"repeat":1,"task_id":"omni-row-1216"}]
仅 B 成功的配对：[{"repeat":0,"task_id":"omni-row-1057"},{"repeat":1,"task_id":"math-train-intermediate_algebra-1130"}]
以上新增/损失来自完整配对；缺失局及其 B 对照仍保留在主面板。两次重复先在题内求均值，不用“任一次成功”放大结果。
按已知题族进行任务层重采样，并包容缺失结果的探索性 95% 区间：{"controls":[-0.125,0.08333333333333333],"overall":[-0.06756756756756757,0.0945945945945946],"related":[0.0,0.19230769230769232]}

| 技能 | 自主选择 | 实际执行 | 正常返回 | 送达续解 | 执行且整题 PASS |
|---|---:|---:|---:|---:|---:|
| _count_distinct_values | 0 | 0 | 0 | 0 | 0 |
| solve | 0 | 0 | 0 | 0 | 0 |
| count_hamiltonian_paths | 0 | 0 | 0 | 0 | 0 |
| factorize | 0 | 0 | 0 | 0 | 0 |
| count_perfect_matchings_2xn | 0 | 0 | 0 | 0 | 0 |

实际调用记录 calls 为空，没有待核查参数或程序返回。所有原 Agent 响应、完整提交、评分和目录送达证据仍逐局保留。
已知 usage 峰值未缓存估算：$0.61386960；两账合并收费或预留 $10.797026，仍未知的原请求预留 $0.019779。实际供应商账单未知，前者不能代表全部支出。
B/R 成本差（R−B）：{"attempted_requests":-3,"input_tokens":360174,"known_usage_peak_uncached_usd":0.08409300000000008,"output_tokens":-19966,"received_responses":-4,"response_usage_unknown":0,"send_unknown":1,"total_tokens":340208,"worker_calls":0,"worker_host_seconds":0,"worker_seconds":0}
完整 episode 配对的成本差（补充）：{"attempted_requests":0,"input_tokens":367453,"known_usage_peak_uncached_usd":0.08820030000000012,"output_tokens":-18363,"received_responses":0,"response_usage_unknown":0,"send_unknown":0,"total_tokens":349090,"worker_calls":0,"worker_host_seconds":0,"worker_seconds":0}
全清单请求差中的缺失局未发轮次不算技能节省；完整配对成本对照与全清单合并账务分别保留。
历史获取及选择成本引用原 Historical_Costs.json；离线修复与故障进程成本见 Engineering_Preparation_Record.json；正式推理与 Worker 成本见本报告机器记录。

新传输最长请求 28.982 秒，最长清理 0.0123 秒；全部已结束执行器均确认退出。原 120 秒是读取超时，新版另有 600 秒总时限和 10 秒清理上限。旧约 50 分钟的具体原因未完全确定。
原 149 个文件及冻结资产核验未变，原 Completion 保留中断状态。新补充协议及独立续跑账本没有给本批增加第二份 $27。

结论范围：此处衡量真实失败、执行反馈和训练正确参考支持下取得的整个技能包。面板有意增加相关题，原题谱系未全部核定，不能等同于独立自然分布总体收益。调用后答对也不能单独归因于代码执行。
