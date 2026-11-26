# 吸收概率：唯一补充修订与来源接入结果

**取得1个新合格受限draft。** 新请求获得完整交付，来源返回`20/31`，原定八项参数检查全部通过，返回置空后无法提交有效答案，现有编译保存／库绑定后真实调用通过。原首稿失败的第一跳直接成功、第一跳直接失败两个案例分别正确返回`1`、`0`，其余六例回归保持正确；目录容量也通过。这是针对真实执行反馈取得的纠错证据，不只是契约变动。

条件性来源Actor检查完成4/4局：**B 2/2，R 2/2**。R自主选择并真实调用2/2次，原始参数正确，返回进入下一轮，随后提交20/31；B没有调用，也两次答对。因此没有观察到本来源的准确率增量，不能把调用等同于挽救。全部属于已曝光2363训练来源开发证据，不并入数对新任务成绩，不称为独立迁移。

## 原未知请求与新身份

补充Run `absorption_revision_supplement_20261125`，协议 `dcfc118f02b34d0051890f0e48d62432c99bf5650312e499331b55d86397aa89`。旧`acquire/absorption/teacher/2`没有恢复可信完整正文：归档仍只有2字节部分正文，缺少供应商响应ID或已确认可用的请求级查询来源；没有拿账单推导内容，没有用生成接口查询，没有拼接候选。

用户单独授权后，以新ID`supplement/absorption/replacement/1`发送一次额外修订。实际wire SHA `c80e20658fa0d4d344942b973400032a42ee938509df9a9b522f9a02d0ee9c07`，与原未知请求完全相同，首稿、八项实际检查、允许训练参考和容量反馈没有被换掉。发送前再次核对旧响应仍缺失，提前固定新发送为主结果；不是按候选成绩选择版本。

新响应ID`c50d9d3b-6409-4068-81ee-355634e0fdd3`，HTTP完整正文和清理回执均绑定新请求。约499.10秒内取得完整正文，`finish_reason=stop`。原Run的`SEND_UNKNOWN`、中断结案、两次发送计数及**$0.345811**预留均保留，旧请求没有伪造结算或释放。新响应不回填成旧Run正常完成。

## 改变了什么，验证到哪里

入口仍为`stop_on_dime_probability(step_a, step_b, prob_a_num, prob_a_den, small_coin_period, large_coin_period)`。新源码 SHA `ef5ebc03312137a9409ebd5d3018085ba602db741f1b480a6dcfec53a784d330`；旧首稿 SHA `90aa90136fd91466fcd0ed9f4d035832fc7d94025a6085dfcfdf08f77268ffa5`。保留原模型新交付的Python字节，编译模块逐字节吻合，没有宿主补算法。来源适配器仍只传公开`(3,7,2,3,5,10)`并做字符串转换，没有预先构造状态或藏入答案；两版适配器仅字节格式不同，分别保存身份。

原首稿为全部非终止剩余类解方程，在两个第一跳就终止的例子里，被与实际起点无关的闭合状态拖成奇异系统。新程序加入第一跳终止的直接混合，并从终止状态反向筛选能到达它们的非终止状态，再建立精确有理数方程。状态建模、目标硬币区分和空起点处理均在模型生成的模块内部。

|固定案例|原首稿实际结果|新修订实际返回|独立参考|
|---|---|---|---|
|unbiased|4/5|4/5|4/5|
|reversed_bias|20/31|20/31|20/31|
|strong_bias|60/121|60/121|60/121|
|only_three|0|0|0|
|only_seven|0|0|0|
|first_jump_success|ValueError|1|1|
|first_jump_failure|ValueError|0|0|
|changed_coin_period|3/10|3/10|3/10|

八例全都实际进入现有隔离Worker后端，未删除失败例、缩小支持范围或用异常作为这两例的成功标准。来源`20/31`另行执行通过。来源返回置空时状态为`UNVERIFIED`（无法得到有效完整答案），说明适配器依赖真实返回；它是干预检查，不是候选自然失败。编译后用`unbiased`案例再次调用返回`4/5`，源码SHA一致。

目录实际条目为1651字节，低于原2048字节限制，未修改框架容量。Python、参数及契约校验通过，说明不再阻止接入。程序声明两个正跳长1..1000、概率分子0..1000／分母1..1000且分子不大于分母、两周期2..12且大周期为小周期的严格倍数、初始0为空。这些有限检查支持来源和列出的边界，不证明声明范围内所有输入，也不把它扩展成任意吸收链求解器。

