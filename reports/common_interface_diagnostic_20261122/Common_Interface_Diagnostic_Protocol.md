# 共同接口诊断：一次冻结协议

状态：**FROZEN_NOT_AUTHORIZED**。正式模型请求 0。
Run：common_interface_diagnostic_20261122。
协议 SHA：d1593976fec06792727e41833fee2376cca35cccc74cb1fad191fb8a93692f72。

本轮只回答：修正共同接口后 G 能否正常推理和提交，R 在受控任务上的优势还保留多少。全部材料已曝光，结果标记 EXPOSED_DEVELOPMENT_COMMON_INTERFACE_DIAGNOSTIC，不作独立自然泛化评价，不启动 G／G＋F／G＋U。

## 样本与对照

32 道不同题，G/R 各运行一次，共 64 局。四个主采样层各 8 题：历史空目录拒算、答案与自身计算不一致、两机制正常适用、控制。实际组成是 28 道受控辅助题及 4 道谱系未确认的自然控制，14 个来源／模板簇；计数相关 8、首次命中相关 14、控制 10。四层是采样用途，现象可以重叠：正常适用指程序契约适用，不保证基线历史上没有接口问题；全清单有 9 题出现过 G 目录拒算。

仅从上一轮 160 题与已落盘诊断中选取。拒算层为 2 计数、4 首次命中、2 自然控制，固定哈希顺序抽取；不一致层为 5 个不可达目标反例及 3 个已有明确自我纠正反例；控制层包括全部 5 个历史损害题、2 个无关调用自然题、1 个末步位置边界题。正常适用层按两机制 × 直接／组合各 2 题，在剩余公开契约相关题中按固定哈希顺序选取。种子 2026112201。旧结果用于开发选例，必须披露选择偏差。

保留原题面字节、原私有标量答案、原家族和题目身份。既不重新生成题目，也不换题凑数。新请求不附带旧回答、旧评分、采样标签或专家参数。

## 仅三项共同接口变化

1. 明确普通推理和计算始终允许。目录只约束外部函数调用，空目录不限制模型自己的计算。
2. 两组都有同样的草稿和最终自查。示例要求先解释、后写检查后的 answer；这只是模型提交约定，宿主不从解释提取或修正数值。
3. 固定四轮及共同预算，不因早期合法草稿提前结束，不免费追加修订。

|请求|G 与 R 共同阶段|可用外部调用|
|---|---|---|
|1|推理、计算、草稿，或请求一个目录操作|R 可选；G 目录为空|
|2|同样的推理／计算机会，接收本局上一轮公开反馈|R 可选；两轮合计至多 2 次|
|3|提交 provisional draft，尚不锁定|两组都不可调用|
|4|核对自己的计算和目标量，保持或修订后提交 final|两组都不可调用|

两组每个正常完成 episode 都发送四次请求，包括不调用工具的 R。只有第四轮合法 final 可以锁定。非法动作、格式错误和工具失败占用该轮；第四轮仍无合法答案则记录交付失败，不提供第五轮，不以草稿替代最终提交。由模型自行检查，没有宿主答案选择或正确性反馈。

明确解释字段不参与数学评分；模型即使在解释中给出正确值但 answer 错误，仍按 answer 评分。标准答案在双方最终锁定之后才被评分阶段解析。除最终答案外，第三轮草稿也在此后作一次独立记录，用于分开报告核对前后的变化，不反馈模型。

## 保持不变的条件

两历史算法原字节、入口、依赖、契约及固定完整目录不变：

- A：_count_distinct_values(nums, ops)，SHA 43cda71416fe598643a93400f493c22ad510b0e5232a44d5927cbe2d9ebe43f8。
- B：solve(parameters)，SHA 5b643f7726199956d140e7cd184a935c304baf14e5c0329f4ec307c63b5684f2，仍返回首次命中概率的 m+n，不能由宿主反推概率。

保持共同空基础操作目录，R 仅增加两项 scoped draft 操作；无通用 Python、联网工具、教师、检索模型或评后库更新。两组沿用 deepseek-flash，thinking disabled，temperature 0，输入硬上限 32,768、输出 4,096 tokens，实际输入按完整 wire 预检。所有目录、转录与返回计入成本。供应商未提供当前通道种子，不承诺完全相同输出。

复用现有 NoGoldMathController、DurableSolver、模型通道、FrozenOperationRuntime、DockerWorker、账本和标量评分。只增加显式诊断模式及必要入口；原 v1/v2 行为仍走原分支。新旧源码差异见 Implementation.patch。旧 160 题 run/report 共 3,921 份材料及旧成绩不改，旧版 199 份实际源码已归档；由于共享模块有向后兼容扩展，历史源码身份依据归档核验，不修改旧 manifest 来伪装源码仍是旧字节。

## 执行、隔离及停止

按冻结任务顺序运行，G/R 顺序交替；每 8 题保存一批，共 4 批。每局独立对话和基础快照，双方最终答案锁定后才评分。R 每题完整展示同一目录，不按标签路由，宿主不生成参数。

新授权绑定本 Run、协议 SHA、官方 api.deepseek.com 目的地、deepseek-flash 和全部限额。授权模板不等于授权；必须有实际用户同意记录。不沿用旧 $114 或其他额度。

