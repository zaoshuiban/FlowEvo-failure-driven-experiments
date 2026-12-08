"""Prepare/freeze an explicitly authorized, independent development run. No API."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo.spreadsheet_domain import canonical,digest
from failure_evo import compiled_v2 as v2
import prepare_wf_sb21 as old
from spreadsheet_w2_fixtures import read,save

OUT=ROOT/'runs/compiled_v2_reliability_20261207'
REPORT=ROOT/'reports/compiled_v2_reliability_20261207'
OLD=old.OUT
DEV=ROOT/'runs/spreadsheet_binding_learn1_dev_v52_20261205'
W0=old.W0
IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'
OLD3={'13-1','17-35','22-47'}


def audit():
    OUT.mkdir(parents=True,exist_ok=True);REPORT.mkdir(parents=True,exist_ok=True)
    if (OUT/'Freeze.json').exists():raise RuntimeError('ALREADY_FROZEN')
    rows=[]
    for p in sorted((OLD/'live/compiled').glob('*/*/episode/Controller_Events.json')):
        for e in read(p):
            if e['event']=='compile_parse_error':
                response=p.parent/f"response_{e['request']}.json"
                value=json.loads(read(response)['choices'][0]['message']['tool_calls'][0]['function']['arguments'])
                rows.append({'arm':p.parent.parent.parent.name,'task_id':p.parent.parent.name,
                    'request':e['request'],'error':e['error'],'kind':value.get('kind'),
                    'plan_keys':list(value.get('plan',{})),
                    'response_path':str(response.relative_to(ROOT)),'response_sha256':digest(response)})
    save(OUT/'Contract_Rejection_Audit.json',{'rows':rows,'total_rejections':len(rows),
        'B_rejected_requests':6,'B_affected_episodes':3,'R_rejected_requests':7,'R_affected_episodes':5,
        'causes':{'late_probe':9,'missing_output_file':4},
        'correction':'6/20 previously referred to rejected requests, not six distinct episodes'})
    olddev=read(DEV/'postrun/Result.json')
    ids=read(DEV/'Schedule.json')['ids']
    covered={x['task_id'] for x in olddev['rows']}
    assert set(ids)==covered and len(ids)==40
    save(OUT/'Exposure_Correction.json',{'user_choice':'保留原Dev40，明确改为已曝光开发复验',
        'all_40_previously_run':True,'old_result':str((DEV/'postrun/Result.json').relative_to(ROOT)),
        'old_result_sha256':digest(DEV/'postrun/Result.json'),'old_80_episode_count':len(olddev['rows']),
        'historical_pre_20261205_exposed_ids':sorted(OLD3),'remaining_37_are_not_now_unexposed':True,
        'additional_A4_ids':[x['id'] for x in read(OLD/'Development_Panels.private.json')['A4']],
        'claim_scope':'Exposed development replication, NOT unexposed generalization or formal noninferiority proof'})
    pins={}
    for p in (OLD/'Freeze.json',OLD/'postrun/Execution_Result.json',OLD/'postrun/Execution_Completion.json',
              OLD/'postrun/Accounting_Audit.json',OLD/'live/budget.jsonl',
              DEV/'Freeze.json',DEV/'postrun/Result.json',DEV/'live/budget.jsonl',
              OLD/'amendments/a4_relative_artifact_audit/Freeze.json'):
        if p.exists():pins[str(p.relative_to(ROOT))]=digest(p)
    for p,h in read(OLD/'Freeze.json')['files'].items():
        assert digest(ROOT/p)==h,p
        pins[p]=h
    for p,h in read(OLD/'Old_Record_Pins.json').items():
        assert digest(ROOT/p)==h,p
        pins[p]=h
    for p in (DEV/'postrun').rglob('*'):
        if p.is_file():pins[str(p.relative_to(ROOT))]=digest(p)
    # Existing future seal: hash metadata only; do not open future records/files.
    seal=read(OLD/'Future_Seal.json')
    assert digest(W0/'splits.json')==seal['split_manifest_sha256']
    save(OUT/'Future_Seal.json',{'inherited_seal':seal,'seal_path':str((OLD/'Future_Seal.json').relative_to(ROOT)),
        'seal_sha256':digest(OLD/'Future_Seal.json'),'future_body_reads':0,'future_workbook_reads':0,
        'future_answer_reads':0,'future_authorized':False,'scope':'This new run; no process-wide historical access claim'})
    save(OUT/'Old_Record_Pins.json',pins)
    print(canonical({'contract_rejections':len(rows),'Dev40_exposed':len(ids),'pinned_old_files':len(pins),'model_requests':0}))


def prepare():
    if (OUT/'Freeze.json').exists():raise RuntimeError('ALREADY_FROZEN')
    audit()
    acceptance=read(OUT/'zero_api/Acceptance.json');assert acceptance['passed']
    d20=read(OLD/'Development_Panels.private.json')['D20']
    dorder=list(dict.fromkeys(x['task_id'] for x in read(OLD/'Development_Panels.private.json')['schedules']['compiled']))
    dev_ids=read(DEV/'Schedule.json')['ids']
    # Use the pre-existing whitelist byte index: never scan/decode Future bodies.
    idx=read(DEV/'Dev_Record_Index.json')
    records={}
    with (W0/'.private/dataset_manifest.private.json').open('rb') as f:
        for tid in dev_ids:
            loc=idx['records'][tid];f.seek(loc['offset']);raw=f.read(loc['length'])
            assert hashlib.sha256(raw).hexdigest()==loc['sha256']
            r=json.loads(raw);assert r['id']==tid and r['split']=='Dev'
            r.update(historical_stratum='historically_exposed_3' if tid in OLD3 else 'historical_remaining_37',
                     current_exposure='EXPOSED_DEVELOPMENT_REPLICATION')
            r['golden_sha256']=digest(r['golden_path']);records[tid]=r
    tasks={r['id']:r for r in d20};tasks.update(records)
    assert len(tasks)==60
    for r in tasks.values():assert digest(r['input_path'])==r['input_sha256']
    schedules={'stage2':[{'task_id':t,'arm':'B_COMPILED_V2'} for t in dorder],
        'stage3':[{'task_id':t,'arm':a} for i,t in enumerate(dev_ids)
                  for a in (['B_DIRECT','B_COMPILED_V2'] if i%2==0 else ['B_COMPILED_V2','B_DIRECT'])]}
    save(OUT/'Panels.private.json',{'tasks':tasks,'schedules':schedules,'D20':dorder,'Dev40':dev_ids,
         'historical_three':sorted(OLD3),'family_rule':'existing group_id; no new independent family claims',
         'order':'Original archived task order; alternate within-task arm order. Reduces, does not eliminate temporal confounding.'})
    p={'version':v2.VERSION,'run_id':OUT.name,'scope':'COMPILED_RELIABILITY_AND_EXPOSED_DEVELOPMENT_REPLICATION',
       'actor':{'model':'deepseek-flash','thinking':{'type':'disabled'},'temperature':0,'max_tokens':8192,'stream':False},
       'endpoint':'https://api.deepseek.com/chat/completions','teacher_max':0,'actor_max':1520,'episode_max':100,
       'usd_cap':10,'stage2_cap_usd':.5,'online_wall_seconds':86400,'deadline':'2026-12-15T23:59:59+08:00',
       'episode':{'input_tokens':200000,'output_tokens':32000,'wall_seconds':1200,'tools':128,
                  'direct_requests':32,'compiled_requests':'3+initial_probe','repairs':2,'tool_seconds':120,
                  'compiled_script_seconds':110,'worker_memory_mib':384,'concurrency':1},
       'prices_microusd_per_million':{'input_miss':300000,'input_hit':6000,'output':1200000},
       'cost_semantics':'Inherited frozen peak all-miss usage settlement; not supplier invoice. Unknown send retains full reserve.',
       'stage2_gate':{'minimum_pass':13,'maximum_rejected_requests':2,'maximum_rejection_episodes':1,
                      'freshness_or_nonzero_submission_violations':0,'requires_all20_resolved':True},
       'stage3_gate':{'primary_historical_stratum_size':37,'minimum_net_success':-1,'minimum_retention':.9,
                      'minimum_total_token_reduction':.75,'minimum_all_miss_cost_reduction':.75,
                      'requires_all40_resolved':True,'controller_submission_violations':0,
                      'interpretation':'Exploratory development signal only, not robust unexposed generalization/noninferiority proof',
                      'net_loss_at_least3':'STOP_EXPANSION','other_threshold_misses':'CRITERIA_NOT_MET'},
       'bootstrap':{'unit':'task/source group','draws':10000,'seed':20261207,'interval':'percentile95 exploratory'},
       'official_score':'Only exit0 + current-attempt fresh readable declaration -> SUBMIT -> unchanged official scorer',
       'diagnostic_exhausted_score':False,'no_artifact_failure':'Formal FAIL, not math FAIL; separate state retained',
       'stage3_direct': 'Unchanged WF-SB2.1 B-Direct; no skills; its original explicit finish required',
       'send_rule':'remaining >=640 seconds; same deadline transport; SEND_UNKNOWN stops globally; no automatic resend',
       'phase_caps':{'stage2':{'episodes':20,'requests':80,'bash_max':80,'score_max':20},
                     'stage3':{'episodes':80,'requests':1440,'logical_tools_max':80*128,'score_max':80}},
       'preparation_local_max':20,'preparation_actual':acceptance['local_dispatches'],
       'future_authorized':False,'skill_packages':[],'old_assets_read_only':True,
       'user_authorization':'User explicitly authorized $10 in the Compiled-v2 plan; subsequent choice retains exposed Dev40.'}
    save(OUT/'Protocol.json',p)
    r=tasks[dorder[0]];public={k:r[k] for k in ('id','instruction','instruction_type','answer_position','group_id','input_sha256')}
    for name,(wire,bound) in {'compiled_first':v2.build_request(public,[],0,0,0,200000,32000),
                             'compiled_after_probe':v2.build_request(public,[],1,1,0,200000,32000),
                             'direct':old.runtime.DirectActor(False).build_request(public,[],{'files':[]})}.items():
        save(OUT/'request_previews'/f'{name}.json',wire);save(OUT/'request_previews'/f'{name}_bound.json',bound)
    save(OUT/'Budget.json',{'maximum_usage_usd':9.84,'rounding_upper_usd':.00152,'hard_cap_usd':10,
        'stage2_hard_cap_usd':.5,'stage2_per_episode_usage_bound':.0984,'stage3_usage_bound':7.872,
        'historical_expected_range_usd':[1.03,1.50],'not_prediction_guarantee':True,
        'new_unknown_reserve_initial':0,'old_budget_not_transferred':True,'Teacher':0,'local_compute_not_monetized':True})
    report='''# Compiled-v2 独立开发复验协议

本轮先执行 D20 的20局共同 Compiled-v2 回归；闸门通过后，原 Dev40 运行同批交错的 B-Direct / B-Compiled-v2 共80局。Teacher=0，无技能包，无 Future。

**曝光纠正已经用户确认：Dev40在旧Run已完成80局，本轮全部属于已曝光开发复验。** 原37/3分层只保留历史身份；不得写成“未曝光Dev37泛化”。同批交错降低时间混淆，不能彻底消除供应商随机性与服务漂移。

旧13次契约拒收＝9次后续probe＋4次缺少output_file。B的6次在3局，R的7次在5局。新schema随阶段关闭probe，明确output_file；无冲突的plan.output仅作精确别名映射。额外probe仍拒绝并消耗请求，不变成免费摸底。

每次完整脚本执行前归档旧声明工件并清空其路径。记录旧SHA、本次脚本SHA、清空状态、实际退出码与新输出SHA；合法修订可通过WF_PREVIOUS_OUTPUT读取旧副本。只有本次新写出、可读、且exit=0才正式SUBMIT。耗尽的失败工件保留但不正式评分；也不从退出0推断题意正确。

Stage2事前闸门：20局齐全；正式PASS至少13；拒收请求≤2且受影响局≤1；旧工件/非零退出误提交为0。Stage2账本硬上限$0.50，发送前预留也不得突破；不到20局不放行。失败即停止，不边跑边修。

Stage3原37题历史子集：净成功≥−1、Direct成功保留率≥90%、总tokens和all-miss费用均降≥75%，并无控制器误提交且全40局完成，才记为开发层面的策略信号。−2题或其他阈值未达均为未达到预设标准；净损失≥3停止扩张。报告全部40题、历史37/3、失败/未验证/未运行及家族相关的探索性区间；不宣称正式非劣效证明。Future另议，本轮绝不启动。

沿用deepseek-flash、thinking disabled、temperature0、8192单响应；单局200k输入/32k输出、1200秒。Direct32请求；Compiled无probe3、有首轮probe4。原传输总600秒、发送前640秒、UNKNOWN停止并保留费用。新Run正式首次启动连续24小时、绝对截止北京时间2026-12-15 23:59:59，不重置。

总100局、Actor最多1520、Teacher0；新账本$10硬上限。累计token理论上界$9.84（另预留每请求微美元向上取整），实际费用未知；经验$1.03–1.50不是承诺。Stage2最大$0.50可能提前停止，不能保证极端情况下跑满20局。准备10次真实本地执行，API费用0；本地算力/工程工时未货币化。
'''
    (REPORT/'Protocol.md').write_text(report)
    files={str(x.relative_to(ROOT)):digest(x) for x in OUT.rglob('*') if x.is_file() and 'slots' not in x.parts}
    for f in ['FlowEvo/src/failure_evo/compiled_v2.py','scripts/prepare_compiled_v2.py','scripts/run_compiled_v2.py','scripts/summarize_compiled_v2.py','scripts/test_compiled_v2.py']:
        files[f]=digest(ROOT/f)
    files[str((REPORT/'Protocol.md').relative_to(ROOT))]=digest(REPORT/'Protocol.md')
    # Freeze the actual reused dependencies, transport and scorer, not old summaries alone.
    for rel in read(OUT/'Old_Record_Pins.json'):
        if rel.endswith('.py'):files[rel]=digest(ROOT/rel)
    f={'files':files,'sha256':hashlib.sha256(canonical(files).encode()).hexdigest()}
    save(OUT/'Freeze.json',f)
    auth={k:p[k] for k in ['run_id','endpoint','teacher_max','actor_max','episode_max','usd_cap','online_wall_seconds','deadline']}
    auth.update(approved=True,protocol_sha256=f['sha256'],phases=['stage2','stage3'],future_authorized=False,
        user_approval_reference='2026-12-07 user: Compiled-v2实验方案，预算已授权；后续选择保留原Dev40，明确改为已曝光开发复验。')
    save(OUT/'User_Authorization.json',auth)
    print(canonical({'freeze':verify(),'episodes_max':100,'actor_max':1520,'Teacher':0,'usd_cap':10,'model_requests':0}))


def verify():
    f=read(OUT/'Freeze.json');assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for p,h in f['files'].items():assert digest(ROOT/p)==h,p
    for p,h in read(OUT/'Old_Record_Pins.json').items():assert digest(ROOT/p)==h,('OLD_CHANGED',p)
    seal=read(OUT/'Future_Seal.json');assert digest(ROOT/seal['seal_path'])==seal['seal_sha256']
    assert digest(W0/'splits.json')==seal['inherited_seal']['split_manifest_sha256']
    assert read(OUT/'zero_api/Acceptance.json')['passed']
    return f['sha256']


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['audit','prepare','verify']);a=p.parse_args()
    if a.command=='audit':audit()
    elif a.command=='prepare':prepare()
    else:print(verify())
