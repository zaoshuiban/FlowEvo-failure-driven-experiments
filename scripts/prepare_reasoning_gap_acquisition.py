"""Freeze two audited exposed sources for a reasoning-Teacher acquisition run."""
import argparse
from dataclasses import asdict
import datetime as dt
import json
import math
from pathlib import Path

import prepare_responsibility_diagnostic as previous
import reasoning_gap_references as reference
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_bounded_protocol import capacity_check
from failure_evo.math_delivery_refinement import delivery_scope
from code_math.no_gold import PublicMathTask
from run_natural_failure_acquisition import copy_library

REPO = previous.REPO
RUN = REPO / 'runs/reasoning_teacher_two_gaps_20261125'
OUT = REPO / 'reports' / RUN.name
LIVE = RUN / 'real_01'
read, sha, p, c = previous.read, previous.sha, previous.p, previous.c
SOURCES = {'digits': 'math-train-counting_and_probability-392',
           'absorption': 'omni-row-2363'}
DEADLINE = previous.DEADLINE
ORIGINAL = REPO / 'runs/natural_failure_acquisition_and_transfer_v1'
NORMALIZED = REPO / 'runs/natural_contract_normalization_20261123'
REPAIR = REPO / 'runs/natural_acquisition_loop_repair_20261123'


def base(): return read(RUN / 'Baseline/Cards.json')
def example(): return read(RUN / 'Actor_Call_Example.json')['object']


