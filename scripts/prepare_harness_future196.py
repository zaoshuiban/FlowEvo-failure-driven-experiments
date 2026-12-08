"""Metadata-only preparation. Never open the private manifest or Future files."""
import argparse
import hashlib
from pathlib import Path
import prepare_compiled_v31 as base
from prepare_compiled_v31 import ROOT,W0,IMAGE,read,save,digest,canonical,v3

OUT=ROOT/'runs/harness_future196_v1_20261208'
REPORT=ROOT/'reports/harness_future196_v1_20261208'
SEAL=ROOT/'runs/wf_sb_2_1_preparation_20261207/Future_Seal.json'
CLAIM=ROOT/'runs/Future196_One_Time_Claim.json'
MANIFEST=W0/'.private/dataset_manifest.private.json'
FILES=['scripts/prepare_harness_future196.py','scripts/run_harness_future196.py',
       'scripts/harness_future196_stats.py','scripts/test_harness_future196.py']


def metadata():
    base.verify()
    seal=read(SEAL)
    assert seal['count']==196 and not seal['task_bodies_workbooks_answers_read']
    assert digest(W0/'splits.json')==seal['split_manifest_sha256']
    rows=[x for x in read(W0/'splits.json')['membership'] if x['split']=='Future']
    assert len(rows)==len({x['id'] for x in rows})==len({x['group_id'] for x in rows})==196
    assert hashlib.sha256(canonical(rows).encode()).hexdigest()==seal['membership_sha256']
    assert all(set(x)=={'id','group_id','split'} for x in rows)
    # The old freeze supplies this identity. Do not hash/read the target here.
    manifest_sha=read(W0/'Freeze.json')['assets'][str(MANIFEST.relative_to(ROOT))]
    return rows,seal,manifest_sha


def schedule(rows):
    return [{'task_id':r['id'],'group_id':r['group_id'],'arm':a,
             'episode_id':f"{i:03}_{r['id']}_{a}"}
            for i,r in enumerate(rows) for a in (['D','C'] if i%2==0 else ['C','D'])]


