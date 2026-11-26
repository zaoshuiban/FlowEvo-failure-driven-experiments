"""Read-only evidence audit and closeout writing; no model/Worker/selection entry."""
import json
from pathlib import Path
import prepare_acquisition_loop_repair as prep
import acquisition_loop_revision as rev
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import write_json

p=prep.p


def ledger(path):
    rows=[json.loads(x) for x in path.read_text().splitlines()]
    # Validate the chain independently of reported aggregate counts.
    previous='0'*64
    for row in rows:
        assert row['previous_hash']==previous
        assert row['record_hash']==fingerprint({k:v for k,v in row.items() if k!='record_hash'})
        previous=row['record_hash']
    reserved={r['payload']['request_id']:dict(r['payload'],reserved_at=r['at']) for r in rows if r['kind']=='RESERVED'}
    settled={r['payload']['request_id']:dict(r['payload'],settled_at=r['at']) for r in rows if r['kind']=='SETTLED'}
    assert set(reserved)==set(settled)
    return dict(rows=rows,reserved=reserved,settled=settled,
        model_calls=sum(v['kind']=='model' for v in reserved.values()),
        workers=sum(v['kind']=='tool' for v in reserved.values()),
        worker_ms=sum(settled[k].get('tool_milliseconds',0) for k,v in reserved.items() if v['kind']=='tool'),
        elapsed_seconds=rows[-1]['at']-rows[0]['at'],
        unknown=sum(r['kind']=='UNKNOWN' for r in rows))