## 来源Actor的实际使用

|重复|B最终答案|R实际调用|R最终答案|配对|
|---|---|---|---|---|
|0|20/31 PASS|公开参数(3,7,2,3,5,10)→20/31|20/31 PASS|双方成功|
|1|20/31 PASS|公开参数(3,7,2,3,5,10)→20/31|20/31 PASS|双方成功|

同一五工具基线、同一deepseek-flash配置、四轮和前两轮工具窗口；执行顺序B/R/R/B，每局独立状态。R没有额外轮数、点名提示或宿主代填参数，新技能只按冻结目录展示。两次都是s0自主交付合法调用，s1立即提交完整返回值，后续维持答案；未观察到遗漏后处理或把局部量当整题答案。

来源已在训练中曝光；R实际目录的`output`字段还包含`20/31`例值，恰为此来源的正确答案。因此真实调用证明链路执行了，随后正确提交不能单独证明独立求解，也不证明Actor可在未来自然题独立建模。B的一次首轮有JSON尾随文本格式错误，消耗原轮次后最终正确，未额外修接口或补轮。没有新增自然题、1216或754补跑。

## 配置、时间和分账

实际Teacher为`deepseek-v4-pro`、`thinking.type=enabled`、`reasoning_effort=high`、生成上限32768，非流式JSON，无temperature确定性承诺。返回模型标识一致，fingerprint `d400d062347a13495558bb956f2a0a0c`。原始推理和最终字段完整归档，仅最终content用于解析；输入15673 tokens，生成21945，其中供应商标记的推理19217，推理已含在生成计量中，不重复相加。

本线实际**1次Teacher＋16次Actor＝17次模型发送**，每个请求都找到完整响应和清理回执，新SEND_UNKNOWN为0。Worker13/19：来源1、固定参数8、返回依赖1、编译1、Actor2；准备0。宿主评分来源及置空共2、Actor4；编译和评分模型0。验证Worker含包装耗时4.5211秒，Actor调用包装耗时0.6589秒、内部执行0.0224秒。

|项目|B|R|R−B|
|---|---:|---:|---:|
|Actor请求|8|8|+0|
|输入tokens|25716|28744|+3028|
|输出tokens|2806|222|-2584|
|总tokens|28522|28966|+444|
|Worker|0|2|+2|
|usage峰时未缓存费用估算USD|0.01108200|0.00888960|-0.00219240|

Teacher usage峰时未缓存估算$0.10759056，本补充全部已知usage估算**$0.12756216**；保守账本占用**$0.480024**，均在新$2上限内。这些不是供应商实际账单；缓存可能使真实费用不同。原未知$0.345811仍在原账本单列，不由新响应冲销，也不与数对$6预算混用。历史获取／版本选择成本保留在旧报告，不能把这次修订费当成从零取得技能的完整成本。

正式计时起点`2026-11-25T09:07:45.002824+00:00`，到末次结算666.3秒，中间宿主核对占用原持续时钟，未重置。每次发送前保留完整请求600秒、清理10秒及必要后处理余量：Teacher共790秒，Actor640秒。17次实际发送均有足够剩余时间，零API验收已覆盖不足时`NOT_SENT_TIME_BUDGET`且不进入网络；未改原120秒读取、600秒请求总限时或隐式重发规则。

## 结案与权限

新程序保存为单来源受限draft，调用权限仅本来源开发Run，未全局激活。本线按一次额外修订封顶结束，不追加第二次Teacher，不将来源B/R全对包装成新任务收益。后续如评估多个产物的自然任务价值，需要另行冻结可信任务、范围权限和预算；本次不自动启动。

驱动原始`Completion.json`中的通用`HOST_REVIEW_PENDING`措辞以及历史核对标记均保留，新派生结案明确全部核对已完成，避免修改执行原件。证据：[补充协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/absorption_revision_supplement_20261125/Absorption_Supplement_Protocol.md)、[旧响应有界核对](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/Unknown_Response_Audit.json)、[完整新交付](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/real_01/jobs/absorption/attempt_0/Full_Provider_Response.json)、[真实验证](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/real_01/jobs/absorption/attempt_0/Validation.json)、[逐请求/调用/分账审计](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/postrun/Actual_Evidence_Audit.json)、[受限产物清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/Qualified_Draft_Manifest.json)、[结案](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/postrun/Closure.json)。
