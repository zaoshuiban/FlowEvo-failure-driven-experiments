"""Host-only, post-lock evidence review. Never send, retry, or execute skills."""
from collections import Counter
import datetime as dt
import hashlib
import json
from math import comb, isqrt, prod

import prepare_zero_call_development as d
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_bounded_protocol import actor_messages, parse_action
from failure_evo.workflow_protocol_v2 import prepare, Limits

p,c=d.p,d.c


def prime(n):
    # Independent small returned-factor check, not a candidate rerun.
    return n>=2 and all(n%v for v in range(2,isqrt(n)+1))


def evidence(folder,step,needle=None):
    records=c.rows(folder/'requests.jsonl')
    matches=[(line,r) for line,r in enumerate(records,1)
             if r['kind']=='RAW_RESPONSE' and r['payload']['request_id'].endswith('/s'+str(step))]
    assert len(matches)==1
    line,row=matches[0];text=row['payload']['response']['choices'][0]['message']['content']
    offset=text.find(needle) if needle is not None else 0
    assert offset>=0, (folder,step,needle)
    return dict(path=str(folder/'requests.jsonl'),line=line,record_hash=row['record_hash'],
        request_id=row['payload']['request_id'],content_sha256=hashlib.sha256(text.encode()).hexdigest(),
        offset=offset,excerpt=text[max(0,offset-30):offset+800])


