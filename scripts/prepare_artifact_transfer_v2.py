#!/usr/bin/env python3
"""Thin fixed-panel orchestration over the existing controller, Worker and ledger."""
import argparse
import copy
import datetime as dt
import fcntl
import hashlib
import json
import math
import sys
import time
from pathlib import Path
import artifact_transfer_v2_support as v
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_scalar_protocol import actor_messages,grade_locked,scalar,SCORER_VERSION
from failure_evo.math_stream import DurableSolver
from failure_evo.network_transport import DEFAULT_POLICY
from failure_evo.runtime import BudgetExhausted
from failure_evo.workflow_protocol_v2 import prepare,Limits,PreflightRejected
from code_math.no_gold import PublicMathTask,NoGoldMathController

def freeze():
    rules=v.read(v.RUN/'Rules_Freeze.json');v.preserve_old()
    for rel,h in rules['templates_and_core'].items():
        if v.digest(v.REPO/rel)!=h:raise ValueError('RULES_CORE_CHANGED:'+rel)
    public=v.read(v.RUN/'Natural_Public_Tasks.json')+v.read(v.RUN/'Auxiliary_Public_Tasks.json')
    metadata=v.read(v.RUN/'Natural_Metadata.json')+v.read(v.RUN/'Auxiliary_Metadata.json')
    bymeta={x['task_id']:x for x in metadata};assert len(public)==len(bymeta)==160
    public.sort(key=lambda t:fingerprint([rules['order_seed'],t['task_id']]))
    metadata=[bymeta[t['task_id']] for t in public]
    gold=v.read(v.RUN/'private/Natural_References.json');gold.update(v.read(v.RUN/'private/Auxiliary_References.json'))
    gold={t['task_id']:dict(gold[t['task_id']],problem_sha256=fingerprint(t['problem'])) for t in public}
    for g in gold.values():scalar(g['gold_answer'])
    v.save(v.RUN/'Public_Tasks.json',public);v.save(v.RUN/'Task_Metadata.json',metadata);v.save(v.RUN/'private/Scoring.json',gold)
    n=len(public);episodes=n*4;calls=episodes*4;tools=n*2*2
    cards=[r['compiled_operations'][0] for r in v.read(v.RUN/'Import_Results.json')]
    permission=v.grant(cards,v.RUN.name,[t['task_id'] for t in public],tools)
    v.save(v.RUN/'Permission.json',permission)
    schedule=[]
    for i,t in enumerate(public):
        for repeat in (1,2):
            for arm in (['G','R'] if (i+repeat)%2 else ['R','G']):
                schedule.append(dict(task_id=t['task_id'],group=arm,repeat=repeat,batch=i//40+1,sequence=len(schedule),episode_id=f"{t['task_id']}/r{repeat}/{arm}"))
    v.save(v.RUN/'Schedule.json',schedule)
    preview=dict(tasks=n,confirmed_independent_natural=0,exploratory_natural_controls=40,auxiliary_tasks=120,
        episodes=episodes,actor_requests=calls,teacher_requests=0,worker_calls=tools,preparatory_workers=v.read(v.RUN/'prepared.json')['real_worker_jobs'],
        preparation_worker_cap=40,host_scores=episodes,private_reference_computations=120,
        input_tokens_per_request=32768,output_tokens_per_request=4096,
        vendor_peak_no_cache_upper_usd=calls*(32768*.30+4096*1.20)/1e6,
        ledger_conservative_upper_microusd=calls*44237,suggested_authorization_usd=math.ceil(calls*44237/1e6),
        actual_billed_usd=None,cost_description='Peak category-rate upper bound and ledger reservation are separate; neither is an actual-cost forecast.',
        worker_timeout_seconds=5,worker_memory_mb=256,worker_cpu=1,worker_pids=32,network='none',worker_output_bytes=8192,
        maximum_reserved_worker_host_milliseconds=tools*15000,wall_seconds=28800,concurrency=1,
        absolute_deadline_utc='2026-11-22T15:59:59+00:00',pricing_checked='2026-11-21',pricing_url='https://api-docs.deepseek.com/quick_start/pricing/',
        model='deepseek-flash',documented_route='DeepSeek-V4.1-Flash-1017',peak_input_cache_hit_usd_per_million=.006,
        peak_input_cache_miss_usd_per_million=.30,peak_output_usd_per_million=1.20,ledger_all_token_usd_per_million=1.20)
    v.save(v.RUN/'Budget_Preview.json',preview)
    checks=[]
    for task in public:
        for arm in ('G','R'):
            msgs=actor_messages(PublicMathTask.parse(task),v.catalog() if arm=='R' else [],[],remaining_requests=4)
            wire=prepare(msgs,limits=Limits(input_token_upper=32768,output_tokens=4096),temperature=0)
            checks.append(dict(task_id=task['task_id'],group=arm,wire_sha256=wire.sha256,measures=wire.measures))
    v.save(v.RUN/'Request_Previews.json',checks)
    first=actor_messages(PublicMathTask.parse(public[0]),v.catalog(),[],remaining_requests=4)
    v.save(v.RUN/'First_Request_Preview.json',first)
    analysis=dict(primary='Verified completion = VALID_FINAL and PASS; all frozen episodes in denominator',
        states='Independent delivery_status, math_verdict and execution_status; missing receipts separately',
        score_gate='All G/R x two repeat locks for a task must exist before any private score for that task',
        bootstrap_seed=rules['bootstrap_seed'],bootstrap_samples=rules['bootstrap_samples'],cluster='original/template family; unresolved natural lineage conservatively grouped by contest source/dataset subject',
        task_unit='mean of two paired repeat completion differences',mcnemar='not used',
        strata=['panel','mechanism_stratum','direct_or_compositional','repeat'],
        main_natural_evidence='No confirmed independent natural task or natural related positive found; no natural generalization claim possible.',
        missing='Keep in denominator; report completion and unknown-score best/worst bounds; never cast None to false math verdict',
        controls='Calling a tool on a control is not automatically wrong; audit parameters, legitimate intermediate use, irrelevance, return misinterpretation and final harm separately',
        decision='If auxiliary benefits: parameter/compositional evidence only, corresponding to scenario C. Otherwise identify selection, mapping, return use, algorithm, baseline headroom, cost or measurement cause. No mid-run changes.')
    v.save(v.RUN/'Analysis_Plan.json',analysis)
    scripts=['scripts/prepare_artifact_transfer_v2.py','scripts/artifact_transfer_v2_support.py','scripts/prepare_artifact_transfer_v2_data.py',
        'scripts/summarize_artifact_transfer_v2.py','scripts/tests/test_artifact_transfer_v2.py','scripts/prepare_math_long_stream200.py','scripts/prepare_historical_artifact_increment.py']
    sources=dict(rules['templates_and_core']);sources.update({p:v.digest(v.REPO/p) for p in scripts})
    names=['Rules_Freeze.json','Baseline_Manifest.json','Artifact_Manifests.json','Import_Results.json','Permission.json','Public_Tasks.json',
        'Task_Metadata.json','private/Scoring.json','Schedule.json','Budget_Preview.json','Analysis_Plan.json','acceptance.json','prepared.json',
        'development_library/primitives.json','Auxiliary_Templates.json','Auxiliary_Public_Tasks.json','Auxiliary_Metadata.json',
        'data_inventory/Exposure_Inventory.json','data_inventory/Funnel.json','data_inventory/Semantic_Review.json','data_inventory/Near_Exposure_Checks.json',
        'data_inventory/Reserved_Identity_Audit.json','Final_Acceptance.json']
    plan=dict(version='artifact-transfer-v2',run_id=v.RUN.name,experiment='固定共同求解器与基础库下，加入历史学习产物的增量评价',
        scope='CONTROLLED_PARAMETER_COMPOSITION_TRANSFER_WITH_EXPLORATORY_NATURAL_CONTROLS',
        policy=rules['policy'],analysis=analysis,budget=preview,model='deepseek-flash',endpoint='https://api.deepseek.com/chat/completions',
        network_policy=DEFAULT_POLICY,thinking={'type':'disabled'},temperature=0,model_seed=None,seed_support='not provided by current frozen channel; repeated calls not claimed bit-reproducible',
        baseline='same actual empty callable catalog; R adds only two scoped draft historical operations; no generic Python or retrieval agent',
        no_teacher=True,no_library_updates=True,artifact_status='scoped draft',sources=sources,
        frozen_inputs={name:v.digest(v.RUN/name) for name in names},cards_sha256=fingerprint(cards),worker=v.backend().manifest(),
        old_protocol_sha256='d4e4f6d51806a8a18efa584d208fed99aab80c98aaa1f57c7bc95a2fa31ebef7',
        prior_run_authorization_reused=False,authorized=False)
    v.save(v.RUN/'Freeze.json',plan);v.save(v.RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    v.save(v.RUN/'Authorization_Template.json',authorization_expected(plan))
    return dict(status='FROZEN_NOT_AUTHORIZED',protocol_sha256=fingerprint(plan),budget=preview)

def authorization_expected(plan):
    b=plan['budget']
    return dict(run_id=plan['run_id'],protocol_sha256=fingerprint(plan),endpoint=plan['endpoint'],model=plan['model'],
        max_actor_requests=b['actor_requests'],max_teacher_requests=0,max_worker_calls=b['worker_calls'],
        max_host_scores=b['host_scores'],max_cost_microusd=b['suggested_authorization_usd']*1000000,
        wall_seconds=b['wall_seconds'],absolute_deadline_utc=b['absolute_deadline_utc'],paid_api_authorized=True)

def verify():
    plan=v.read(v.RUN/'Freeze.json')
    if fingerprint(plan)!=v.read(v.RUN/'Freeze_Receipt.json')['protocol_sha256']:raise ValueError('PROTOCOL_DRIFT')
    for rel,h in plan['sources'].items():
        if v.digest(v.REPO/rel)!=h:raise ValueError('SOURCE_DRIFT:'+rel)
    for rel,h in plan['frozen_inputs'].items():
        if v.digest(v.RUN/rel)!=h:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    cards=[r['compiled_operations'][0] for r in v.read(v.RUN/'Import_Results.json')]
    if fingerprint(cards)!=plan['cards_sha256']:raise ValueError('CARD_DRIFT')
    for c in cards:
        if v.digest(c['code_path'])!=c['source_sha256']:raise ValueError('OPERATION_SOURCE_DRIFT')
    if v.backend().manifest()!=plan['worker']:raise ValueError('WORKER_DRIFT')
    v.preserve_old();return plan

def score_task(folder,task,locks,gold):
    """Only invoked after all four final locks. Existing receipts are never rescored."""
    if set(locks)!={(arm,r) for arm in ('G','R') for r in (1,2)}:raise ValueError('ALL_FOUR_LOCKS_REQUIRED')
    if gold['problem_sha256']!=fingerprint(task.problem):raise ValueError('GOLD_TASK_BINDING')
    lock_refs={f'{arm}/r{r}':lock['locked_sha256'] for (arm,r),lock in locks.items()}
    scores=[]
    for (arm,r),lock in locks.items():
        path=folder/f'r{r}'/arm/'score.json'
        identity=dict(task_id=task.task_id,episode_id=lock['episode_id'],locked_sha256=lock['locked_sha256'],
            all_four_locks=lock_refs,scorer_version=SCORER_VERSION,gold_record_sha256=fingerprint(gold))
        if path.exists():
            saved=v.read(path)
            if any(saved.get(k)!=val for k,val in identity.items()):raise ValueError('SCORE_RECEIPT_DRIFT')
            scores.append(saved);continue
        began=time.monotonic();verdict=grade_locked(lock,gold['gold_answer'])
        record=dict(identity,math_verdict=verdict,delivery_status=lock['delivery_status'],execution_status=lock['execution_status'],
            correct=True if verdict=='PASS' else False if verdict=='FAIL' else None,scorer_host_seconds=time.monotonic()-began,
            scored_at=time.time(),private_feedback_to_actor=False)
        v.save(path,record);scores.append(record)
    return scores

def lock_input_stop(ctl,client,task,item,exc):
    """Lock a known, unsent per-episode wire limit without fabricating an answer."""
    responses=[r['payload']['response'] for r in client.cache.records() if r['payload']['request_id'].startswith(item['episode_id']+'/s')]
    invalid=False
    for r in responses:
        try:invalid|=json.loads(r['text']).get('action')=='final'
        except (ValueError,AttributeError,TypeError):pass
    result=dict(episode_id=item['episode_id'],task_id=task.task_id,sequence=item['sequence'],
        final_output='',final_answer=None,explanation=None,delivery_status='INVALID_FINAL_FORMAT' if invalid else 'NO_FINAL',
        execution_status='BUDGET_STOP',actor_status='EPISODE_INPUT_BUDGET_EXHAUSTED',selection='no_final',
        responses=responses,operator_events=[],public_transcript=[],reconstruction='settled response cache; tool receipts remain separate',
        model_calls=len(responses),input_tokens=sum(r['usage']['prompt_tokens'] for r in responses),
        output_tokens=sum(r['usage']['completion_tokens'] for r in responses),reasoning_tokens=sum(r.get('reasoning_tokens',0) for r in responses),
        tool_seconds=0,fallback=False,seconds=0,gold_exposed=False,protocol='actor_tools_v2',
        unsent_preflight=dict(reason=exc.reason,details=exc.details))
    result['locked_sha256']=fingerprint(result);ctl.events.append('MATH_ANSWER_LOCKED',result,time.time());return result

def run(authorization):
    plan=verify();auth=v.read(authorization)
    if auth!=authorization_expected(plan):raise PermissionError('EXACT_NEW_RUN_AUTHORIZATION_REQUIRED')
    if Path(authorization).resolve()==(v.RUN/'Authorization_Template.json').resolve():raise PermissionError('TEMPLATE_IS_NOT_USER_AUTHORIZATION')
    # The application records the user's grant separately; a paid run never promotes its own template.
    grant_record=v.read(v.RUN/'Authorization_Record.json')
    if grant_record.get('user_authorized') is not True or grant_record.get('authorization_sha256')!=v.digest(authorization) or grant_record.get('protocol_sha256')!=fingerprint(plan):
        raise PermissionError('USER_GRANT_RECORD_REQUIRED')
    live=v.RUN/'real_01';live.mkdir(exist_ok=True);binfo=plan['budget']
    deadline=dt.datetime.fromisoformat(binfo['absolute_deadline_utc']).timestamp()
    with (live/'run.lock').open('a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        budget=v.account(live/'budget.jsonl',plan['run_id'],fingerprint(plan),calls=binfo['actor_requests'],tools=binfo['worker_calls'],cost=auth['max_cost_microusd'],seconds=binfo['wall_seconds'])
        def health():
            verify()
            if time.time()>=deadline or budget.remaining_seconds<=0:raise BudgetExhausted('ABSOLUTE_OR_RUN_DEADLINE')
            for rid in budget.snapshot()['unknown_or_pending_requests']:
                if not budget.safe_pre_send(budget.request_state(rid),plan['network_policy']):raise RuntimeError('UNSETTLED_REQUEST_NO_REISSUE')
        public={t['task_id']:PublicMathTask.parse(t) for t in v.read(v.RUN/'Public_Tasks.json')}
        private=v.read(v.RUN/'private/Scoring.json');schedule=v.read(v.RUN/'Schedule.json')
        cards=[r['compiled_operations'][0] for r in v.read(v.RUN/'Import_Results.json')];permission=v.read(v.RUN/'Permission.json')
        baseline=v.read(v.RUN/'Baseline_Manifest.json');locks={};current=None;stage='execution'
        try:
            for item in schedule:
                current=item;tid=item['task_id'];arm=item['group'];repeat=item['repeat'];health()
                folder=live/'episodes'/tid/f'r{repeat}'/arm
                v.save(folder/'Baseline_Manifest.json',copy.deepcopy(baseline))
                runtime=FrozenOperationRuntime(copy.deepcopy(cards),permission=copy.deepcopy(permission),run_id=plan['run_id'],task_id=tid,
                    backend=v.backend(),journal=folder/'tools.jsonl',budget=budget) if arm=='R' else None
                client=DurableSolver(folder,budget,health=health,network_policy=plan['network_policy'],mode='actor_tools_v2')
                ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=v.POLICY,tools=runtime)
                try:lock=ctl.solve(public[tid],episode_id=item['episode_id'],sequence=item['sequence'],resume=True)
                except PreflightRejected as exc:lock=lock_input_stop(ctl,client,public[tid],item,exc)
                locks.setdefault(tid,{})[arm,repeat]=lock
                if len(locks[tid])==4:
                    stage='scoring';score_task(live/'episodes'/tid,public[tid],locks[tid],private[tid]);stage='execution'
                    print(canonical(dict(task_completed=tid,batch=item['batch'],completed_tasks=len(locks),actor_requests=budget.calls,worker_calls=budget.tool_calls)),flush=True)
                    if len(locks)%40==0:
                        v.save(live/f'batches/{item["batch"]}.json',dict(batch=item['batch'],completed_tasks=len(locks),budget=budget.snapshot(),protocol_sha256=fingerprint(plan)))
            verify();v.save(live/'Completion.json',dict(status='COMPLETE',tasks=len(public),episodes=len(schedule),budget=budget.snapshot(),completed_at=time.time()))
        except BaseException as exc:
            state='RUN_BUDGET_STOP' if isinstance(exc,BudgetExhausted) else 'MODEL_UNKNOWN' if budget.snapshot()['unknown_or_pending_requests'] else 'SYSTEM_ERROR'
            row=dict(execution_status=state,stage=stage,error_type=type(exc).__name__,reason=str(exc)[:1000],item=current,budget=budget.snapshot(),at=time.time(),new_sends_stopped=True)
            path=live/f'interruptions/{time.time_ns()}.json';v.save(path,row)
            if current:
                folder=live/'episodes'/current['task_id']/f'r{current["repeat"]}'/current['group']
                if not (folder/'interruption.json').exists():v.save(folder/'interruption.json',row)
            raise
    return report()

def report():
    from summarize_artifact_transfer_v2 import summarize
    result=summarize(v.RUN);v.OUT.mkdir(parents=True,exist_ok=True)
    (v.OUT/'Artifact_Transfer_Result.json').write_text(canonical(result)+'\n')
    s=result['summary'];g=s['groups']['G'];r=s['groups']['R'];pairs=s['pair_matrix']
    mechanisms=[]
    for key in ('auxiliary/count','auxiliary/first_hit','panel:exploratory_natural','panel:auxiliary'):
        x=result['strata'].get(key,{})
        mechanisms.append(f"|{key}|{x.get('tasks',0)}|{x.get('effect')}|{x.get('ci95')}|")
    if result['status']!='COMPLETE':decision='批次尚未完成；仅报告已锁定证据，尚不能作完整批次效果判断。'
    elif any((result['strata'].get('auxiliary/'+m,{}).get('effect') or 0)>0 for m in ('count','first_hit')):
        decision='至少一种机制在辅助集有正向点估计；结论限定为参数／组合迁移，需结合区间、成本和控制损害判断。独立自然相关题证据仍为空，不能据此启动声称已获自然泛化支持的前瞻性比较。'
    else:decision='该面板未显示机制辅助集的净完成收益。结案后依据实际选择、参数、返回理解、算法或成本记录定位一个主因，不在本批继续调提示或换程序。'
    text=f'''# 固定历史产物迁移评价 v2

状态：**{result['status']}**。范围：**CONTROLLED_PARAMETER_COMPOSITION_TRANSFER_WITH_EXPLORATORY_NATURAL_CONTROLS**。

1. 已确认独立自然原题 0；自然来源但原题谱系未确认的控制题 40；受控迁移题 120。保留来源／模板家族共 {s['families']} 个，未把重复运行算成新题。
2. 完整任务可验证完成：G {g['verified_complete']}/{g['episodes']}（{g['completion_rate']:.2%}），R {r['verified_complete']}/{r['episodes']}（{r['completion_rate']:.2%}）。
3. 数学确定改善 FAIL→PASS {pairs.get('FAIL/PASS',0)}，确定损害 PASS→FAIL {pairs.get('PASS/FAIL',0)}；格式改善 {s['format_improvements']}、退化 {s['format_degradations']}；含 UNVERIFIED 的配对 {sum(n for k,n in pairs.items() if 'UNVERIFIED' in k)}。缺失回执仍独立标记。
4. 两个机制的效果见下表；不存在可检验自然相关题收益的主集，不能声称两个机制均有独立自然泛化收益。
5. 控制成本和损害分别见自然控制层与辅助控制层，以及逐次工具参数、返回与最终成绩。控制题调用不自动判错。
6. 两次运行按预定顺序完整保留；第一次／第二次的配对三态矩阵记录在机器结果 repeat_pair_matrix。
7. G/R 分别消耗 {g['actor_requests']}/{r['actor_requests']} 次 Actor 请求、{g['worker_started']}/{r['worker_started']} 次 Worker 启动。峰时分类费率估计 ${g['peak_rate_estimate_usd']:.6f}/${r['peak_rate_estimate_usd']:.6f}，不是供应商实际账单；预留金额另列。
8. {decision}

|分层|题数|R−G 每题两次平均完成率差|家族聚类 95% 区间|
|---|---:|---:|---|
{chr(10).join(mechanisms)}

评分只读 answer，精确分数比较；格式失败不写成已确认数学错误。所有预纳入 episode 都在分母中。结果、缺失回执和最坏／最好边界见同目录 JSON。工具返回进入下一请求不等于内部推理使用已被因果证明。

历史获取、版本筛选与准备成本另见 Historical_Cost_Context.json 和准备报告。实际请求、答案锁、工具与预算回执保存在独立 Run 的 real_01/episodes 和 budget.jsonl。上一轮 24 局未改动、未重评分。
'''
    (v.OUT/'Artifact_Transfer_Result.md').write_text(text)
    return dict(status=result['status'],summary=result['summary'])

def main():
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','freeze','verify','run','report']);parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command=='prepare':result=v.prepare()
    elif args.command=='freeze':result=freeze()
    elif args.command=='verify':p=verify();result=dict(status='VERIFIED',protocol_sha256=fingerprint(p),budget=p['budget'])
    elif args.command=='run':
        if args.authorization is None:parser.error('--authorization is required')
        result=run(args.authorization)
    else:result=report()
    print(canonical(result))
if __name__=='__main__':main()
