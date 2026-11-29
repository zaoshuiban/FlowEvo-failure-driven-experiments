# 非攻击归档程序补验结果

**两份归档都能无损导入，且都通过真实来源和原六案例；共14次Worker，新增模型0。尚未取得合格draft：两份目录均为2145 escaped wire bytes，超过2048上限97 bytes。按原链，返回置空及编译调用均未执行，不能称全部验证通过。**

| 问题 | IMPLEMENT | REVISE |
| --- | --- | --- |
| 单层无损解包 | 通过 | 通过 |
| Python／适配器字节保持 | 是 | 是 |
| 静态安全、入口、契约、来源绑定 | 通过 | 通过 |
| 来源omni-row-453 | PASS，返回68 | PASS，返回68 |
| 原六案例 | 6/6通过 | 6/6通过 |
| 实际Worker | 7 | 7 |
| 实际目录容量 | 2145/2048，不通过 | 2145/2048，不通过 |
| 返回置空／编译调用 | NOT_EXECUTED | NOT_EXECUTED |
| 合格draft／是否选中 | 否／否 | 否／否 |

Run：`nonattacking_archive_validation_v1_20261126`。角色：`POSTHOC_ARCHIVE_NORMALIZATION_AND_DEVELOPMENT_VALIDATION`。协议SHA：`a350763c6ca5690e92c89c83acbe5341ff10828d9ae9b79ddaac201a8b436dbc`。本次是新协议下的归档开发补验，旧Run的拒绝、结案与成绩均保持原样。

## 原始身份与唯一转换

读取两份真实供应商响应，并与原持久完整HTTP正文、请求ID和wire哈希核对。正式content均以stop结束，严格JSON无重复键，顶层恰好delivery_schema；内层字段齐全。仅移除这一层，子对象逐字段等价，未知字段和值完整保留；没有从推理内容抽取程序，没有补import、改签名、算法、契约、注释或换行。原operations均已按入口键控，第二层契约适配记录为ALREADY_KEYED，未发生变换。

| 身份 | IMPLEMENT | REVISE |
| --- | --- | --- |
| 原正式content SHA256 | `3a0d92eccdab886acdbaf689f6518b92f533400ba85b2ce8c404d0371ebf7221` | `b5aadaec49fb08459864c2304626e7e7960b7cf5cb756686c218c616953b42da` |
| 规范化对象SHA256 | `b77c979ec313354ca7c1cd71e69a9a2322be159f86897b5f2877946f898ac2a0` | `affa665ba71d1d91623ef8a00f3fe1e5ee7cab85cebbcb92221c22cd80d1d8e1` |
| 源码SHA256 | `238d1871e7ef4d67cec73b9a705a35906182f414112a0b0d8e8184135b32b196` | `46dfa9f6fb9e8e635490c5cf36f4deca9388ba0baef7c684c684ce8aad725709` |
| 源码UTF-8字节 | `4915` | `4651` |
| 适配器SHA256 | `f2a8ca0b5df44db5cd4fbe93b6e4d0c51ff18e096294756f961f96843d5018dd` | `f2a8ca0b5df44db5cd4fbe93b6e4d0c51ff18e096294756f961f96843d5018dd` |
| 适配器UTF-8字节 | `184` | `184` |

适配规则：one-level-archived-bundle-wrapper-v1，字段路径/delivery_schema。两份源码哈希不同，分别进入独立验证目录和Worker身份，没有合并。归档身份与原源码字节一致，不代表模型自行修复了包装。

## 真实检查结果

| 检查 | 原独立参考 | IMPLEMENT实际返回 | REVISE实际返回 |
| --- | --- | --- | --- |
| source_omni_row_453 | 68 | 68，PASS | 68，PASS |
| no_attack_small | 15 | 15，PASS | 15，PASS |
| orthogonal_neighbors | 22 | 22，PASS | 22，PASS |
| knight_small | 412 | 412，PASS | 412，PASS |
| quagga_maximum | 1 | 1，PASS | 1，PASS |
| quagga_impossible | 0 | 0，PASS | 0，PASS |
| knight_near_maximum | 68 | 68，PASS | 68，PASS |