def initialize():
    if (RUN / 'Initialization.json').exists():
        return verify_initial()
    previous.verify()
    assert read(previous.RUN / 'postrun/Closure.json')['review_complete']
    protected = {}
    def keep(path):
        path = Path(path)
        if path.is_file() and path.suffix != '.lock':
            protected[str(path.relative_to(REPO))] = sha(path)
    for root in (previous.RUN, previous.OUT):
        for path in root.rglob('*'): keep(path)
    for name in ('Freeze.json', 'Baseline_Manifest.json', 'Train_Public_Tasks.json'):
        keep(ORIGINAL / name)
    cards = copy_library(previous.base(), RUN / 'Baseline')
    immutable(RUN / 'Baseline/Cards.json', cards)
    assert len(cards) == 5 and p.prior.catalog(cards) == p.prior.catalog(previous.base())
    immutable(RUN / 'Baseline_Manifest.json', dict(
        role='CURRENT_FIVE_TOOL_SOURCE_DEVELOPMENT_BASELINE',
        cards=cards, catalog=p.prior.catalog(cards),
        not_historical_training_L0=True, includes_754=False))
    facts = reference.references()
    immutable(RUN / 'private/Independent_Reference_Facts.json', facts)
    manifest = []
    tasks = []
    for job, tid in SOURCES.items():
        root = ORIGINAL / 'real_01/episodes/B' / tid / 'B'
        event = read(root / 'Acquisition_Event.json')
        lock, score = read(root / 'Locked.json'), read(root / 'score.json')
        assert event['problem_id'] == tid and score['math_verdict'] == 'FAIL'
        requests = [x['payload'] for x in c.rows(root / 'requests.jsonl')
                    if x['kind'] == 'NO_GOLD_REQUEST']
        raw = [x['payload']['response'] for x in c.rows(root / 'requests.jsonl')
               if x['kind'] == 'RAW_RESPONSE']
        assert len(requests) == len(raw) == 4
        catalog = json.loads(requests[0]['wire']['messages'][1]['content'])['catalog']
        assert len(catalog) == 2
        assert all(json.loads(x['wire']['messages'][1]['content'])['catalog'] == catalog for x in requests)
        assert [x['text'] for x in lock['responses']] == [x['choices'][0]['message']['content'] for x in raw]
        for path in root.rglob('*'): keep(path)
        immutable(RUN / 'sources' / f'{job}.json', event)
        immutable(RUN / 'sources' / f'{job}_Full_Actor_Record.json', dict(
            problem_id=tid, source_setting='ORIGINAL_TWO_TOOL_L0',
            source_catalog=catalog, current_five_tool_failure_retested=False,
            full_public_responses=[dict(slot=i, model=x.get('model'),
                finish_reason=x['choices'][0]['finish_reason'],
                provider_response_sha256=fingerprint(x),
                content=x['choices'][0]['message']['content']) for i, x in enumerate(raw)]))
        manifest.append(dict(job_id=job, task_id=tid, role='EXPOSED_TRAINING_DEVELOPMENT',
            public_problem_complete=True, full_problem=event['public_source']['problem'],
            baseline_at_failure='ORIGINAL_TWO_TOOL_L0',
            baseline_sha256=fingerprint(catalog), current_five_tool_retested=False,
            original_episode=str(root), locked_sha256=lock['locked_sha256'],
            score_sha256=sha(root / 'score.json'), final=event['public_source']['locked_submission'],
            provisional=event['public_source']['provisional_submission'],
            independently_verified_answer=facts[job]['source_answer'],
            source_lineage_id=event['source_lineage_id'],
            request_ids=[x['request_id'] for x in requests],
            request_hashes=[fingerprint(x['wire']) for x in requests]))
        tasks.append(dict(task_id=tid, problem=event['public_source']['problem']))
    normalized_report = REPO / 'reports/natural_contract_normalization_20261123/Contract_Normalization_Result.json'
    digit_result = next(x for x in read(normalized_report)['validation_results']
                        if x['entry_point'] == 'count_no_zero_digit_pairs')
    keep(normalized_report)
    old_absorption = []
    for attempt in (0, 1):
        root = REPAIR / 'real_01/jobs/job_3' / f'attempt_{attempt}'
        for path in root.rglob('*'): keep(path)
        v = read(root / 'Validation.json')
        old_absorption.append(dict(attempt=attempt, validation_ref=str(root / 'Validation.json'),
            source=v['public_feedback']['source'], parameter_checks=v['public_feedback']['parameter_checks'],
            semantic_review=v['semantic_review'], qualified=v['passed']))
    immutable(RUN / 'Historical_Gap_Evidence.json', dict(
        digits=digit_result, absorption=old_absorption,
        raw_old_candidates_not_teacher_templates=True))
    immutable(RUN / 'Source_Manifest.json', dict(
        fixed_order=list(SOURCES), sources=manifest, source_switch_after_generation=False,
        independent_future_tasks=0, source_role_always_development=True))
    immutable(RUN / 'Actor_Public_Tasks.json', tasks)
    immutable(RUN / '1216_Branch_Closure.json', dict(
        parent_run=previous.RUN.name, parent_report=str(previous.OUT / 'Responsibility_Diagnostic_Result.md'),
        autonomous_responsibility_selection_observed=True, mathematical_implementation_failed=True,
        actual_feedback_revision_corrected_error=False, additional_1216_requests=0,
        additional_1216_workers=0, existing_qualified_artifacts_permissions_unchanged=True))
    immutable(RUN / 'Allowed_Training_References.json', dict(
        permission='Current user sections3,5,6 permit correct exposed TRAIN references and mathematical explanations.',
        public_facts={
            'digits': dict(source_answer='738', original_final='576',
                explanation='Both summands are positive integers written normally, without padding. Restricting both to three nonzero digits gives only576. Valid length pairs (1,3),(2,3),(3,3),(3,2),(3,1) contribute9,72,576,72,9; their sum is738. Carry conditions, unequal lengths and positivity must all be handled inside the operation.',
                original_candidate_evidence='A later archived candidate actually returned0 at source total1000 and at total10; independent total10 enumeration gives nine ordered pairs (1,9) through (9,1).',
                reference_provenance='Direct integer enumeration and archived real Worker receipts, not candidate self-tests.'),
            'absorption': dict(source_answer='20/31', original_final='70/93',
                explanation='The initial0 is empty. Absorb only after a jump lands on a coin. The residue modulo10 distinguishes dime0 from nickel5; modulo5 alone loses the event. +3 and +7 have different residues modulo5. With terminal values h0=1,h5=0, exact recurrence gives h3=15/31,h7=30/31. The mandatory first-jump mixture is(2/3)*(15/31)+(1/3)*(30/31)=20/31.',
                alternative_reference='Let d=count(+3)-count(+7), position=5*steps-2*d. First noninitial coin corresponds to d=0 or +/-5; gambler-ruin geometric sums yield the same20/31.',
                original_candidate_evidence='The generic transition-matrix helper passed several small local chains. The archived source adapter was rejected for keyword/positional binding; its declared start_state0 was also a target and a real local call returned1. No valid complete source answer was submitted. A transition solver alone leaves the event/state construction outside the skill.',
                reference_provenance='Exact mathematical derivation, independent rational equations plus finite path bounds, and separately archived guard/Worker evidence.')}
    ))
    immutable(RUN / 'Training_Reference_Disclosure.json', dict(
        actual_information_condition='Real original failure/recovery traces, correct training answers and mathematics, currentC5 catalog, legal binding example; new actual feedback within each job.',
        raw_private_scorer_or_reference_code_sent=False, future_tasks_sent=False,
        reasoning_field_parsed_as_candidate=False, old_bad_candidate_template_supplied=False,
        source_Actor_is_development=True))
    immutable(RUN / 'Binding_Example.json', read(previous.RUN / 'Binding_Example.json'))
    immutable(RUN / 'Actor_Call_Example.json', read(previous.RUN / 'Actor_Call_Example.json'))
    fixture = previous.RUN / 'preparation/Binding_Fixture_Result.json'
    assert read(fixture)['passed']
    immutable(RUN / 'Preparation_Evidence.json', dict(
        reused_binding_fixture=str(fixture), reused_fixture_sha256=sha(fixture),
        new_worker_calls=0, new_model_requests=0,
        reason='Existing binder, Worker and compiler are unchanged. New Teacher wire uses local intercept tests.'))
    immutable(RUN / 'Validation_Policy.json', dict(
        cases={job: facts[job]['cases'] for job in SOURCES},
        per_delivery_max_parameters=8, per_delivery_max_workers=11,
        full_scope_rule='Map the fixed raw conditions to candidate parameters using only representation conversion. No precomputed digit categories, corrected bounds or transition matrix in host/source adapter. Each case remains in the record; unsupported cases never disappear.',
        scope_rejection_rule='Truthfully declared unsupported values may be guard-rejected or raise the documented error; never count this as numerical success. Source must be supported. For digits, total2,3,10,11,100 must execute correctly; for absorption, unbiased/reversed_bias/strong_bias must execute with internally constructed source event. Other fixed cases may be explicitly rejected only when outside original declared scope. No post-result scope narrowing.',
        local_helper_rule='A narrow helper may receive diagnostic checks but cannot qualify if the original error remains external. For a raw transition solver reuse up to8 old local checks from Historical_Gap_Evidence, with the existing independent references; fixed raw-process cases are NOT_MAPPED. No source-local-return versus full-answer confusion.',
        no_dynamic_extra_test_cases=True, parameter_expected_from_candidate=False,
        source_execute_before_coverage_review=True, no_wording_equality_gate=True,
        qualification='Complete source; necessary declared-scope parameters; responsibility inside module; true guide; no answer bypass; return ablation; original-SHA compiled call; catalog capacity. All are separate states.',
        unsupported_is_not_algorithm_failure=True,
        host_review_is_authorized_offline_work=True))
    exposed = {x['task_id']: x for x in read(ORIGINAL / 'Train_Public_Tasks.json')}
    immutable(RUN / 'Reuse_Leads.json', dict(
        inspected_pool=str(ORIGINAL / 'Train_Public_Tasks.json'), pool_role='ALREADY_EXPOSED_TRAINING_ONLY',
        entries=[
            dict(task_id='math-train-counting_and_probability-673', problem=exposed['math-train-counting_and_probability-673']['problem'],
                 relation='Adjacent digit parity, leading zero allowed; different predicate from zero-free ordered sum pairs. Not a confirmed direct use.'),
            dict(task_id='omni-row-733', problem=exposed['omni-row-733']['problem'],
                 relation='Digit constraints with divisibility and alternating parity; related enumeration ideas but not the same operation.'),
            dict(archive=str(REPAIR / 'real_01/jobs/job_3/attempt_1/Validation.json'),
                 relation='Exposed geometric-loop and multi-absorber fixtures support a transition-solver reuse lead. A raw periodic-jump interface does not automatically support arbitrary chains.'),
        ],
        same_operation_independent_natural_opportunities_confirmed=0,
        conclusion='Known finite developmental uses and related needs, no proven independent-natural reuse opportunity for a not-yet-generated contract. This is not an acquisition gate.',
        future_material_viewed=False))
    immutable(RUN / 'Source_Audit.json', dict(
        sources_qualified_for_attempt=list(SOURCES), different_computational_responsibilities=True,
        digits=dict(error='Missing unequal decimal lengths and leading-padding semantics.',
                    program_may_take_over='Ordered positive zero-free pair count from a raw sum.',
                    old_correct_full_program_found=False, independent_reference='Direct enumeration.'),
        absorption=dict(error='Coin event/state construction, special empty start, transition arithmetic and final mixture.',
                        program_may_take_over='Build a bounded periodic-jump stopping model from public steps/weights/coin conditions and compute the event probability.',
                        old_correct_full_program_found=False,
                        existing_partial_program='Generic rational transition solver locally verified but source model/binding not qualified.',
                        old_first_hit_tool_not_equivalent='Uniform bounded<=20-step2D target tool returns reduced numerator+denominator, not infinite-horizon competing-coin probability.'),
        current_baseline='Actual five-tool package, unchanged; historical failures remain original2-tool failures.',
        reuse_not_forced_new_algorithm=True))
    immutable(RUN / 'Preservation.json', protected)
    immutable(RUN / 'Initialization.json', dict(run_id=RUN.name,
        created_utc=dt.datetime.now(dt.timezone.utc).isoformat(), sources=SOURCES,
        new_model_requests=0, new_worker_calls=0))
    return verify_initial()


