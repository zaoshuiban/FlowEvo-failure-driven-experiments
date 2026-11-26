# 数对冻结学习包：新任务小面板结果

已完成10题×B/D/R共30局、120次Actor请求，全部答案完整锁定和评分，无未验证、基础设施缺失或未启动单元。R自主调用数对程序6次，6次参数合法、真实执行、独立核对返回正确，并进入后续实际请求；其中4题最终正确，2题组合未完成。

**B 7/10，D 5/10，R 8/10。** R对B新增成功2题、损失成功1题，净+1；R对D新增成功4题、损失1题，净+3。四道控制题R全部正确、零调用，没有观察到R对B的控制题负迁移。D在禁止0和7的控制题失败，未执行任何程序。

自然适用题为0，**自然迁移不可估计**。本面板只有5道受控结构题、1道纯参数题和4道构造边界题，全部保留与来源392的派生谱系。支持受控结构／组合迁移的探索性观察，不代表自然分布总体收益。

## 冻结条件与证据边界

Run `frozen_zero_free_transfer_20261125`，协议 `2f3609345824aadbda2d99e2213a1292ae262b7cf1f86bf219173746ef06df1a`。数对源码 `7b7db5e3f126584398dcb372242258b489a4e9ab882a8037b939ac49c4b53cbf`，说明、契约、范围2..1000000、编译绑定均保持不变。基线为原定当前五工具。D/R收到逐值相同的说明与训练用法，D没有新操作注册或模拟返回，R多一个真实调用入口；额外目录tokens全部计费。三个条件均4轮，前两轮可调用，每局最多2次，无点名、无代填参数、无免费续解。

有限自然筛选查看9107条，排除已知曝光／近族后完整审查22条，未找到该精确操作的适用题，按预定规则结束筛选。构造题与参考在Actor前冻结，参考来自独立枚举和数字集合交叉核验，没有运行候选来生成标准答案。10个结构子家族共享一个已知来源祖先，不能视为10个独立自然题族。

## 全部逐题结果

|任务（类型）|B答案|D答案|R答案|独立参考|
|---|---|---|---|---|
|pair-direct-2025（参数）|1152（PASS）|120（FAIL）|1152（PASS）|1152|
|pair-conditional-137（结构）|47/68（PASS）|57/68（FAIL）|47/68（PASS）|47/68|
|pair-unordered-246（结构）|90（FAIL）|82（PASS）|82（PASS）|82|
|pair-independent-345（结构）|63/29584（FAIL）|263/118336（FAIL）|57/29584（PASS）|57/29584|
|pair-two-stages（结构）|50976（PASS）|2520（FAIL）|20736（FAIL）|50976|
|pair-alternative-totals（结构）|216（FAIL）|504（PASS）|432（FAIL）|504|
|control-three-addends（控制）|225（PASS）|225（PASS）|225（PASS）|225|
|control-octal（控制）|37（PASS）|37（PASS）|37（PASS）|37|
|control-forbid-seven（控制）|40（PASS）|42（FAIL）|40（PASS）|40|
|control-zeros-allowed（控制）|313（PASS）|313（PASS）|313（PASS）|313|

5道结构题：B2/5、D2/5、R3/5；1道参数题：B1/1、D0/1、R1/1；4道控制题：B4/4、D3/4、R4/4。

|比较|双方成功|仅前组成功|仅后组成功|双方失败|净成功差|
|---|---:|---:|---:|---:|---:|
|R−B|6|2|1|1|+1|
|D−B|3|2|4|1|−2|
|R−D|4|4|1|1|+3|

R对B的新增成功是`pair-unordered-246`、`pair-independent-345`，损失成功是`pair-two-stages`。全部冻结题均进入主比较；缺失影响为0，但每条件只有一次样本且共享祖先，不据此给出虚假的精确置信区间或稳定总体效应。

## 调用与整题结果分别核查

