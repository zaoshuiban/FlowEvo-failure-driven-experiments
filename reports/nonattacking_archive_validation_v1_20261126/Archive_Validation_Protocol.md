# 非攻击归档无损解包与开发验证协议

Run：nonattacking_archive_validation_v1_20261126。
角色：POSTHOC_ARCHIVE_NORMALIZATION_AND_DEVELOPMENT_VALIDATION。

本协议仅消费原 nonattacking_delivery_v1_20261126 的两份完整供应商正式响应，按 IMPLEMENT、REVISE 顺序分别验证。原Run、授权、账本、评分、源码和结案保持不变；本次结果不回填原实验。

## 唯一适配

版本 one-level-archived-bundle-wrapper-v1。要求单一choice、finish_reason=stop、完整严格JSON对象、无重复键、唯一顶层delivery_schema且其值为完整候选对象；拒绝冲突、第二层嵌套、缺字段和推理内容补齐。只移除这一层，所有未知字段和值仍保留。原正式content、原子对象、规范化对象、源码与适配器的字节数及SHA分别归档。Python及适配器UTF-8字节必须完全相同，不调整import、签名、注释或换行。

随后重新通过原 strict parser / inspect_candidate。原operations适配单列，不与外层转换混记。结构诊断新版明确BUNDLE_WRAPPER_MISMATCH和/delivery_schema/code→/code；源码长度、语法和契约检查仍由各自检查记录表达。

未来Teacher提示使用 explicit-top-level-delivery-fields-v1，明确候选字段直接处于顶层、delivery_schema只是输入中的格式说明。这里只保存和验收新消息投影，未发送新请求，也不修改旧请求或旧冻结提示函数。

## 原验证内容与门槛

来源omni-row-453，原六案例no_attack_small、orthogonal_neighbors、knight_small、quagga_maximum、quagga_impossible、knight_near_maximum。原始条件、答案及独立参考从原冻结文件复制；不运行新参考、不使用模型自报expected、不增删或替换案例。

每份最多来源1＋原六案例6＋返回置空1＋编译绑定1，共9次；两份合计最多18次。原静态安全、契约和参数限制保持。实际Sandbox5秒；15秒仅为单次账本预留；Docker镜像与隔离后端复用旧身份。新Run采用1小时本地执行安全上限，时钟不重置。

职责审查仅记录程序内是否构造攻击关系并计数；宿主只复制height、width、pieces和leap_lengths原始字段。不提供攻击图、分类或已算答案。目录仍限2048 escaped-wire bytes，并计入实际operation ID及SHA元数据。原链允许安全候选先做来源和六案例诊断；未通过全部准入前置项时，返回依赖和编译保持NOT_EXECUTED，不因诊断许可而准入。

两份都检查。选择规则在执行前固定为：按原生成顺序选第一份通过全部原验证要求的候选。没有合格候选则空选，不按速度、风格或未来成绩换版本。合格产物只进入本Run受限库副本，不全局激活，不自动评价。

## 零模型及保护

Teacher=0，Actor=0，其他模型=0；账本max_calls/max_tokens/max_cost=0。入口没有请求模型或未来评价阶段。原归档和依赖检查器以哈希保护；验收包括一层无损、恶意或不完整结构拒绝、字段位置、无意外模型、候选和六参考隔离、9/18预算及5秒设置。

当前用户任务已明确授权这18次以内本地Worker验证，无需新增付费模型授权。实际执行、超时、异常、错误数值和未执行分别报告；本次不能证明Actor自主复用或跨任务收益。验证结束即结案，不追加Teacher。

## 冻结文件

Input_Manifest.json、Protocol_Declaration.json、archives/attempt_0和attempt_1、原六案例与参考副本、Old_Protected_Identities.json、Zero_Model_Acceptance.json。最终Freeze.json同时锁定运行脚本、适配器、验收脚本与复用校验/Worker源码。Freeze_Receipt.json记录协议SHA。
