# 获取闭环修复与有界修订：实际结果

**本轮已结案：工程闭环完成，新增 2 个通过验证和编译绑定的受限 draft。6 次模型请求，新增 45 次 Worker；连同零 API 阶段共 57 次。未来任务筛选和评价均未启动。**

1. 两个完整归档程序均真实执行。四份完整 JSON 保留独立来源，按完整验证身份去重为两个程序；两份无效 JSON 没有抽取或人工修补源码。
2. 两份准确 JSON 根因确实进入 DeepSeek 请求，并收到模型响应。最终 wire、原始响应、发送与费用回执相互绑定；不是只修了本地日志。
3. 酒店递推错误得到真实执行确认。质因子旧来源仍按守卫记为未执行，不能把静态上限冲突说成旧来源运行失败。吸收概率的索引问题和最后版本的错误初始状态也取得了局部调用证据。
4. 模型修好了质因子的来源参数、范围和工作量声明，修好了酒店递推及两方向组合；吸收概率修好了 JSON 和部分映射结构，但没有完成来源恢复。
5. 最终合格技能为质因子分解和 2×n 网格单向匹配计数，各有一个训练来源。吸收概率不准入，也不继续追加修订。

| 作业 | 两次新增请求的实际结果 | 最终来源与参数检查 | 结论 |
|---|---|---|---|
| 质因子分解，omni-row-709 | 第一次仍是旧版本；第二次把来源 bound 改为 200183，明确整数和试除范围，增加工作量守卫 | 来源 1200974 正确；6/6 参数检查通过，含 2 个预期报错；返回置空后不能作答；编译绑定通过 | 合格受限 draft |
| 酒店分配，omni-row-457 | 第一次仍返回 55；第二次修正递推初值，并由模型适配器将单向返回平方 | 来源 34²=1156 正确；0、1、2、3、8、30 六个宽度全部通过；返回依赖和编译绑定通过 | 合格受限 draft |
| 吸收概率，omni-row-2363 | 两次新 JSON 均完整；第一次来源列表/索引/调用不一致，第二次改为模 10 但仍错误地把初始 0 当作目标 | 每版 6/6 局部检查通过；原适配器两次被调用绑定守卫拒绝。最后按其声明参数直接调用返回 [1,1]，不代表原题 20/31 | 来源建模、调用协议、目录和范围问题未解决，不准入 |

“6/6 局部检查”包含已声明的预期拒绝，不能等同于来源成功。吸收概率的局部函数并非据此判为整体算法错误；它在已测小链上能正确计算，但未形成可用于该来源的完整能力。

## 模型具体改了什么

质因子旧代码在合法小输入上已有正确的分解骨架，本次不是发现了一个全新分解算法。模型第二次修订修正了来源 bound 和错误的目录因子列表，声明 n≤10^32−1、bound≤10^6，并加入迭代上限。真实 Worker 返回六个已独立验证的素因子，模型适配器对返回值求和得到 1200974。超出该输入范围由契约入口拒绝；剩余因子大于 bound 则报错，不承诺任意大整数分解。裸 Python 函数自身未检查 n 最大值，因此保存的能力明确依赖已验证的契约调用入口。

酒店旧程序在 n=2 返回 3、n=8 返回 55；独立边覆盖枚举分别为 2、34。模型将递推初值从 (1,2) 改为 (1,1)，并自行将来源适配器改为 one_direction * one_direction。核心函数仍只返回 2×n 网格的一份完美匹配数，范围为整数 0..30；没有将其包装成任意关系矩阵的分配算法。完整来源另由 16 位客人的目的地单射枚举确认 1156。

吸收概率收到的两个旧解析根因为 JSONDecodeError：Expecting value（行63、列30、偏移8528）和 Expecting property name enclosed in double quotes（行70、列27、偏移9321）。新交付通过解析后获得了真实参数回执；没有因目录过长或说明文字不同而阻止这些诊断。第二次交付修正了列表层级和模10状态，但仍用关键字调用不符合当前绑定，且 start_state=0 同时属于 target_states=[0]。直接按候选声明参数调用得到概率 1，证明它表示“已经在目标”的事件；原题起点没有硬币，独立参考为 20/31。宿主没有改写适配器来救题。目录仍超过 2048 字节，范围说明也没有按实际奇异系统限制收紧。两次额度已用满。

