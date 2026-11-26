"""Post-stop read-only reconciliation. Never sends, retries or settles a request."""
import collections
import datetime as dt
import json
from pathlib import Path
import prepare_frozen_package_transfer as p
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,require_lock
from failure_evo.math_bounded_protocol import validate_actor_messages
from run_multimechanism_natural import records,episode_folder

def audit():
    plan=p.verify();p.check_authorization(plan,p.RUN/'Authorization.json')
    ledger_path=p.LIVE/'budget.jsonl';ledger_before=p.sha(ledger_path)
    budget=p.account(plan);ledger=records(ledger_path)
    reserved={r['payload']['request_id']:r for r in ledger if r['kind']=='RESERVED'}
    unknown={r['payload']['request_id']:r for r in ledger if r['kind']=='UNKNOWN'}
    sends=collections.Counter(r['payload']['request_id'] for r in ledger if r['kind']=='NETWORK_SEND_STARTED')
    settled={r['payload']['request_id']:r for r in ledger if r['kind']=='SETTLED'}
    assert len(unknown)==1 and len(reserved)==9 and len(settled)==8
    assert sends==collections.Counter({rid:1 for rid in reserved})
    last_unknown=max(r['at'] for r in unknown.values())
    assert not any(r['kind']=='RESERVED' and r['at']>last_unknown for r in ledger)
    assert budget.snapshot()['tool_calls']==0
    tasks={r['task_id']:r for r in p.read(p.RUN/'Evaluation_Public_Tasks.json')}
    metadata={r['task_id']:r for r in p.read(p.RUN/'Evaluation_Metadata.json')}
    refs=p.read(p.RUN/'private/Evaluation_Scoring.json')
    requests=[];runs=[];uses={g:collections.Counter() for g in ('B','R')}
    for scheduled in p.read(p.RUN/'Schedule.json'):
        tid=scheduled['task_id'];repeat=scheduled['repeat']
        for group in ('B','R'):
            folder=episode_folder(p.LIVE,tid,repeat,group)
            journal=records(folder/'requests.jsonl')
            raw={r['payload']['request_id']:r['payload']['response'] for r in journal if r['kind']=='RAW_RESPONSE'}
            cached={r['payload']['request_id']:r['payload']['response'] for r in records(folder/'response_cache.jsonl')}
            emitted=[r['payload'] for r in journal if r['kind']=='NO_GOLD_REQUEST']
            assert len(raw)==len(cached)
            calls=[]
            for req in emitted:
                rid=req['request_id'];wire=req['wire'];body=validate_actor_messages(wire['messages'])
                assert body['problem']==tasks[tid]['problem']
                assert body['catalog']==p.prior.catalog(p.base() if group=='B' else p.enhanced())
                assert req['wire_sha256']==reserved[rid]['payload']['request_hash']
                assert fingerprint(wire)==req['wire_sha256']
                assert wire['model']==plan['actor_model'] and wire['temperature']==plan['temperature']
                assert wire['max_tokens']==plan['policy']['output_tokens']
                assert wire['thinking']==plan['thinking']
                state=budget.request_state(rid)
                assert state['status']==('unknown' if rid in unknown else 'settled')
                row=dict(request_id=rid,task_id=tid,repeat=repeat,group=group,
                    status='SEND_UNKNOWN' if rid in unknown else 'RECEIVED_USAGE_SETTLED',
                    wire_sha256=req['wire_sha256'],request_receipt=str(folder/'requests.jsonl'),
                    input_upper=reserved[rid]['payload']['input_upper'],
                    output_upper=reserved[rid]['payload']['output_upper'],
                    ledger_reservation_usd=reserved[rid]['payload']['cost_upper_microusd']/1e6,
                    no_resend=sends[rid]==1,public_projection_verified=True)
                uses[group]['attempted_requests']+=1
                uses[group]['ledger_reserved_usd']+=row['ledger_reservation_usd']
                if rid in raw:
                    u=raw[rid]['usage'];choice=raw[rid]['choices'][0]
                    assert raw[rid]['model']==plan['actor_model'] and choice['finish_reason']=='stop'
                    assert u['total_tokens']==u['prompt_tokens']+u['completion_tokens']
                    assert cached[rid]['text']==choice['message']['content']
                    row.update(usage=u,provider_response_id=raw[rid]['id'],
                        actual_model=raw[rid]['model'],system_fingerprint=raw[rid].get('system_fingerprint'),
                        finish_reason=choice['finish_reason'],
                        peak_uncached_usage_estimate_usd=(u['prompt_tokens']*.30+u['completion_tokens']*1.20)/1e6)
                    uses[group]['received_requests']+=1
                    uses[group]['input_tokens']+=u['prompt_tokens']
                    uses[group]['output_tokens']+=u['completion_tokens']
                    uses[group]['peak_uncached_known_usage_usd']+=row['peak_uncached_usage_estimate_usd']
                    try:action=json.loads(choice['message']['content'])
                    except (ValueError,TypeError):action={}
                    if action.get('action')=='call':calls.append(action)
                else:
                    assert rid in unknown and rid not in cached
                    start=next(r['at'] for r in ledger if r['kind']=='NETWORK_SEND_STARTED' and r['payload']['request_id']==rid)
                    row.update(usage=None,provider_response_id=None,
                        actual_model_response_unknown=True,actual_cost_unknown=True,
                        send_to_unknown_seconds=unknown[rid]['at']-start,
                        configured_socket_response_timeout_seconds=plan['network_policy']['response_timeout_seconds'],
                        last_trace='TimeoutError inside HTTPResponse.read -> chunked body -> SSL socket read; no complete response stored.')
                    uses[group]['unknown_requests']+=1
                    uses[group]['unknown_cost_reservation_usd']+=row['ledger_reservation_usd']
                requests.append(row)
            assert calls==[] and records(folder/'tools.jsonl')==[]
            score=p.read(folder/'score.json') if (folder/'score.json').exists() else None
            lock=p.read(folder/'Locked.json') if (folder/'Locked.json').exists() else None
            if score:
                assert lock is not None
                require_lock(lock,folder/'controller.jsonl')
                assert score['locked_sha256']==lock['locked_sha256']
                assert score['reference_sha256']==fingerprint(refs[tid])
                assert score['private_feedback_to_actor'] is False
                assert lock['gold_exposed'] is False
                for arm,digest in score['all_final_locks'].items():
                    other=p.read(episode_folder(p.LIVE,tid,repeat,arm)/'Locked.json')
                    assert other['locked_sha256']==digest
                state='COMPLETED_SCORED'
            elif any(r['request_id'] in unknown for r in emitted):state='INTERRUPTED_SEND_UNKNOWN'
            elif emitted:state='INCOMPLETE'
            else:state='NOT_STARTED'
            runs.append(dict(task_id=tid,repeat=repeat,group=group,
                sequence=scheduled['sequence'],stratum=metadata[tid]['primary_stratum'],
                execution_state=state,math_verdict=score['math_verdict'] if score else None,
                final_answer=lock['final_answer'] if lock else None,
                requests_attempted=len(emitted),responses_received=len(raw),worker_calls=0,
                autonomous_tool_selections=0,catalog_delivery_confirmed=bool(raw),
                catalog_transmission_unknown=bool(emitted) and not raw,
                score_ref=str(folder/'score.json') if score else None,
                lock_ref=str(folder/'Locked.json') if lock else None,
                request_ref=str(folder/'requests.jsonl') if emitted else None,
                family_id=metadata[tid]['family_id']))
    assert len(runs)==148 and len(requests)==9
    assert collections.Counter(r['execution_state'] for r in runs)=={
        'COMPLETED_SCORED':2,'INTERRUPTED_SEND_UNKNOWN':1,'NOT_STARTED':145}
    assert all(r['math_verdict']=='PASS' for r in runs if r['score_ref'])
    assert all(r['execution_state']=='NOT_STARTED' for r in runs if r['stratum']!='control')
    assert p.sha(ledger_path)==ledger_before
    no_learning=not any((p.LIVE/x).exists() for x in ('learning_channel','jobs','learning_jobs','learned_library'))
    assert no_learning
    snapshot=budget.snapshot()
    unknown_rows=[r for r in requests if r['status']=='SEND_UNKNOWN']
    final=dict(status='INTERRUPTED_SEND_UNKNOWN',all_scheduled_runs_completed=False,
        research_result='NOT_ESTIMABLE_INFRASTRUCTURE_INTERRUPTION',
        protocol_sha256=fingerprint(plan),frozen_tasks=37,scheduled_runs=148,
        related_opportunities_pre_run=dict(factorization=11,grid_2xn=2,related_tasks_executed=0,
            interpretation='Private pre-run opportunity assessment, not observed autonomous use. Original contest lineage incompletely recovered.'),
        execution_counts=dict(collections.Counter(r['execution_state'] for r in runs)),
        complete_B_R_repeats=1,complete_tasks_with_both_repeats=0,
        actual_model_requests=9,received_requests=8,send_unknown=1,
        teacher_requests=0,acquisition_requests=0,revision_requests=0,compiler_model_requests=0,
        formal_worker_calls=0,preparation_worker_calls=4,formal_host_scores=2,preparation_host_scores=7,
        operation_usage=[dict(operation_id=c['primitive_id'],entry_point=c['helper_name'],
            B_delivered_episodes=int(c['primitive_id'] in {b['primitive_id'] for b in p.base()}),
            R_delivered_episodes=1,autonomous_selections=0,executions=0,continuation_with_tool_result=0)
            for c in p.enhanced()],
        by_group={g:dict(v) for g,v in uses.items()},
        known_usage_difference={k:uses['R'][k]-uses['B'][k] for k in ('received_requests','input_tokens','output_tokens','peak_uncached_known_usage_usd')},
        attempted_request_difference=uses['R']['attempted_requests']-uses['B']['attempted_requests'],
        unknown_request_records=unknown_rows,actual_supplier_bill_usd=None,
        ledger_snapshot=snapshot,ledger_sha256=ledger_before,
        ledger_online_elapsed_to_stop_seconds=last_unknown-ledger[0]['at'],
        scoring_summary=dict(B=dict(PASS=1,FAIL=0,UNVERIFIED_scored=0,not_started=73,denominator=74),
            R=dict(PASS=1,FAIL=0,UNVERIFIED_scored=0,interrupted=1,not_started=72,denominator=74),
            confirmed_paired_gain=0,confirmed_paired_loss=0,confirmed_pass_difference=0,
            overall_missingness_bounds=[-73/74,73/74],related_missingness_bounds=[-1,1],
            control_missingness_bounds=[-47/48,47/48],
            inferential_effect='NOT_ESTIMABLE',
            bootstrap_note='The frozen raw aggregator yields[0,0] for confirmed-PASS counts, because every missing slot contributes0. This is not a confidence interval for the intended treatment effect and must not be interpreted as no effect. Missing-outcome bounds dominate.'),
        privacy=dict(all9_public_wires_validated=True,private_problem_labels_or_reference_not_projected=True,
            scored_after_both_locks=True,source_adapters_not_invoked=True),
        preservation=dict(frozen_sources_and_inputs_verified=True,closed_parent_files_verified=True,
            scoring_and_selection_unchanged=True,ledger_unmodified_by_audit=True),
        no_automatic_retry=True,no_new_network_calls_during_audit=True,no_additional_workers_during_audit=True,
        remaining_budget_reused=False,
        next_step='Do not diagnose nonuse or transfer from this run. First reconcile the one unknown request from a trustworthy provider receipt if obtainable; no replay or continuation under the unchanged global-stop protocol.',
        audit_code_sha256=p.sha(__file__))
    immutable(p.RUN/'postrun/Actual_Run_States.json',runs)
    immutable(p.RUN/'postrun/Request_Accounting_Audit.json',requests)
    immutable(p.RUN/'postrun/Interruption_Audit.json',final)
    observed=[r for r in runs if r['math_verdict']=='PASS']
    lines=['# 冻结技能包自然任务评价：发送未知中断','',
        '**本批未完成。第9次Actor请求在读取HTTP响应正文时超时，按冻结协议全局停止，未重发。148局中仅完成2局；1局中断、145局未启动。不能判断技能包的迁移收益。**','',
        '1. 事前找到13道可审计的自然使用机会（质因子11、2×n匹配2），但这些相关题均未运行。它们仍是事前适用判断，完整原题谱系未核定。',
        '2. Hamilton、质因子、酒店匹配自主调用均为0；两个共同旧工具也为0。仅一道控制题的B/R目录收到完整模型响应，不能据此判定用途识别失败。',
        '3. 没有正式参数构造、程序执行或工具返回续解证据。中断属于通信/基础设施，不是技能数学正确性失败。',
        '4. 第一控制题的一次B/R配对均PASS；没有任何一道题完成预定的两次配对。完整任务效果不可估计，不能把这一小段成绩当作全部评价。',
        '5. 本轮没有支持或否定自然迁移的结果；已验证draft保持原身份和范围，不因此修改算法、说明或任务。','',
        '## 全部冻结运行记录','',
        '| 分层 | 每组计划局数 | B：PASS／FAIL／已评分UNVERIFIED | R：PASS／FAIL／已评分UNVERIFIED | 未完成情况 |',
        '|---|---:|---|---|---|',
        '| 13道相关题 | 26 | 0／0／0 | 0／0／0 | B/R各26局未启动 |',
        '| 24道控制题 | 48 | 1／0／0 | 1／0／0 | B47局未启动；R1局中断、46局未启动 |',
        '| 合计 | 74 | 1／0／0 | 1／0／0 | 146局未完成 |','',
        '唯一完成的配对：math-train-intermediate_algebra-440，repeat0；两组最终answer均为3，锁定后评分PASS。omni-row-2652，repeat0，R/s0发送未知；其B组未开始。两个repeat仍按预定题内单位保留，没有“两次任意一次通过”的改口径。','',
        '按全部计划记录列示，B和R各1/74已确认PASS，这不是完整样本成功率的估计。已确认配对新增/损失均0；整体缺失结果允许差异范围约−98.65至+98.65个百分点，相关题为−100至+100个百分点。冻结原始聚合器中已确认PASS差的bootstrap[0,0]不能解释为真实处理效应的置信区间；本报告明确将效应标为不可估计。','',
        '## 发送未知的具体证据','',
        '请求：'+unknown_rows[0]['request_id'],'',
        '只有一次连接和一次发送标记；没有完整RAW_RESPONSE、响应ID、usage或可重放缓存。异常栈停在HTTPResponse.read的chunked正文读取，再由SSL socket读触发TimeoutError。无法知道供应商是否已完成计算及计费，不能按未发送处理。',
        f'配置的socket响应超时为120秒，发送标记至UNKNOWN事件的实际墙钟记录为{unknown_rows[0]["send_to_unknown_seconds"]:.3f}秒。该配置不是整次响应的独立墙钟截止；仅据此无法判断供应商实际计算耗时或长等待原因。本轮没有改超时、网络策略或冻结实现。','',
        '执行进程已以非零状态退出。Completion.json明确为INTERRUPTED_SEND_UNKNOWN且all_scheduled_runs_completed=false；原账本继续保留未知状态，未伪造费用结算或释放预留。','',
        '## 请求、tokens与费用','',
        '| 组别 | 尝试请求 | 完整响应 | 已知输入tokens | 已知输出tokens | 已知usage峰值未缓存估算 | 正式Worker |',
        '|---|---:|---:|---:|---:|---:|---:|',
        f'| B | 4 | 4 | {uses["B"]["input_tokens"]} | {uses["B"]["output_tokens"]} | USD{uses["B"]["peak_uncached_known_usage_usd"]:.8f} | 0 |',
        f'| R | 5 | 4，另1未知 | {uses["R"]["input_tokens"]}＋未知 | {uses["R"]["output_tokens"]}＋未知 | USD{uses["R"]["peak_uncached_known_usage_usd"]:.8f}＋未知 | 0 |','',
        f'已返回8次合计20231输入、2550输出、22781tokens，按冻结峰值未缓存费率估算USD{sum(v["peak_uncached_known_usage_usd"] for v in uses.values()):.8f}，不是供应商账单。R比B已知输入多5139、输出多78、已知估算多USD0.00163530，另有1次未知请求，不能称为完整B/R成本效应。',
        f'未知请求继续保留USD{unknown_rows[0]["ledger_reservation_usd"]:.6f}；账本总保守已收费或预留为USD{snapshot["charged_or_reserved_cost_microusd"]/1e6:.6f}，也不是实际支出。未超USD27授权；未使用额度不转作追加实验。','',
        '本轮Teacher／获取／修订／编译模型请求均0，正式Worker0、正式评分2；准备仍是4次Worker及7次夹具评分。历史训练、全部候选选择与修订费用单列在Historical_Costs.json，最后约USD0.14修订费用没有被当作从零获取成本。','',
        '## 完整性与后续边界','',
        '9份实际构造请求均核验为冻结公开投影；B/R的Actor配置和目录身份一致于协议。评分绑定双方最终锁定哈希，私有参考、适用标签和来源适配器未送模型。原学习Run、候选源码、冻结任务、评分与预算规则保持不变。未知后无新请求。',
        '该批应按基础设施中断解释，不能转写为技能零收益或泛化失败。恢复前需要对未知请求做可信回执核对并明确后续中断处理；现冻结协议不允许自动跳过它继续或重发。当前未启动任何恢复实验。','',
        '机器证据：postrun/Actual_Run_States.json（全部148局）、postrun/Request_Accounting_Audit.json（9次请求）、postrun/Interruption_Audit.json；原始聚合结果Frozen_Package_Transfer_Result.json和完整日志均保留。','',
        '协议SHA：'+fingerprint(plan)]
    (p.OUT/'Frozen_Package_Transfer_Result.md').write_text('\n'.join(lines)+'\n')
    p.verify()
    assert p.sha(ledger_path)==ledger_before
    sealpaths=[p.LIVE/'Completion.json',p.OUT/'Frozen_Package_Transfer_Result.md',
        p.OUT/'Frozen_Package_Transfer_Result.json',p.RUN/'postrun/Actual_Run_States.json',
        p.RUN/'postrun/Request_Accounting_Audit.json',p.RUN/'postrun/Interruption_Audit.json',ledger_path]
    immutable(p.RUN/'Interruption_Report_Seal.json',dict(protocol_sha256=fingerprint(plan),
        files={str(f.relative_to(p.REPO)):p.sha(f) for f in sealpaths},
        audit_script=str(Path(__file__).resolve()),audit_script_sha256=p.sha(__file__)))
    return dict(status=final['status'],completed_runs=2,interrupted_runs=1,not_started=145,
        requests=9,received=8,unknown=1,formal_workers=0,unknown_reservation_preserved=True)

if __name__=='__main__':print(canonical(audit()))
