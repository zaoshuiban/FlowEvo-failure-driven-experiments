"""Read-only outcome extraction and preparation documents for this run."""
from collections import Counter
from pathlib import Path
import json
import random
import prepare_training_demand_transfer as p
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable,require_lock
from failure_evo.pilot_runtime import write_json
from failure_evo.run_health import trusted_usage

def inventory():
    events=p.read(p.ORIGINAL/'real_01/Training_Source_Events.json')
    old=p.read(p.RUN/'Previous_Training_Qualification.json')
    decisions={
      'math-train-counting_and_probability-392':('历史合格，未纳入','无零数对已有完整实现；本池只确认同一来源，其他数字条件不等价。'),
      'omni-row-2363':('历史合格，未纳入','周期跳跃概率已有完整实现；两分领先比赛不是该入口的直接适用例。'),
      'omni-row-2536':('当前C5可复用','Hamilton计算已验证；建图仍由Actor负责。'),
      'omni-row-709':('当前C5可复用','有界分解已通过来源；必须走已验证契约入口。'),
      'omni-row-457':('当前C5部分覆盖','单向匹配数可调用；两方向组合仍需理解，不把局部34视为整题1156。'),
      'omni-row-1069':('排名4，未生成','完整胜场约束计数；五工具基线加四项超过现有八工具上限，生成前缩为前三项。'),
      'omni-row-1248':('未选','2012车配置与最终并列选择，参考可审计但压缩状态/递推职责较复杂；本轮有限排序不纳入。'),
      'omni-row-2325':('未选，计算负担低','主要是均匀性与首个插入方向的概念处理；正确后仅1/7!。'),
      'omni-row-1968':('未选，证明负担','有限枚举能给下界，完整最长区间仍需覆盖无界进位结构的上界证明。'),
      'math-train-number_theory-30':('未选，范围很小','五个约数的环邻接；C5分解仅辅助，Hamilton计数不直接返回邻数；完整操作未覆盖。'),
      'omni-row-2418':('未选','首位区间重叠计数可参数化，但训练相邻操作不足且需无限整数区间论证。'),
      'omni-row-941':('未选','立方体标签差约束可枚举，单一几何编码；未发现相邻同操作，比前三项优先级低。'),
      'omni-row-1496':('未选，概念为主','投影事件与角概率关系；计算本身是3个期望相加，不宜提取简单乘法掩盖原错误。'),
      'math-train-counting_and_probability-650':('未选，概念为主','握手需双方同意；没有明显需要程序承担的大计算。'),
      'omni-row-2481':('未选','素数像与阶乘赋值类别证明；当前分解只承担辅助手段，不能冒充完整计数能力。')}
    selected={tid:job for job,tid in p.SOURCES.items()}
    rows=[]
    for r in old['rows']:
        tid=r['task_id']
        if tid in selected:decision,reason='选中新增',p.ERRORS[selected[tid]]+' '+p.RESPONSIBILITIES[selected[tid]]
        elif tid in decisions:decision,reason=decisions[tid]
        else:decision,reason='排除：'+r['eligibility'],r['reason']
        rows.append(dict(task_id=tid,old_verdict=r['old_final_verdict'],source_eligibility=r['eligibility'],
            actual_failure_baseline='ORIGINAL_TWO_TOOL_L0',current_C5_not_retested=True,decision=decision,reason=reason,
            source_receipt=str(p.ORIGINAL/'real_01/episodes/B'/tid/'B/score.json')))
    adjacent={
      'modular_sum':[
        dict(task_id='omni-row-1184',relation='随机乘积末位概率；不是加权和，不能直接算作同一操作。'),
        dict(task_id='math-train-number_theory-131',relation='确定性模9求和；可能退化为单点分布，但计算很简单，不算强增益机会。')],
      'integer_grid':[
        dict(task_id='omni-row-2853',relation='网格行列与对角线模5限制，重复值规则不同；仅邻近需求，不声称当前职责可直接覆盖。'),
        dict(task_id='omni-row-457',relation='网格房间双射并非整数行列和填充；已有局部匹配程序不替代本职责。')],
      'polynomial_permutations':[
        dict(task_id='math-train-intermediate_algebra-930',relation='有限差分求首项系数；相同数学构件，不是置换多项式完整计数。'),
        dict(task_id='omni-row-1989',relation='给定值插值；不是枚举所有置换及其次数。')]}
    immutable(p.RUN/'Training_Demand_Table.json',dict(pool_count=200,verdict_counts=dict(Counter(e['final_math_verdict'] for e in events)),
        credible_error_count=18,rows=rows,adjacent_training_demands=adjacent,
        exact_same_operation_recurrence='Only one confirmed source per selected duty. Adjacent concepts are not counted as direct repeats.',
        selected_three_before_generation=True,selection_is_host_assisted=True))
    immutable(p.RUN/'Existing_Capability_Lookup.json',dict(current_five_catalog=p.catalog(p.base()),
        lookup='Read currentC5 and qualified artifact manifests; bounded keyword lookup of other archived manifests.',
        no_current_five_entry_computes_selected_complete_responsibilities=True,
        historical_related=[dict(ref='runs/flowevo_v4_20261028/artifact_manifest.json',entries=[6,7,8],
            role='T/F/FC identities retained; known point interpolation/scaling operators, not permutation-degree counting. No claim of full current capability from shared word interpolation.')],
        no_historical_baseline_redefinition=True,no_task_only_artifact_relabeling=True))
    header=['# 训练需求盘点与来源选择','',
      '盘点上限及实际数量均为200条旧训练轨迹；未重新求解。23条旧FAIL中18条已有可信数学审查，3条材料不足、1条评分不匹配、1条语义未确定；另3条UNVERIFIED仅记交付线索。旧评分不改。',
      '','按完整错误职责、公开输入、独立有限参考与计算负担作定性排序，再用训练相邻需求作投入参考。选题由Codex辅助研究者离线完成，不是在线Agent自主选择。',
      '','前三项固定为1176模余期望、1083整数网格计数、1326置换多项式次数计数。排名4的1069仅保留需求：实际入口最多8工具，C5最多加3项。这个缩减发生于新生成之前，原四候选准备记录保留。',
      '','三个职责各只有1个确认的同操作失败来源；相邻材料并不能证明未来适用频率。允许尝试，但不声称需求已广泛重复。数对与吸收历史产物、旧20题和未知预留保持不变，本轮不纳入增量包。',
      '','| 来源 | 处置 | 真实错误／仍需承担的工作 |','|---|---|---|']
    header += [f"| {r['task_id']} | {r['decision']} | {r['reason']} |" for r in rows]
    header += ['', '历史失败来自两工具L0；本轮B是实际五工具C5。没有把后取得的Hamilton、分解或匹配程序追溯加回历史L0，也没有宣称C5已经对这些来源再次失败。',
               '', '新程序固定来源＋6项参数＋返回依赖＋原SHA编译调用；每个最多初稿及一次修订，不安排来源Actor重复。数学参考及边界在生成前锁定。完整原始Actor响应与请求绑定见sources目录。']
    (p.OUT/'Training_Demand_Inventory.md').write_text('\n'.join(header)+'\n')

