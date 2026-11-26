# 工作负载明确的失败学习：冻结协议

Run：`board_counting_failure_transfer_20261126`。当前仅完成零API准备；尚无当前C5训练成绩、Teacher交付或未来B/R成绩。旧NO-GO与所有历史结案保持原样。

## 研究问题与范围

当前C5在有限矩形棋盘／数组配置计数中实际做错的操作，能否由推理Teacher形成可执行技能，并帮助同一范围的其他自然题？这是一项固定库学习包评价，不是完整原生FlowEvo在线累积学习，也不比较失败选题与成功选题的优劣。
从上一轮53条实质需求记录选择一个棋盘计数范围；不重新审计200条轨迹。三个非攻击放置题有共同的原始几何输入需求，其余行列规则、禁形、连通图形、路径和排序概率分别标记，不把12题当成同一操作。选题与后续错误归类由Codex辅助研究者完成。

## 阶段和停止规则

1. 当前实际C5完成下表12题，每题一次、固定四轮、前两轮最多两次工具调用。仅最终答案锁定后评分；原始响应完整保存。预算、工具与接口不因训练成绩改变。
2. 审查全部12条本轮轨迹。仅完整有效提交的可信数学FAIL、且有明确可参数化计算错误，进入选择。交付异常、基础设施缺失、材料不足单列；不把旧L0错误冒充本轮失败。
3. 按同一职责在12题中的出现次数降序、再按首个可信失败的训练顺序，最多选两项不同职责。成功训练题可以支持职责定义。既有五工具可直接承担的操作不重新获取；其他历史产物身份保留，不自动并入本包。
4. Teacher前冻结实际来源、错误步骤、公开原始条件及每项六个独立训练参数检查，形成`Learning_Jobs_Freeze.json`。这一步使用训练证据，不读未来结果、不从未来题设计参数。候选失败后不换来源。
5. 每项最多初稿一次＋基于真实反馈修订一次；立即检查／执行再决定修订。安全候选可以先执行，职责说明不作逐字门槛。来源、六参数、错误覆盖、返回依赖、同SHA编译调用都通过，才保存本Run受限draft。通过即停；宿主不改算法或适配器。
6. 全部12题正确则记录没有暴露当前缺口并结束；未验证项不能算成功。无可信可获取错误或无合格产物，同样不运行未来对照。至少一项合格后一次冻结整个包，再完整执行固定24题B/R。没有来源Actor补跑。

## 当前C5训练清单

| 顺序 | 自然题ID | 开发职责标签 |
|---|---|---|
| 1 | omni-row-1563 | binary_margin_probability |
| 2 | omni-row-2853 | modular_array_constraints |
| 3 | omni-row-839 | connected_shape_orbits |
| 4 | omni-row-2250 | rank_saddle_probability |
| 5 | math-train-counting_and_probability-565 | domino_endpoint_paths |
| 6 | omni-row-453 | nonattacking_placements |
| 7 | omni-row-1292 | row_or_column_occupancy |
| 8 | omni-row-1683 | nonattacking_placements |
| 9 | omni-row-1804 | switch_image_count |
| 10 | omni-row-2553 | mutual_visibility_placements |
| 11 | omni-row-1844 | local_pattern_avoidance |
| 12 | omni-row-2312 | nonattacking_placements |

12题均来自已经曝光的144条；现在明确为TRAIN，不是独立评价。完整题面保留，12个完整答案均已通过独立枚举或推导并与固定数据参考一致。31骑士题使用私有宿主行轮廓穷举核对，参考程序不是模型学习产物，也不进入Teacher／技能卡。
`omni-row-673`的参考为2^1100，十进制332位，超出原256字符最终答案限制；本轮不改评分接口而排除。

## 条件性自然未来面板

固定MATH与Omni-MATH版本、公开词法检索和哈希顺序，最多96条相关候选、24条控制候选。实际一批审阅65＋15＝80条后，按固定顺序取得16＋8＝24题。导出候选120条不等于完整审阅120条。所有本轮检索材料不进入Teacher。
排除历史曝光／封存身份、旧160条候选、旧80题及144条需求审阅记录；检查规范文本、数字屏蔽与近文本改写。不同原题共享操作保留。两道自然题仅因相同机制不会被删除；已知同原题改写或参数派生不能纳入。
以下是24条项目内未曝光自然记录、24个规范文本家族；原竞赛题号和跨语种谱系未全部核定，不能宣称已证实24个独立竞赛原题。无构造题或纯参数测试。完整题面／哈希、源文件／版本／行号、原参考和私有独立依据均已冻结。
相关层按事前工作负载定义，不按待学程序契约筛题；包括容易题及可能不适用于最终技能的边界。控制层是相邻非棋盘组合概率题，不预判尚未生成的程序一定不能合法用于其中间量。

| 分层 | 固定ID |
|---|---|
| related | omni-row-2471 |
| related | math-train-counting_and_probability-39 |
| related | math-train-counting_and_probability-309 |
| related | omni-row-2011 |
| related | omni-row-768 |
| related | math-train-counting_and_probability-371 |
| related | math-train-counting_and_probability-113 |
| related | omni-row-2315 |
| related | omni-row-3114 |
| related | omni-row-800 |
| related | omni-row-2388 |
| related | omni-row-1127 |
| related | omni-row-2113 |
| related | omni-row-1117 |
| related | math-train-counting_and_probability-356 |
| related | omni-row-1448 |
| controls | omni-row-1044 |
| controls | math-train-counting_and_probability-569 |
| controls | math-train-counting_and_probability-184 |
| controls | math-train-counting_and_probability-476 |
| controls | math-train-counting_and_probability-635 |
| controls | omni-row-2679 |
| controls | math-train-counting_and_probability-372 |
| controls | math-train-counting_and_probability-233 |

