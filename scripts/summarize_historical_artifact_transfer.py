#!/usr/bin/env python3
"""Read-only postprocessing of the unchanged frozen Actor experiment.

No model, Worker, new scoring, candidate editing, or learning-store mutation.
Private answers are never read here; use original post-lock score receipts.
"""
import json
import re
import sys
from collections import Counter
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'FlowEvo/src'),str(REPO/'scripts')]
import prepare_historical_artifact_increment as driver
from failure_evo.contracts import canonical, fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_actor_tools import parse_action
from failure_evo.persistent_budget import PersistentBudget

LABEL='EXPLORATORY_EXPOSED_DESIGN_TRANSFER'

def public_panel(task):
    text=task['problem'];lower=text.lower()
    if 'smallest numerical value' in lower:category='CONTROL_MINIMUM'
    elif 'largest numerical value' in lower:category='CONTROL_MAXIMUM'
    elif 'how many full parenthesizations' in lower:category='CONTROL_FORMS'
    else:
        if 'how many distinct values' not in lower and 'how many values' not in lower:raise ValueError('UNCLASSIFIED_PUBLIC_TARGET')
        category='COUNT_TARGET'
    normalized=re.sub(r'\\+(?:cdot|times)', '*',text).replace('×','*').replace('−','-')
    expressions=re.findall(r'\d+(?:\s*[+*\-]\s*\d+)+',normalized)
    if len(expressions)!=1:raise ValueError('PUBLIC_PARAMETER_AUDIT_UNCERTAIN')
    tokens=re.findall(r'\d+|[+*\-]',expressions[0])
    return dict(task_id=task['task_id'],panel=category,source_lineage_id='legacy-source-failure-index:7',
        natural_task=False,parameterized=True,previously_exposed=True,
        public_arguments=dict(nums=list(map(int,tokens[::2])),ops=tokens[1::2]))

def pair_state(g,r):
    if type(g) is not bool or type(r) is not bool:return 'UNVERIFIED_PAIR'
    return 'BOTH_SUCCESS' if g and r else 'R_ONLY' if r else 'G_ONLY' if g else 'BOTH_FAIL'

def usage_cost(usage):
    """Comparable rate estimate, never called a billed amount."""
    prompt=usage.get('prompt_tokens',0);out=usage.get('completion_tokens',0)
    hit=usage.get('prompt_cache_hit_tokens',0)
    if type(hit) is not int or not 0<=hit<=prompt:hit=0
    peak=(hit*.006+(prompt-hit)*.30+out*1.20)/1e6
    return dict(peak_rate_estimate_usd=peak,offpeak_rate_estimate_usd=peak/2,
        cache_tokens_reported='prompt_cache_hit_tokens' in usage,
        provider_billed_cost_usd=None)

def records(path):return EvidenceStore(path).records() if Path(path).exists() else []
def payloads(rows,kind):return [r['payload'] for r in rows if r['kind']==kind]
def ref(path):return str(Path(path).relative_to(REPO))

