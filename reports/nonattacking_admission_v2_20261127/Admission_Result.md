# 非攻击程序准入收尾结果

**两份版本均通过新版目录政策下的完整准入要求，按事前顺序采用IMPLEMENT。** 本轮引用原14项数值回执，没有重跑来源或六案例；仅新增4次Worker，完成两份各自的返回置空和编译后真实绑定调用。新增Teacher、Actor及其他模型请求全部0。

准确结论：**既有模型生成的非攻击放置程序，在新版目录资源配置下，完成了来源与开发数值、返回依赖和编译接入验收。** 这是同一职责的两个合格版本、一个选中技能，不是两种新能力，也不是自主复用或跨任务收益证据。

| 项目 | IMPLEMENT | REVISE |
| --- | --- | --- |
| 来源与原六案例 | 引用旧Run的7项PASS；本轮未执行 | 引用旧Run的7项PASS；本轮未执行 |
| 返回置空 | 真实函数返回68；适配器得到None，无法提交正确答案 | 同左 |
| 编译后真实调用 | 原no_attack_small参数，返回15，PASS | 原no_attack_small参数，返回15，PASS |
| 真实目录字节／新上限 | 2145/4096，PASS | 2145/4096，PASS |
| 新增Worker | 2 | 2 |
| 合格状态 | 受限draft | 受限draft |
| 按事前规则选中 | **是** | 否，保留全部证据 |

Run：`nonattacking_admission_v2_20261127`。协议SHA：`5ea4f490cb32bd371d8c98e72834fdbb3c071498262aef7072e8fa3409c6e57f`。新策略只影响本Run；旧2048结果、原始请求、授权、源码和账本不变。

## 统一目录配置与完整请求

Resource_Config.json由新版本CatalogResourcePolicy读取。静态占位ID、真实operation ID、编译目录、受限库/Actor注册以及完整请求预览都从同一配置取得4096；默认仍为2048。没有全仓库替换、删契约前提或丢弃ID/SHA字段。

| 检查层 | 实际观测 | 结果 |
| --- | --- | --- |
| 候选静态占位ID投影 | 两份2198 bytes | 4096下通过；原2048观察仍保留为legacy拒绝 |
| 真实operation ID投影 | 两份2145 bytes | 通过 |
| 编译后实际目录 | 两份2145 bytes | 通过；源码、入口、契约及依赖身份一致 |
| 受限库/Actor注册 | 原权限与bundle检查通过，目录与投影逐值相等 | 未额外执行Actor或Worker |
| 旧来源夹具＋C5＋任一新版本 | 完整四轮输入代理预留28258/32768 | 通过 |
| 同一夹具＋C5＋两版本 | 30404/32768 | 容量检查通过，不是未来评价配置 |

完整输入代理上界沿用序列化UTF-8字节与协议余量计量，不是实际供应商tokens。两组单候选预览包含15968基础上界及12290的三条公开回放预留。总输入32768、输出4096和最多8条目录均未放大。验收专门构造了“8条各自小于4096，但总请求超过32768”的情况，确认仍拒绝；不能认为提高单条上限后最大数量的条目必然装得下。未来任何新题和实际目录都仍须独立做完整输入检查。

## 旧数值证据为何可以引用

原数值Run为`nonattacking_archive_validation_v1_20261126`。两份来源均68/PASS，原六结果依次为15、22、412、1、0、68。分别核对完整候选、源码与适配器字节、入口、契约、参数、冻结expected、独立参考SHA、旧Worker输入/输出、镜像及调用日志身份。14份执行身份使用当前相同镜像和日志实现重新计算一致，原5秒执行限制未变。

现有compile_probe接收已验证parameter rows，不要求数值回执来自当前Run，故未启用最多18次的重放后备。新记录明确为VERIFIED_IN_PRIOR_RUN_NOT_REEXECUTED，保存原路径、SHA和原执行身份；没有复制旧Validation并改qualified，也没有把旧Worker换成新请求ID。

[IMPLEMENT旧证据引用](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/candidates/attempt_0/Reused_Numerical_Evidence.json)；[REVISE旧证据引用](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/candidates/attempt_1/Reused_Numerical_Evidence.json)。

## 返回依赖与编译调用

每份新增消融都实际启动并正常结束（status OK、returncode0）；日志记录指定入口恰好一次started和returned，源码/入口/参数身份一致，无操作error。原函数returned事件仍记录68，实际bundle及事件的ablate_return均为true。适配器输出`{"answer":"None"}`，锁定答案为空，评分为UNVERIFIED。依赖判定来自这条真实置空链，而非仅凭“不PASS”、权限拒绝或基础设施故障。

随后使用原确定性编译链保存源码和卡片，通过真实受限库绑定在原no_attack_small参数上返回15。保存Python字节与旧模型源码完全相同；入口、契约、依赖均核对一致。生成卡片或import本身没有被当成调用成功。原Compiler_Public_Trace中的actual_feedback_revision是复用编译模板的旧标签，新Admission记录明确本轮没有模型修订。

| 版本 | 源码SHA256 |
| --- | --- |
| IMPLEMENT（选中） | `238d1871e7ef4d67cec73b9a705a35906182f414112a0b0d8e8184135b32b196` |
| REVISE | `46dfa9f6fb9e8e635490c5cf36f4deca9388ba0baef7c684c684ce8aad725709` |

两份适配器SHA仍为`f2a8ca0b5df44db5cd4fbe93b6e4d0c51ff18e096294756f961f96843d5018dd`；契约SHA仍为`a53117a9c773c49dbc7052cbc5ec90343002b7fc4d3d385bc24c87cf5e5f06f7`。选择由原生成顺序决定，没有比较速度、代码风格或未来成绩。两份卡片均为draft，仅存在本Run库副本；来源许可限定于本Run训练支持，未全局激活或授予未来评价权限。

[IMPLEMENT返回依赖](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/real_01/jobs/board_job_1/attempt_0/Return_Dependency_Assessment.json)；[IMPLEMENT编译调用](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/real_01/jobs/board_job_1/attempt_0/Compiled_Call.json)；[REVISE返回依赖](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/real_01/jobs/board_job_1/attempt_1/Return_Dependency_Assessment.json)；[REVISE编译调用](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/real_01/jobs/board_job_1/attempt_1/Compiled_Call.json)。

## 资源、保护与结束

新增模型0、供应商费用0；实际新增Worker **4**，原数值重放 **0**。Worker账本耗时1.753秒，逐执行宿主观测合计1.750秒（含执行器开销，不是纯算法CPU时间）。实际Sandbox仍5秒，15秒仅为计账预留。本地执行有资源消耗，未把零模型说成零成本。

六类零模型验收通过；默认2048语义保持，所有新容量层统一，严格依赖检查能排除基础设施假阳性，模型入口关闭，两个候选都检查且按顺序选择。223个旧保护文件及冻结运行身份核对通过。原SEND_UNKNOWN及USD0.234777预留未动。

本程序的获取与接入阶段到此结束。后续可在新独立自然任务协议下验证自主选择、使用及完整任务收益；本轮不自动启动，也不据这些开发验收宣称广泛正确性或迁移增益。

[选中受限draft](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/real_01/Selected_Draft_Manifest.json)；[产物冻结](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/real_01/Artifact_Freeze.json)；[完整机器结果](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/postrun/Admission_Result.json)；[协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/nonattacking_admission_v2_20261127/Admission_Protocol.md)；[代码diff](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/postrun/Implementation.diff)；[零模型验收](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/Zero_Model_Acceptance.json)；[完整性与账本审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_admission_v2_20261127/postrun/Integrity_And_Accounting_Audit.json)。
