# 准备与冻结结果

已完成零 API 准备；本轮尚未生成程序、未执行未来题，新增真实模型请求为 **0**。下一步只待这一新 Run 的一次预算授权。

Run：`natural_training_demand_transfer_20261125`。协议 SHA：`e7c8dbf19cf0db5c0f65660db4a7ce571d792439845b6be4b08da69be2747398`。

## 训练需求与选中职责

盘点200条已有训练记录，优先核对23条旧FAIL及原始执行依据；18条已有可信数学错误审查，其余保留材料／评分／语义限制。没有重跑训练Actor。历史失败来自当时的两工具L0；本轮B为当前实际五工具C5，未声称C5已再次失败。

| 固定来源 | 原错误 | 程序应承担的工作 | 独立来源参考 |
|---|---|---|---|
| omni-row-1176 | 将未归约余数期望相加，答案359/2超出余数范围 | 从公开权重、均匀范围和模数，计算整个和的精确模余期望 | 63/2 |
| omni-row-1083 | 未执行的枚举声称只有12种 | 同时处理行列和、正数不重复及零可重复，完整计数 | 216 |
| omni-row-1326 | 猜测96个例外，得到624 | 根据集合大小和次数，在程序内枚举／判定并合并准确次数类别 | 714 |

选择由Codex辅助研究者离线完成。每个职责只有一个已确认的同操作失败来源；相邻材料仅作投入排序依据，不等于重复适用证据。现有C5与历史插值程序不能直接承担这三个完整操作。

原排序第4项1069锦标赛计数保留为需求记录，未发送生成。实际共享目录上限为8，因此五工具基线只再纳入最多3项；这一缩减发生在生成前，保留最初四项准备记录和独立容量决议。没有为了凑数量修改通用接口。

历史数对、吸收程序保持原源码、说明及权限，本轮不加入增量包；1216、754和旧20题不重新运行。原SEND_UNKNOWN与USD0.345811预留不查询、不释放、不转入本预算。

## 自然任务与方法边界

锁定Hendrycks MATH train版本及预定hash顺序，数论32题、组合概率32题、中级代数16题。有限候选审阅83条，按既定规则排除3条后冻结80条：一条已曝光模板直接变体、一条答案提取不支持的多解题、一条符号未约定导致非唯一答案。没有构造题填充，没有按新函数参数或未来B/R成绩挑题。

这80条都是自然数据集记录、80个不同文本家族；完整原始竞赛题谱系尚未核定，不能称为80个已证实独立竞赛来源。已知曝光、直接改写及保留池按冻结口径排除；共享计算机制不会仅因此被排除。另有36个事前粗粒度相关性簇用于敏感性分析。

B为固定C5，R为同一C5加本轮首次合格的0..3项。没有合格产物就不执行未来对照；至少一项合格即可按固定全80题运行，不换题。每题两组各一次，共160局；四轮、前两轮最多两次工具调用、相同Actor与最终核对机会。只追加一条共同的条件／返回含义提醒，不由宿主填参数或后处理。无D组，结果解释为整个学习包的增量。

## 接通、验证与资源

六项针对性离线验收通过，另核对缺失结果的统计上下界。旧开发夹具的正式调度路径完成3次真实Worker调用，8条假Actor响应与2次夹具评分；本轮正式模型请求仍为0。Teacher实际wire拦截另有2条假响应，验证JSON根因不会在修订投影中丢失，且不解析或重放推理正文。没有调用供应商或读取密钥。

所有80题在五个旧工具加三个2048字节新目录项、三个最长公开回放记录下均通过容量检查；最大保守输入代理为32375/32768。已有读取／总时限与取消机制保持不变。

| 项目 | 新协议上限 |
|---|---:|
| 推理Teacher：每来源初稿＋至多一次真实反馈修订 | 6 |
| 未来Actor | 640 |
| 全部模型请求 | 646 |
| 新候选验证Worker | 54 |
| 未来正式Worker | 320 |
| 准备Worker | 4（已用3） |
| Worker合计 | 378 |
| 来源／返回依赖评分 | 12 |
| 未来评分 | 160 |
| 准备fixture评分 | 2 |
| 编译／检索／聚类／评分模型 | 0 |

Teacher为deepseek-v4-pro，thinking enabled/high，每次最多32768生成tokens（含推理）；Actor沿用deepseek-flash及4096输出。新供应商分类峰值费用上界约 **USD 11.253842**，既有账本保守预留上界 **USD 32.204522**，申请独立总上限 **USD33**。这些是上限而非实际支出预测；历史训练、获取与选择成本另列，不把原修订小额费用当成从零成本。

正式启动后单一12小时时钟，绝对截止北京时间2026-11-30 23:59:59。准备与等待授权不计入正式时钟；开始后含候选审查时间，不暂停或重置。Actor发送前保留640秒，Teacher790秒；不足记录NOT_SENT_TIME_BUDGET。SEND_UNKNOWN保存并停止，不自动重发。各阶段额度不能转为追加任务或版本。

## 可审查材料

- [需求盘点](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_training_demand_transfer_20261125/Training_Demand_Inventory.md>)
- [完整协议](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_training_demand_transfer_20261125/Natural_Workload_Protocol.md>)
- [实际三来源与排序](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Effective_Learning_Jobs.json>)
- [80题公开清单](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Future_Public_Tasks.json>)；[身份与曝光／家族记录](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Future_Metadata.json>)
- [固定验证计划](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Effective_Validation_Policy.json>)
- [原始训练材料及正确参考权限](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Training_Reference_Disclosure.json>)
- [Teacher实际请求预览](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Teacher_Request_Previews.json>)；[Actor实际请求预览](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Actor_Request_Preview.json>)
- [零API验收](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Offline_Checks.json>)；[真实接通回执](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Acceptance.json>)
- [独立预算](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Budget_Preview.json>)；[历史成本引用](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Historical_Cost_References.json>)
- [冻结文件](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Freeze.json>)；[最终预检](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Final_Preflight_Receipt.json>)
- [待授权具体范围](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_training_demand_transfer_20261125/Authorization_Template.json>)

本轮尚无技能获取或迁移结果。任务第9节要求新增付费部分单独授权；旧已结案余额不覆盖本Run。授权后使用现有run入口连续执行每份交付的真实验证、必要修订、联合包冻结及条件性未来评价，无来源Actor重复。
