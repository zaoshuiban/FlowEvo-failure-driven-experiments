# 历史学习产物增量评价：实现与冻结

在 `feat/historical-artifact-tools` 分支完成本轮实现，基准为 `52be59638505e4037085a9efe2130aafe8d06133`。10 项针对性验收、5 项旧数学路径回归均通过；另完成 3 次真实隔离 Docker 调用。新增付费模型请求 **0**，Teacher 请求 **0**。第二阶段已冻结，尚未执行模型实验；目前没有新的收益结论。

## 本轮形成的可执行路径

- `acquisition_selectors.py` 分开证据有效性、机会类别和学习动作。库覆盖未知不再等于证据不可信；真实恢复不抹去失败；G＋U 从成败无关的合法共同池抽样。
- `AcquisitionScheduler.import_verified_artifact()` 无需 Teacher，使用实际入口验证回执、原生成响应及源码身份导入。它与原生恢复／教师链共享操作编译和 draft 保存。私有验证只允许身份、状态和回执引用投影进入编译输入。
- `CompileAdmissionResult` 分别记录源码、依赖、契约验证、registry 新增与 draft 权限。去重／shadow 在新获取路径中必须实际重放；整题原有发布政策保持不变。
- `PrimitiveStore` 按已知问题谱系统计独立来源，未知谱系不会借用 trace ID。重复导入幂等，评价不调用支持更新。新归档 draft 的权限绑定 Run、操作、源码、契约、依赖、任务范围和调用上限。
- 新增默认关闭的 `actor_tools_v1`。原 Actor 选择参数化调用，冻结 Worker 返回真实值或错误，同一 Actor 再提交最终答案。最后请求槽禁用工具；格式纠正和续解都计入同一预算。固定两消息模板和公开转录与受限模型通道同步接通，保留 wire 身份、已结算缓存和未知请求不重发规则。

本次导入 `math_p2_all12_20261027_01` 的 GPT-5.4 历史失败学习产物，完整模块 SHA：

`43cda71416fe598643a93400f493c22ad510b0e5232a44d5927cbe2d9ebe43f8`

只暴露已有 `_count_distinct_values(nums, ops)`，计算有序表达式全部括号化后的**不同数值个数**。宿主仅做通用参数分派、类型／范围检查、序列化和记录；源码字节未改，旧 `math_operator(problem)` 的宽泛匹配未升级。这是归档算法的新调用接口，本轮新算法生成数为 **0**。

处理作业 1、导入 1、独立来源 1、Teacher 请求 0；产物仍为 **draft**。原候选有三个来源事件，但其问题谱系相同，不能计成三个独立来源。数学冻结执行已就绪；数学 Teacher 获取仍未就绪。当前薄入口限于顶层位置参数函数、标准库依赖和有界 JSON 参数／结果，不声称支持任意 Python 签名或外部依赖。

## 基线与第二阶段范围

采用 **“共同基础库＋归档产物增量实验”**，不声称恢复了历史学习前的完整能力库。核查 `code_math.runner.run_condition()`：`no_gold` 分支直接进入单独控制路径，不构造普通分支的 `CodeSkillLibrary`，也不执行其 `add()`；该库本身对不同数学 task ID 不做 few-shot 检索。本轮冻结这一未传入 router 的实际入口，基础可调用操作清单为空；没有移除原本通过该入口可调用的正确技能。

|项目|冻结值|
|---|---|
|产物|上述同一源码、同一契约、一个参数化计数入口|
|任务|此前审查已锁定的全部 12 个相关 P3 Design 案例：8 个计数题、4 个其他目标量控制题|
|数据性质|全部已曝光，按历史候选已应用范围选入；与来源共享旧谱系 7，是开发性复用评价，不能作为独立泛化结论|
|G|共同基础库独立副本，空操作目录|
|R|同一基础库独立副本，加冻结归档操作|
|共同控制|同一新 Actor 控制器；无通用 Python 工具；逐题交替 G/R 顺序；每题两组答案都锁定后才评分|
|请求|每组每题最多 3 次，合计最多 72 次 `deepseek-flash`；Teacher 0|
|工具|每题最多 2 次；R 合计最多 24 次 Docker 作业；最后请求槽只接受最终作答|
|费用／时间|新预算上限 $4、1 小时；每请求输入上限 32,768、输出上限 4,096 tokens|
|冻结后行为|不修订、不换候选、不升级库；本题评分不进入下一题；不运行 G/F/U 三组比较|

预算按全部 tokens 使用 $1.20／百万的保守费率预留，72 次请求逐次向上取整约 $3.185064。费率依据 2026-11-21 核对的 [DeepSeek 官方价格页](https://api-docs.deepseek.com/quick_start/pricing/)；$4 是新阶段的上限，不沿用旧额度。本阶段没有创建授权文件或发起付费请求。

主指标：G 失败而 R 成功的局数、G 成功而 R 失败的局数、请求数差；同时保存实际工具调用、错误和执行成本。工具返回成功不等于任务成功，Mock 不计学习成果。

冻结协议 SHA：

`d4e4f6d51806a8a18efa584d208fed99aab80c98aaa1f57c7bc95a2fa31ebef7`

## 验收及运行入口

10 项检查覆盖：恢复证据、基线身份、G＋U 成功抽样、无 Teacher 导入、去重／验证失败、谱系及重复导入、draft 权限、Actor 续解、私有投影、共同预算与未知请求恢复。另通过旧模式的固定求解日程、未知请求拒绝重发、未授权拒绝发送、原 runner 路径、默认关闭操作库 5 项检查。

真实 Docker 的两次公开参数验证和一次 Actor 续解链路调用均通过，三次宿主执行耗时合计约 1.21 秒。Actor 续解边界用了 2 次标为 Mock 的响应，真实函数执行使用原模块。六个被引用的历史输入文件哈希未变；历史源码、计分和报告没有改写。

入口：`scripts/prepare_historical_artifact_increment.py` 的 `prepare`（离线）、`freeze`（冻结）、`verify`（只读检查）、`run --authorization <新授权文件>`（未来真实阶段）。`prepare` 已完成，再次执行只返回已有状态，不重跑 Worker。

针对性验收：`python scripts/tests/test_historical_artifact_increment.py`。

本地交付：

- [代码 diff](../../runs/historical_artifact_increment_20261121/implementation.patch)
- [Baseline Manifest](../../runs/historical_artifact_increment_20261121/Baseline_Manifest.json)
- [产物来源清单](../../runs/historical_artifact_increment_20261121/Artifact_Manifest.json)
- [实际入口验证回执](../../runs/historical_artifact_increment_20261121/entry_validation_ref.json)
- [验收结果](../../runs/historical_artifact_increment_20261121/acceptance.json)
- [第二阶段冻结协议](../../runs/historical_artifact_increment_20261121/Stage2_Freeze.json)
- [任务清单](../../runs/historical_artifact_increment_20261121/Stage2_Public_Tasks.json)
- [首个请求预览](../../runs/historical_artifact_increment_20261121/First_Request_Preview.json)