def summarize():
    plan=driver.verify();root=driver.RUN;live=root/'real_01'
    if not live.exists():raise RuntimeError('REAL_RUN_NOT_STARTED')
    reporting=driver.read(root/'Reporting_Plan.json')
    panel={r['task_id']:r for r in reporting['tasks']}
    tasks=driver.read(root/'Stage2_Public_Tasks.json')
    assert set(panel)=={t['task_id'] for t in tasks}
    artifact=driver.read(root/'Artifact_Manifest.json');card=driver.read(root/'import_result.json')['compiled_operations'][0]
    req_rows=records(live/'requests.jsonl');tool_rows=records(live/'tools.jsonl');budget_rows=records(live/'budget.jsonl')
    states,_=PersistentBudget._state(budget_rows)
    req={p['request_id']:p for p in payloads(req_rows,'NO_GOLD_REQUEST')}
    received={p['request_id']:p['response'] for p in payloads(req_rows,'RAW_RESPONSE')}
    worker_start={p['call_id']:p for p in payloads(tool_rows,'FROZEN_CALL_STARTED')}
    worker_done={p['call_id']:p for p in payloads(tool_rows,'FROZEN_CALL_FINISHED')}
    request_evidence=[];call_evidence=[];episodes=[];pairs=[]
    for task in tasks:
        tid=task['task_id'];correct={}
        for group in ('G','R'):
            eid=group+'/'+tid;folder=live/group/tid
            controller=records(folder/'controller.jsonl');score_rows=records(folder/'scores.jsonl')
            locks=payloads(controller,'MATH_ANSWER_LOCKED');scores=payloads(score_rows,'MATH_PRIVATE_SCORE')
            if len(locks)>1 or len(scores)>1:raise ValueError('MULTIPLE_LOCK_OR_SCORE')
            lock=locks[0] if locks else None;score=scores[0] if scores else None
            if lock and fingerprint({k:v for k,v in lock.items() if k!='locked_sha256'})!=lock['locked_sha256']:raise ValueError('LOCK_DRIFT')
            if score and (not lock or score['locked_sha256']!=lock['locked_sha256']):raise ValueError('UNBOUND_SCORE')
            correct[group]=score.get('correct') if score else None
            sent_ids=[rid for rid in req if rid.startswith(eid+'/s')]
            actor_ids=[rid for rid,s in states.items() if rid.startswith(eid+'/s') and s['kind']=='model' and s['status']!='not_sent']
            shown=False;episode_calls=[];input_tokens=0;output_tokens=0;total_tokens=0;peak=0;offpeak=0
            for rid in sorted(sent_ids,key=lambda x:int(x.rsplit('/s',1)[1])):
                prepared=req[rid];body=json.loads(prepared['wire']['messages'][1]['content'])
                raw=received.get(rid);state=states.get(rid,{})
                catalog=body['catalog'];delivered=raw is not None
                shown |= delivered and any(c['operation_id']==card['primitive_id'] for c in catalog)
                usage=raw.get('usage',{}) if raw else {};cost=usage_cost(usage)
                if raw:
                    input_tokens+=usage.get('prompt_tokens',0);output_tokens+=usage.get('completion_tokens',0)
                    total_tokens+=usage.get('total_tokens',0);peak+=cost['peak_rate_estimate_usd'];offpeak+=cost['offpeak_rate_estimate_usd']
                request_evidence.append(dict(run_id=plan['run_id'],task_id=tid,group=group,repeat=1,request_id=rid,
                    wire_sha256=prepared['wire_sha256'],model=raw.get('model') if raw else prepared['wire']['model'],
                    response_received=delivered,budget_status=state.get('status','NOT_RESERVED'),usage=usage,
                    cost=cost,reference=ref(live/'requests.jsonl'),budget_reference=ref(live/'budget.jsonl')))
                if not raw:continue
                try:action=parse_action(raw['choices'][0]['message']['content'])
                except (KeyError,TypeError,ValueError):continue
                if action['action']!='call':continue
                step=int(rid.rsplit('/s',1)[1]);call_id=eid+'/tool'+str(step)
                start=worker_start.get(call_id);done=worker_done.get(call_id)
                returned=done['public_result'] if done else None
                next_id=eid+'/s'+str(step+1);followup=req.get(next_id)
                transcript=json.loads(followup['wire']['messages'][1]['content'])['transcript'] if followup else []
                feedback=transcript[-1]['feedback'] if transcript else None
                if returned is None and lock:
                    matches=[row['feedback'] for row in lock.get('public_transcript',[]) if row['actor']==raw['choices'][0]['message']['content']]
                    returned=feedback or (matches[-1] if matches else None)
                included=bool(followup and feedback is not None and returned==feedback)
                delivered_to_actor=True if included and next_id in received else 'UNKNOWN' if included and states.get(next_id,{}).get('network_send_started') else False
                row=dict(run_id=plan['run_id'],task_id=tid,group=group,repeat=1,
                    actor_request_id=rid,call_id=call_id,operation_id=action['operation_id'],
                    source_sha256=artifact['source_sha256'] if action['operation_id']==card['primitive_id'] else None,
                    dependency_sha256=artifact['dependency_sha256'] if action['operation_id']==card['primitive_id'] else None,
                    contract_sha256=artifact['contract_sha256'] if action['operation_id']==card['primitive_id'] else None,
                    arguments=action['arguments'],parameters_match_public_expression=action['arguments']==panel[tid]['public_arguments'],
                    requested_quantity_matches_operation=panel[tid]['panel']=='COUNT_TARGET',
                    shown_before_selection=shown,worker_start_recorded=start is not None,
                    worker_response_received=done is not None,worker_status=done['worker_status'] if done else 'NOT_EXECUTED_OR_UNKNOWN',
                    returned_value=(done['public_result'].get('value') if done else None),public_feedback=returned,
                    result_in_followup_wire=included,result_delivered_to_actor=delivered_to_actor,
                    followup_request_id=next_id if followup else None,followup_response_received=next_id in received,
                    elapsed_time=done.get('seconds',0) if done else None,worker_compute_seconds=done.get('worker_seconds') if done else None,
                    budget_receipt=dict(path=ref(live/'budget.jsonl'),request_id=call_id,status=states.get(call_id,{}).get('status','NOT_RESERVED')),
                    evidence_ref=ref(live/'tools.jsonl'),complete_task_correct=correct[group])
                call_evidence.append(row);episode_calls.append(row)
            score_status=score.get('status') if score else 'NOT_SCORED'
            episodes.append(dict(task_id=tid,group=group,repeat=1,panel=panel[tid]['panel'],
                locked=bool(lock),lock_sha256=lock.get('locked_sha256') if lock else None,
                task_correct=correct[group],score_status=score_status,
                scoring_verdict='CORRECT' if correct[group] is True else 'INCORRECT' if correct[group] is False else 'UNVERIFIED',
                actor_status=lock.get('actor_status') if lock else 'NOT_LOCKED',final_output=lock.get('final_output') if lock else None,
                operation_shown=shown,actor_requests=len(actor_ids),received_responses=sum(rid in received for rid in sent_ids),
                input_tokens=input_tokens,output_tokens=output_tokens,total_tokens=total_tokens,
                operation_selections=len(episode_calls),worker_calls=sum(c['worker_response_received'] for c in episode_calls),
                normal_returns=sum(c['worker_status']=='OK' for c in episode_calls),
                returned_then_followup=sum(c['worker_status']=='OK' and c['result_delivered_to_actor'] is True for c in episode_calls),
                worker_wall_seconds=sum(c['elapsed_time'] or 0 for c in episode_calls),
                peak_rate_estimate_usd=peak,offpeak_rate_estimate_usd=offpeak,
                model_cost_reservation_usd=sum(states[r]['cost_upper_microusd'] for r in actor_ids)/1e6,
                unknown_requests=[r for r in actor_ids if states[r]['status']!='settled'],
                controller_receipt=ref(folder/'controller.jsonl'),score_receipt=ref(folder/'scores.jsonl')))
        pairs.append(dict(task_id=tid,panel=panel[tid]['panel'],repeat=1,G=correct['G'],R=correct['R'],pair_state=pair_state(correct['G'],correct['R'])))
    totals={}
    additive=['actor_requests','received_responses','input_tokens','output_tokens','total_tokens','operation_selections',
              'worker_calls','normal_returns','returned_then_followup','worker_wall_seconds','peak_rate_estimate_usd',
              'offpeak_rate_estimate_usd','model_cost_reservation_usd']
    for group in ('G','R'):
        group_rows=[r for r in episodes if r['group']==group]
        totals[group]={key:sum(r[key] for r in group_rows) for key in additive}
        totals[group].update(successes=sum(r['task_correct'] is True for r in group_rows),
            incorrect=sum(r['task_correct'] is False for r in group_rows),unverified=sum(r['task_correct'] is None for r in group_rows),
            tasks_with_operation_shown=sum(r['operation_shown'] for r in group_rows),
            tasks_with_worker_call=sum(r['worker_calls']>0 for r in group_rows),
            count_successes=sum(r['task_correct'] is True and r['panel']=='COUNT_TARGET' for r in group_rows),
            control_successes=sum(r['task_correct'] is True and r['panel']!='COUNT_TARGET' for r in group_rows))
    summary=dict(classification=LABEL,run_id=plan['run_id'],protocol_sha256=fingerprint(plan),
        status='COMPLETE' if all(e['locked'] and e['score_status']!='NOT_SCORED' for e in episodes) else 'INCOMPLETE',
        natural_tasks=0,parameterized_tasks=12,known_original_lineages=1,repeats=1,
        paired_counts=dict(Counter(p['pair_state'] for p in pairs)),groups=totals,
        R_minus_G={k:totals['R'][k]-totals['G'][k] for k in additive},
        task_ids_R_only=[p['task_id'] for p in pairs if p['pair_state']=='R_ONLY'],
        task_ids_G_only=[p['task_id'] for p in pairs if p['pair_state']=='G_ONLY'],
        target_mismatch_selections=sum(not c['requested_quantity_matches_operation'] for c in call_evidence if c['group']=='R'),
        parameter_mismatch_selections=sum(not c['parameters_match_public_expression'] for c in call_evidence if c['group']=='R'),
        unknown_model_requests=[rid for rid,s in states.items() if s['kind']=='model' and s['status'] not in {'settled','not_sent'}],
        unknown_worker_calls=[rid for rid,s in states.items() if s['kind']=='tool' and s['status'] not in {'settled','not_sent'}],
        teacher_requests=0,actual_billed_cost_usd=None,
        cost_interpretation='Usage from provider. Comparable rate estimates and ledger reservations are not billed charges.',
        preparation=driver.read(root/'prepared.json'),historical_cost=driver.read(root/'Historical_Cost_Context.json'))
    out=driver.OUT;out.mkdir(exist_ok=True)
    for name,value in [('Artifact_Transfer_Result.json',dict(summary=summary,pairs=pairs,episodes=episodes)),
                       ('Artifact_Transfer_Calls.json',call_evidence),('Artifact_Transfer_Requests.json',request_evidence)]:
        (out/name).write_text(canonical(value)+'\n')
    table='\n'.join(f"|{i+1}|{p['task_id']}|{p['panel']}|{p['G']}|{p['R']}|{p['pair_state']}|" for i,p in enumerate(pairs))
    g=totals['G'];r=totals['R'];counts=summary['paired_counts'];delta=summary['R_minus_G']
    if summary['status']!='COMPLETE':decision='运行尚未完成；保留已发送请求与未知状态，不据部分结果改程序或换题。'
    elif r['tasks_with_worker_call']==0:decision='工具已展示但未建立实际调用。最多另议一次有界使用诊断，不继续围绕本题调 Prompt。'
    elif counts.get('R_ONLY',0)>counts.get('G_ONLY',0) or (g['successes']==r['successes'] and delta['peak_rate_estimate_usd']<0):
        decision='当前探索面板观察到增量，值得下一轮纳入不同机制并使用独立自然题验证；本轮不证明稳定泛化或失败经验优于其他学习信息。'
    else:decision='当前面板未显示净增量，先依据选择、参数、续解与成本记录判断使用方式；结束本批，不改此程序或反复调整 Prompt。'
    text=f'''# 历史学习产物增量实验结果

**{LABEL}** · {summary['status']}

本协议只有一个已冻结历史计数产物。R 在 12 题中的 {r['tasks_with_worker_call']} 题真实执行它，共 {r['worker_calls']} 次；正常返回 {r['normal_returns']} 次，返回进入后续已收到响应的 Actor 请求 {r['returned_then_followup']} 次。后者不等于已证明模型在推理中使用了返回值。

完整任务成功 G {g['successes']}/12、R {r['successes']}/12；8 个计数题分别 {g['count_successes']}/8、{r['count_successes']}/8；4 个其他目标量任务分别 {g['control_successes']}/4、{r['control_successes']}/4。明确评分配对中仅 R 成功 {counts.get('R_ONLY',0)}，仅 G 成功 {counts.get('G_ONLY',0)}；不可靠或缺少评分的配对 {counts.get('UNVERIFIED_PAIR',0)}，单列而不强算失败。目标量不匹配的 R 选择 {summary['target_mismatch_selections']} 次，参数与公开表达式不一致的选择 {summary['parameter_mismatch_selections']} 次。

{decision}

## 调用与完整任务证据

|顺序|任务|公开目标分类|G 正确|R 正确|配对状态|
|---|---|---|---|---|---|
{table}

逐次调用见 `Artifact_Transfer_Calls.json`，逐请求见 `Artifact_Transfer_Requests.json`，完整任务与评分回执引用见 `Artifact_Transfer_Result.json`。原 `real_01` 运行文件、锁定答案和私有评分不改写。

## 本轮成本

|指标|G|R|R−G|
|---|---:|---:|---:|
|Actor 请求|{g['actor_requests']}|{r['actor_requests']}|{delta['actor_requests']}|
|输入 tokens|{g['input_tokens']}|{r['input_tokens']}|{delta['input_tokens']}|
|输出 tokens|{g['output_tokens']}|{r['output_tokens']}|{delta['output_tokens']}|
|总 tokens|{g['total_tokens']}|{r['total_tokens']}|{delta['total_tokens']}|
|Worker 调用|{g['worker_calls']}|{r['worker_calls']}|{delta['worker_calls']}|
|Worker 宿主时间（秒）|{g['worker_wall_seconds']:.4f}|{r['worker_wall_seconds']:.4f}|{delta['worker_wall_seconds']:.4f}|
|按高峰价格和实际 usage 估算（USD）|{g['peak_rate_estimate_usd']:.6f}|{r['peak_rate_estimate_usd']:.6f}|{delta['peak_rate_estimate_usd']:.6f}|
|账本模型费用预留（USD）|{g['model_cost_reservation_usd']:.6f}|{r['model_cost_reservation_usd']:.6f}|{delta['model_cost_reservation_usd']:.6f}|

价格估算采用 2026-11-21 核对的 [DeepSeek 官方费率](https://api-docs.deepseek.com/quick_start/pricing/)，有缓存命中用其报告值，没有则按未缓存估算。低峰估算为表中一半；未核验供应商实际扣费，预留和价格估算不称为实际账单，完整 usage 保留。未知请求保留全额预留。Teacher 请求 0。

历史获取／选择：整个 P2 归纳及三个候选合计 4 次请求、88,774 tokens、15 次 Worker 调用，账本预留 $3.623715，不仅是最后选中的一次生成；此前失败获取及共享工程无法完整归属，详见 `Historical_Cost_Context.json`。P3 共享功能筛选另有 156 次 Worker 调用，后续历史审查还有 17 次诊断执行，均不归入本轮推理收益。第一阶段包装／验收为 3 次真实 Worker、0 次付费模型；本轮只读预检没有新 Worker。

全部 12 题是已曝光参数化 Design 案例，同一已知旧谱系，非独立自然题。结果不证明失败学习优于 Task-only／成功经验，也不是前瞻性全自动累积学习实验。
'''
    (out/'Artifact_Transfer_Result.md').write_text(text)
    print(canonical({k:summary[k] for k in ['classification','status','paired_counts','groups','R_minus_G','task_ids_R_only','task_ids_G_only','unknown_model_requests','unknown_worker_calls']}))

if __name__=='__main__':summarize()