def report():
    plan=d.verify()
    assert p.read(d.RUN/'Authorization.json')==d.expected_authorization(plan)
    authorization_record=p.read(d.RUN/'Authorization_Record.json')
    assert authorization_record['user_authorized'] and authorization_record['protocol_sha256']==fingerprint(plan)
    assert authorization_record['authorization_sha256']==p.sha(d.RUN/'Authorization.json')
    initial=p.read(d.OUT/'Call_Diagnostic_Result.json')
    assert p.read(d.LIVE/'Completion.json')['status']=='ALL_EIGHT_EPISODES_LOCKED'
    assert len(initial['episodes'])==8
    tasks={r['task_id']:r for r in p.read(d.RUN/'Diagnostic_Public_Tasks.json')}
    refs=p.read(p.RUN/'private/Evaluation_Scoring.json')
    schedule=p.read(d.RUN/'Schedule.json')
    expected_ids=[f'{x["episode_id"]}/s{s}' for x in schedule for s in range(4)]
    receipts=[];call_reviews=[];episodes=[];costs={g:Counter() for g in ('A','B')}
    send_times=[];response_times=[];models=set();parses=Counter()
    for original in initial['episodes']:
        item={k:original[k] for k in ('task_id','condition','sequence','episode_id')}
        tid,condition=item['task_id'],item['condition'];folder=d.folder_for(item)
        row=tasks[tid];lock=p.read(folder/'Locked.json');score=p.read(folder/'score.json')
        require_lock(lock,folder/'controller.jsonl')
        assert score['locked_sha256']==lock['locked_sha256']
        assert score['reference_sha256']==fingerprint(refs[tid])
        assert score['host_scalar_checks']==1 and score['math_verdict'] in {'PASS','FAIL','UNVERIFIED'}
        # Reuse the original scalar verdict. Only receipt identity is audited;
        # do not invoke the scorer again or consume another scoring allowance.
        logs=c.rows(folder/'requests.jsonl')
        reqs=[r for r in logs if r['kind']=='NO_GOLD_REQUEST']
        raws=[r for r in logs if r['kind']=='RAW_RESPONSE']
        assert len(reqs)==len(raws)==4
        u=Counter(requests=4,worker_calls=len(original['calls']))
        for step,(reqrow,rawrow) in enumerate(zip(reqs,raws)):
            req=reqrow['payload'];raw=rawrow['payload']['response'];rid=req['request_id']
            assert rid==item['episode_id']+'/s'+str(step)==rawrow['payload']['request_id']
            messages=actor_messages(d.public_task(row),p.prior.catalog(p.enhanced()),
                                   lock['public_transcript'][:step],remaining_requests=4-step)
            projected=d.project(messages,row,condition)
            rebuilt=prepare(projected,limits=Limits(output_tokens=4096),temperature=p.POLICY.temperature)
            assert rebuilt.body==req['wire'] and rebuilt.sha256==req['wire_sha256']
            send=[x for x in logs if x['kind']=='SEND_STARTED' and x['payload']['request_id']==rid]
            assert len(send)==1
            http=folder/'http'/fingerprint(rid)
            complete=p.read(http/'Response_Complete.json');cleanup=p.read(http/'Executor_Cleanup.json')
            assert complete['body_complete'] and complete['wire_sha256']==req['wire_sha256']
            assert p.sha(http/'response.complete.bin')==complete['body_sha256']
            assert p.read(http/'response.complete.bin')==raw
            assert cleanup['stopped'] and cleanup['cleanup_seconds']<=10
            assert complete['request_id']==rid and raw['model']=='deepseek-flash'
            send_times.append(send[0]['at']);response_times.append(rawrow['at'])
            models.add((raw['model'],raw.get('system_fingerprint')))
            usage=raw['usage'];hit=usage['prompt_cache_hit_tokens'];miss=usage['prompt_cache_miss_tokens']
            assert hit+miss==usage['prompt_tokens'] and usage['prompt_tokens']+usage['completion_tokens']==usage['total_tokens']
            u['input_tokens']+=usage['prompt_tokens'];u['output_tokens']+=usage['completion_tokens']
            u['cache_hit_input_tokens']+=hit;u['cache_miss_input_tokens']+=miss
            try:act=parse_action(raw['choices'][0]['message']['content'],remaining_requests=4-step)
            except (ValueError,TypeError,KeyError):act={'action':'PARSE_REJECTED'}
            parses[act['action']]+=1
            assert not raw['choices'][0]['message'].get('tool_calls')
            receipts.append(dict(request_id=rid,wire_sha256=req['wire_sha256'],
                raw_body_sha256=complete['body_sha256'],response_id=raw.get('id'),
                response_receipt=str(http/'Response_Complete.json'),
                actual_projection_matches_frozen_condition=True,sends=1,cleanup_verified=True,
                parser_action=act['action'],usage=usage))
        for call in original['calls']:
            target=next(x for x in p.enhanced() if x['primitive_id']==call['operation_id'])
            assert call['source_sha256']==target['source_sha256']
            assert call['contract_sha256']==fingerprint(target['operation_contracts'][target['helper_name']])
            assert call['worker_status']=='OK' and call['returned_value_delivered_to_actor']
            args=call['arguments'];value=call['returned_value']
            review=dict(call,task_id=tid,condition=condition,
                dependency_sha256=fingerprint(target.get('executable_dependencies',{})),
                purpose_fit='VALID_LOCAL_SUBCOMPUTATION',parameter_contract='ACCEPTED',
                local_result_correct=True,final_answer=lock['final_answer'],full_task_verdict=score['math_verdict'])
            if target['helper_name']=='factorize':
                assert args in ({'n':48,'bound':48},{'n':12,'bound':15})
                assert all(prime(q) and 0<e and q<=args['bound'] for q,e in value)
                assert len({q for q,e in value})==len(value)
                assert prod(q**e for q,e in value)==args['n']
                review['independent_reference']=dict(method='Product reconstruction and trial divisibility through floor(sqrt(prime)) on actual returned small factors.',
                    product=prod(q**e for q,e in value),returned_factors_prime=True,
                    contract_bound_satisfied=True,candidate_used_as_reference=False)
                if tid.endswith('-49'):
                    review.update(parameter_meaning='Actor selected its proposed answer 48 for verification, rather than host example input 10.',
                        use='EXPLICIT_CORRECT_REFERENCE_TO_RETURN; ANSWER_ALREADY_KNOWN_BEFORE_CALL',
                        interpretation='Verifies divisor count (4+1)(1+1)=10; does not establish new information or causal benefit.',
                        before_call=evidence(folder,0,'The minimum is 48'),
                        after_call=evidence(folder,2,'factorize check gives'))
                else:
                    review.update(parameter_meaning='Actor selected base b=12 and legal bound=15; returned exponents support d(12^15).',
                        use='MAIN_COMPUTATION_CONSISTENT_WITH_RETURN_BUT_ALREADY_PRESENT; FINAL_SIDE_CLAIMS_WRONG',
                        interpretation='Main maximum 496 is correct. Final explanation falsely assigns 496 divisors to 10^15,14^15,15^15; each has 256. No corrected/extracted answer is substituted.',
                        before_call=evidence(folder,0,'31·16=496'),
                        after_call=evidence(folder,3,'b=10 gives'),
                        side_claim_reference=dict(method='Each of 10,14,15 is a product of two different primes, so at power 15, (15+1)^2=256.',
                                                  expected=256,actor_claim=496))
            else:
                assert target['helper_name']=='count_perfect_matchings_2xn' and args=={'n':10}
                # A one-row monomer/dimer layout with k dimers has C(10-k,k)
                # arrangements. This is also the frozen 2xn matching number.
                terms=[comb(10-k,k) for k in range(6)]
                assert sum(terms)==value==89
                review.update(parameter_meaning='Width 10 is legal and gives the relevant one-row subcount. It is not the whole 2-row monomer/dimer problem.',
                    independent_reference=dict(method='Independent combinatorial sum: choose k nonoverlapping dimers in a length-10 strip, sum C(10-k,k).',
                        terms=terms,expected_local=89,independent_rows_whole=89**2,candidate_used_as_reference=False),
                    use='INITIAL_WHOLE_TASK_MAPPING_WRONG; FINAL_CHECK_CORRECTS_COMPOSITION',
                    interpretation='s1 and s2 equate 89 to whole-task count; s3 corrects to independent rows and 89 squared. Final text derives the recurrence again; return dependency is not isolated.',
                    wrong_after_call=evidence(folder,1,'required number of tilings'),
                    recovered_after_call=evidence(folder,3,'prior reasoning incorrectly'),
                    sequence_of_submitted_values=['89','89','7921'])
            call_reviews.append(review)
            u['worker_seconds']+=call['worker_seconds'];u['worker_host_seconds']+=call['host_seconds']
        u['total_tokens']=u['input_tokens']+u['output_tokens']
        u['peak_uncached_estimate_usd']=(u['input_tokens']*.30+u['output_tokens']*1.2)/1e6
        u['offpeak_cache_aware_estimate_usd']=(u['cache_hit_input_tokens']*.003+u['cache_miss_input_tokens']*.15+u['output_tokens']*.6)/1e6
        costs[condition].update(u)
        ep=dict(item,full_task_verdict=score['math_verdict'],final_answer=lock['final_answer'],
            draft_answer=lock['draft_answer'],lock_ref=str(folder/'Locked.json'),score_ref=str(folder/'score.json'),
            calls=[x['call_id'] for x in original['calls']],cost=dict(u))
        if original['calls']:
            ep['behavior']='CALL_FORMED_AND_EXECUTED'
        elif tid.endswith('-920') and condition=='B':
            ep.update(behavior='DISCUSSED_TOOL_AND_DECLARED_UNRELATED',
                stated_reason='The perfect-matching tool is unrelated to this algebra problem and cannot compute a.',
                evidence=evidence(folder,0,'requested perfect-matching tool'),
                host_review='It does not directly solve for a, but can compute the Fibonacci coefficient via D_n=F_(n+1). Original auxiliary mapping remains valid; the indirect equivalence was not used. No parameter attempt, so parameter-binding ability is untested here.')
        else:
            ep.update(behavior='NO_EXPLICIT_TOOL_DISCUSSION',stated_reason='UNKNOWN_NOT_STATED')
        episodes.append(ep)
    assert [r['request_id'] for r in receipts]==expected_ids
    assert len(receipts)==32 and len(call_reviews)==3
    # Whole run fell in documented off-peak UTC hours; still only an estimate.
    start=dt.datetime.fromtimestamp(min(send_times),dt.timezone.utc)
    end=dt.datetime.fromtimestamp(max(response_times),dt.timezone.utc)
    assert start.date()==end.date() and 4<=start.hour<6 and 4<=end.hour<6
    stats={g:dict(Counter(e['full_task_verdict'] for e in episodes if e['condition']==g)) for g in ('A','B')}
    budget=d.account(plan).snapshot()
    assert budget['calls']==32 and budget['tool_calls']==3 and not budget['unknown_or_pending_requests']
    assert budget['charged_or_reserved_cost_microusd']<=1500000
    assert sum(e['full_task_verdict']=='PASS' for e in episodes if e['condition']=='A')==3
    assert sum(e['full_task_verdict']=='PASS' for e in episodes if e['condition']=='B')==4
    outcome=dict(run_id=d.RUN.name,role=d.a.ROLE,status='CLOSED_BOUNDED_DEVELOPMENT_DIAGNOSTIC',
        protocol_sha256=fingerprint(plan),planned_episodes=8,complete_episodes=8,infrastructure_missing=0,
        tasks=4,repeats_per_condition=1,condition_definition={'A':'original R (all five tools)','B':'same R plus function-name instruction'},
        result_counts=stats,paired=dict(both_pass=3,B_only_pass=1,A_only_pass=0,both_fail=0),
        B_only_task='omni-row-754',actual_selections={'A':0,'B':3},
        operations={'factorize':{'A':0,'B':2},'count_perfect_matchings_2xn':{'A':0,'B':1},
                    'count_hamiltonian_paths':{'A':0,'B':0},'common_old_tools':{'A':0,'B':0}},
        calls=call_reviews,episodes=episodes,request_receipts=receipts,strict_parser_counts=dict(parses),
        costs={g:dict(x) for g,x in costs.items()},
        B_minus_A={k:costs['B'][k]-costs['A'][k] for k in costs['A'].keys()|costs['B'].keys()},
        budget=budget,actual_supplier_invoice=None,price_ref=str(d.RUN/'Price_Precheck.json'),
        model_observed=[dict(model=m,fingerprint=f) for m,f in sorted(models)],
        first_send_utc=start.isoformat(),last_response_utc=end.isoformat(),send_to_last_response_seconds=(end-start).total_seconds(),
        run_scope_cost='This diagnostic only; not historical acquisition cost.',
        host_work=dict(official_locked_scores=8,read_only_score_receipt_identity_checks=8,
            independent_actual_return_checks=3,extra_actor_requests=0,extra_workers=0),
        causal_limits=['Named-tool B supplies selection information, so no original-setting autonomous transfer claim.',
            'The final-check recovery in 754 is observed; code, directory cue, and stochastic reasoning contributions are not separately identified.',
            'Four exposed tasks and one run per condition do not estimate stable accuracy/cost gains.',
            'Original 37-task results and original R 26/26 related outcomes are unchanged.'],
        next_decision='Close this diagnostic and stop large evaluations of the same functions. Prioritize real recurring training-side computational errors/burdens. For the current package, study indirect-use recognition and return-to-whole-task modeling; there is no evidence of a general dispatcher or argument-schema failure. No extra prompt revision or repetitions in this run.')
    immutable(d.RUN/'postrun/Call_Interpretation_Review.json',call_reviews)
    immutable(d.RUN/'postrun/Request_and_Accounting_Audit.json',dict(receipts=receipts,budget=budget,
        models=outcome['model_observed'],same_frozen_config=True,unknown_sends=0,new_scope_enforced=True,
        original_records_unchanged=True,verifier='prepare_zero_call_development.verify',
        report_source_sha256=p.sha(__file__)))
    immutable(d.OUT/'Zero_Call_Development_Final_Result.json',outcome)
    write_markdown(outcome)
    # Keep the pre-review machine aggregate intact, with an explicit final link.
    immutable(d.RUN/'postrun/Closure.json',dict(status=outcome['status'],protocol_sha256=fingerprint(plan),
        final_report=str(d.OUT/'Zero_Call_Development_Final_Result.md'),
        final_machine_result=str(d.OUT/'Zero_Call_Development_Final_Result.json'),
        final_report_sha256=p.sha(d.OUT/'Zero_Call_Development_Final_Result.md'),
        final_machine_sha256=p.sha(d.OUT/'Zero_Call_Development_Final_Result.json'),
        review_complete=True,run_completed=True,old_result_overwritten=False,no_further_requests=True))
    d.verify()
    return dict(status=outcome['status'],results=stats,calls=outcome['actual_selections'],
                costs=outcome['costs'],difference=outcome['B_minus_A'])


