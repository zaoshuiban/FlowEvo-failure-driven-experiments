# 固定学习产物价值验证：准备与冻结

状态：**已冻结，等待本 Run 的正式 Actor 费用授权**。新模型请求为0。尚未取得新的 B/R 成绩，不能判断是否增加成功或降低成本。

采用两项已经合格的既有产物：非攻击放置计数、加权随机和的余数期望。B 完整保留原 C5，R 在同一五工具基线上增加这两项；源码、契约、目录、训练示例不改。Teacher、获取、修订及编译模型均为0。

Run：`fixed_skill_value_20261127`。

协议 SHA：`ef0d8de2fa2b28e03698752d3c1409ce2195b8e7d6171a66f5e411be4aa375cc`。

## 已冻结面板

- 12道受控新任务：8道相关、4道边界。
- 6道组合目标、2道纯参数变化、4道条件变化；10个构造家族、2种机制。
- 自然原题为0，自然迁移指标为 `NOT_ESTIMABLE`。
- B/R 各一次，共24局；四轮协议、前两轮调用窗口、每局最多两次工具调用；先后顺序交替。
- 独立参考来自原始占位子集和随机变量取值穷举及精确分数，不依赖候选输出。所有题目、评分、家族、权限和顺序在真实请求前锁定。

这是一轮**固定学习包的受控条件性价值验证**，不是自然分布总体评价或新的前瞻性失败学习。不设 D 组，因此不能把完整学习包的差异都归因于代码执行。

## 零 API 接通与核验

已用旧453开发夹具完成2次真实 Worker：B调用共同旧工具，R调用冻结非攻击入口。新增入口在B被拒绝；两次真实返回均送入后续请求。八份 Actor 响应为本地固定替身，不创建网络连接、不读取密钥。完成两次 fixture 宿主评分。正式新题没有用于调试接口。

独立审查确认：C5 五卡除本地路径外与原快照逐字段一致，七份源码哈希一致，八相关题在实际契约内，四边界题保留合法辅助用途的可能。十二题的独立参考重算一致；组间权限、完整目录、四轮窗口与共同提示均通过。

目录4096 escaped wire bytes上限对两组一致，完整输入代理上限仍32768；正式任务最坏预览最大29639。Sandbox 实际执行5秒，15秒仅为计账预留。没有修改传输层、算法、旧结案或旧未知费用。

## 请求及费用边界

| 项目 | 上限／已用 |
|---|---:|
| 正式 Actor | 96次，已发送0 |
| Teacher及其他模型 | 0 |
| 正式 Worker | 48次 |
| 准备 Worker | 已用2/2次 |
| Worker总计 | 50次 |
| 正式锁定后宿主评分 | 24次 |
| fixture宿主评分 | 已用2次，单列 |
| 独立费用硬上限 | USD 5 |
| 正式时限 | 4小时 |
| 绝对截止 | 北京时间2026-11-30 23:59:59 |

分类高峰计费预留约USD1.416，现有账本保守预留约USD4.247；两者都不是实际费用预测。按 [DeepSeek 官方价格](https://api-docs.deepseek.com/quick_start/pricing/) 核对的价格及 wire 上限见预算文件。正式请求使用原 deepseek-flash 配置；旧Run余额不继承。每次发送前保留640秒；SEND_UNKNOWN保留预留并停止，不自动重发。

历史成本与本轮分开。非攻击产物沿用原12题训练及未知Teacher记录、三阶段交付、14次归档数值执行、4次准入收尾；余数产物包括初稿和修订而非只算最后一次成功。原训练、共同库和版本选择成本无法完整专属分配时明确列出限制。详见 `Historical_Cost_Record.json`。

## 交付位置和执行入口

所有冻结材料在 `runs/fixed_skill_value_20261127/`：

- `Value_Validation_Protocol.md`：具体协议与结果解释。
- `Artifact_Manifest.json`、`Baseline/`、`Increment/`：完整联合身份。
- `Public_Tasks.json`、`Task_Manifest.json`、`private/Scoring.json`、`Schedule.json`：题目、家族、独立参考、顺序。
- `Acceptance.json`、`Offline_Acceptance_Summary.json`、`preparation/`：真实接通回执及零API验收。
- `Freeze.json`、`Freeze_Receipt.json`、`Budget_Plan.json`：冻结与预算。
- `Authorization_Template.json`：仅为可审查模板，不能作为已授权文件执行。

准备代码为 `scripts/prepare_fixed_skill_value.py`、`scripts/fixed_value_panel.py`、`scripts/run_fixed_skill_value.py`。正式入口：

```sh
python scripts/prepare_fixed_skill_value.py verify
python scripts/run_fixed_skill_value.py run --authorization <本Run真实授权文件>
```

未授权入口与模板授权都已验证拒绝。取得精确匹配本协议的授权后，按一次冻结批次连续执行，不按成绩换题或追加学习。结案报告以全部十二题为分母，分别给出新增/损失成功、边界损害、调用链和完整成本；本准备报告不预判收益。
