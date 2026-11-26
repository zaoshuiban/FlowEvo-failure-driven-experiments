# 必要接口改动与零模型验收

只新增本Run准备、审阅与观察脚本，未修改任何已有算法或旧执行入口。无新模型、评分器、Worker执行器、通信层、编译器或技能治理框架。正式Actor未启动。

| 文件 | 目的 |
|---|---|
| `scripts/prepare_demand_aligned_diagnostic.py` | 固定旧证据、职责、数据源、检索规则与上限；只导出有界公开题面 |
| `scripts/review_demand_aligned_diagnostic.py` | 144条完整题面的逐项职责判断；保留超出范围的需求；产生空面板和开发曝光清单 |
| `scripts/demand_aligned_observation.py` | 装饰现有FrozenOperationRuntime，保存完整Worker回执；以契约生成quantity说明；分开各调用阶段；严格解析不放宽 |
| `scripts/check_demand_aligned_diagnostic.py` | 重放历史13条格式失败；用固定假模型响应检验原四轮Controller、原调度和真实Docker Worker |
| `scripts/audit_demand_aligned_preparation.py` | 只读绑定真实wire与各阶段回执，产出最终审计；不发模型、不启Worker、不重评分 |

## 共同接口

所有新行为必须显式进入Run局部scope。离开后，旧提示、解析器、反馈字段和限额恢复。沿用已启用的同一短提醒，不再加反思模板。return.quantity逐字来自冻结契约的purpose/output，不读题目、参考或私有标签；value不变。真实完整回执独立保存，过长公开反馈仍按统一有界投影明确省略，不能恢复丢失的输出。

新增记录只观察调用，不从文本提取参数替Actor执行。格式错误按原剩余轮数继续。已有Runtime的锁、call_id一致性和持久重放继续生效，同一调用不会再次进入Worker。不得将FROZEN_CALL_STARTED单独解释为执行：它在预算及容器打开之前写入；新增WORKER_CALL_ENTERED和RAW_WORKER_RECEIPT分别说明真实进入和完整返回。缺少回执明确标INCOMPLETE_RECEIPT，不误写成没执行或成功。

Hamilton源码实际用`adj[v][u]`扩展状态；旧参数说明也明确写过directed extension。新夹具C5目录将purpose/参数说明/output统一为“按所给有向邻接项计数顶点序列；对称矩阵表示无向图，反向序列另计”。源码SHA仍`0a51df5952c2fa81c5e86c04a207d58a0cf99eb20303abff388ee047322074e2`，输入schema、尺寸2..12及Worker限制原样。只在新Run旧夹具权限内调用，不全局激活或扩范围。

## 已完成验收

- 13份历史格式失败（其中5份finish_reason=length）仍全部拒绝；原轮次已消耗、每局仍4轮；未追加请求。
- CP387/R第二轮的Hamilton调用意图保留，解析根因和位置保留；没有恢复、执行那个8顶点对象，也没改原答案。
- Actor自述“tool returned99”不构成真实回执；非法JSON片段、数值守卫拒绝和B中的未注册新函数均未执行。
- 两个旧夹具各4份本地替身响应走实际序列化路径，calls_allowed依次true/true/false/false。B/R的system相同，目录分别5／7项；R中的两项只作注册夹具，不代表已获正式评价资格。
- 真实Worker共3次：3顶点单向链返回1、旧模余参数案例返回14/9、3顶点对称链返回2。返回进入下一轮wire，数学量说明与契约一致。链的排列可直接列举，模余参考复用旧独立检查。未重跑新题或技能参数大测试。
- 每组重放同一call_id，Worker次数未增加；非法n1被守卫拒绝。B调用未注册的新程序返回UNKNOWN_OPERATION。
- 各工具回执包装与最长公开记录检查通过；1536字节反馈仍在原4096字节记录内。gold字段被拒绝；超长输出明确标省略并保留哈希。传输、时间检查和输入输出总额未改。

准备中一次沙箱拒绝发生在docker info之前，原工程记录保留。获本地Docker访问后在独立夹具目录完成上述3次调用；没有未知模型发送或付费重发。计入准备占用4/12，而非隐藏失败尝试。

初版派生阶段记录曾把“提供了目录”直接标为已送达。准备阶段已改为必须传入实际wire，未给wire时为未知；重新从已保存wire派生最终审计，**没有重跑Worker或假模型响应**。初版文件保留，最终以Verified_Call_Stages为准。

自然语言语义适用、Actor自主建模、余下任务求解与最终准确率均未由这些固定替身证明。此处只验收接口与记录。

证据：[最终调用阶段审计](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/demand_aligned_reuse_diagnostic_20261126/preparation/Verified_Call_Stages.json>)；[真实连接检查](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/demand_aligned_reuse_diagnostic_20261126/preparation/Connection_Check.json>)。
