# 非攻击放置：分阶段完整交付协议

审查基准为35f70efd4c6268d92c9427cb69598bdfb54a5859。新Run为nonattacking_delivery_v1_20261126，仅处理原board_job_1；不调用原训练、续跑或未来评价入口。当前付费状态以Authorization_Status.json与新授权文件为准，旧授权不复制、不继承余额。

本轮检验分阶段交付能否得到承担原错误步骤的完整程序。A的固定16题形状覆盖核对是独立的事后开发分析；其题目、结果、参数映射和标签均不进入本Run。A的结果不决定本Run是否允许获取。

## 固定训练材料与旧状态

原C5十二题8PASS、4个最终FAIL、48次Actor已结案；来源omni-row-453，支持题1683（PASS）和2312（FAIL）。原非攻击替代请求收到完整HTTP响应，但正式JSON在生成上限处截断，没有进入数学执行。原旧获取与续跑共四次Teacher，其中一次SEND_UNKNOWN及USD0.234777预留保持；本次若用满三次，历史累计七次。

原形状产物、C5、旧成绩及权限不变；旧24题已曝光，不能再称新的独立确认题。原未来B23/24、R21/24，形状程序执行0，不能把两题损失归因于执行了新代码。保护对象为实际依赖的训练输入、两份Completion／账本、既有产物及权限、四份指定报告，逐文件SHA留在Old_Protected_Identities.json；不重新全仓审计。

Input_Whitelist.json逐项列出源路径、SHA及允许投影。Train_Payload.json复用原teacher_messages/teacher_wire_messages的TRAIN材料构造；仅替换原阶段指令，禁止保留原high/32768发送参数。正式训练轨迹使用原有界公开投影，原记录仍完整留在旧Run。

允许材料为原job1公开source、职责条目、六个冻结输入、已允许的正确TRAIN参考和数学说明、C5契约目录、原绑定示例、同职责支持题及真实结果；后续只增加本Run正式PLAN、自身候选和实际验证反馈。六案例的expected保留验证侧，实际反馈后按原规则提供。独立参考代码、旧截断reasoning_content或源码片段、A和未来材料一律不输入。当前尚无候选，不由宿主预写攻击图、分类或计数。

## 唯一分阶段方案

| 阶段 | 模型 | thinking / effort | max_tokens | temperature | 最多 |
| --- | --- | --- | ---: | --- | ---: |
| PLAN | deepseek-v4-pro | enabled / high | 16384 | 不设置 | 1 |
| IMPLEMENT | deepseek-v4-pro | disabled / none | 16384 | 0 | 1 |
| REVISE | deepseek-v4-pro | disabled / none | 16384 | 0 | 1 |

均为Chat Completions非流式严格JSON。它不是原请求的等价重发，也不保证正确、确定性或不截断。PLAN只交付职责、原始参数、内部关系构造、算法概要、六案例表示、复杂度／诚实范围及来源剩余处理。正式JSON上限8192 UTF-8字节，不要求完整Python、适配器或长证明。截断、空content、只有推理、非法JSON、超限均结束为PLAN_DELIVERY_FAILED；不追加规划路线，不进入Worker或库。

IMPLEMENT接受完整正式方案及哈希、同一训练投影、原完整delivery_schema；可以根据训练证据纠正规划，不把方案当成已证明的算法。一次交付完整源码、契约、参数、适配器和使用说明。保留原2048 escaped-wire-byte目录预算及原身份元数据计量。源码安全、契约、绑定和规范化全部沿用既有路径，宿主不删字段、不改算法、不拼片段。

IMPLEMENT先真实验证；合格立即冻结。未合格才发一次REVISE：完整HTTP但正式截断、空content／非法JSON、静态／契约／目录问题、来源与六项实际反馈、未执行原因、返回依赖／编译状态一次汇总。没有完整候选时，这次属于交付修复，不能称数学反馈纠错。最后不合格即结束，不换来源或继续采样。

## 验证与权限

PLAN不占代码attempt。IMPLEMENT对应attempt_0，REVISE对应attempt_1，均绑定独立物理请求ID。代码安全允许时先执行，不新增逐字语义门槛。每个候选最多来源1、固定六案例6、返回置空1、确定性编译真实调用1，共9个Worker；总上限18。

六案例、原独立参考及职责必须不变。Host_Validation_Plan只做原始条件到候选表示的绑定，不能手填攻击图、预先计算分类或计数。合格要求mode=FULL_ERROR，responsibility_inside_module=true，adapter_does_error_step=false，inputs_contain_solved_step=false，representation_only=true；来源、全部六案例、安全／契约／目录、返回依赖和编译身份均通过。缺项和未执行不能计通过。

执行超时5秒，账本每工具预留15秒；Docker无网络、只读文件系统和既有资源约束不变。参考实现不能复制成候选。验证参考只用于Host评分，进入编译与Teacher的是既有公开投影，私有executed_code不进入技能材料。

若需要人工语义／表示核对，入口返回HostValidationReviewRequired，原时钟继续；正常核对不再申请预算授权。取得合格程序只保存受限draft，不激活旧库，不执行Actor，不进入未来评价。

## 网络、费用与新授权

实际发送前生成并归档wire预览，再逐字段核对实际wire。尚依赖PLAN／候选／反馈的后续请求只保存精确模板与容量上界，不能伪造实际请求。原始响应、reasoning字段、正式content、finish_reason、usage、模型及fingerprint分别归档；仅正式content参与方案／候选解析。

新物理ID分别为本Run/board_job_1/plan/1、implement/1、revise/1。复用post_teacher_with_deadline：总限600秒、清理10秒、单调计时、无发送后自动重试。发送前必须剩余至少790秒（含180秒持久化／验证余量）；不足记NOT_SENT_TIME_BUDGET。完整身份绑定回执可重放而不POST；发送未知保留费用并停止。完整响应但交付失败，与SEND_UNKNOWN分开。

模型仅Teacher≤3；Actor、编译、检索、评分模型均0。单次输入代理上界≤131072（序列化wire字节加余量，不是实际供应商tokens），输出≤16384。正式首次授权启动后2小时，人工核对与重启不暂停或重置；准备、等待授权另计。绝对截止北京时间2026-11-30 23:59:59。

2026-11-26核对的[官方价格](https://api-docs.deepseek.com/quick_start/pricing/)：Pro峰时未缓存输入USD1.32、输出USD3.96／百万token；[配置文档](https://api-docs.deepseek.com/guides/thinking_mode/)支持显式开关，推理模式下temperature不提供确定性保证。按全三次输入／输出上限估算约USD0.714；按较高输出费率对输入也预留约USD1.752，均低于本轮新硬上限USD2，均非账单预测。实际PLAN预览和后续容量上界见Budget_Preview.json；实际usage和未知预留分别记录。

旧USD14及未知USD0.234777不抵扣新预算。本任务尚未获得绑定新Run／协议的付费授权时，完成全部离线工作后仅提交一次具体申请；授权校验同时核对新Run、协议SHA、来源、阶段、金额、时限和用户授权记录。

## 结案边界

分开报告方案完整性、程序完整性、来源／六案例、职责覆盖、返回依赖／编译及修订消除的问题。没有任何新Actor或自然未来任务，本轮自主调用和未来整题收益均为未测量。

后续独立确认需另行冻结；曝光索引至少加入旧12训练、旧24未来、建议保守纳入已导出的120候选、既有144审阅及其他历史曝光、本次A表及后续开发材料。相同操作跨不同自然原题仍可构成正常迁移机会，不以宽泛棋盘关键词或B/R成绩筛题。本Run不启动该准备或评价。
