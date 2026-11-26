# 首个请求发送前中断与一次恢复补充

原冻结协议不变：0c4e6ad4ff9008c59f20f9057d6105f3c635288b0168d075eb1d1c33b6001f65。新补充SHA：b38cc7fcf6d312009703e7076ac8505e07d229d2a58166038a9e3a4f55712b08。

首次启动在受限执行环境中解析api.deepseek.com失败，3次连接尝试均为gaierror；没有NETWORK_SEND_STARTED，没有响应，没有模型费用，也没有Worker。原请求acquire/digits/teacher/1已标NOT_SENT、retry_allowed=false，执行器已清理。切换到可联网执行环境的只读DNS核对成功，未读取凭据或发送API请求。不是模型生成失败，也不是SEND_UNKNOWN。

冻结账本不允许自动进行第四次连接。准备一次明确授权的补充：仅为这个已证实未发送的逻辑槽，在可联网环境最多再连接1次；完整请求体与SHA不变，仍走既有600秒总时限/10秒清理的发送器。新物理请求ID presend_recovery/digits/teacher/1，在原同一账本另行计账；原NOT_SENT及3次失败记录不修改、不清零。完整原始响应和usage返回后，以显式映射供原逻辑槽重放，再继续原冻结流程。未知发送绝不适用本恢复路径。

不增加来源、模型获取次数、Worker或金额：Teacher总计最多4、Actor条件性32、Worker60、金额仍USD5。原四小时运行时钟不重置，在线截止北京时间2026-11-25 16:01:31；绝对截止仍2026-11-29 23:59:59。若本次连接仍失败或发送后未知，停止，不继续重试。原脚本及冻结材料未修改。

准备完成，缺少补充授权时入口已验证会在读取凭据和发请求前拒绝。当前新模型请求0、Worker0、费用0。[恢复补充](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/presend_recovery/Supplement.json)；[零API预检](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/reasoning_teacher_two_gaps_20261125/presend_recovery/Offline_Preflight.json)；[一次恢复脚本](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/scripts/recover_reasoning_gap_presend.py)。