def prepare():
    assert not OUT.exists(),'PREPARATION_EXISTS'
    assert not CLAIM.exists(),'FUTURE_ALREADY_CLAIMED'
    rows,seal,manifest_sha=metadata()
    OUT.mkdir(parents=True);REPORT.mkdir(parents=True,exist_ok=True)
    p=dict(run_id=OUT.name,experiment='Harness-Future196-v1',variant='alpha_original_v31',scale='F-Full',
        endpoint='https://api.deepseek.com/chat/completions',actor='deepseek-flash',
        thinking={'type':'disabled'},temperature=0,max_tokens=8192,stream=False,
        teacher_max=0,actor_max=196*(32+20),episode_max=392,tasks=196,groups=196,
        usd_cap=40.,online_wall_seconds=43200,deadline='2026-12-12T23:59:59+08:00',
        send_remaining_min_seconds=640,request_total_seconds=600,cleanup_seconds=10,
        episode_input_max=200000,episode_output_max=32000,episode_wall_seconds=1200,
        direct_requests_max=32,compiled_requests_max=20,compiled_stage_max=4,fallback_max=16,
        local_execution_max=392*128,official_scoring_max=392,local_total_max=392*129,
        rates_microusd_per_million={'input_all_miss':300000,'output':1200000,'input_cache_hit':6000},
        rescue_rule='positive_count_descriptive',
        gate={'accuracy_delta_min':.10,'mcnemar_two_sided_p_lt':.01,'retention_min':.90,
              'rescue_count_min':1,'cost_ratio_max':.50,'usd_per_pass_ratio_max':.35,
              'actor_wall_ratio_max':.60,'unresolved_max':0,'controller_bypass_max':0},
        future_authorization_required=True,manifest_sha256=manifest_sha,
        membership_sha256=seal['membership_sha256'],split_manifest_sha256=seal['split_manifest_sha256'],
        inherited_v31_freeze_sha256=base.verify(),image=IMAGE,
        forbidden_components=['recalc_and_read','profile_workbook','guarded_write','FlowEvo-Memory-v1'],
        stop='One start only. Any unknown send/identity/budget/scoring infrastructure failure stops. No resume, retry, sample replacement, or automatic next experiment.',
        scope='Researcher/Codex designed harness informed by exposed failures; not autonomous learned-skill benefit or proof of superiority of failure selection.')
    save(OUT/'Protocol.json',p);save(OUT/'Future_Metadata.json',rows);save(OUT/'Schedule.json',schedule(rows))
    save(OUT/'Future_Seal_Audit.json',dict(seal=seal,private_manifest_hash_inherited_not_recomputed=manifest_sha,
        metadata_only=True,future_task_body_reads=0,future_workbook_reads=0,future_answer_reads=0))
    save(OUT/'Budget.json',dict(usage_ceiling_usd=38.5728,per_request_rounding_allowance_usd=.010192,
        hard_cap_usd=40,local_dispatch_max=50568,actor_max=10192,teacher_max=0,
        local_compute_monetized=False,old_balances_and_unknown_reserves_not_reused=True,
        expected_usd=[8.5,9.5],expected_cost_is_not_a_guarantee=True,
        local_accounting='Logical bash/health/scoring dispatches; workspace inventory, export and container lifecycle are included in wall time, not extra logical Worker calls.'))
    # Only a synthetic public task. No Future sample is used for wiring.
    public=dict(id='synthetic',instruction='Write the value 7 into Sheet!A1 and save the workbook.',
                instruction_type='Cell-Level Manipulation',answer_position='A1',group_id='synthetic',input_sha256='0'*64)
    w,b=v3.build_compiled_request(public,[],0,0,0,200000,32000,[])
    save(OUT/'previews/compiled.json',w);save(OUT/'previews/compiled_capacity.json',b)
    w,b=v3.v2.old.DirectActor(False).build_request(public,[],{'files':[]},used_requests=0,
                                                remaining_input=200000,remaining_output=32000)
    save(OUT/'previews/direct.json',w);save(OUT/'previews/direct_capacity.json',b)
    (REPORT/'Future_Eval_Protocol.md').write_text(DOC)
    print(canonical({'status':'PREPARED_PENDING_OFFLINE_ACCEPTANCE_AND_AUTHORIZATION','future_reads':0}))