原Validation中的frozen_case_disposition保留准备阶段清单；下表及新增Actual_Check_Matrix使用parameter_checks.executed/status/output和真实来源回执作为最终状态，没有改写原验证记录。

全部14次执行状态为OK，无超时、异常或已观察到的数值错误。各返回与原冻结参考一致；未采用候选validation_proposals中自报的expected，也未重新计算或更换参考。原始Worker输入、输出、stderr、技能调用事件及身份均保留。[逐项状态与回执映射](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/postrun/Actual_Check_Matrix.json)。

表示绑定只复制height、width、pieces、leap_lengths。源代码内部构造攻击关系、连通分量、独立子集多项式及组合计数；来源适配器只调用一次learned_op(8,8,51,[5,6])并格式化返回。真实调用记录确认入口返回及参数绑定。以上支持原错误指向的完整计算已由程序在这些开发案例中承担，但返回置空消融未执行，不能将其补写为已验证的依赖证据。

## 剩余准入阻断

原静态目录检查拒绝ACTOR_CATALOG_CAP_2048；以真实operation ID、source SHA、contract SHA和原契约投影再次计量，两份均为2145 bytes。契约相同，因此容量问题相同。未删除说明、压缩契约、缩短入口或扩大上限。

复用的validate_delivery在来源、六案例、职责及目录等前置条件全部通过后，才启动返回置空和compile_probe。此次目录未通过，后两项按原顺序保留NOT_EXECUTED，不构成数学失败，也不能算通过。合格数量为0，事前“原生成顺序首份全部通过”规则没有可选对象，未生成Selected_Draft_Manifest、未全局激活或自动加入未来评价。

两份都通过来源与六案例，不能据此认为修订改进了数学正确性；原修订时并未收到数学执行反馈。本次新增证据是**既有模型产物经没有算法改写的交付适配后，通过了原来源及六项开发数值检查，但未通过完整准入流程**。

## 最小代码变更与验收

新增版本化archive_bundle_adapter及只消费归档的run_nonattacking_archive_validation入口。原解析器、静态安全、Worker、评分、编译和容量限制未修改。旧源码文件保持冻结身份。

新版结构反馈明确BUNDLE_WRAPPER_MISMATCH，实际/delivery_schema/code、预期/code、执行NOT_EXECUTED；缺字段、长度超限和语法错误分别诊断，契约问题继续使用原检查器结果。未来提示投影明确候选字段直接位于顶层，delivery_schema只描述格式，禁止再次包装；仅离线生成并验收，未发送请求或更改旧提示档案。

六类零模型验收通过：无损身份，冲突／重复键／双层／缺字段／截断／推理片段拒绝，字段位置和未来提示，候选及原六参考隔离，9次/候选与18次总预算和5秒Sandbox，以及无模型／未来调度与“首份通过仍检查次份”的固定选择。验收使用mock，未额外消耗真实Worker。

[代码diff](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/postrun/Implementation.diff)；[零模型验收](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/Zero_Model_Acceptance.json)；[协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/nonattacking_archive_validation_v1_20261126/Archive_Validation_Protocol.md)；[输入清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/Input_Manifest.json)。

## 资源与保护

新增Teacher、Actor、其他模型均0，模型tokens与供应商费用均0。真实Worker14/18次，计账耗时5.644秒；逐执行宿主观测总耗时5.635秒，含执行器开销，不是纯算法CPU时间。每次实际Sandbox时限5秒，15秒仅作计账预留。本轮没有借用旧付费额度；零模型不等于没有本地执行成本。

最终核对128个旧保护文件及冻结输入／代码身份全部一致。原Run的Completion、授权、账本、请求、响应和旧评分未覆盖；旧未知请求及USD0.234777预留不动。没有新增题目、数学案例或参考计算；未运行1216、754、旧未来题或新评价。本轮正常结案，不追加Teacher或其他Worker检查。

[机器结果](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/postrun/Archive_Validation_Result.json)；[完整性审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/postrun/Integrity_Audit.json)；[初稿完整验证](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/real_01/jobs/board_job_1/attempt_0/Validation.json)；[修订完整验证](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/real_01/jobs/board_job_1/attempt_1/Validation.json)；[本轮账本](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/nonattacking_archive_validation_v1_20261126/real_01/budget.jsonl)。
