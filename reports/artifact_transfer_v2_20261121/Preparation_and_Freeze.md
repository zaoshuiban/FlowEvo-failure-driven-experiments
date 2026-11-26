# 准备与冻结完成

**等待本轮新授权；尚无正式 G/R 结果。**

- 实际清单：160 题；已确认独立自然原题 0，谱系未确认的自然控制 40，受控辅助 120。合法自然相关正例 0；未用变体填充自然配额。
- 两个原模块 SHA 保持不变；B 的真实入口、累计首次命中和 m+n 返回已核验。均通过现有编译入口保存为 draft，运行期间不学习。
- 新增 8 项针对性验收、旧版 10 项兼容检查通过。真实 Worker 6 次；新模型／Teacher 0。格式纠正占用 Actor 预算，四锁评分门槛和三态只读汇总已验证。
- 上轮 193 份实际源码已归档；136 份旧材料哈希仍一致。原 24 局、三态成绩、尾部异常和只读恢复均保留，未重评分。
- 协议 SHA：`c05a29f5d41edfd970b161b080110040345c71f3a45bca7a591ad7c27590225e`。只读 verify 已通过；凭据可用性仅作布尔检查，未试发模型请求。

受控题生成分支原先被当成 26 个模板簇；授权前核查发现部分措辞完全共享，已按既定聚类规则合并到 18 簇。仅修正聚类元数据，题面、答案、提示、算法和请求预算未变；旧预授权草案已归档。该修正发生在真实模型请求为 0 时，见 [记录](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/artifact_transfer_v2_20261121/Preauthorization_Clustering_Correction.json)。

当前不能回答 G/R 成功率、两个机制收益、损害、重复一致性或增量成本；这些均等待完整冻结批次。自然相关题证据为空这一限制已经确定，结果不能写作独立自然原题泛化。

[公共任务清单](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/artifact_transfer_v2_20261121/Public_Tasks.json) · [逐题身份与分层](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/artifact_transfer_v2_20261121/Task_Metadata.json) · [只读预检](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/artifact_transfer_v2_20261121/Readonly_Preflight.json) · [预算预览](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/artifact_transfer_v2_20261121/Budget_Preview.json) · [历史与准备成本](/Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/artifact_transfer_v2_20261121/Historical_Cost_Context.json)

执行入口（获新授权后）：

```sh
python scripts/prepare_artifact_transfer_v2.py run --authorization runs/artifact_transfer_v2_20261121/Authorization.json
```

从落盘锁与评分回执重建报告（不会请求模型、Worker 或重评分）：

```sh
python scripts/prepare_artifact_transfer_v2.py report
```