## 共同接口、资料边界

B是当前实际C5：表达式不同值、旧有限首次命中计算、Hamilton路径、受限质因子分解、2×n单向匹配。R仅追加本轮0至2项合格新程序；不自动加入754、数对、吸收或上一轮三个窄程序。
继承上一轮已验收的Hamilton方向说明和契约返回含义回放。两组普通推理始终允许，完全相同的核对提醒、四轮控制器、调用窗口、输出4096、输入32768、标量最终答案协议。无强制调用、题目标签、宿主参数填写或免费续解。每局独立，B/R顺序逐题交替；供应商无固定seed保证。
Teacher为deepseek-v4-pro，thinking enabled、reasoning_effort high、max_tokens32768、stream false。该上限含推理与最终交付；仅正式content解析，保留完整原始响应、reasoning字段、finish_reason及usage。不存在temperature0的确定性承诺。Actor保持deepseek-flash既有非思考配置。
Teacher只收到已选TRAIN公开题面、现有有界公开轨迹、明确的错误与职责、正确TRAIN参考／数学解释、同职责训练支持、六个冻结训练输入，以及自己的新交付与真实反馈。全部原始轨迹本地归档；不免费调用摘要模型。来源适配器仅映射公开输入与格式转换，不能由宿主完成难点、写入答案或向未来Actor提供。
私有参考代码、未来题面、未来答案及评分实现不进入Teacher或可检索编译材料。Compiler使用已验收的公开验证状态投影，不携带私有executed_code。六参数输入在Teacher前冻结；候选返回不能定义标准答案。必要Host检查为已授权范围内的记录步骤，不追加用户确认，但正式总时钟持续计时。

## 验收与预算

8项零API验收通过：实际请求格式与C5目录、36题加最多两个新条目的最坏输入容量、旧真实接通回执身份、错误排序／空来源停止、私有投影隔离、JSON根因进入最终Teacher wire、推理参数及阶段预算／授权守卫。复用历史3次真实Worker接通证据；本轮新增Worker为0，不重复测试旧算法。最大输入上界30745，低于32768。

| 阶段 | Actor | Teacher | Worker上限 | 宿主评分上限 |
|---|---:|---:|---:|---:|
| 12题当前C5训练 | 48 | 0 | 24 | 12 |
| 至多2项获取，初稿＋修订 | 0 | 4 | 36 | 8 |
| 条件性24题B/R，48局 | 192 | 0 | 96 | 48 |
| 合计 | 240 | 4 | 156 | 68 |

新独立费用上限USD14。全部wire预留口径上界USD13.212108；按供应商输入／输出分类峰值价计算上界约USD4.750049，均不是实际费用预测。历史支出、未知请求和预留原样保留，不继承旧余额。零模型的宿主参考CPU耗时独立记录。
官方价格与模型配置在2026-11-26核对：[定价](https://api-docs.deepseek.com/quick_start/pricing/)、[推理配置](https://api-docs.deepseek.com/guides/thinking_mode/)、[Chat Completion](https://api-docs.deepseek.com/api/create-chat-completion/)。Flash峰值输入0.30、输出1.20美元／百万token；Pro输入1.32、输出3.96。账本对输入采用更保守费率以保留可靠上界。
正式首个授权run建立唯一12小时时钟，准备及等待授权不计入；Host检查、重启均不暂停或重置。绝对截止北京时间2026-11-30 23:59:59。读取120秒、请求总时限600秒、清理10秒沿用原执行器；Actor发送前至少640秒，Teacher至少790秒。SEND_UNKNOWN保存并全局停止，不自动重发、不释放未知预留。连接前失败按原冻结连接策略，未增加隐式HTTP重发。

## 结案指标与解释

所有24题／48局均保留。按相关／控制先分层，再报B/R完整PASS、数学FAIL、UNVERIFIED、基础设施缺失、未启动。配对新增成功、损失成功、双方成功／失败以完整任务为准；缺失影响上下界和完整配对子集同时披露。
逐调用记录真实目录送达、合法交付、范围守卫、模块入口、原始回执、后续请求送达，以及Host独立评估的参数语义、返回正确性、后处理与最终答案。未审查语义不能自动写成正确。合法Worker返回不代替整题成功；未执行不冒充数学错误。
分别报告历史获取／选择、本轮参考准备、当前C5训练、新获取和未来推理执行成本；B/R差只使用本轮完整任务记录，缺失请求不能算效率收益。任务家族未知相关性、小样本和无重复都明确披露，不制造精确总体区间。
本轮检验的是带正确训练参考和执行反馈的固定学习包增量；没有D组，不分离说明与代码的因果贡献。不论增益、零调用、下降或全对，完成固定范围即结案；不换题、不补跑、不增加Teacher，不以取得有利结果为停止条件。

## 执行入口

`python scripts/board_counting_run.py verify`核验冻结身份。
`python scripts/board_counting_run.py run --authorization <本Run新授权文件>`运行至下一Host记录点或完成。训练后按冻结排序写入真实审查与六参数计划，再运行`freeze-jobs`；候选到达后写入表示映射与审查记录，再继续同一run。所有正常阶段不另要一次预算。