def verify_initial():
    previous.verify()
    for rel, digest in read(RUN / 'Preservation.json').items():
        if sha(REPO / rel) != digest: raise ValueError('OLD_EVIDENCE_CHANGED:' + rel)
    for card in base():
        if sha(card['code_path']) != card['source_sha256']: raise ValueError('C5_DRIFT')
    return read(RUN / 'Initialization.json')


def authorization_expected(plan):
    return dict(run_id=RUN.name, protocol_sha256=fingerprint(plan), paid_api_authorized=True,
        endpoint=plan['endpoint'], source_tasks=list(SOURCES.values()),
        teacher_model='deepseek-v4-pro', teacher_thinking='enabled', teacher_reasoning_effort='high',
        teacher_max_tokens=32768, max_teacher_requests=4, max_teacher_requests_per_source=2,
        actor_model='deepseek-flash', max_actor_requests=32, max_model_requests=36,
        max_workers=60, preparation_workers=0, max_host_source_scores=8, max_host_actor_scores=8,
        compiler_model_requests=0, independent_natural_evaluation=0, rerun_1216_or_754=0,
        max_cost_microusd=5000000, wall_seconds=14400, absolute_deadline_utc=DEADLINE,
        data_scope='Two fixed exposed public problems, real original Actor traces, disclosed correct TRAIN references and mathematical explanations, current five-tool catalog, legal interface example, each job own new candidate/final delivery and public validation feedback. Actor sees public source, fixed catalog and own public transcript. No private scorer/reference code or future tasks.',
        workflow='digits then absorption, each draft then at most1 real-feedback revision; stop first qualified. Immediately run that qualified source B/R twice each, R adds only its own new artifact; no hints or extra rounds. First SEND_UNKNOWN stops without resend.')