def dependence_clusters():
    # Coarse conservative sensitivity groups, NOT asserted common contest origins.
    mapping={
      'nt_gcd':('number_theory',[164,406,394,789]),
      'nt_divisors':('number_theory',[201,97,811,128,207,779]),
      'nt_modular':('number_theory',[303,816,693,729,520,202,676,273,320]),
      'nt_digits':('number_theory',[690,650,569,454,610,645]),
      'nt_factorial':('number_theory',[570,300]),
      'cp_subsets':('counting_and_probability',[552,298,571,586,248,240,464]),
      'cp_complement':('counting_and_probability',[192,187]),
      'cp_digits':('counting_and_probability',[723,641,466]),
      'cp_binomial':('counting_and_probability',[156,734,175]),
      'cp_conditional_draws':('counting_and_probability',[591,615,581,316]),
      'cp_elementary_expectation':('counting_and_probability',[118,124,618]),
      'ia_quadratic_extrema':('intermediate_algebra',[1055,1241,19,1284]),
      'ia_polynomial_identity':('intermediate_algebra',[1120,1257,1078]),
      'ia_integer_factor_extrema':('intermediate_algebra',[869,91])}
    tags={f'math-train-{s}-{i}':k for k,(s,ids) in mapping.items() for i in ids}
    rows=[dict(task_id=t['task_id'],known_text_family=t['family_id'],dependence_cluster=tags.get(t['task_id'],t['task_id']))
          for t in p.read(p.RUN/'Future_Metadata.json')]
    immutable(p.RUN/'Dependence_Clusters.json',dict(rows=rows,clusters=len({x['dependence_cluster'] for x in rows}),
        rule='Pre-outcome coarse mathematical-template sensitivity clusters; not original contest lineage proof. Shared mechanisms retained as legitimate transfer opportunities.',
        main_denominator='80tasks,160episodes; never tool calls as samples',
        uncertainty='Report paired full-task counts/missing bounds and exact discordance descriptively. Also1000 cluster bootstrap replicates, seed20261125, if sufficient nonempty clusters; mark dependence/lineage uncertainty. No stability claim from a narrow sample.'))

