# 共同接口诊断：锁定结果

状态：INCOMPLETE。这是已曝光开发材料的接口诊断，不是独立泛化评价。

G 完整成功 11/32；R 12/32。配对：{"FAIL/PASS":1,"PASS/PASS":11,"UNVERIFIED/UNVERIFIED":20}。
两组固定四次请求完成局数：G 13，R 12。
Actor 请求：G 52，R 51；Worker：G 0，R 9。
草稿→最终变化：G {"FAIL/FAIL":1,"PASS/PASS":3,"UNVERIFIED/PASS":8,"UNVERIFIED/UNVERIFIED":20}；R {"PASS/PASS":3,"UNVERIFIED/PASS":9,"UNVERIFIED/UNVERIFIED":20}。

|诊断层|题数|G 成功|R 成功|R−G 完成率|
|---|---:|---:|---:|---:|
|answer_self_inconsistency|8|4|4|+0.000|
|controls|8|2|2|+0.000|
|empty_catalog_refusal|8|3|3|+0.000|
|normal_applicability|8|2|3|+0.125|

模型请求数相同仍不等于计算资源或上下文 tokens 相同。两组只有第四轮最终提交被锁定；
草稿评分发生在双方锁定之后，不反馈给求解。宿主不从解释抽取答案。旧成绩未改。

同题旧版两次平均成绩、分机制差异、家族区间、用量和所有调用回执见同名 JSON。
是否仍因空目录拒算、解释与答案是否一致，需要在全批结束后核读原文；自动汇总不冒充语义判断。
单次结案后不按结果改提示或追加重跑。后续优先研究真实任务流中反复出现的计算需求，
这属于投入优先级，不是学习前必须证明迁移的资格门槛。两原程序继续保留，暂不启动 G／G＋F／G＋U。