def closeout():
    plan=prep.verify();prep.check_authorization(plan,p.RUN/'Authorization.json')
    completion=p.read(p.LIVE/'Completion.json')
    assert completion['status']=='CLOSED'
    online=ledger(p.LIVE/'budget.jsonl');offline=ledger(p.RUN/'offline/budget.jsonl')
    assert online['model_calls']==6 and online['workers']==45 and offline['workers']==12
    assert not online['unknown'] and not completion['budget']['unknown_or_pending_requests']
    receipts=[];attempts=[];qualified=[];wire_checks=[];sequential=[]
    for job,tid in p.SOURCES.items():
        event=p.read(p.RUN/'sources'/f'{job}.json')
        result=p.read(p.LIVE/'jobs'/job/'Result.json')
        for attempt in range(result['attempts']):
            folder=p.LIVE/'jobs'/job/f'attempt_{attempt}'
            channel=p.LIVE/'channel/requests/acquire'/job/'teacher'/str(attempt+1)
            raw=p.read(folder/'Full_Provider_Response.json')
            checked=p.read(folder/'Checks.json');validation=p.read(folder/'Validation.json')
            candidate=checked['candidate']
            receipt=p.read(channel/'receipt.json');wire=p.read(channel/'request.json')
            assert raw==p.read(channel/'response.json')
            assert wire==p.read(folder/'Teacher_Wire_Preview.json')
            assert receipt['wire_sha256']==fingerprint(wire)
            assert not receipt['dry'] and receipt['model_response']=='deepseek-v4-pro'
            assert wire['model']==plan['teacher_model'] and wire['max_tokens']==12288
            assert raw['choices'][0]['finish_reason']=='stop'
            assert checked['identity']['source_sha256']==fingerprint_source(candidate['code'])
            original=json.loads(raw['choices'][0]['message']['content'])
            assert candidate['code'].encode()==original['code'].encode()
            assert candidate['source_adapter_code'].encode()==original['source_adapter_code'].encode()
            body=json.loads(wire['messages'][1]['content'])
            assert body['source']==event['public_source']
            assert body['allowed_training_reference']['facts']==p.read(p.RUN/'Training_References.json')[job]
            assert not forbidden_key(body)
            if attempt==0:
                assert wire==p.read(p.RUN/'Teacher_Request_Previews'/f'{job}.json')
            else:
                before=p.LIVE/'jobs'/job/'attempt_0'
                expected=p.read(before/'Validation.json')['public_feedback']
                assert body['revision']['actual_feedback']==expected
                assert body['revision']['previous_delivery']['provider_response_sha256']==fingerprint(p.read(before/'Full_Provider_Response.json'))
                key='acquire/'+job+'/teacher/2'
                completed=[online['settled'][k]['settled_at'] for k,v in online['reserved'].items()
                           if v['kind']=='tool' and '/'+job+'/attempt_0/' in k]
                assert completed and max(completed)<online['reserved'][key]['reserved_at']
                sequential.append(dict(job_id=job,prior_worker_checks_completed_before_revision=True,
                    latest_worker_settled_at=max(completed),revision_reserved_at=online['reserved'][key]['reserved_at'],
                    exact_feedback_sha256=fingerprint(expected)))
            if job=='job_3':
                old_reports=body['archive_feedback']['archival_checks']
                assert [v['parse']['char_offset'] for v in old_reports]==[8528,9321]
                assert all(v['parse']['error_type']=='JSONDecodeError' for v in old_reports)
                assert all(all(c['status']=='NOT_EVALUATED' for c in v['checks'].values()) for v in old_reports)
                for index,item in enumerate(body['archived_deliveries']):
                    prior=p.read(p.RUN/'archive/job_3'/f'attempt_{index}'/'Full_Provider_Response.json')
                    assert item['complete_original_content']==prior['choices'][0]['message']['content']
                wire_checks.append(dict(request_id=receipt['request_id'],wire_sha256=fingerprint(wire),
                    original_complete_contents_preserved=True,root_types_positions_contexts_preserved=True,
                    sent_and_response_received=True,receipt_ref=str(channel/'receipt.json')))
            receipts.append(receipt)
            s=validation['source'];cases=validation['parameter_checks']
            ablation=validation['return_ablation'];compiled=validation['compiled']
            attempts.append(dict(job_id=job,task_id=tid,attempt=attempt+1,identity=checked['identity'],
                provider_response_ref=str(folder/'Full_Provider_Response.json'),wire_ref=str(channel/'request.json'),
                parser=checked['parse'],static_checks={k:v for k,v in checked['checks'].items() if k!='usage_guide'},
                source=dict(worker_executed=bool(s.get('execution')),entry_returned=s.get('exported_entry_returned',False),
                    answer=s.get('source_answer'),verdict=s.get('math_verdict','NOT_EXECUTED'),
                    source_argument_mapping=s.get('source_argument_mapping_verified'),
                    guard_error='SOURCE_CALL_ARGUMENTS_DIFFER_FROM_VALIDATED_BINDING' if 'SOURCE_CALL_ARGUMENTS_DIFFER_FROM_VALIDATED_BINDING' in s.get('execution',{}).get('stderr','') else None,
                    reason=s.get('reason'),receipt=str(folder/'source.json') if s.get('execution') else None),
                parameters=[dict(label=c['case']['label'],arguments=c['case']['arguments'],
                    expected=c['case'].get('expected'),expected_error=c['case'].get('expected_error'),
                    actual=c.get('output'),passed=c['passed'],status=c['status'],
                    unsupported=c['case'].get('unsupported',False),worker_identity=c.get('execution',{}).get('identity')) for c in cases],
                parameter_passes=sum(c['passed'] for c in cases),parameter_checks=len(cases),
                return_dependency_verified=bool(ablation and ablation['math_verdict']!='PASS' and s.get('passed')),
                compiled_binding_passed=bool(compiled and compiled['passed']),qualified=validation['passed'],
                semantic_review=validation['semantic_review'],validation_ref=str(folder/'Validation.json'),
                correct_training_reference_was_visible=True))
            if validation['passed']:
                assert ablation and ablation['math_verdict']!='PASS' and compiled['passed']
                trace=p.read(folder/'Compiler_Public_Trace.json');assert not forbidden_key(trace)
                card=compiled['card']
                assert p.sha(card['code_path'])==checked['identity']['source_sha256']
                assert card['status']=='draft' and card==result['card']
                qualified.append(dict(job_id=job,task_id=tid,
                    actual_mechanism='bounded_prime_factorization' if job=='job_1' else 'grid_2xn_perfect_matching_count',
                    status='VALIDATED_RESTRICTED_DRAFT',independent_training_sources=1,
                    card=card,identity=checked['identity'],usage_guide=candidate['usage_guide'],
                    source_evidence_id=event['evidence_id'],source_lineage_id=event['source_lineage_id'],
                    model_request_receipt=str(channel/'receipt.json'),candidate_ref=str(folder/'Checks.json'),
                    source_verification=str(folder/'source.json'),parameter_and_scope_verification=str(folder/'Validation.json'),
                    return_ablation=str(folder/'source_return_none.json'),compiled_binding=str(folder/'Compiled_Call.json'),
                    allowed_permission=compiled['permission'],future_evaluation_permission_granted=False))
    assert len(qualified)==completion['qualified_skills']==2
    assert all(not (p.RUN/name).exists() for name in ['Panel_Freeze.json','selection/Public_Candidates.json','Evaluation_Public_Tasks.json'])
    assert not list(p.LIVE.glob('episodes/**/*'))
    input_tokens=sum(x['usage']['input_tokens'] for x in receipts)
    output_tokens=sum(x['usage']['output_tokens'] for x in receipts)
    cost=sum(x['price_bound_microusd'] for x in receipts)
    assert input_tokens+output_tokens==completion['budget']['charged_or_reserved_tokens']
    assert cost==completion['budget']['charged_or_reserved_cost_microusd']
    accounting=dict(teacher_requests=6,teacher_requests_per_job=2,actor_requests=0,compiler_model_requests=0,
        input_tokens=input_tokens,output_tokens=output_tokens,total_tokens=input_tokens+output_tokens,
        provider_models=sorted({r['model_response'] for r in receipts}),
        provider_system_fingerprints=sorted({r['system_fingerprint'] for r in receipts}),
        model_config=plan['teacher_config'],all_finish_reasons_stop=True,
        online_workers=online['workers'],archive_workers=offline['workers'],total_workers=online['workers']+offline['workers'],
        worker_ms=dict(archive=offline['worker_ms'],online=online['worker_ms'],total=offline['worker_ms']+online['worker_ms']),
        ledger_online_elapsed_seconds=online['elapsed_seconds'],
        provider_wait_seconds=sum(r['seconds'] for r in receipts),
        settled_peak_bound_usd=cost/1e6,usage_peak_estimate_usd=(input_tokens*132+output_tokens*396)/100000000,
        price_kind='Peak uncached rate applied to observed provider usage, rounded up per request; not actual supplier invoice.',
        actual_supplier_bill_usd=None,fee_cap_usd=4,all_requests_settled=True,send_unknown=0,
        connection_attempts=completion['budget']['connection_attempts'],no_automatic_retries=True,
        historical_costs='These are new-run costs only. Earlier200-task training and archived candidate acquisition are not reallocated or represented as free.')
    immutable(p.RUN/'Qualified_Draft_Manifest.json',dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),
        qualified_count=2,artifacts=qualified,unqualified=['finite_state_absorption_probability'],
        no_global_activation=True,source_bytes_model_original=True))
    disclosure=dict(version='training-reference-disclosure-v1',training_reference_visible=True,
        source_correct_answers_visible={'omni-row-709':'1200974','omni-row-457':'1156','omni-row-2363':'20/31'},
        permission='Current user task sections4/5 and matched new-run authorization.',
        supplied='Public source, archived real attempts, real Worker feedback, exact allowed training references and counterexamples/recovery explanations.',
        forbidden_material_not_projected=['future tasks/answers','private scorer implementation','VerifierFeedback.executed_code'],
        legacy_receipt_note='MathSourceValidator writes host_reference_visible_to_model=false because its callback is not directly projected. This inherited flag is NOT a claim that this run hid the training answer: the allowed_training_reference wire field explicitly disclosed it. This disclosure supersedes that interpretation; raw receipts remain unchanged.',
        no_claim='No pure-failure-information, no-reference learning, failure-over-success advantage, or future-transfer result is established.')
    immutable(p.RUN/'Training_Reference_Disclosure.json',disclosure)
    rules=p.parent.RUN/'Panel_Selection_Rules.json'
    handoff=dict(status='READY_FOR_SEPARATELY_FROZEN_EVALUATION_PREPARATION',future_screening_started=False,
        new_actor_authorization=False,new_actor_requests=0,
        acquired_manifest_ref=str(p.RUN/'Qualified_Draft_Manifest.json'),
        acquired_manifest_sha256=p.sha(p.RUN/'Qualified_Draft_Manifest.json'),
        actual_new_mechanisms=[x['actual_mechanism'] for x in qualified],
        excluded_increment='Absorption candidate is not qualified and must not enter an Actor package.',
        existing_plan_ref=str(rules),existing_plan_sha256=p.sha(rules),
        prior_group_definition=dict(B='Original frozen L0 with its two old operations',
            R='Same L0 + unchanged prior Hamilton draft + these two new validated drafts, as specified by the existing plan'),
        scope_correction='Hotel operation is2xn grid perfect matching only. Do not label arbitrary restricted-bijection tasks applicable. Factorization requires all prime factors within declared bound.',
        proposed_upper_limits=dict(related_per_actual_mechanism=16,ordinary_controls=24,tasks=56,
            groups=2,repeats=2,full_runs=224,actor_requests=896,worker_calls=448),
        quota_policy='56 is only an upper bound. Shrink if independently identified unexposed natural tasks in the actual contracts are insufficient. No generated substitutes, baseline-failure selection or exposure recycling.',
        exposure_policy='Continue excluding old200 training, old200 evaluated future, all previously exposed/reserved identities, near duplicates and source families.',
        scope_permission='Drafts remain training-support only. A new evaluation run must freeze package, task list, budget and scoped evaluation permission before any Actor execution.',
        no_new_screening_or_api_request=True,old_or_current_unused_budget_reusable=False)
    immutable(p.RUN/'Next_Evaluation_Handoff.json',handoff)
    audit=dict(status='CLOSED_ENGINEERING_LOOP_COMPLETE_TWO_QUALIFIED_DRAFTS',
        protocol_sha256=fingerprint(plan),parent_preservation=p.preserve(),
        frozen_sources_and_inputs_match=True,archive_responses=6,archive_complete_json=4,archive_invalid_json=2,
        archive_unique_programs_executed=2,archived_candidate_and_adapter_bytes_preserved=True,
        all_new_candidate_and_adapter_bytes_match_provider=True,
        source_and_compiler_payload_private_boundary_verified=True,
        json_root_delivery_evidence=wire_checks,validate_before_revision=sequential,
        accounting=accounting,qualified_count=2,future_screening_started=False,
        no_new_evaluation_actor=True,hamilton_reruns=0,
        online_ledger_sha256=p.sha(p.LIVE/'budget.jsonl'),offline_ledger_sha256=p.sha(p.RUN/'offline/budget.jsonl'),
        report_generator_sha256=p.sha(Path(__file__)))
    immutable(p.RUN/'Closeout_Audit.json',audit)
    report=dict(status=audit['status'],protocol_sha256=fingerprint(plan),
        engineering_loop_complete=True,qualified_skills=2,attempts=attempts,accounting=accounting,
        artifacts=qualified,training_reference_disclosure=disclosure,followup=handoff,
        audit_ref=str(p.RUN/'Closeout_Audit.json'),future_evaluation_started=False)
    write_json(p.OUT/'Acquisition_Loop_Repair_Result.json',report)
    lines=[
        '# 获取闭环修复与有界修订：实际结果','',
        '**本轮已结案：工程闭环完成，新增 2 个通过验证和编译绑定的受限 draft。6 次模型请求，新增 45 次 Worker；连同零 API 阶段共 57 次。未来任务筛选和评价均未启动。**','',
        '1. 两个完整归档程序均真实执行。四份完整 JSON 保留独立来源，按完整验证身份去重为两个程序；两份无效 JSON 没有抽取或人工修补源码。',
        '2. 两份准确 JSON 根因确实进入 DeepSeek 请求，并收到模型响应。最终 wire、原始响应、发送与费用回执相互绑定；不是只修了本地日志。',
        '3. 酒店递推错误得到真实执行确认。质因子旧来源仍按守卫记为未执行，不能把静态上限冲突说成旧来源运行失败。吸收概率的索引问题和最后版本的错误初始状态也取得了局部调用证据。',
        '4. 模型修好了质因子的来源参数、范围和工作量声明，修好了酒店递推及两方向组合；吸收概率修好了 JSON 和部分映射结构，但没有完成来源恢复。',
        '5. 最终合格技能为质因子分解和 2×n 网格单向匹配计数，各有一个训练来源。吸收概率不准入，也不继续追加修订。','',
        '| 作业 | 两次新增请求的实际结果 | 最终来源与参数检查 | 结论 |',
        '|---|---|---|---|',
        '| 质因子分解，omni-row-709 | 第一次仍是旧版本；第二次把来源 bound 改为 200183，明确整数和试除范围，增加工作量守卫 | 来源 1200974 正确；6/6 参数检查通过，含 2 个预期报错；返回置空后不能作答；编译绑定通过 | 合格受限 draft |',
        '| 酒店分配，omni-row-457 | 第一次仍返回 55；第二次修正递推初值，并由模型适配器将单向返回平方 | 来源 34²=1156 正确；0、1、2、3、8、30 六个宽度全部通过；返回依赖和编译绑定通过 | 合格受限 draft |',
        '| 吸收概率，omni-row-2363 | 两次新 JSON 均完整；第一次来源列表/索引/调用不一致，第二次改为模 10 但仍错误地把初始 0 当作目标 | 每版 6/6 局部检查通过；原适配器两次被调用绑定守卫拒绝。最后按其声明参数直接调用返回 [1,1]，不代表原题 20/31 | 来源建模、调用协议、目录和范围问题未解决，不准入 |','',
        '“6/6 局部检查”包含已声明的预期拒绝，不能等同于来源成功。吸收概率的局部函数并非据此判为整体算法错误；它在已测小链上能正确计算，但未形成可用于该来源的完整能力。','',
        '## 模型具体改了什么','',
        '质因子旧代码在合法小输入上已有正确的分解骨架，本次不是发现了一个全新分解算法。模型第二次修订修正了来源 bound 和错误的目录因子列表，声明 n≤10^32−1、bound≤10^6，并加入迭代上限。真实 Worker 返回六个已独立验证的素因子，模型适配器对返回值求和得到 1200974。'
        '超出该输入范围由契约入口拒绝；剩余因子大于 bound 则报错，不承诺任意大整数分解。裸 Python 函数自身未检查 n 最大值，因此保存的能力明确依赖已验证的契约调用入口。','',
        '酒店旧程序在 n=2 返回 3、n=8 返回 55；独立边覆盖枚举分别为 2、34。模型将递推初值从 (1,2) 改为 (1,1)，并自行将来源适配器改为 one_direction * one_direction。'
        '核心函数仍只返回 2×n 网格的一份完美匹配数，范围为整数 0..30；没有将其包装成任意关系矩阵的分配算法。完整来源另由 16 位客人的目的地单射枚举确认 1156。','',
        '吸收概率收到的两个旧解析根因为 JSONDecodeError：Expecting value（行63、列30、偏移8528）和 Expecting property name enclosed in double quotes（行70、列27、偏移9321）。'
        '新交付通过解析后获得了真实参数回执；没有因目录过长或说明文字不同而阻止这些诊断。第二次交付修正了列表层级和模10状态，但仍用关键字调用不符合当前绑定，且 start_state=0 同时属于 target_states=[0]。'
        '直接按候选声明参数调用得到概率 1，证明它表示“已经在目标”的事件；原题起点没有硬币，独立参考为 20/31。宿主没有改写适配器来救题。目录仍超过 2048 字节，范围说明也没有按实际奇异系统限制收紧。两次额度已用满。','',
        '## 执行与准入证据','',
        '所有新增源码和来源适配器逐字节来自对应模型响应；宿主只编写守卫、独立参考和验证计划。来源执行前加的是参数绑定检查，未补写题目求解逻辑。'
        '本轮沿用原 Worker、完整标量评分、PrimitiveCompiler 和库绑定；编译模型请求为 0。两个合格程序的返回置空试验都使模型原适配器无法提交有效答案，编译后的真实调用也通过。'
        '原 Run、原候选、旧评分和结案状态经哈希核验保持不变。','',
        '6 次真实请求均使用 deepseek-v4-pro，temperature=0，thinking disabled，输出上限 12288；响应模型名与配置一致，system_fingerprint 为 d400d062347a13495558bb956f2a0a0c。'
        '角色名本身不是模型强度证据；本轮未比较其他 Teacher。三份第二次请求都逐字包含其第一份新交付的完整验证反馈，且对应 Worker 结算早于第二次请求预留。没有先发完两次再统一验证。','',
        '## 成本与边界','',
        f'- 输入 {input_tokens:,}、输出 {output_tokens:,}，合计 {input_tokens+output_tokens:,} tokens；6/6 Teacher，Actor 0，编译模型 0。',
        f'- Worker：归档诊断 12，新交付验证 45，合计 57/72。计账调用耗时 {(online["worker_ms"]+offline["worker_ms"])/1000:.3f} 秒（含调用开销，不是纯 CPU 时间）；在线账本跨度 {online["elapsed_seconds"]:.1f} 秒。',
        f'- 按冻结[官方峰值未缓存价格](https://api-docs.deepseek.com/quick_start/pricing/)和已返回 usage 计算为 USD {(input_tokens*132+output_tokens*396)/100000000:.8f}；逐请求向上取整的账本费用上界为 USD {cost/1e6:.6f}，低于 USD 4 上限。这不是供应商实际账单。',
        '- 所有请求均已结算，无发送未知或待定请求；6 次连接、无重发。剩余执行和费用额度随结案关闭，不转为额外版本或新评价。',
        '- 这是新增 Run 的费用；先前 200 题训练及历史候选获取成本未重新归因，不能把本轮数值称为从零获取能力的完整成本。','',
        '**本轮 Teacher 明确看到了允许的训练侧正确参考、反例和恢复步骤，包括三个来源答案。** 私有评分器实现、未来题和 VerifierFeedback.executed_code 没有进入模型或编译材料。'
        '共享来源回执中的旧字段 host_reference_visible_to_model=false 只反映回调没有直接投影，不能据此声称本轮隐藏了训练答案；独立 Training_Reference_Disclosure.json 已明确记录实际信息条件，原回执未改。','',
        '本轮支持“在真实反馈与允许训练参考下，模型在限定修订内形成了两个可调用的受限程序”。没有无反馈修订对照，不能单独归因于失败信息；也没有证明优于成功经验或 Task-only，更没有未来自然任务收益结果。','',
        '## 后续交接','',
        '已有两个合格新机制，足以接回自然任务评价准备，无需等待吸收概率。沿用原计划的 B=L0、R=L0+原 Hamilton+新合格产物定义，按两项实际能力给出最多 56 题（每机制最多16道相关题，加24道控制题）、2组×2重复、224局的交接上限。'
        '它不是已冻结任务清单，也不是要求凑满配额。酒店只按2×n特例判适用；独立自然题不足就缩减，不能拿一般分配题代替，也不能生成参数题补数。'
        '本轮没有筛选新题、建立评价包权限或启动 Actor。新评价需要独立 Run、任务与预算冻结、受限 draft 的评价权限及匹配授权。','',
        '必要机器记录：','',
        f'- [逐交付结果]({p.OUT/"Acquisition_Loop_Repair_Result.json"})',
        f'- [结案核验]({p.RUN/"Closeout_Audit.json"})',
        f'- [两个受限技能及身份]({p.RUN/"Qualified_Draft_Manifest.json"})',
        f'- [后续评价交接]({p.RUN/"Next_Evaluation_Handoff.json"})',
        f'- [实际训练参考披露]({p.RUN/"Training_Reference_Disclosure.json"})',
        f'- [冻结协议]({p.OUT/"Acquisition_Loop_Repair_Protocol.md"})','',
        '协议 SHA：'+fingerprint(plan),
    ]
    (p.OUT/'Acquisition_Loop_Repair_Result.md').write_text('\n'.join(lines)+'\n')
    # Seal final reports and decisive records, without touching the old run.
    files=[p.OUT/'Acquisition_Loop_Repair_Result.md',p.OUT/'Acquisition_Loop_Repair_Result.json',
           p.RUN/'Qualified_Draft_Manifest.json',p.RUN/'Training_Reference_Disclosure.json',
           p.RUN/'Next_Evaluation_Handoff.json',p.RUN/'Closeout_Audit.json',p.LIVE/'Completion.json']
    immutable(p.RUN/'Final_Report_Seal.json',dict(status=audit['status'],
        protocol_sha256=fingerprint(plan),files={str(f.relative_to(p.REPO)):p.sha(f) for f in files}))
    return dict(status=audit['status'],qualified=2,requests=6,workers=57,ledger_peak_usd=cost/1e6,
                report=str(p.OUT/'Acquisition_Loop_Repair_Result.md'))


def fingerprint_source(code):
    from failure_evo.skill_runtime import sha
    return sha(code)


def forbidden_key(value):
    if isinstance(value,dict):
        return any(k in {'executed_code','private_gold','scorer_code','hidden_tests','future_tasks'} and v not in ('',None,[],{})
                   or forbidden_key(v) for k,v in value.items())
    if isinstance(value,list):return any(forbidden_key(v) for v in value)
    return False


if __name__=='__main__':
    print(json.dumps(closeout(),ensure_ascii=False,indent=2))