def write_protocol(b):
    inventory();dependence_clusters()
    (p.OUT/'Natural_Workload_Protocol.md').write_text(f'''# 训练需求选择后的自然工作负载评价协议

Run：{p.RUN.name}。状态：零API准备，尚未取得本轮付费授权。原数对／吸收20题结案、源码、契约、受限权限与旧SEND_UNKNOWN预留均保持原样；1216、754不重开。

## 研究对象与来源

对原200条训练轨迹做离线盘点。来源排序和职责选择由Codex辅助完成，非在线Agent自主选题。历史失败发生时Actor实际拥有两工具L0；本轮评价B使用上一轮真实五工具C5。不得混同。

固定三个新增作业：omni-row-1176（加权独立均匀整数和的模余期望，旧359/2，独立63/2）、omni-row-1083（行列和及非零不重复约束的整数网格完整计数，旧12，独立216）、omni-row-1326（置换插值多项式的精确次数计数，旧624，独立714）。各自只有一个确认的同操作来源；相邻需求另列，不能当成直接复用证据。

初始需求排序还列出1069锦标赛计数。预检定位现有目录上限8，五工具只能加3项，因此生成前取前三项；保留四候选初始准备和容量决议，不改通用接口、不临时换来源。原数对与吸收产物不纳入此次增量；仍是有效历史产物。其他已有程序与新职责的差别见需求表。

Teacher使用deepseek-v4-pro，真实wire启用thinking.type=enabled、reasoning_effort=high、max_tokens32768、stream=false、JSON对象；不发送无效temperature或宣称确定性。输入上限131072，生成上限同时覆盖推理和最终内容。完整原始响应、reasoning/content/finish_reason/usage分别留存，仅最终content严格解析，不拼接截断交付。依据[官方推理说明](https://api-docs.deepseek.com/guides/thinking_mode/)和[官方价格](https://api-docs.deepseek.com/quick_start/pricing/)，价格核对日2026-11-25。

每来源初稿1＋必要时真实验证反馈修订1。给定完整训练题、真实失败、正确训练参考与数学说明、C5目录及合法调用示例；不给未来题、答案或评分实现。各作业隔离新代码与反馈。核心算法、入口及适配器由模型完整输出。来源适配器只映射原始公开输入、一次位置调用和格式转换，不能代做原错误的分类、范围或全局约束。

每份安全交付先执行来源，再按固定六个原始参数案例建立可审计绑定；原始六项不删、不按结果缩小承诺。区分解析、未执行、契约拒绝、真实算错、职责不足、编译问题。通过后做返回置空及原SHA编译绑定。每交付最多9Worker、每来源最多18，总验证54。检查内容与预期见Effective_Validation_Policy.json。没有合格产物即结束，无空技能包未来实验；有至少一个则所有合格首次版本共同冻结。无来源B/R重复。

## 自然工作负载与公平接口

在生成前固定来源为Hendrycks MATH train锁定版本（commit21a5633…）：数论32、组合概率32、中级代数16。预定hash顺序、每层审阅上限64/64/32、不重新分配配额；不按函数参数、B失败或R成功选题。实际审阅83条，排除3条后冻结80条，均为自然数据记录，0构造填充。排除一条已曝光数字多重集模板变体、一条多答案被旧提取器仅取最后标量、一条因子符号导致答案不唯一。评分器不为它们修改。

已知曝光／保留ID、精确文本、数值掩码改写和具体同源证据排除；相同数学机制本身保留。80条有不同文本家族，但完整原始竞赛题谱系未恢复，不宣称已确认80个独立竞赛来源。自然题、来源与独立核对位于Future_Metadata及私有Host_Reviews；未来材料未进入Teacher字段白名单。

B是冻结C5；R是C5＋本轮0..3合格draft，评价权限仅限本Run80题。共同旧工具完整保留。正式R展示原契约（用途、输入、输出及限制），模型usage_guide完整归档但不另注入额外示例；来源适配器不供Actor调用。估计整个程序及目录包的增量，无D组，不把差异全归给执行代码。

实际共享入口是math_delivery_refinement.delivery_scope内的math_bounded_protocol.SYSTEM。本Run独立作用域仅追加一句共同提醒：调用前核对条件与工具假设；返回后确认量的含义并完成剩余目标。B/R完全相同，不添字段或逐题规则，不改变原提示文件。原四轮、前两轮工具窗口、最多两次工具、4096输出、32768输入及标量最终答案协议不变。目录原每项2048字节限制不变，最多8项。预检用旧吸收来源的固定假响应验证注册隔离和返回续解，模型0、真实Worker3；不重跑旧20题模型评价。

每题B/R各一次，160局，组别先后交替，按预定hash题序。每局独立库副本；原Actor deepseek-flash配置不变，无种子字段，不保证随机重现。禁止强制调用、提示函数名、代填参数或后处理、免费续解、中途变更库／任务／说明／评分。学习结束生成Package_Freeze，绑定根协议、全部合格源码／契约／依赖／编译身份和实际完整请求容量；验证后才开放未来执行。

## 评分、成本与停止

每题两组最终答案分别锁定后，现有exact-scalar评分；数学FAIL、UNVERIFIED、基础设施缺失、未启动分开。主分母80任务及160计划局全部保留。报告双方成功、仅R、仅B、双方失败、缺失影响上下界；完整成本配对子集单列。按三学科层统计；任务为配对单元，另按事前粗粒度相关性簇做敏感性分析，不把重复机制或调用当独立样本。

逐调用保留目录送达、真实选择、参数／守卫、执行、原始返回、后续wire、整题结果和语义审查。独立区分计算错、不适用、后处理错、无调用推理错、交付／基础设施问题。控制用途不是本次抽样分层，不能根据表现删除题；合法子问题调用不自动是误用。无调用原因未说明则未知。

新增上限Teacher6、Actor{b['actor_requests']}、全部模型{b['max_model_requests']}；验证Worker54、正式{b['formal_worker_cap']}、准备4（已用3）、合计{b['total_worker_cap']}；来源／置空宿主评分12、未来160、准备2。编译／模型评分／模型检索／模型聚类0。额度各阶段不可挪用，无额外重复。费用分类峰值上界USD{b['supplier_classified_peak_upper_usd']:.6f}；既有账本统一保守预留上界USD{b['ledger_reservation_upper_microusd']/1e6:.6f}；新授权上限USD{b['max_cost_microusd']/1e6:.0f}，均不是实际支出预测。

正式单一时钟最长12小时，绝对截止北京时间2026-11-30 23:59:59。准备与等授权单列，正式后含离线候选审查时间且不暂停／重置。保留120秒读取、600秒请求总限、10秒清理；发送前Actor保留640秒、Teacher790秒。不足记NOT_SENT_TIME_BUDGET，未知发送保存并全局停止，不重发、不释放预留。闭合旧Run余额不继承。匹配Run和根协议的用户授权是唯一新付费入口；条件性Package_Freeze不引入新来源／题目／额度。

历史训练与C5选择／获取成本按可追溯报告引用单列，无法归属的部分明确未知；当前所有初稿、失败和修订都计账，不只报成功版本。剩余获取失败不换题；有收益、无收益、下降或零调用都正常结案，不追加Teacher／重复／参数变体。不声称失败选题优于其他策略，也不声称完整原生FlowEvo持续学习。
''')