## 执行与准入证据

所有新增源码和来源适配器逐字节来自对应模型响应；宿主只编写守卫、独立参考和验证计划。来源执行前加的是参数绑定检查，未补写题目求解逻辑。本轮沿用原 Worker、完整标量评分、PrimitiveCompiler 和库绑定；编译模型请求为 0。两个合格程序的返回置空试验都使模型原适配器无法提交有效答案，编译后的真实调用也通过。原 Run、原候选、旧评分和结案状态经哈希核验保持不变。

6 次真实请求均使用 deepseek-v4-pro，temperature=0，thinking disabled，输出上限 12288；响应模型名与配置一致，system_fingerprint 为 d400d062347a13495558bb956f2a0a0c。角色名本身不是模型强度证据；本轮未比较其他 Teacher。三份第二次请求都逐字包含其第一份新交付的完整验证反馈，且对应 Worker 结算早于第二次请求预留。没有先发完两次再统一验证。

## 成本与边界

- 输入 68,035、输出 12,585，合计 80,620 tokens；6/6 Teacher，Actor 0，编译模型 0。
- Worker：归档诊断 12，新交付验证 45，合计 57/72。计账调用耗时 23.574 秒（含调用开销，不是纯 CPU 时间）；在线账本跨度 671.5 秒。
- 按冻结[官方峰值未缓存价格](https://api-docs.deepseek.com/quick_start/pricing/)和已返回 usage 计算为 USD 0.13964280；逐请求向上取整的账本费用上界为 USD 0.139646，低于 USD 4 上限。这不是供应商实际账单。
- 所有请求均已结算，无发送未知或待定请求；6 次连接、无重发。剩余执行和费用额度随结案关闭，不转为额外版本或新评价。
- 这是新增 Run 的费用；先前 200 题训练及历史候选获取成本未重新归因，不能把本轮数值称为从零获取能力的完整成本。

**本轮 Teacher 明确看到了允许的训练侧正确参考、反例和恢复步骤，包括三个来源答案。** 私有评分器实现、未来题和 VerifierFeedback.executed_code 没有进入模型或编译材料。共享来源回执中的旧字段 host_reference_visible_to_model=false 只反映回调没有直接投影，不能据此声称本轮隐藏了训练答案；独立 Training_Reference_Disclosure.json 已明确记录实际信息条件，原回执未改。

本轮支持“在真实反馈与允许训练参考下，模型在限定修订内形成了两个可调用的受限程序”。没有无反馈修订对照，不能单独归因于失败信息；也没有证明优于成功经验或 Task-only，更没有未来自然任务收益结果。

## 后续交接

已有两个合格新机制，足以接回自然任务评价准备，无需等待吸收概率。沿用原计划的 B=L0、R=L0+原 Hamilton+新合格产物定义，按两项实际能力给出最多 56 题（每机制最多16道相关题，加24道控制题）、2组×2重复、224局的交接上限。它不是已冻结任务清单，也不是要求凑满配额。酒店只按2×n特例判适用；独立自然题不足就缩减，不能拿一般分配题代替，也不能生成参数题补数。本轮没有筛选新题、建立评价包权限或启动 Actor。新评价需要独立 Run、任务与预算冻结、受限 draft 的评价权限及匹配授权。

必要机器记录：

- [逐交付结果](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_acquisition_loop_repair_20261123/Acquisition_Loop_Repair_Result.json)
- [结案核验](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_acquisition_loop_repair_20261123/Closeout_Audit.json)
- [两个受限技能及身份](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_acquisition_loop_repair_20261123/Qualified_Draft_Manifest.json)
- [后续评价交接](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_acquisition_loop_repair_20261123/Next_Evaluation_Handoff.json)
- [实际训练参考披露](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_acquisition_loop_repair_20261123/Training_Reference_Disclosure.json)
- [冻结协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/natural_acquisition_loop_repair_20261123/Acquisition_Loop_Repair_Protocol.md)

协议 SHA：9b0dc60dae095ff4f095329db48fb3ab53a38168ec6c5ec066839ebcc0036c41
