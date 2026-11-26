"""Explicit unsent feedback aggregation from three archived deliveries; no execution."""
import ast
import hashlib
import json
import prepare_frozen_754_transfer as p
import acquisition_feedback_checks as checks
import run_error_step_acquisition as acquisition
from failure_evo.artifact_import import CONTRACT_FIELDS
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable


def audit():
    p.verify_initial();root=p.RUN/'1216_feedback';items=[]
    for index in range(3):
        folder=p.origin.LIVE/'jobs/lcm_1216'/f'attempt_{index}'
        raw=p.read(folder/'Full_Provider_Response.json');archived=p.read(folder/'Checks.json')
        parsed=checks.parse_delivery(raw)
        assert parsed==archived and parsed['parse']['status']=='PASS'
        candidate=parsed['candidate'];entry=candidate['entry_point']
        assert checks.unique_function(candidate['code'],entry,parameterized=True)==['limit','p']
        actual=candidate['operations'][entry]
        assert set(actual)=={'contract'} and CONTRACT_FIELDS<=set(actual['contract'])
        # Existing normalization only supports flat operations->entry wrapping.
        # It does not remove an inner `contract`, so do not invent a conversion.
        assert parsed['normalization']=='ALREADY_KEYED' and not parsed['diagnostic_execution_allowed']
        v=p.read(folder/'Validation.json')
        assert not v['source'].get('execution') and not v['parameter_checks'] and v['compiled'] is None
        code_lines=candidate['code'].splitlines();adapter_lines=candidate['source_adapter_code'].splitlines()
        tree=ast.parse(candidate['source_adapter_code'])
        limits=next(ast.literal_eval(n.value) for n in ast.walk(tree) if isinstance(n,ast.Assign)
                    and any(isinstance(t,ast.Name) and t.id=='limits' for t in n.targets))
        assert limits==[1000,333,111,12,1]
        loops=[n for n in ast.walk(tree) if isinstance(n,ast.For) and isinstance(n.iter,ast.Name) and n.iter.id=='limits']
        assert len(loops)==1
        calls=[n for n in ast.walk(loops[0]) if isinstance(n,ast.Call) and isinstance(n.func,ast.Name) and n.func.id=='learned_op']
        assert len(calls)==1
        sent=p.read(folder/'Teacher_Wire_Preview.json');body=json.loads(sent['messages'][1]['content'])
        prior_feedback=body.get('revision',{}).get('actual_feedback')
        items.append(dict(attempt=index,provider_response_id=raw['id'],raw_ref=str(folder/'Full_Provider_Response.json'),
            code_sha256=hashlib.sha256(candidate['code'].encode()).hexdigest(),
            adapter_sha256=hashlib.sha256(candidate['source_adapter_code'].encode()).hexdigest(),
            actual_contract_path=f'$.operations.{entry}.contract',expected_contract_path=f'$.operations.{entry}',
            original_statuses=dict(parse=parsed['parse'],contract=parsed['checks']['contract'],
                source_arguments=parsed['checks']['source_arguments'],source='NOT_EXECUTED',parameters='NOT_EXECUTED',compilation='NOT_EXECUTED'),
            code_evidence=[dict(line=i+1,text=line) for i,line in enumerate(code_lines) if 'limit' in line or 'm % p' in line],
            adapter_evidence=[dict(line=i+1,text=line) for i,line in enumerate(adapter_lines) if 'limits =' in line or 'for lim' in line or 'learned_op(' in line],
            static_loop_call_count=len(limits)*len(calls),actual_execution_count=0,
            existing_normalizer_result='INNER_CONTRACT_UNWRAP_NOT_IMPLEMENTED_NO_CONVERSION',
            prior_revision_feedback=prior_feedback,
            no_code_adapter_or_contract_edits=True))
    findings=[
        dict(kind='CONTRACT_STRUCTURE',provenance='Strict parsing and static field inspection',
            actual_path='$.operations.count_square_coprime.contract',required_path='$.operations.count_square_coprime',
            explanation='All required fields exist under an extra contract object. Existing normalizer does not unwrap that shape. No host transformation applied.'),
        dict(kind='SOURCE_BINDING',provenance='Independent static inspection; dependent runtime check was NOT_EVALUATED',
            observed='source_arguments is [1000,3], a list, while check_arguments requires a dictionary keyed by the exported parameter names.',
            interface_evidence='scripts/acquisition_feedback_checks.py::check_arguments'),
        dict(kind='ERROR_STEP_STILL_EXTERNAL',provenance='Static code and research_note; no candidate execution',
            observed='count_square_coprime(limit,p) only loops k*k<=limit and excludes multiples ofp. It does not derive admissible exponent classes or class-specific bounds from the original integer bound and lcm condition.',
            original_error_can_remain='Caller can repeat the wrong limit or omit thea=1 class exactly as in the historical failure.'),
        dict(kind='SOURCE_ADAPTER_BYPASS_OF_TARGET_STEP',provenance='AST of the unmodified archived adapter',
            observed='The literal limits=[1000,333,111,12,1] encodes solved per-class bounds outside the operation. A for-loop makes5 intended learned_op calls.',
            interface_permits=False,
            interface_basis='Frozen acquisition INSTRUCTIONS specify exactly1 positional source call with source_arguments. ScopedSourceValidator.execute binds every actual call to that exact argument list; MathSourceValidator.source also requires exactly1 started/returned event. The old source_adapter PASS only checked syntax/safety, not this dynamic call count.',
            evidence=['scripts/run_error_step_acquisition.py::INSTRUCTIONS',
                      'scripts/acquisition_loop_revision.py::ScopedSourceValidator',
                      'FlowEvo/src/failure_evo/math_acquisition.py::MathSourceValidator.source']),
        dict(kind='SCOPE_INCONSISTENCY',provenance='Static observation, no measured counterexample',
            observed='The description says prime/typically prime p, but no primality guard exists. m%p!=0 is not generally equivalent to gcd(m,p)=1 for compositep.'),
        dict(kind='NOT_EXECUTED',provenance='All3 archived Validation.json records',
            observed='No source, parameter, ablation or compiled Worker execution occurred. Mathematical correctness is unknown, not FAIL.')]
    last=p.origin.LIVE/'jobs/lcm_1216/attempt_2'
    feedback=p.read(last/'Error_Coverage_Validation.json')['public_feedback']
    feedback['independent_static_findings']=findings
    feedback['error_step_coverage']['review']=dict(status='POSTRUN_STATIC_REVIEW_NOT_EXECUTION',
        verdict='RELATED_HELPER_ONLY',original_error='Exponent-dependent bounds/class inclusion',
        remaining_outside_core='Admissible exponents, all class limits, aggregation',
        adapter_contains_solved_step=True,source_verified=False,parameter_verified=False)
    messages=acquisition.messages_for('lcm_1216',p.read(last/'Full_Provider_Response.json'),feedback)
    wire=acquisition.wire_for(messages)
    projected=json.loads(wire['messages'][1]['content'])['revision']['actual_feedback']
    assert projected['independent_static_findings']==findings
    assert projected['checks']['checks']['contract']['message']=='OPERATION_CONTRACT_REQUIRED'
    assert projected['source']['executed'] is False
    immutable(root/'Archive_Replay.json',dict(deliveries=items,all_complete_json=True,raw_candidate_sha_preserved=True,
        normalization_performed=False,normalization_reason='Existing adapter does not support this inner wrapper; no new transformation required for requested feedback-only repair.',
        real_model_requests=0,worker_calls=0))
    immutable(root/'Aggregated_Revision_Feedback.json',feedback)
    immutable(root/'Unsent_Teacher_Wire_Preview.json',wire)
    result=dict(status='OFFLINE_FEEDBACK_REPAIR_COMPLETE_NOT_SENT',source_run=p.origin.RUN.name,
        archive_responses=3,distinct_content_count=len({x['code_sha256'] for x in items}),
        source_sha_preserved=True,adapter_sha_preserved=True,all_runtime_states_preserved=True,
        full_wire_contains_root_and_independent_static_findings=True,wire_sha256=fingerprint(wire),
        real_model_requests=0,worker_calls=0,old_outcome_unchanged=True,new_revision_authorized=False)
    immutable(root/'Audit.json',result)
    p.OUT.mkdir(parents=True,exist_ok=True)
    (p.OUT/'1216_Feedback_Repair_Audit.md').write_text('''已完成1216离线反馈汇总：3份完整原响应、3份检查及对应修订wire均已核对。新增模型0、Worker0，未改原源码、适配器、契约、评分或结案。

| 项目 | 可审查事实 |
| --- | --- |
| 实际契约路径 | `$.operations.count_square_coprime.contract` |
| 当前接口要求 | `$.operations.count_square_coprime`直接包含purpose、parameters等契约字段 |
| 原拒绝原因 | `OPERATION_CONTRACT_REQUIRED`；JSON解析本身通过 |
| 原执行状态 | 来源、参数、返回依赖及编译调用全部未执行；不是数学FAIL |
| 核心职责 | 输入limit已包含外部求出的分类上界，循环只数`k*k <= limit`；没有推导指数类别或各自上界 |
| 适配器证据 | 明写`limits=[1000,333,111,12,1]`，循环中每项调用一次，共5次静态调用意图，实际调用0 |
| 真实接口限制 | 冻结获取说明要求一次来源调用；现有ScopedSourceValidator逐次核对与source_arguments完全一致，来源验证另要求恰好一次开始/返回。语法PASS不是调用形态已通过。 |
| 规范化 | 现有流程只支持平铺operations字段的无损外包，不支持本次内部contract层。未另造转换，也没有宣称结构可读便是技能合格。 |

修复后的反馈同时保留原契约根因、NOT_EVALUATED/NOT_EXECUTED状态，并追加带出处的职责外置、来源硬编码上界、多次调用和参数表示静态问题。静态发现明确标注，不伪造运行返回。通过已有请求构造器形成完整但未发送的Teacher wire，再检查最终投影确实保留全部问题；没有新增逐字匹配条件或模糊语义执行门槛。

机器记录位于本Run的`1216_feedback/Archive_Replay.json`、`Aggregated_Revision_Feedback.json`和`Unsent_Teacher_Wire_Preview.json`。后者只是一份反馈预览，不是请求授权；本轮不调用Teacher，不修算法，不改变旧结案。
''')
    return result


if __name__=='__main__':print(json.dumps(audit(),ensure_ascii=False,indent=2))
