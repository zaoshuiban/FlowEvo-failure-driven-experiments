# 共同接口诊断：准备与冻结

已完成 32 题选择、共同四轮接口、运行／评分入口、冻结和离线验收，**尚未发送真实模型请求**。

- G/R 各 32 局，每局固定四次请求；第三轮 draft，第四轮共同最终核对，不根据前面正确性或是否调用工具提前结束。
- 两历史算法、契约和目录未改；旧成绩与 3,921 份旧材料保留。代码在实际最新工作树上扩展，未回退旧 HEAD。
- 6 项针对性检查和 18 项兼容检查通过；2 次原程序 Docker 调用及返回后的续解通过；只读汇总可重复且不把缺失评分当 FAIL。
- 仅固定目录外部调用受限，普通推理始终允许；宿主不抽取解释中的答案，不向模型暴露 gold。
- 新付费范围：256 次 Actor，Teacher 0，64 次正式 Worker，128 次宿主标量检查，最高 $12，在线 1 小时，截止北京时间 2026-11-23 23:59:59。
- 协议 SHA：d1593976fec06792727e41833fee2376cca35cccc74cb1fad191fb8a93692f72。原 $114 授权只绑定旧 c05a… 协议，不能覆盖本轮；新通道要求匹配本 Run 和哈希的授权文件与用户记录。
- 后续投入优先级已写明：关注真实任务流重复需求，属于优先级而非学习前必须证明迁移的资格门槛；两旧程序保留，不启动正式三组比较。

授权后一次性执行：

    python scripts/prepare_common_interface_diagnostic.py run --authorization runs/common_interface_diagnostic_20261122/Authorization.json

[具体协议与 32 题清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/common_interface_diagnostic_20261122/Common_Interface_Diagnostic_Protocol.md) · [验收记录](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/Acceptance.json) · [首请求预览](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/common_interface_diagnostic_20261122/First_Request_Previews.json) · [后续学习优先级](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/reports/common_interface_diagnostic_20261122/Future_Learning_Priority.md)
