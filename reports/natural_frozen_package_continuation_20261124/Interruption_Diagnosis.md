# 中断诊断与原响应核对

原 120 秒设置是 HTTP 连接 socket 的逐次读取超时；外层没有真正的整次请求截止。原栈停在 HTTPResponse.read → chunked body → SSL read。发送至异常约 2979.885 秒，但没有逐块到达时间、原响应头或部分正文，原因未完全确定，不能归因于模型推理。

供应商说明非流式请求可能发送空行保活，流式请求可能发送 SSE 注释。这表明逐次读取超时可能不能限制整次请求；它不是本次 50 分钟原因的直接证据。[官方保活说明](https://api-docs.deepseek.com/quick_start/rate_limit/)

实际路径是 http.client，直连、无环境代理、无 SDK 隐式 POST 重试。3 次上限仅用于发送前连接，旧账本显示目标请求只连接一次、发送一次。没有上层线程池超时后等待线程退出的证据。

一次有界核对覆盖原 request/response journals、原 run 和报告内的 response/raw/tmp/transport/proxy 文件、带本实验名的临时文件以及现有传输日志。找到的完整响应均属于原两局或旧准备夹具，没有第九次响应。没有原供应商响应 ID 或当前可用请求级回查途径，不虚构查询，不从账单推导答案，不等待后续账单。Recovery_Check.json 保留文件哈希与查询限制。

因此选择 C 分支：旧 request 保持 SEND_UNKNOWN 和完整 $0.019779 预留；对应 episode 在续跑目录追加基础设施缺失封存。旧文件全部保全，哈希清单见 Original_Preservation.json。

本次离线修改仅为传输总时限、持久化恢复和统一续跑调度。算法、目录、Actor 的实际载荷、答案协议、评分材料及既有结果不变。