def paired_summary(pairs,clusters):
    """Whole frozen denominator; missing answers are not assigned mathematical FAIL."""
    n=len(pairs);counts=dict(Counter(x['outcome'] for x in pairs))
    lower=sum(x['difference_bounds'][0] for x in pairs)
    upper=sum(x['difference_bounds'][1] for x in pairs)
    result=dict(tasks=n,paired=counts,net_success_bounds=[lower,upper],
        rate_difference_bounds=[lower/n,upper/n] if n else None,
        complete_pairs=sum(x['outcome']!='UNVERIFIED_OR_MISSING' for x in pairs),
        cluster_uncertainty=dict(status='NOT_ESTIMABLE_INCOMPLETE_OR_FEWER_THAN_10_CLUSTERS',
            original_contest_lineage_not_established=True))
    grouped={}
    for row in pairs:grouped.setdefault(clusters[row['task_id']],[]).append(row)
    if n and result['complete_pairs']==n and len(grouped)>=10:
        rng=random.Random(20261125);keys=sorted(grouped);values=[]
        for _ in range(1000):
            sample=[row for key in rng.choices(keys,k=len(keys)) for row in grouped[key]]
            values.append(sum(x['difference_bounds'][0] for x in sample)/len(sample))
        values.sort()
        result['cluster_uncertainty']=dict(status='DESCRIPTIVE_CLUSTER_BOOTSTRAP',clusters=len(keys),
            replicates=1000,seed=20261125,percentile_95=[values[24],values[974]],
            original_contest_lineage_not_established=True,
            limitation='Conditional on frozen workload and coarse clusters; not a guarantee of population effects. A degenerate interval with no discordances is not proof of equivalence.')
    return result

