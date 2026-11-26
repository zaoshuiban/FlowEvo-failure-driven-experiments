# 数对主线与吸收补充：冻结准备结果

当前真实模型请求为 **0**；尚未获得两条新Run的匹配授权，正式时钟均未启动。

| 工作线 | 冻结内容 | 请求上限 | Worker上限 | 新金额上限 |
| --- | --- | ---: | ---: | ---: |
| 数对新任务 | 10题、B/D/R各1次，共30局；5结构题、1参数题、4控制题；自然适用0 | 120 Actor，Teacher0 | 正式60＋准备4＝64，准备已用4 | $6 |
| 吸收补充 | 同一首稿与8项反馈，仅1次额外修订；合格后来源B/R各2次 | 1 Teacher＋条件16 Actor | 19，准备0 | $2 |

两条线各自账本、各自正式运行最多4小时；绝对截止均为北京时间2026-11-30 23:59:59。旧额度不转入。供应商分类计价满额上界分别约$1.769472和$0.53870592；账本保守上界分别$5.308440和$1.356599；授权金额不是费用预测。

主线协议 SHA：`2f3609345824aadbda2d99e2213a1292ae262b7cf1f86bf219173746ef06df1a`。
吸收补充协议 SHA：`dcfc118f02b34d0051890f0e48d62432c99bf5650312e499331b55d86397aa89`。

数对源码 SHA `7b7db5e3f126584398dcb372242258b489a4e9ab882a8037b939ac49c4b53cbf`、说明、契约和绑定未变。D/R实质说明逐值一致；D不注册新操作，R仅新面板draft权限。旧来源假响应接通显示D调用被拒、R调用返回738且进入下一轮、范围守卫生效。原夹具有1次错误的模拟最终格式，已保留并修正假响应；合计4个准备Worker，未改真实协议。

自然筛选先冻结规则，9107条一次扫描后22条全文审查，适用0，已结束。10个受控题共享已曝光数对谓词的已知祖先，不能冒充10个独立自然来源。完整题面与家族在[面板记录](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/Panel.private.json>)；评分依据另在private目录。没有用候选执行结果选择题或产生唯一参考。

旧吸收请求仍只有2字节部分正文，未找到与请求身份匹配的完整响应；没有已确认可用的供应商请求级恢复来源。原SEND_UNKNOWN及$0.345811预留均保留。新的额外发送使用独立ID；若之前找回可信旧响应则不发送，否则新响应为主，晚到旧响应不按优劣替换。

发送前时间检查已通过7项零API验收：Actor至少剩640秒、Teacher至少790秒，否则NOT_SENT_TIME_BUDGET；600秒请求总时限与10秒清理上限不变。Run计时只从授权后首次正式执行开始，不重置原Run计时。

[数对协议](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/frozen_zero_free_transfer_20261125/Zero_Free_Transfer_Protocol.md>) · [吸收补充协议](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/absorption_revision_supplement_20261125/Absorption_Supplement_Protocol.md>) · [未知回执核查](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/Unknown_Response_Audit.json>) · [主线实际请求预览](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/frozen_zero_free_transfer_20261125/Derived_Request_Preview.json>) · [吸收实际请求预览](</Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/absorption_revision_supplement_20261125/Teacher_Request_Preview.json>)。

依据用户第六、九节，这两条新范围须分别有对应授权；历史$5和旧未知费用不能覆盖新协议。授权后按冻结清单连续执行，途中不加题、不改说明、不追加修订。