def freeze():
    assert not (OUT/'Freeze.json').exists(),'ALREADY_FROZEN'
    metadata();a=read(OUT/'zero_api/Acceptance.json');assert a['passed'] and a['model_requests']==a['worker_calls']==a['official_scoring']==0
    core={n:digest(ROOT/n) for n in ['FlowEvo/src/failure_evo/compiled_v31.py',
        'FlowEvo/src/failure_evo/compiled_v31_provenance.py','FlowEvo/src/failure_evo/compiled_v3_checks.py',
        'FlowEvo/src/failure_evo/wf_sb21_runtime.py','FlowEvo/src/failure_evo/deadline_transport.py',
        'runs/spreadsheet_workflow_w0_20261201/upstream/evaluation.py']}
    save(OUT/'Controller_Identity.json',dict(variant='alpha_original_v31',files=core,
        prior_freeze_sha256=base.verify(),new_controller_changes=0,skill_or_memory_loading=False))
    (REPORT/'Preparation_Result.md').write_text('''# Harness-Future196-v1：零读取准备结果

状态：准备完成，等待本次独立解封与付费授权。推荐方案 α＋F-Full；196题/196个既有组，392局按题交错。

8项零API验收全部通过：清单与零正文读取、匹配授权、一次性原子启动、原版wire与无技能注入、预算/640秒发送前拒绝、未知发送不重试、精确统计与缺失处理、Direct/Compiled双入口mock派发及锁后评分顺序。

新模型请求0、Teacher0、Worker0、官方评分0。模拟评分不是真实评分；控制器数学/健康检查使用原冻结证据，本轮未重新执行容器。Future题面/工作簿/答案读取0，私有清单哈希只从旧Freeze继承。新源码只增加实验驱动、统计、准备与测试；原控制器、schema、Layer A、预锁、Diff和回退字节不变。

原清单SHA：c8dab6f05209b68cdbe1da1ed43279dbe4141af81c28f8564737a2f9fe56872b。
Future成员SHA：a8ea0f6d934c8981e6715ab629aa1f0b94c506f1c3a2cee4f063f61d8a504622。
Compiled-v3.1 Python SHA：0834bcb497e891981b5d5d2ecad56c86d00e9aac6cb82b5a1d86669e1af3531e。

独立$40，usage上界$38.5728，舍入余量上界$0.010192；10192次Actor、50568次逻辑本地派发（含392评分）。授权拟截止北京时间2026-12-12 23:59:59，正式启动连续12小时。所有旧预留不变。经验费用/耗时仅为估计。

按用户2026-12-08澄清，未交卷挽救门槛为至少1题，附精确95%区间，不另称显著；零未交卷样本为不可估计。其余原四项共同必要门槛不放宽。只有完整终局与审计后才给PASSED/NOT_PASSED。

授权模板：runs/harness_future196_v1_20261208/Authorization_Required.json（approved=false）。不解封、不试发模型、不复用上一Run $8。启动后有全局一次性标记，任何中断不自动重试、续跑或重新取样。
''')
    files={str(f.relative_to(ROOT)):digest(f) for f in OUT.rglob('*') if f.is_file()}
    for n in FILES:files[n]=digest(ROOT/n)
    files[str((REPORT/'Future_Eval_Protocol.md').relative_to(ROOT))]=digest(REPORT/'Future_Eval_Protocol.md')
    files[str((REPORT/'Preparation_Result.md').relative_to(ROOT))]=digest(REPORT/'Preparation_Result.md')
    # Full inherited source identities, including transport/scorer/runtime.
    for n,h in read(base.OUT/'Freeze.json')['files'].items():
        if n.endswith('.py'):files[n]=h
    sha=hashlib.sha256(canonical(files).encode()).hexdigest()
    save(OUT/'Freeze.json',dict(files=files,sha256=sha))
    p=read(OUT/'Protocol.json')
    auth={k:p[k] for k in ['run_id','endpoint','actor_max','episode_max','usd_cap','online_wall_seconds','deadline','teacher_max','local_total_max']}
    auth.update(approved=False,protocol_sha256=sha,future_authorized=True,variant=p['variant'],scale=p['scale'],
                rescue_rule=p['rescue_rule'],user_approval_reference=None)
    save(OUT/'Authorization_Required.json',auth)
    print(canonical({'freeze_sha256':verify(),'authorized':False,'future_reads':0}))


def verify():
    metadata();f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for n,h in f['files'].items():assert digest(ROOT/n)==h,('FROZEN_CHANGED',n)
    return f['sha256']


