# 未来自然任务评价：准备及冻结完成

已完成新 Run `natural_hamilton_future_eval_20261123` 的实现、独立权限、离线验收、任务及预算冻结。正式模型请求为 **0**，未来题已执行 **0**。状态为 `VERIFIED_AWAITING_MATCHING_AUTHORIZATION`。

协议 SHA：`32d4843663358ec326022a38e5f9998ab46e00a7450783c1cbe5aef7ee3d2e23`。

本轮全量使用原封存 200 题，MATH／Omni-MATH 各 100；每题 B、B＋Hamilton 各一次，共 400 局。两组原 L0、Actor、四轮接口、前两轮最多两次工具调用和评分相同；唯一差别是 B＋Hamilton 多一项原样受限 draft。Actor 自主建图、传参及后续计算，没有专家参数或适用性标签。评价期间不学习、不修订、不更新库。

独立上限：1,600 次 Actor，Teacher 0；800 次运行期 Worker，400 次宿主评分；准备阶段另已执行 2 次 Worker、2 次 fixture 评分。在线最多 8 小时，绝对截止北京时间 2026-11-25 23:59:59，费用上限 **$71**。按本日官方峰时价格的分类计价上界约 $23.593，现有账本保守预留 $70.7792，均非实付预测。详情见 [完整冻结协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_hamilton_future_eval_20261123/Future_Evaluation_Protocol.md)。

## 已完成检查

- 3 项定向验收通过：两库及权限隔离；两组锁定前禁止读取私有评分项；固定 mock Actor 配合真实 Worker 的四轮续解。
- 两次真实 Worker 分别执行旧表达式入口和 Hamilton 入口，均返回 2 并进入后续模型请求结构；8 个模型响应全部为本地固定回放，API 请求及网络连接为 0。模拟账本的 token／金额是回放夹具的测试数值，不是实付或真实模型消耗。
- 全 200 题增强目录下最坏四轮输入代理最大 22,219，低于 32,768；题面、完整目录不截断。
- 原公开任务、元数据、私有评分三份文件逐字节一致，任务顺序不变；2,463 个旧实验／规范化文件受保护，旧保护链及新 `verify` 通过。
- Hamilton 原源码 SHA、原规范化契约 SHA 和 draft 状态未改变。原训练权限未扩大；新评价权限仅绑定新 Run、这 200 个 task ID、固定版本及每局两次调用。
- 首次实际 wire 结构除目录外完全相同。调用图只有既有 Actor 通道，无学习、Teacher、参数提取或摘要模型入口。
- 原 $114 授权及未签署的新授权模板均被当前入口拒绝；没有启动正式账本，等待线上时限尚未开始。

## 已备交付

- [任务身份、完整 ID 清单与数据哈希](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_hamilton_future_eval_20261123/Task_Manifest.json)
- [新技能及验证来源清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_hamilton_future_eval_20261123/Artifact_Manifest.json)
- [首次请求完整 wire 预览](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_hamilton_future_eval_20261123/First_Wire_Previews.json)
- [冻结协议机器记录](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_hamilton_future_eval_20261123/Freeze.json)
- [只读预检回执](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_hamilton_future_eval_20261123/Preflight.json)
- [独立预算](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_hamilton_future_eval_20261123/Budget_Preview.json)

新增代码仅为独立评价入口、结果汇总和定向验收；旧执行源码及旧成绩未改。运行命令：

```text
python scripts/prepare_natural_hamilton_evaluation.py run --authorization <新授权文件>
```

授权后按完整冻结批次执行；结果会分别报告实际调用、参数／返回续解、完整任务配对收益与损失、未验证配对及全部成本。未调用不自动解释为没有自然使用机会。没有实际评价结果前不预报收益。

需要本轮新授权的原因：旧 $114 文件只授权旧 Run 与协议 `7f292306…`，旧实验已经结案；现有通道核验新的 Run ID、完整协议哈希和预算，旧剩余额度不能转入。本轮不绕过校验，也不在正常执行步骤重复请求许可。