已发送但结果未知的请求停止新发送，不自动重发；只允许既有传输规则下可证明未发送的连接重试。源码／数据身份漂移、预算或截止耗尽、不可恢复的状态／私有边界问题均停止并保存证据。完整 wire 超限不通过免费压缩或额外模型绕过。普通数学失败和控制题损害保留在结果内，不据此改变流程。只执行此冻结批次，结束后不调提示、选好结果重跑或追加参数题。

## 预算

|项目|新正式批次上限|
|---|---:|
|题目／完整局数|32／64|
|Actor 请求|256（正常完整批次固定值）|
|Teacher、新算法生成／修订|0|
|历史工具 Worker|64|
|私有标量检查|128：64 final ＋ 64 draft|
|每请求输入／输出|32,768／4,096 tokens|
|并发／运行时长|1／至多 1 小时|
|绝对截止|北京时间 2026-11-23 23:59:59|
|供应商峰时分类价格上界|$3.7748736|
|账本要求的保守预留上界|$11.324672|
|申请的新费用上限|$12|

报价已于 2026-11-22 核对 [DeepSeek 官方价格](https://api-docs.deepseek.com/quick_start/pricing/)；表中分类上界采用峰时未命中输入 $0.30/M、输出 $1.20/M，账本按全部预留 tokens 的 $1.20/M 上取整。两者都不是实际费用预测，实际使用另计缓存与时段，实付仍需账单。

准备已用真实模型 0、持久化 Mock 续解请求 4、真实本地 Worker 2；单元验收另有临时 Mock 调用。准备开销单列。正式 Worker 使用现有镜像，网络关闭、256 MB、单次 5 秒。宿主时间不隐去，也不把零 Teacher 等同于免费。

## 冻结分析

主指标为预算内合法 final 且 PASS。保留全部 32 对，包括 FAIL、UNVERIFIED、缺失、格式失败和系统中断，明确最好／最坏边界。G/R 均成功、仅 R 成功、仅 G 成功、均失败分别报告。

分别报告四个诊断层、两个相关机制、控制、直接／组合；每题一对是统计单位，共享原题／模板按家族聚类 bootstrap（10,000 次，种子 2026112201），小样本区间只描述这个已曝光面板。

主要回答：
- G 是否仍出现以空目录为由拒算；逐条核读原文并附回执，不把关键词匹配自动当事实。
- final 的完整成功率、稿件到 final 的改善／损害，以及提交不一致是否仍出现。
- R 是否调用原模块、参数／返回是否正确、返回是否进入后续同一 Actor 请求；工具正常返回不代替整题正确。
- 固定相同请求轮数后，22 道受控相关题的 G/R 差异，控制题是否付出损害。
- 同一 32 题旧版两次平均与新版一次结果的变化。该前后比较仅为开发诊断，不是随机化的接口因果估计。
- 请求、token、缓存、Worker 内部／宿主时间及费用；相同请求数不表示相同上下文或计算量。

本次仍不能完全分离目录上下文、算法计算与返回语义各自作用。结案后只提出一个下一步判断，不启动正式 G／G＋F／G＋U。

## 固定任务清单

|task_id|主诊断层|机制层|使用类型|
|---|---|---|---|
|omni-row-2060|空目录拒算|control_first_hit|control|
|aux-count-5-03|程序正常适用|count|compositional|
|aux-control-count-0-00|控制|control_count|control|
|aux-first-hit-7-01|答案／自身计算不一致|first_hit|direct|
|aux-first-hit-7-00|答案／自身计算不一致|first_hit|direct|
|aux-first-hit-2-03|空目录拒算|first_hit|compositional|
|omni-row-2336|空目录拒算|control_first_hit|control|
|aux-first-hit-7-04|答案／自身计算不一致|first_hit|direct|
|aux-first-hit-3-03|程序正常适用|first_hit|direct|
|aux-first-hit-7-03|答案／自身计算不一致|first_hit|direct|
|aux-first-hit-5-04|程序正常适用|first_hit|compositional|
|aux-control-other-0-03|控制|control_other|control|
|omni-row-1094|控制|control_first_hit|control|
|aux-first-hit-1-02|程序正常适用|first_hit|direct|
|aux-count-0-01|程序正常适用|count|direct|
|aux-control-count-1-02|控制|control_count|control|
|aux-count-1-03|程序正常适用|count|direct|
|aux-first-hit-7-02|答案／自身计算不一致|first_hit|direct|
|aux-first-hit-0-04|空目录拒算|first_hit|direct|
|aux-first-hit-6-00|程序正常适用|first_hit|compositional|
|aux-first-hit-0-00|答案／自身计算不一致|first_hit|direct|
|aux-control-first-hit-2-01|控制|control_first_hit|control|
|aux-count-5-00|答案／自身计算不一致|count|compositional|
|aux-count-3-02|答案／自身计算不一致|count|compositional|
|aux-first-hit-4-03|空目录拒算|first_hit|direct|
|aux-first-hit-6-01|空目录拒算|first_hit|compositional|
|aux-control-first-hit-3-00|控制|control_first_hit|control|
|omni-row-2038|控制|control_first_hit|control|
|aux-count-3-01|空目录拒算|count|compositional|
|aux-count-4-00|空目录拒算|count|compositional|
|aux-control-other-0-01|控制|control_other|control|
|aux-count-3-00|程序正常适用|count|compositional|

[完整公共题面](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/Public_Tasks.json) · [私有审计侧元数据](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/Task_Metadata.json) · [实际首请求预览](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/First_Request_Previews.json) · [机器协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/Freeze.json) · [预算](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/Budget_Preview.json) · [代码 diff](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/Implementation.patch)
