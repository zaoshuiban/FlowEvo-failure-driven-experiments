# 实施与冻结验收

准备完成，尚未执行正式评价；本轮实验真实模型请求0，旧夹具隔离Worker4。

新增准备/筛选、独立私有参考审阅、旧夹具接通、正式运行、结果分析及5项定向测试。共享Actor/Worker/评分代码和所有算法源码均未改。

37题中13道相关、24道控制；两次B/R共148局。上限592次Actor、296次正式Worker、148次正式评分。准备另已用4/8次Worker、7次夹具评分；新预算USD27、8小时，绝对截止北京时间2026-11-27 23:59:59。

真实L0和3项增量逐项通过身份检查；范围守卫、返回回放、4轮共同答案协议和私有投影均通过。5项定向测试通过。一次宿主验收断言错误已记录，未重发模型或重复Worker。

完整比赛原题谱系核定0；保留来源集合和文本家族、不把自然数据行号当成原题独立性证明。相关计算等级：关键3、辅助3、很简单7。

协议SHA：1fc735902f1eed37453c61447f51464e531864794ff5042535680ae26f8d7c6e

正式启动命令：

    python scripts/prepare_frozen_package_transfer.py run --authorization runs/natural_frozen_package_transfer_20261123/Authorization.json

该文件目前不存在；Authorization_Template.json只是待授权模板，正式入口会拒绝将模板当作授权。

文档：Frozen_Package_Transfer_Protocol.md、Frozen_Task_List.md；冻结身份、账本预算、权限及私有评分位于对应Run目录。

新增脚本：prepare_frozen_package_transfer.py、review_frozen_package_panel.py、check_frozen_package_transfer.py、run_frozen_package_transfer.py、report_frozen_package_transfer.py、tests/test_frozen_package_transfer.py。