def check_authorization(plan, path):
    if path is None or Path(path).resolve() == (RUN / 'Authorization_Template.json').resolve():
        raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED_USER_SECTION_8')
    if read(path) != authorization_expected(plan): raise PermissionError('EXACT_NEW_SCOPE_REQUIRED')
    record = read(RUN / 'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256') != fingerprint(plan) or record.get('authorization_sha256') != sha(path):
        raise PermissionError('MATCHING_EXPLICIT_GRANT_REQUIRED')
    if dt.datetime.now(dt.timezone.utc) >= dt.datetime.fromisoformat(DEADLINE):
        raise PermissionError('AUTHORIZATION_EXPIRED')


def freeze():
    if (RUN / 'Freeze.json').exists(): return verify()
    initialize()
    import run_reasoning_gap_acquisition as r
    assert read(RUN / 'Offline_Acceptance.json')['passed']
    previews = {}
    for job in SOURCES:
        wire = r.wire_for(r.messages_for(job))
        immutable(RUN / f'Teacher_{job}_Request_Preview.json', wire)
        previews[job] = len(canonical(wire).encode()) + 256 + r.PREVIOUS_CAP + r.FEEDBACK_CAP + 128
    assert max(previews.values()) <= r.INPUT_CAP
    capacity = {}
    with delivery_scope(example()):
        for task in read(RUN / 'Actor_Public_Tasks.json'):
            cap = capacity_check(PublicMathTask.parse(task), p.prior.catalog(base()))
            assert cap['full_schedule_input_proxy_upper'] + 2049 <= 32768
            capacity[task['task_id']] = dict(baseline=cap,
                with_one_new_operation_upper=cap['full_schedule_input_proxy_upper'] + 2049)
    immutable(RUN / 'Capacity_Preview.json', dict(teacher_full_revision_upper=previews,
        teacher_input_cap=r.INPUT_CAP, previous_final_cap=r.PREVIOUS_CAP,
        feedback_cap=r.FEEDBACK_CAP, actor=capacity, reasoning_replayed=False))
    budget = dict(teacher_requests=4, teacher_per_source=2, actor_requests=32,
        total_model_requests=36, compiler_model_requests=0,
        learning_workers=44, learning_workers_per_source=22, actor_workers=16,
        preparation_workers=0, all_workers=60, source_host_scores=8, actor_host_scores=8,
        teacher_input_cap=r.INPUT_CAP, teacher_output_cap=r.OUTPUT_CAP,
        actor_input_cap=32768, actor_output_cap=4096,
        max_tokens=4*(r.INPUT_CAP+r.OUTPUT_CAP)+32*36864,
        supplier_classified_peak_upper_usd=4*(r.INPUT_CAP*1.32+r.OUTPUT_CAP*3.96)/1e6+32*(32768*.3+4096*1.2)/1e6,
        ledger_conservative_upper_microusd=4*math.ceil((r.INPUT_CAP+r.OUTPUT_CAP)*3.96)+32*math.ceil(36864*1.2),
        max_cost_microusd=5000000, wall_seconds=14400, absolute_deadline_utc=DEADLINE,
        unused_budget_nontransferable=True, one_qualified_source_actor_cap=16,
        zero_qualified_actor_cap=0)
    assert budget['ledger_conservative_upper_microusd'] <= budget['max_cost_microusd']
    immutable(RUN / 'Budget_Preview.json', budget)
    immutable(RUN / 'Provider_Configuration_Check.json', dict(
        checked_date='2026-11-25', docs=[
            'https://api-docs.deepseek.com/guides/thinking_mode/',
            'https://api-docs.deepseek.com/api/create-chat-completion/',
            'https://api-docs.deepseek.com/quick_start/pricing/'],
        teacher_wire_fields=dict(model='deepseek-v4-pro', thinking={'type':'enabled'},
                                reasoning_effort='high', max_tokens=32768, stream=False),
        temperature_omitted=True, deterministic_guarantee=False,
        output_limit='Shared generated-token ceiling including reasoning and final content; not32768 tokens of guaranteed candidate space.',
        response_fields=['choices[0].message.reasoning_content','choices[0].message.content',
                         'choices[0].finish_reason','model','system_fingerprint','usage',
                         'usage.completion_tokens_details.reasoning_tokens'],
        usage_rule='Provider completion_tokens bills total generated output. reasoning_tokens is a sub-breakdown when returned; absent is unknown, never zero by inference. Do not double count.',
        teacher_price_peak_usd_per_million=dict(input=1.32, output=3.96, version='DeepSeek-V4-Pro-0813'),
        actor_price_peak_usd_per_million=dict(input=.30, output=1.20, version='DeepSeek-V4.1-Flash-1017'),
        not_provider_invoice=True, actor_config_unchanged=True))
    write_protocol(budget)
    old = previous.verify()
    scripts = ['scripts/prepare_reasoning_gap_acquisition.py','scripts/run_reasoning_gap_acquisition.py',
               'scripts/reasoning_gap_references.py','scripts/tests/test_reasoning_gap_acquisition.py']
    plan = dict(run_id=RUN.name, version='reasoning-two-gaps-v1', role='EXPOSED_TRAINING_DEVELOPMENT',
        source_tasks=SOURCES, job_order=list(SOURCES), attempts_per_source=2,
        endpoint='https://api.deepseek.com/chat/completions',
        teacher_config=dict(model='deepseek-v4-pro', thinking={'type':'enabled'},
                            reasoning_effort='high', max_tokens=32768, stream=False,
                            response_format={'type':'json_object'}, temperature_omitted=True),
        actor_model='deepseek-flash', actor_policy=asdict(p.POLICY),
        actor_delivery_version='shared-delivery-refinement-v1', actor_order=['B/r0','R/r0','R/r1','B/r1'],
        network_policy=old['network_policy'], transport_limits=old['transport_limits'],
        provider_seed=old['provider_seed'], worker=old['worker'], budget=budget, deadline=DEADLINE,
        callgraph=dict(teacher=4, actor=32, compiler=0, scorer_model=0, other=0),
        rules='One unified fresh-acquisition condition per source. Immediate real validation before revision; qualified source goes directly to its own four Actor episodes. No new sources,1216,754,future evaluation. No silent retries or budget carryover.',
        scripts={f:sha(REPO/f) for f in scripts},
        inherited=dict(old['inherited'], **old['scripts']),
        inputs={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*')
                if f.is_file() and f.suffix not in {'.lock','.log'}},
        documents={str((OUT/'Reasoning_Gap_Protocol.md').relative_to(REPO)):sha(OUT/'Reasoning_Gap_Protocol.md')})
    immutable(RUN/'Freeze.json', plan)
    immutable(RUN/'Freeze_Receipt.json', dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json', authorization_expected(plan))
    return verify()


def verify():
    verify_initial()
    plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for section in ('scripts','inherited','documents'):
        for rel,digest in plan[section].items():
            if sha(REPO/rel)!=digest: raise ValueError('FROZEN_SOURCE_DRIFT:'+rel)
    for rel,digest in plan['inputs'].items():
        if sha(RUN/rel)!=digest: raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    return plan


def write_protocol(budget):
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT/'Reasoning_Gap_Protocol.md').write_text(f'''# 两类计算缺口：推理Teacher获取协议

Run：{RUN.name}。两个已曝光训练来源先验固定：无零数字有序数对 math-train-counting_and_probability-392；周期跳跃的吸收事件概率 omni-row-2363。原题完整，旧真实失败分别是576对738、70/93对20/31。后者中途曾正确，最终退化；不改记其轨迹。历史失败来自真实两工具L0，本轮来源检查共同基线是当前五工具，不宣称该基线已经再次失败。1216分支终止，754/Hamilton等旧权限和证据保持不变。

来源完整文字、四轮原始响应及请求身份已核对。无零数对旧程序有真实算错反例；吸收旧通用helper有局部正确证据，但没有完成空初始状态与币种事件建模。当前五工具的有限步首次命中m+n工具不等价于无限时域非均匀概率及竞争吸收事件。未发现能够直接承担两项完整职责的已验证工具。复用线索只来自已曝光训练材料，记录相近但不等价的谓词；没有把概念相近称为直接迁移机会，也不以机会尚未证明阻止获取。

同一获取流程，不增加职责分组。Teacher deepseek-v4-pro，实际JSON请求启用thinking.type=enabled、reasoning_effort=high，max_tokens=32768，非流式、JSON交付；不发送无效temperature，也不声称确定性。参考[官方推理说明](https://api-docs.deepseek.com/guides/thinking_mode/)与[端点说明](https://api-docs.deepseek.com/api/create-chat-completion/)。32768是包括推理与最终内容的生成上限，不保证同等源码空间。完整原始响应保存；推理与正式content分开归档，候选只从content严格解析。finish_reason非stop不拼接；usage的completion_tokens用于输出计账，可取得的reasoning_tokens独立记录、缺失标未知。修订只回放本作业正式交付的有界记录，不提取或续写推理字段。

两作业均获得完整公开题面、真实失败/中途恢复、正确训练答案与数学解释、同一五工具目录、已验证合法契约及一次位置调用示例。从头选入口/参数/算法，可使用内部helper；不附旧错误候选作为修补骨架。宿主只做接口、独立参考和验证，不修改新源码或适配器。说明不是逐字匹配门槛。输入必须是公开原始数量条件；原错误的分类、边界或状态构建应由新模块承担，不能由来源适配器或宿主预先解完。

固定顺序digits→absorption。每来源初稿1、必要时真实检查后修订1；初稿合格即停。各作业不获取另一作业的新反馈或代码。安全且绑定明确即执行来源，随后绑定事前固定的8个逻辑参数案例；独立参考在发送前计算并锁定。数对沿用既有7项并增加101：2,3,10,11,100,1000000,1,101。概率采用三种内部偏置、两个确定步边界、首跳成功/失败和改变币周期共8项。参考是枚举及独立精确方程/有限路径界，不使用候选自报expected。范围外可真实拒绝并保留状态，不能删除案例；必要正例集合、拒绝和窄helper政策见Validation_Policy.json。不得根据成绩缩小原声明范围。

来源答案、参数数学结果、职责移入模块、实际错误消除、返回依赖和编译调用分开记录。只在来源/必要参数/职责/说明通过后，做原适配器返回置空与原SHA确定性编译真实调用。局部helper正确不能代替来源。每交付最多来源1+参数8+置空1+编译1=11次Worker。原有通用执行/传输/Actor代码不改，新Run仅添加明确Teacher推理请求构造及有限编排。

每取得一个合格产物立即完成该来源B/R各2次：B当前五工具，R仅加该来源产物。B/r0→R/r0→R/r1→B/r1；各局独立四轮、前两轮可调用、每局最多2次。同一Actor deepseek-flash旧配置，不点名、不代填、不加轮次。锁定双方后评分；来源材料已用于学习，只是开发证据。两个产物同时合格也不互相放进对方来源的R。

准备复用已验证旧夹具，新增Worker0。Teacher最多4，条件Actor最多32，所有模型36；Worker获取最多44、Actor16，总60。来源及置空评分最多8、Actor评分8。编译/评分模型0。输入上限Teacher131072、Actor32768；输出Teacher32768、Actor4096。按[当前官方峰值价格](https://api-docs.deepseek.com/quick_start/pricing/)分类费用上界USD {budget['supplier_classified_peak_upper_usd']:.8f}，既有账本保守预留USD {budget['ledger_conservative_upper_microusd']/1e6:.6f}，独立上限USD5；均非实际费用预测。

在线4小时，绝对截止北京时间2026-11-29 23:59:59，沿用600秒请求总时限、10秒清理、120秒读超时及原发送前有限连接规则。发送后未知保留预留并全局停止，不重发。无匹配新授权不调用模型，旧余额不继承。每来源2次用完即结束；没有合格产物Actor0，仅一个合格Actor最多16。未用额度不追加版本/来源/测试/重复。不进行新自然评价或1216、754补跑。本轮不与非思考旧Run合并为同组，不预先判断推理模式优越。
''')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('command', choices=['initialize','freeze','verify','run'])
    ap.add_argument('--authorization', type=Path)
    args=ap.parse_args()
    if args.command=='run':
        from run_reasoning_gap_acquisition import run
        result=run(args.authorization)
    else: result=globals()[args.command]()
    if args.command in {'freeze','verify'}:
        result=dict(run_id=RUN.name, protocol_sha256=fingerprint(result), budget=result['budget'], verified=True)
    print(canonical(result))
