# 四题开发调用诊断冻结协议

标记 `EXPOSED_DEVELOPMENT_DIAGNOSTIC`；协议 SHA `acf3e1c9af2f15c3dfb230ba12b1bd423f240fb6713d8fd0b93195452e37bcde`。
路径 C 的依据见零调用审查；不是仅因调用为零而启动。当前新增模型 0、Worker 0。

固定顺序（每题两条件，单次重复）：

- 1. math-train-number_theory-49 / A
- 2. math-train-number_theory-49 / B
- 3. math-train-intermediate_algebra-920 / B
- 4. math-train-intermediate_algebra-920 / A
- 5. math-train-number_theory-501 / A
- 6. math-train-number_theory-501 / B
- 7. omni-row-754 / B
- 8. omni-row-754 / A

A 完全沿用原 R 五项技能、四轮协议、前两轮调用窗口；B 只在公开题面后加以下统一指示，替换函数名：

> 本轮用于检查自然题到工具调用的衔接。请使用目录中的 `<函数名>` 完成它能够承担的相关计算，自行根据题目确定参数，再按原协议完成答案。若题目条件不足或无法满足契约，不要猜补条件。

题号 49、501 指定 factorize；920、754 指定 count_perfect_matchings_2xn。无参数、参考中间值、适用性解释或答案进入新增指示。目录保持原文，包含原有训练例子，不能把原有例子误记为本轮新泄漏。
前两轮可调用，每局最多两次；第三轮提交当前答案，第四轮共同核对；模型自行完成参数和后续计算。仅最终轮锁定，配对两局锁定后按原标量规则评分。无强制宿主调用或答案提取。
上限：32 Actor、16 Worker、8 宿主评分、Teacher/学习/修订/编译模型 0；输入 32768、输出 4096，每局独立；金额 USD 1.50，在线 1 小时，截止北京时间 2026-11-25 23:59:59。
供应商峰值分类上界 USD 0.4718592；现有账本全 token 保守预留上界 USD 1.415584。均不是实际成本预测或账单；旧 USD 27 余额不用。
价格依据：[DeepSeek 官方价目页](https://api-docs.deepseek.com/quick_start/pricing/)，2026-11-24 核对；具体模型与响应 fingerprint 运行时保存。
沿用已验证 120 秒读取、600 秒请求总限、10 秒清理，不修改传输。首次未知发送全局停止，保留预留，不重发；只重放可证明对应原请求的完整响应。失败、无调用及拒绝均为结果，不追加试验。
验收：A 四题各四轮归档 wire 重建一致；B 仅增加同一函数名模板；验证真实 client 包装层交接、草稿权限和最大回放容量。正式调度、范围拒绝、返回后续解沿用旧来源夹具四次真实 Worker 证据；本轮不再运行数学测试或模型 smoke。
后续调用审查分别记录选择、题意参数、契约、执行、独立参考、返回送达、使用和最终答案；缺少理由记 UNKNOWN。只有指定函数后成功，不能声称原设置自主使用。全部一次性完成后结案，不改提示直到出现调用。

运行入口：`python scripts/prepare_zero_call_development.py run --authorization /Users/majiatong/lab/FlowEvo与V3全数据集对比资料包/FlowEvo-failure-driven-experiments/runs/natural_zero_call_development_20261124/Authorization.json`。
需要与此 Run/哈希/费用匹配的新显式授权；Authorization_Template.json 本身不构成授权。
