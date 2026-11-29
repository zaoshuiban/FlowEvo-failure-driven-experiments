# 非攻击放置分阶段交付：准备完成

冻结协议SHA：`48d9f31650770539f6058108b1ac4d575bfa6eebc934e821bfe25ff1e5df3dfc`。新Run：`nonattacking_delivery_v1_20261126`。审查基准提交35f70efd4c6268d92c9427cb69598bdfb54a5859。

本轮真实Teacher、Actor、Worker均为0；状态为AWAITING_NEW_RUN_AUTHORIZATION。没有复制旧授权、创建正式费用账本或启动2小时时钟。旧两份Completion、账本、候选和权限保护对象核对通过。

| 要回答的问题 | 当前状态 |
| --- | --- |
| 正式方案是否完整交付 | NOT_SENT，未请求 |
| 完整程序是否交付 | NOT_SENT，依赖PLAN |
| 来源及六案例是否通过 | NOT_EXECUTED |
| 原错误职责是否在模块内完成 | NOT_EVALUATED |
| 是否取得新合格draft | 尚无新候选 |
| 修订消除了什么问题 | 未运行修订 |
| 自主调用与未来收益 | 本轮不测量，Actor固定0 |

来源固定453、支持1683和2312，原六案例不变。PLAN为high thinking，IMPLEMENT/REVISE为disabled/none、temperature0；每次max_tokens16384，全部非流式。PLAN正文最多8192UTF8字节，仅解析正式content。最多3次Teacher、18次Worker（每候选9）、确定性编译模型0，执行仍5秒，工具账本预留15秒。

首个实际PLAN请求预览的输入代理上界22613（wire序列化字节加256），后两阶段尚依赖真实正式输出，只保存精确模板、构造函数身份和每次131072上限。运行时仍逐份核对，不把代理字节数称作供应商token，不伪造实际后续请求。

[预算预览](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_delivery_v1_20261126/Budget_Preview.json)按三次最大输入输出计算峰时未缓存上界USD0.71368704、账本保守预留USD1.751778，新硬上限USD2。2小时自首次正式授权run开始，不重置，绝对截止北京时间2026-11-30 23:59:59。Teacher发送前790秒检查、600秒单请求总限、10秒清理沿用既有机制。旧四次Teacher和未知USD0.234777预留另存，不抵扣新费用。

六类零API验收全部通过：TRAIN白名单及精确投影、阶段参数与实际wire一致、正式交付失败处理、预算/未知发送/可信回执重放、原六案例与9/18Worker界限、无意外Actor或评价入口。全部为mock，无网络socket和候选Worker。包含保存完整正文后退出、非有限JSON、完整响应但usage缺失的状态区分。复用旧通信故障注入证据，没有新增付费接通测试。

冻结前最终验收补充断言与首次准备冻结发生近同时写入，已保留preparation/Preliminary_Freeze.json及刷新说明。最终冻结只更新验收测试/结果身份，运行代码、阶段、输入与预算未变；更新前后无授权或正式请求。现已最终verify通过。

[协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/nonattacking_delivery_v1_20261126/Nonattacking_Delivery_Protocol.md)；[输入白名单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_delivery_v1_20261126/Input_Whitelist.json)；[PLAN预览](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_delivery_v1_20261126/Request_Previews/PLAN.json)；[IMPLEMENT模板](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_delivery_v1_20261126/Request_Previews/IMPLEMENT_Template.json)；[REVISE模板](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_delivery_v1_20261126/Request_Previews/REVISE_Template.json)；[验收](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_delivery_v1_20261126/Zero_API_Acceptance.json)；[真实授权状态](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_delivery_v1_20261126/Authorization_Status.json)。

入口：`python scripts/run_nonattacking_delivery.py run --authorization <本Run新授权文件>`。授权核验在正式账本创建前；模板不是授权。本轮未启动任何Actor／未来任务，也不会因取得draft自动评价。