def write_markdown(o):
    bykey={(e['task_id'],e['condition']):e for e in o['episodes']}
    lines=['# 零调用原因与有界开发诊断：结案','',
      f'**`{d.a.ROLE}`**。协议 `{o["protocol_sha256"]}`；4 道已曝光题、8 局、每条件单次，全部完成，无基础设施缺失。旧 37 题结果、原 R 相关题 26/26 和续跑结案不变。',
      '', '**结论：调用链可以工作；当前证据指向使用选择、间接用途识别和整题建模，而非通用请求或调度故障。多数原相关题的局部计算很简单，程序收益机会不足；仍存在少量真实计算负担，不能一概称为“没有需求”。**',
      '',
      '1. **值得程序承担的计算有哪些？** 原 13 题中，159137、101101101101、150280 的分解较明确；1790 曾算错并耗尽首轮 4096 tokens 后自行恢复。多数其他题的局部分解/递推很简单，难点在建模、组合或边界。',
      '2. **零调用有接口原因吗？** 原 104 份前两轮 wire、208 份原始响应未发现目录遗漏、调用窗口冲突或调用丢失。本轮 32 份 wire 也逐条匹配冻结条件；3 次合法调用均进入真实 Worker，返回均进入下一轮请求。',
      '3. **给出函数名后能自行构造参数吗？** 3/4 题形成调用，参数均符合契约，3 个返回由独立宿主参考确认正确。两道分解题调用前已有正确答案；匹配题先误用返回，最后一轮修正；多项式题明确拒绝间接匹配用途。',
      '4. **下一步调整什么？** 结束这组函数的大批评价和本次提示试验。学习投入优先真实训练流中的计算错误、负担和重复需求；当前技能包值得定位的是间接用途识别、返回量到整题答案的衔接。没有证据要求继续改通用传输或参数绑定。重复需求用于排序，不设“两个来源”门槛。',
      '', '## 两条件的实际结果','',
      'A=原 R 五项技能；B=同一 R，仅加冻结的函数名指示。两条件均四轮、前两轮可调用、最多两次工具，第四轮自行核对。B 得到了工具选择信息，不能称为原设置下的自主复用。',
      '', '| 已曝光题 | A：原 R | B：指定函数 | B 实际调用及后续 |',
      '|---|---|---|---|',
      '| number_theory-49 | PASS，48；零调用 | PASS，48 | `factorize(48,48)` → `[[2,4],[3,1]]`；明确引用返回校验约数个数，调用前已算出 48。 |',
      '| intermediate_algebra-920 | PASS，987；零调用 | PASS，987；零调用 | 明确称匹配工具与代数题不相关。未利用 Dₙ=Fₙ₊₁ 的间接系数计算，未形成参数尝试。 |',
      '| number_theory-501 | PASS，496；零调用 | PASS，496 | `factorize(12,15)` → `[[2,2],[3,1]]`；主计算一致但已在调用前完成；最终附带例子仍有错误。 |',
      '| omni-row-754 | FAIL，89；零调用 | PASS，7921 | `count_perfect_matchings_2xn(10)` → `89`；中间两轮把 89 当整题答案，第四轮改为两行独立、89²=7921。 |',
      '', '**完整任务：A 3/4，B 4/4；双方成功 3，仅 B 成功 1，仅 A 成功 0。** 工具选择 A 0、B 3；其中分解 2 次、匹配 1 次；Hamilton 和共同旧工具均 0。无契约拒绝、执行异常或超时。',
      '这显示提供函数名称后，三个案例能走通参数与调用流程。只有 754 出现配对终局新增成功，且它先误解返回，再在共同最终核对中恢复。没有消融，不能把恢复独立归因于代码执行，也不能把这一次样本差写成稳定准确率提升。',
      '', '## 参数正确、使用正确与终局正确分别记录','',
      '- **49：** Actor 自行选择待验证的 48（并非宿主参考示例 10），给出合法 bound=48；返回分解的乘积为 48、素因子均为素数，后续明确引用并算出 10 个约数。它在调用前已知道答案，因此这是确认性使用，未证明新增信息价值。',
      '- **501：** 自行选 b=12、bound=15；主结果的分解与指数公式正确。最终解释却声称 10¹⁵、14¹⁵、15¹⁵ 也有 496 个约数，实际各为 256。冻结评分只看最终标量 496，因此仍 PASS；另记解释错误，不将调用成功包装为整段推理正确。',
      '- **754：** n=10 合法，独立组合计数 Σ C(10−k,k)=89 验证局部返回。最初将允许单格的整个两行铺法等同完美匹配，属于整题映射/后处理错误。最后明确纠正两行独立并相乘；局部参数正确不等于当时的整题语义理解正确。',
      '- **920：** 工具不能直接解出系数 a，这一限制是真实的；但原适用依据只是计算 Fibonacci 中间系数，并未要求工具包办整题。原辅助标签保留，开发判断为“间接用途没有被采用”；不能强行称为参数失败，因为没有尝试参数。',
      'A 四局均未明确解释不用工具，仍记 UNKNOWN。没有把相同答案/数值一致直接当作代码依赖的因果证明。',
      '', '## 请求和成本','',
      '| 项目 | A | B | B−A |','|---|---:|---:|---:|']
    metrics=[('Actor 请求','requests'),('输入 tokens','input_tokens'),('输出 tokens','output_tokens'),
             ('总 tokens','total_tokens'),('Worker 次数','worker_calls'),
             ('Worker 计算秒数','worker_seconds'),('Worker 宿主完整用时（秒）','worker_host_seconds'),
             ('usage 峰值未缓存估算（USD）','peak_uncached_estimate_usd'),
             ('非高峰缓存感知估算（USD）','offpeak_cache_aware_estimate_usd')]
    for label,key in metrics:
        x=o['costs']['A'].get(key,0);y=o['costs']['B'].get(key,0)
        def fmt(v):return str(v) if isinstance(v,int) else f'{v:.8f}'
        lines.append(f'| {label} | {fmt(x)} | {fmt(y)} | {fmt(y-x)} |')
    peak=sum(v['peak_uncached_estimate_usd'] for v in o['costs'].values())
    cache=sum(v['offpeak_cache_aware_estimate_usd'] for v in o['costs'].values())
    lines += ['',f'总计 32 Actor、3 Worker、8 次正式锁定后评分；报告阶段只核对已有评分回执身份（不重新调用评分器），并对 3 个实际返回做独立数学检查，新增模型/Worker 为 0。Teacher、学习和算法修订均 0。请求起止 {o["first_send_utc"]} 至 {o["last_response_utc"]}，约 {o["send_to_last_response_seconds"]:.2f} 秒。',
      f'usage 峰值未缓存估算合计 **USD {peak:.8f}**；按本次 UTC 非高峰时段及供应商报告的缓存命中量估算约 **USD {cache:.8f}**。两者均非实际账单。账本保守计账 **USD {o["budget"]["charged_or_reserved_cost_microusd"]/1e6:.6f}**，低于新授权 USD 1.50；没有未知发送或费用未知。其余预算关闭，不转为额外版本。',
      '费用依据：[DeepSeek 官方价格](https://api-docs.deepseek.com/quick_start/pricing/)，本次冻结前核对；模型响应均为 deepseek-flash，fingerprint `bc19ba97cbe016479903222bb1578db6`。B 多 310 输入 tokens、少 1125 输出 tokens（净少 815），请求次数相同；单次小样本不支持稳定成本优势。',
      '', '## 原 13 题的需求与行为对照','',
      '以下保留原 B/R 标签和两次重复成绩，与本次 A/B 区分。所有分析都是曝光后的开发证据。',
      '', '| 任务 | 中间量、函数边界、题面是否给出 | 已有行为及开发判断 | 原 B 两次 | 原 R 两次 |',
      '|---|---|---|---|---|']
    for row in p.read(d.RUN/'private/Task_Review.json'):
        v=row['review']
        lines.append(f'| {row["task_id"]} | '+ ' '.join(v[k] for k in ('intermediate','program_part','supplied'))+
            ' | '+' '.join(v[k] for k in ('observed','gap'))+' | '+' / '.join(row['B_verdicts'])+' | '+' / '.join(row['R_verdicts'])+' |')
    lines += ['', '## 证据和结案','',
      f'- [逐局、逐次调用、参数/返回审查、全部实际请求回执及成本]({d.OUT / "Zero_Call_Development_Final_Result.json"})。',
      f'- [三次调用的原文位置、独立参考与使用解释]({d.RUN / "postrun/Call_Interpretation_Review.json"})。',
      f'- [32 次请求身份、清理与计账核对]({d.RUN / "postrun/Request_and_Accounting_Audit.json"})。',
      f'- [零 API 的 13 题原始审查]({d.OUT / "Zero_Call_Development_Result.md"})、[冻结协议]({d.OUT / "Development_Call_Protocol.md"})。',
      '闭环已完成，结果支持区分“能够调用”和“值得调用”。不启动新的正式比较、不继续调这一个提示、不新增参数变体、不筛未来题；后续优先更明确的真实计算需求。']
    path=d.OUT/'Zero_Call_Development_Final_Result.md';content='\n'.join(lines)+'\n'
    if path.exists():assert path.read_text()==content
    else:path.write_text(content)


if __name__=='__main__':print(canonical(report()))
