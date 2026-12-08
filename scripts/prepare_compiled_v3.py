"""Freeze a zero-Teacher, exposed Dev40 router replication; no live requests."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import prepare_compiled_v2 as previous
from failure_evo import compiled_v3 as v3
from failure_evo.spreadsheet_domain import canonical,digest
from spreadsheet_w2_fixtures import read,save

OUT=ROOT/'runs/compiled_v3_router_dev_20261207'
REPORT=ROOT/'reports/compiled_v3_router_dev_20261207'
IMAGE=previous.IMAGE
W0=previous.W0
FILES=['FlowEvo/src/failure_evo/compiled_v3.py','FlowEvo/src/failure_evo/compiled_v3_checks.py',
       'scripts/prepare_compiled_v3.py','scripts/run_compiled_v3.py','scripts/summarize_compiled_v3.py',
       'scripts/test_compiled_v3.py','scripts/test_compiled_v3_limits.py']


def prepare():
    if (OUT/'Freeze.json').exists():raise RuntimeError('ALREADY_FROZEN')
    previous.verify();REPORT.mkdir(parents=True,exist_ok=True)
    accepted=read(OUT/'zero_api_final/Acceptance.json');limits=read(OUT/'zero_api_limits/Acceptance.json')
    assert accepted['passed'] and limits['passed']
    retry=read(OUT/'zero_api_retry01/Acceptance.json')
    assert retry['errors']==0 and retry['failures']==1 # replaced by final complete archive replay
    local=sum(len(f.read_text().splitlines()) for f in OUT.glob('zero_api*/Dispatches.jsonl'))
    assert local<=80
    old_panels=read(previous.OUT/'Panels.private.json');ids=old_panels['Dev40']
    tasks={tid:old_panels['tasks'][tid] for tid in ids}
    assert len(tasks)==40 and all(t['current_exposure']=='EXPOSED_DEVELOPMENT_REPLICATION' for t in tasks.values())
    save(OUT/'Panels.private.json',{'ids':ids,'tasks':tasks,'order':'unchanged archived Dev40 order',
        'scope':'EXPOSED_ROUTER_DEVELOPMENT_REPLICATION','historical_baseline_not_concurrent':True})
    old_result=read(previous.OUT/'live/stage3/Result.json')
    direct=[x for x in old_result['rows'] if x['arm']=='B_DIRECT']
    assert len(direct)==40 and sum(x['state']=='PASS' for x in direct)==19
    save(OUT/'Historical_Direct_Reference.json',{'rows':direct,'result_sha256':digest(previous.OUT/'live/stage3/Result.json'),
        'all_miss_usd':old_result['arms']['B_DIRECT']['all_miss_usd'],'successes':19,
        'comparison':'historical per-task reference; not concurrent randomized or independent generalization evidence'})
    p={'run_id':OUT.name,'version':v3.VERSION,'scope':'EXPOSED_DEVELOPMENT_ROUTER_VALUE',
       'actor':{'model':'deepseek-flash','thinking':{'type':'disabled'},'temperature':0,'max_tokens':8192,'stream':False},
       'endpoint':'https://api.deepseek.com/chat/completions','teacher_max':0,'actor_max':800,'episode_max':40,
       'usd_cap':4,'online_wall_seconds':43200,'deadline':'2026-12-15T23:59:59+08:00',
       'episode':{'compiled_max':'3+one_initial_probe','repairs':2,'direct_fallback_requests':16,
                  'total_requests':20,'input_tokens':200000,'output_tokens':32000,'wall_seconds':1200,
                  'actor_and_guard_local_dispatches':128,'official_score_max':1,'tool_seconds':120,'compiled_script_seconds':110},
       'routing':'One fallback only after no legal Compiled SUBMIT; no private score-driven reroute; checker infra failure stops.',
       'handoff':'New clean container; original input only; read-only failed scripts and bounded exact public diagnostic excerpts; locked checks persist.',
       'checks':{'source':'host frozen module, separate offline container','public_checks':'declarative JSON, exact immutable first workflow snapshot',
                 'allowed_public_provenance':['task_quote','input_cell'],'provenance_limit':'quotation traceability is not semantic proof; omitted/incorrect initial checks remain possible',
                 'new_errors':'compare original and candidate after separate recalculation',
                 'missing_formula_cache':'new/changed formulas; explicit OOXML typed empty strings are NOT missing',
                 'semantic_diff':['structure','data/formulas','effective core styles'],
                 'known_limits':['valid no-op may be rejected','not a full Excel equivalence checker','public check pass is not task correctness',
                                 'unchanged formula depending on edited inputs can still yield a legitimate or incorrect blank; host does not infer semantics']},
       'dev_gate':{'minimum_direct_success_retention':.9,'minimum_retained_of19':18,'minimum_net_success':0,
                   'minimum_all_miss_cost_reduction':.65,'requires_all40_resolved':True,'controller_bypass':0,
                   'interpretation':'historical development signal only; no formal noninferiority or unexposed claim'},
       'future_authorized':False,'other_arm_or_ablation':False,'skill_packages':[],
       'preparation_local_max':80,'preparation_local_used':local,
       'prices_microusd_per_million':{'input_miss':300000,'input_hit':6000,'output':1200000},
       'send_rule':'remaining >=640s; inherited 600s deadline/120s read timeout; SEND_UNKNOWN stop/no resend; clock never reset',
       'local_rule':'remaining >=130s before <=120s isolated dispatch; all checks included in shared counters and time',
       'concurrency':'one Actor episode; checker container co-resident while Actor idle; each 384MiB/1CPU/network-none',
       'old_budget_transfer':False,'requires_new_explicit_authorization':True}
    save(OUT/'Protocol.json',p)
    save(OUT/'Budget.json',{'usage_ceiling_usd':40*(200000*.3/1e6+32000*1.2/1e6),
        'rounding_allowance_usd':.0008,'hard_cap_usd':4,'actor_max':800,'teacher_max':0,
        'formal_local_max':40*129,'local_compute_not_monetized':True,
        'baseline_reference_usd':old_result['arms']['B_DIRECT']['all_miss_usd'],
        'cost_gate_max_usage_usd':old_result['arms']['B_DIRECT']['all_miss_usd']*.35,
        'old_balances_and_unknown_reserves_not_reused':True,'actual_cost_not_guaranteed':True})
    evidence=[]
    for f in (OUT/'zero_api_final').glob('archive_*/check_000/Result.json'):
        r=read(f);evidence.append({'task_id':f.parents[1].name.removeprefix('archive_'),'status':r['status'],
            'codes':sorted({x['code'] for x in r.get('issues',[])}),'path':str(f.relative_to(ROOT)),'sha256':digest(f)})
    save(OUT/'Acceptance.json',{'passed':True,'model_requests':0,'official_scores':0,'functional_groups':8,
        'additional_limits_tests':3,'local_dispatches_total':local,'archive_checks':evidence,
        'earlier_failed_attempts_preserved':['zero_api','zero_api_retry01'],
        'initial_bug':'openpyxl TableList.items returns range strings; access objects by key',
        'policy_precision':'OOXML typed empty-string caches disambiguate None; no Actor allow-blank escape',
        'evidence_composition':['zero_api_retry01 non-cache/router tests passed','zero_api_final all semantic and real-archive affected checks passed','zero_api_limits passed']})
    r=tasks[ids[0]];public={k:r[k] for k in v3.PUBLIC_KEYS}
    w,b=v3.build_compiled_request(public,[],0,0,0,200000,32000,None)
    save(OUT/'previews/compiled.json',w);save(OUT/'previews/compiled_bound.json',b)
    handoff={'stage1_evidence':[{'record_excerpt':'Known public diagnostic excerpt','truncated':False}],
             'locked_public_checks':[],'workspace_reset':True}
    state={'requests':4,'input':20000,'output':6000,'local_dispatches':6}
    w,b=v3.build_direct_request(public,[],{'files':[]},state,handoff)
    save(OUT/'previews/fallback.json',w);save(OUT/'previews/fallback_bound.json',b)
    pins=read(previous.OUT/'Old_Record_Pins.json')
    pins.update(read(previous.OUT/'Freeze.json')['files'])
    for f in [previous.OUT/'Freeze.json',previous.OUT/'Completion.json',previous.OUT/'live/budget.jsonl',
              previous.OUT/'live/stage3/Result.json',previous.REPORT/'Result.md',previous.OUT/'postrun/Accounting_Audit.json']:
        pins[str(f.relative_to(ROOT))]=digest(f)
    for root in [OUT/'zero_api',OUT/'zero_api_retry01',OUT/'zero_api_final']:
        for f in root.rglob('Identity.json'):
            # These input copies are new, while original evidence stays read-only.
            assert read(f)['checker_sha256']==digest(f.parent/'input/checks.py')
    save(OUT/'Old_Record_Pins.json',pins)
    save(OUT/'Future_Seal.json',{'inherited':read(previous.OUT/'Future_Seal.json'),
        'future_body_reads':0,'future_workbook_reads':0,'future_answer_reads':0,'future_authorized':False})
    report=f'''# Compiled-v3：零API准备与开发复验协议

本轮已完成三层检查及一次Compiled→干净Direct回退的真实本地接通；真实模型请求0，官方评分0。旧结果不改，Future196未读、未授权。选用方案A；不新增方案B消融、不生成技能。

先核对数字：旧Dev40的19个Compiled PASS确实为15题2次请求、4题3次；12个4请求episode均非成功。但19/40是47.5%，不能把“约70%快通道完成”视为已经测得的成功比例；成本和挽救率均留待新运行。

证据修正：57262的T8=8来自公开输入；T12=18是Actor自拟推导，原题未声明，输入T12为空。旧代码确实改了自检列表，但不能把18锁定成可信数学答案。新测试使用公开T8=8，断言更改通过独立合成测试检查。39190也不只是纯样式任务，还要求生成Delete标记；其合法空字符串公式不能误作缺失缓存。另有真正只改变fill的夹具。

## 已验证的行为

- 原始复制、无改动openpyxl重存和ZIP元数据重打包均NO_SUBSTANTIVE_CHANGE；纯fill、合并、条件格式、数据验证变化可识别。
- 45896快照无实质变化被拦；50683 Q2:Q5和1925新增Excel错误被拦；57262违反公开T8=8被拦；32438不因原始格式字符串不同被误拒；39190合法缓存空字符串/样式被接受。这里的接受只是公共健康检查，不是重新官方评分。
- public_checks采用声明式标量核对，不运行Actor自写验收器；键、目标、期望、容差和出处整体冻结，删除/替换/放宽均CHECK_TAMPERING。None与数字比较不会抛Python类型异常。
- 完整mock流程真实运行：快通道完成；篡改拦截后换新容器，保留原输入与只读失败脚本；Direct finish仍受同一检查，复制原表不能从回退绕过。
- 19次mock请求用尽无probe的3+16边界；累计tokens不重置；未知异常只尝试一次，不进入回退。原始缓存缺失与重算后的typed empty string分别验证。

本地准备累计{local}次派发（含两次被发现并保全的失败验收），新模型/评分为0。已修复TableList遍历兼容问题；精确区分OOXML字符串空值，不以删掉失败案例获得通过。

## 固定执行设计

原Dev40全部40题按原顺序各运行一次Compiled-v3 Router；只与已冻结的本轮之前B-Direct逐题记录作历史开发比较，**不是同批新B/R对照或未曝光泛化**。不按五个损失题选子集，不重跑“直到救回”。

Compiled：可选首轮probe+完整脚本+至多2次修复（最多4请求）；未形成合法SUBMIT时只允许一次最多16请求的Direct回退。两阶段合计≤20请求、200k输入/32k输出、1200秒；Actor执行和独立检查共享128次本地上限，另外最多1次官方评分。回退新容器没有半成品xlsx，只有原输入、锁定检查和只读失败脚本/定长公开反馈。官方FAIL后不得回退。

Layer A在独立无网络384MiB容器中执行，原输入/候选均只读；Actor无法改检查器或宿主锁定对象。检查器失败不是数学失败，停止并保存。健康检查对原输入和候选分别重算，已有错误不冒充新增；确定的OOXML空字符串不是缺失缓存。它仍不是完整Excel语义证明：无须改动的合法任务、未涵盖的绘图/功能、初始遗漏或误解公开断言都有局限，不宣称零误杀。

门槛在运行前固定：40题齐全、至少保留历史Direct的18/19成功（≥90%）、净成功≥0、all-miss费用比历史Direct下降≥65%、无控制器绕过。即使达到，也只是历史开发信号；Future196需要另行协议与授权，本入口没有Future分支。

## 待授权预算

40局，Actor最多800，Teacher/编译/评分模型0；正式本地执行（含健康检查与官方评分）最多5160次，使用既有隔离环境。模型累计usage理论上限$3.936，取整余量$0.0008，独立硬上限**$4**；不继承旧$10或历史未知预留。正式连续12小时、绝对截止北京时间2026-12-15 23:59:59；发送前至少640秒，未知发送保留并停止，不重发、不重置时钟。费用为冻结费率估算，额外重算的本地时间/派发如实计入，未货币化。

准备与等待授权不计正式时钟。尚未产生任何新的付费请求。初稿常量锁不能保证模型一开始就写全/写对；实际是否恢复Direct成功、节费是否≥65%，本地验收不能提前回答。
'''
    (REPORT/'Preparation_Result.md').write_text(report)
    files={str(f.relative_to(ROOT)):digest(f) for f in OUT.rglob('*') if f.is_file() and f.suffix in ('.json','.jsonl','.py','.xlsx') and 'slots' not in f.parts}
    for name in FILES:files[name]=digest(ROOT/name)
    files[str((REPORT/'Preparation_Result.md').relative_to(ROOT))]=digest(REPORT/'Preparation_Result.md')
    for name,h in pins.items():
        if name.endswith('.py'):files[name]=h
    freeze={'files':files,'sha256':hashlib.sha256(canonical(files).encode()).hexdigest()};save(OUT/'Freeze.json',freeze)
    auth={k:p[k] for k in ['run_id','endpoint','teacher_max','actor_max','episode_max','usd_cap','online_wall_seconds','deadline']}
    auth.update(approved=False,protocol_sha256=freeze['sha256'],future_authorized=False,
        reason='Old $10 binds closed Compiled-v2; no new v3 paid approval in current task yet.')
    save(OUT/'Authorization_Required.json',auth)
    print(canonical({'freeze':verify(),'Teacher':0,'new_models':0,'local_preparation':local,'approval_pending_usd':4}))


def verify():
    f=read(OUT/'Freeze.json');assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name,h in f['files'].items():assert digest(ROOT/name)==h,('FROZEN_CHANGED',name)
    for name,h in read(OUT/'Old_Record_Pins.json').items():assert digest(ROOT/name)==h,('OLD_CHANGED',name)
    previous.verify()
    assert read(OUT/'Acceptance.json')['passed']
    return f['sha256']


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','verify']);a=p.parse_args()
    if a.command=='prepare':prepare()
    else:print(verify())