DOC='''# Harness-Future196-v1：一次性独立终测协议（待授权）

采用 α：原 Compiled-v3.1 字节不变；采用 F-Full：196 个冻结组、196 题、392 局。Teacher、技能生成、技能加载、经验卡与双验层均为 0。未使用本次 Future 题面、工作簿或答案准备控制器或提示。既有 split 顺序保留，奇数题 Direct→Compiled，偶数题反向；同批配对减轻时间混淆，不能声称完全消除随机波动。

本实验检验由研究者/Codex 根据历史失败改进的固定 harness 的整体价值；不是新学习包收益，也不是失败选题策略或完整在线 FlowEvo 的独立优势。独立性限于本项目已核验的分组与曝光边界，不证明公开基准从未进入供应商预训练。196 个既有 group_id 分别独立，原发布谱系仍有局限。

## 固定入口与资源

D 直接使用 wf_sb21_runtime.DirectActor(False) 和无技能 LibraryEpisode；C 直接使用 compiled_v31.run_router。保留已有 PLAN_TYPE / PROBE_ONLY_FIRST 摩擦，不修 schema、提示、锁、健康检查、语义 Diff 或回退逻辑。D 没有 C 的额外宿主健康门禁，这是被测策略差异。两组均使用同一 Docker 镜像与官方评分器，独立容器、相同原输入、主机独占私有评分参考。

官方 deepseek-flash；thinking disabled；temperature=0；stream=false；单次输出最多8192，后续按累计剩余额度缩减。D≤32请求，C≤20（Compiled≤4，干净 Direct 回退≤16），两组均200k输入/32k输出、1200秒。按真实 wire 上界持久化预留；usage超预留立即停止。请求600秒、清理10秒；每次发送仍要求剩余Run及episode时间≥640秒。完整响应释放多余美元预留，未知发送保留满额，不重发。

独立硬上限 $40。usage理论上界$38.5728；逐请求向上取微美元的额外上界$0.010192。最多10192 Actor请求、50176执行/健康逻辑派发、392官方评分，总50568；本地资源不冒称无成本。只统计逻辑派发，容器生命周期/状态读取/工件导出另计墙钟。缓存账单估计和all-miss分别报告，估计不冒称供应商实付。经验$8.5–$9.5、约6小时不是保证。

正式时钟在一次性全局解封标记建立时启动，连续12小时不暂停；拟授权截止北京时间2026-12-12 23:59:59。准备、授权等待不计入。独立新账本；旧余额、历史unknown预留不释放、不转移。出现SEND_UNKNOWN、错身份、账本故障、评分基础设施未完成即停止；本次终测不自动续跑或替换题。未启动单元保留。完整跑完或中断均永久结案，不再基于Future调参重测。

## 解封与不可重跑

准备只读取 splits.json 的 id/group_id/split 和既有 seal；私有清单身份从 W0 Freeze 继承而不读取正文。正式运行必须匹配新协议 SHA、明确Future授权及$40上限。取得文件锁后，原子新建全局 Future196_One_Time_Claim.json，再开始私有清单读取与输入导出。第二次启动即拒绝；旧Future_Seal和历史零读取记录保持不变，新Exposure/Terminal记录单列。私有golden只交给锁定后的宿主评分，不进入Actor上下文。

## 预设结案判据：四项全部满足才 PASSED

1. 在冻结全部196题上，C−D≥20个成功，配对精确双侧McNemar p<0.01。精确检验为二项分布p=.5双倍较小尾概率，上限1；无不一致对时p=1。
2. 保留率≥90%（保留成功≥ceil(.9×D成功)），且至少挽救1道D的FAIL_NO_FINISH。挽救率以全部D未交卷题为分母，报告Clopper–Pearson精确95%区间；按用户确认不另称“显著”。D无成功或无未交卷时对应指标不可估计，不能当门槛通过。
3. 总all-miss费用C≤50%D；USD/PASS C≤35%D；Actor墙钟总和C≤60%D。墙钟含控制器、API等待、本地求解/健康检查与容器保全，排除官方评分；另报含评分总墙钟。不能把缺失请求带来的少费用当效率收益。
4. 全392局有已验证结果，无UNVERIFIED/INCOMPLETE/NOT_STARTED，无错锁、旧工件、空拷贝或非零退出误SUBMIT、无泄漏或评分身份错配。受控预算耗尽但已正式结束的未交卷仍为失败；全局停机/未知发送是缺失。完整审计前只报AWAITING_AUDIT。

主分母始终196题。另报完整配对子集及排除原因；有缺失时主McNemar与主bootstrap不输出，给出缺失结果下净差最坏/最好范围；终局NOT_PASSED，不把“不满足全部门槛”改写为已证明无效。所有已完成配对的精确统计只作补充。

固定组级配对bootstrap种子20261208，10000次，以group为重采样单位，百分位95%区间；本次196组各一题。仅一个主准确率检验，其余为共同必要门槛；快通道/回退与题型分层为描述，不能事后挑亚组替代主结果。输出成功转移、未交卷挽救、保留率、Layer A/Diff/Pre-Lock拦截与常量锁审计，记录请求、tokens、缓存、all-miss/缓存峰价估计、bash/健康/评分次数、墙钟的均值/中位数/P90/最大和USD/PASS。

全程不看中途组间成绩作任何决策；进度仅报告已处理数量、请求阶段、费用与剩余时间。协议准入规则与代码身份机械核对。最终读取全量档案作只读审计，不重算官方评分、不改旧结果。无论结论如何，停止且不自动启动任何下一阶段。
'''

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','freeze','verify']);a=p.parse_args()
    if a.command=='prepare':prepare()
    elif a.command=='freeze':freeze()
    else:print(verify())