|R任务|真实参数→返回|整题衔接证据|
|---|---|---|
|pair-direct-2025|{'total': 2025} → 1152|s0调用total=2025返回1152；后续提交1152。没有额外换算。B也正确，不能计为新增挽救。|
|pair-conditional-137|{'total': 137} → 94|s0自行计成96，s1调用返回94；s2明确写94/136=47/68。真实返回后的公开续解纠正了局部计数，但B最终也正确。|
|pair-unordered-246|{'total': 246} → 165|s0自行得到171并拟答85；s1返回165；s2/s3改答82，与(165-1)/2一致。后续没有解释，不能声称观察到内部推理或代码的单独因果效果。|
|pair-independent-345|{'total': 345} → 228|s0已经自行算得228及57/29584；s1调用返回228，随后维持正确答案。因此这一R对B的成功差不能单独归因于该次计算。|
|pair-two-stages|{'total': 203} → 144|s0明确需要203与507两项计数后相乘，但只剩s1一个调用窗口；实际仅调用203得到144，未取得507的354。最终20736错误，恰等于144平方；平方复用是数值关系观察，不是模型明确说明的原因。|
|pair-alternative-totals|{'total': 309} → 216|s0交付格式错误，s1仅调用309得到216；未取得411的288。最终432错误，恰为216的两倍；不能将此数值关系当作已证实的内部推理。|

D在`pair-unordered-246`与`pair-two-stages`各尝试一次未注册的新函数，均正常拒绝`UNKNOWN_OPERATION`，真实Worker为0；拒绝反馈确实进入续轮。不能把D的尝试算成执行，也不能把这个按设计的不可调用条件称为调度故障。

两道需要两项计数的题均先消耗了s0，只在最后一个调用窗口s1计算第一项，随后整题失败。这是已有四轮／两窗口协议下的组合安排与续解问题，不是本次返回值算错；本轮不增加调用窗口或补跑。独立抽样概率题在调用前已经算对，说明该题的配对增益不能直接归于代码执行。R−D还包含可调用目录、行为及随机响应差异，不能机械解释为纯计算因果效应。

控制题均无真实调用。八进制题R明确指出该工具只处理十进制；其余未说明选择理由时不推测心理。格式问题原样保留：B/D/R中间轮格式拒绝分别为8/7/1次，仍消耗原固定轮数，没有宿主选答案、重试或修改旧成绩。

## 成本与身份

|组别|请求|输入tokens|输出tokens|Worker|Worker内部秒 / 调用总秒|usage费用估算USD|
|---|---:|---:|---:|---:|---:|---:|
|B|40|126991|35616|0|0.0000 / 0.0000|0.080836|
|D|40|149287|27833|0|0.0000 / 0.0000|0.078186|
|R|40|158998|17236|6|0.0640 / 3.8097|0.068383|

R相对B：输入+32007，输出-18380，总tokens+13627，usage费用估算-0.012454美元；相对D：输入+9711，输出-10597，总tokens-886，费用估算-0.009803美元。请求均40次，未减少；成本下降主要来自更短输出，不能只计程序运行时间。

本线完整usage按冻结未缓存峰值价格估算合计$0.227405，不是供应商账单；保守账本仍占用$2.969754，在$6内，未知费用0。正式Worker6次，另有准备4次，总10/64；正式评分30、夹具评分4。正式计时到最后结算491.5秒，所有成本比较均使用完整4轮，未将少发请求当效率收益。

历史两来源Run实际发送19次、完整18次，已知usage费用估算$0.14274816，另保留旧未知$0.345811；数对选中初稿$0.03856908只是其中一笔，不称为从零获取全部技能的成本。本线准备、评价、历史获取及吸收补充分账，均不借用旧余额。

## 结案

数对产物已在条件概率、无序去重等新构造结构中接入，观察到小面板整题净收益和较短输出，但两项组合计算仍有明显衔接失败。保持现有受限产物，不改源码或说明，不追加重复、学习或更难题。自然任务价值仍待单独有可信材料的评价，不能用本面板替代。

协议与清单：[协议](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/frozen_zero_free_transfer_20261125/Zero_Free_Transfer_Protocol.md)、[任务/家族/参考](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/Panel.private.json)。完整证据：[逐题结果与成本](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/postrun/Final_Result.json)、[调用语义核查](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/postrun/Semantic_Call_Review.json)、[120份实际wire与原响应绑定](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/postrun/Execution_Audit.json)、[资源账本](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/postrun/Resource_Accounting.json)、[结案](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/postrun/Closure.json)。