def snapshot(plan):
    from training_demand_run import folder,account
    schedule=p.read(p.RUN/'Schedule.json');meta={t['task_id']:t for t in p.read(p.RUN/'Future_Metadata.json')};records=[]
    for item in schedule:
        f=folder(item);row=dict(item,subject=meta[item['task_id']]['subject'],family_id=meta[item['task_id']]['family_id'],
                              status='NOT_STARTED',answer=None,calls=[])
        req=p.c.rows(f/'requests.jsonl') if (f/'requests.jsonl').exists() else []
        if req:row['status']='INFRASTRUCTURE_MISSING'
        if (f/'Locked.json').exists():
            lock=p.read(f/'Locked.json');require_lock(lock,f/'controller.jsonl');row.update(status='UNVERIFIED',answer=lock['final_answer'])
            if (f/'score.json').exists():row['status']=p.read(f/'score.json')['math_verdict']
        if (f/'tools.jsonl').exists():row['calls']=p.c.rows(f/'tools.jsonl')
        raw=[x['payload']['response'] for x in req if x['kind']=='RAW_RESPONSE'];usages=[trusted_usage(x) for x in raw];known=[u for u in usages if u]
        row['usage']=dict(complete_responses=len(raw),known_responses=len(known),input_tokens=sum(u['input_tokens'] for u in known),
            output_tokens=sum(u['output_tokens'] for u in known),unknown_usage_responses=len(raw)-len(known))
        row['usage']['peak_uncached_usd']=(row['usage']['input_tokens']*.3+row['usage']['output_tokens']*1.2)/1e6
        row['request_ref']=str(f/'requests.jsonl');row['call_semantics']='HOST_REVIEW_REQUIRED' if row['calls'] else 'NO_DISPATCH_RECORDED'
        records.append(row)
    pairs=[]
    def interval(status):return (1,1) if status=='PASS' else (0,0) if status=='FAIL' else (0,1)
    for tid,t in meta.items():
        by={r['group']:r for r in records if r['task_id']==tid};a,b=by['R']['status'],by['B']['status']
        outcome=('BOTH_PASS' if a==b=='PASS' else 'BOTH_FAIL' if a==b=='FAIL' else 'ONLY_R' if a=='PASS' else 'ONLY_B') if a in {'PASS','FAIL'} and b in {'PASS','FAIL'} else 'UNVERIFIED_OR_MISSING'
        al,au=interval(a);bl,bu=interval(b)
        pairs.append(dict(task_id=tid,subject=t['subject'],outcome=outcome,difference_bounds=[al-bu,au-bl],
            cost_eligible=all(by[g]['usage']['complete_responses']==by[g]['usage']['known_responses']==4 for g in ('B','R'))))
    clusters={r['task_id']:r['dependence_cluster'] for r in p.read(p.RUN/'Dependence_Clusters.json')['rows']}
    result=dict(run_id=p.RUN.name,records=records,pairs=pairs,planned_tasks=len(meta),planned_episodes=len(schedule),
        groups={g:dict(Counter(r['status'] for r in records if r['group']==g)) for g in ('B','R')},
        paired=dict(Counter(x['outcome'] for x in pairs)),new_requests_or_scores=0,
        full_panel=paired_summary(pairs,clusters),
        subject_strata={s:paired_summary([r for r in pairs if r['subject']==s],clusters) for s in sorted({t['subject'] for t in meta.values()})},
        budget=account(plan).snapshot() if (p.LIVE/'budget.jsonl').exists() else 'NOT_STARTED',
        conclusion='Pending execution/semantic review; no fabricated acquisition or transfer result')
    write_json(p.RUN/'postrun/Result_Snapshot.json',result)
    return dict(planned_tasks=len(meta),groups=result['groups'],status='READ_ONLY_SNAPSHOT')
