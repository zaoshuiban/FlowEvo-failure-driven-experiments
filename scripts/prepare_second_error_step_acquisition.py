"""One exposed1216 job, a common delivery revision, no future evaluation."""
import argparse
from dataclasses import asdict
import datetime as dt
import json
import math
from pathlib import Path

import prepare_error_step_acquisition as origin
import prepare_frozen_754_transfer as transfer
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_actor_tools import parse_action, validate_json_value
from failure_evo.math_delivery_refinement import delivery_scope, prompt_values
from failure_evo.math_bounded_protocol import capacity_check
from code_math.no_gold import PublicMathTask
from run_natural_failure_acquisition import copy_library

REPO = origin.REPO
RUN = REPO / 'runs/second_error_step_acquisition_20261124'
OUT = REPO / 'reports' / RUN.name
LIVE = RUN / 'real_01'
SOURCES = {'lcm_1216': 'omni-row-1216'}
DEADLINE = '2026-11-28T15:59:59+00:00'
read, sha, p, c = origin.read, origin.sha, origin.p, origin.c


def base():
    return read(RUN / 'Baseline/Cards.json')


def example():
    return read(RUN / 'Shared_Call_Example.json')['object']


def initialize():
    if (RUN / 'Initialization.json').exists():
        return verify_initial()
    origin.verify(); transfer.verify()
    assert read(origin.RUN / 'postrun/Closure.json')['review_complete']
    assert read(transfer.RUN / 'postrun/Closure.json')['review_complete']
    protected = {str(f.relative_to(REPO)): sha(f)
        for root in (origin.RUN, origin.OUT, transfer.RUN, transfer.OUT)
        for f in root.rglob('*') if f.is_file() and not f.name.endswith('.lock')}
    immutable(RUN / 'Preservation.json', protected)
    baseline = copy_library(origin.base(), RUN / 'Baseline')
    immutable(RUN / 'Baseline/Cards.json', baseline)
    catalog = p.prior.catalog(baseline)
    assert catalog == p.prior.catalog(origin.base()) and len(catalog) == 5
    assert all(x['source_sha256'] != transfer.CODE_SHA for x in catalog)
    grant = p.prior.permission(baseline, ['omni-row-1216'], 2, 'development_diagnostic', RUN.name)
    immutable(RUN / 'Baseline_Permission.json', grant)
    immutable(RUN / 'Baseline_Manifest.json', dict(name='CURRENT_C5_WITHOUT_754',
        origin=str(origin.RUN/'Baseline/Cards.json'), catalog=catalog, new_run_permission=grant,
        actual_callable_scope='This exposed source under the same new common protocol in both B/R.',
        historical_L0_unchanged=True, skill754_globally_activated=False))
    for name in ('lcm_1216.json', 'lcm_1216_Origin.json', 'lcm_1216_Full_Actor_Record.json'):
        immutable(RUN / 'sources' / name, read(origin.RUN / 'sources' / name))
    source = read(RUN / 'sources/lcm_1216.json')
    full = read(RUN / 'sources/lcm_1216_Full_Actor_Record.json')
    origins = read(RUN / 'sources/lcm_1216_Origin.json')
    assert origins['source_setting'] == 'EARLIER_TWO_TOOL_B'
    assert source['public_source']['locked_submission'] == '52'
    immutable(RUN / 'Source_Manifest.json', dict(task_id='omni-row-1216',
        full_original_problem=source['public_source']['problem'], source_setting=origins['source_setting'],
        current_five_tool_failure_retested=False, data_role='EXPOSED_TRAINING_DEVELOPMENT',
        trajectory_submissions=['31 (malformed full message)', '43 (unverified intermediate)', '52', '52 (locked FAIL)'],
        source_reference='43', original_raw_refs=origins['full_response_refs'],
        original_source_manifest_sha256=sha(origin.RUN/'Source_Manifest.json'),
        original_trace_preserved=True, full_actor_record_sha256=fingerprint(full)))
    raw_contents = []
    for attempt in range(3):
        folder = origin.LIVE / 'jobs/lcm_1216' / f'attempt_{attempt}'
        for name in ('Full_Provider_Response.json', 'Checks.json', 'Validation.json',
                     'Teacher_Wire_Preview.json', 'Error_Coverage_Validation.json'):
            immutable(RUN/'archive'/f'attempt_{attempt}'/name, read(folder/name))
        raw = read(folder/'Full_Provider_Response.json')
        raw_contents.append(raw['choices'][0]['message']['content'])
    assert len(set(raw_contents)) == 1
    feedback = read(transfer.RUN/'1216_feedback/Aggregated_Revision_Feedback.json')
    feedback['new_targeted_responsibility'] = {
        'required_computation': 'From public original conditions, determine admissible classes, class-dependent valid ranges, exclusions and the total inside one parameterized exported operation.',
        'source_adapter': 'One summary call with raw problem parameters and scalar conversion only. Do not supply solved class bounds, a preselected admissible exponent list, class counts or fixed final answer.',
        'model_design': 'Teacher chooses the interface, honest scope and algorithm. Direct bounded enumeration and internal helpers are permitted. No novel-algorithm requirement.',
        'correct_contract_shape': 'operations[entry_point] itself contains purpose, parameters, preconditions, output, side_effects, failure and input_schema; no extra contract wrapper.',
        'correct_source_binding': 'source_arguments is a name-to-value dictionary; recover_source() calls learned_op once positionally in the declared parameter order.',
        'current_source_conditions': 'Positive integers n<=1000, lcm(n,9) a perfect square. The original error is not simply factoring9 or adding precomputed counts.'}
    immutable(RUN/'1216_Targeted_Revision_Feedback.json', feedback)
    facts = read(origin.RUN/'private/Independent_Reference_Facts.json')['lcm_1216']
    immutable(RUN/'private/Independent_Reference_Facts.json', {'lcm_1216': facts})
    immutable(RUN/'Allowed_Training_References.json', dict(public_facts={'lcm_1216':
        {k:v for k,v in facts.items() if k!='source_members'}},
        reference_source=str(Path(origin.reference.__file__).resolve()),
        reference_source_sha256=sha(origin.reference.__file__), candidate_used_as_reference=False))
    immutable(RUN/'Training_Reference_Disclosure.json', dict(
        actual_information_condition='REAL_FAILURE_AND_INTERMEDIATE_CORRECT_REASONING_PLUS_CORRECT_TRAINING_REFERENCES_AND_REAL_EXECUTION_FEEDBACK',
        correct_training_answer_visible_to_teacher='43', reference_implementation_sent=False,
        private_scorer_or_future_material_sent=False,
        actor_scope='Public source text, fixed catalog and own public records only; no per-task function instruction or host-filled parameters.',
        permission='Current user sections4.2 and5 explicitly permit correctly attributed TRAIN references and counterexamples.'))
    fixture = REPO/'runs/natural_acquisition_loop_repair_20261123/real_01/jobs/job_2/attempt_1/parameters/n_2.json'
    receipt = read(fixture)
    assert receipt['passed'] and receipt['executed'] and receipt['case']['arguments'] == {'n':2}
    old = next(x for x in catalog if 'count_perfect_matchings_2xn' in x['operation_id'])
    obj = dict(action='call', operation_id=old['operation_id'], arguments={'n':2})
    assert parse_action(canonical(obj)) == obj
    validate_json_value(obj['arguments'], old['contract']['input_schema'])
    immutable(RUN/'Shared_Call_Example.json', dict(object=obj, generated_from_actual_call_schema=True,
        source_catalog_item=old, old_development_reference=str(fixture), reference_sha256=sha(fixture),
        current_1216_parameters_or_new_function=False, generation='Use exact existing call keys and an already-verified old baseline fixture; validate with actual parser and parameter schema.'))
    bad=[]
    for repeat in (0,1):
        folder=transfer.LIVE/'episodes/constructed-754-identical-rows-v1'/f'repeat_{repeat}'/'R'
        rows=c.rows(folder/'requests.jsonl')
        qs=[x['payload'] for x in rows if x['kind']=='NO_GOLD_REQUEST']
        rs=[x['payload'] for x in rows if x['kind']=='RAW_RESPONSE']
        bad.append(dict(kind='CALL_INTENT_INVALID_WHOLE_DELIVERY', request=qs[0], response=rs[0],
            next_actual_request=qs[1], worker_executions=0, inferred_result_is_not_worker_receipt=True,
            source_journal=str(folder/'requests.jsonl')))
        for group in ('D','R'):
            folder=transfer.LIVE/'episodes/omni-row-1141'/f'repeat_{repeat}'/group
            rows=c.rows(folder/'requests.jsonl')
            qs=[x['payload'] for x in rows if x['kind']=='NO_GOLD_REQUEST']
            rs=[x['payload'] for x in rows if x['kind']=='RAW_RESPONSE']
            assert rs[-1]['response']['choices'][0]['finish_reason']=='length'
            assert read(folder/'score.json')['math_verdict']=='UNVERIFIED'
            bad.append(dict(kind='COMPLETE_HTTP_TRUNCATED_MODEL_OUTPUT',request=qs[-1],response=rs[-1],
                worker_executions=0,network_missing=False,source_journal=str(folder/'requests.jsonl')))
    immutable(RUN/'Shared_Delivery_Archived_Evidence.json', bad)
    immutable(RUN/'Actor_Public_Tasks.json', [dict(task_id='omni-row-1216',problem=source['public_source']['problem'])])
    schedule=[]
    for repeat in (0,1):
        for group in (('B','R') if repeat==0 else ('R','B')):
            schedule.append(dict(sequence=len(schedule),job_id='lcm_1216',task_id='omni-row-1216',
                repeat=repeat,group=group,episode_id=f'{RUN.name}/omni-row-1216/r{repeat}/{group}'))
    immutable(RUN/'Actor_Schedule_All.json', schedule)
    immutable(RUN/'Parameter_Review_Policy.json', dict(maximum_cases_per_delivery=6,
        canonical_problem='Count positive n<=N satisfying exact square(lcm(n,K)); API names are model-chosen.',
        logical_cases=[{'N':n,'K':k,'independent_count':len(origin.reference.lcm_square_members(n,k))}
                       for n,k in [(1,9),(2,9),(3,9),(8,9),(9,9),(100,3)]],
        binding='Bind before parameter execution from public original N/K (or their explicitly declared raw representation), never from candidate returned values. The first5 cover minimum/boundaries/classes. The sixth changes the condition if supported.',
        narrow_scope='If K=3 is honestly unsupported, record that limitation and use N=81,K=9 as the fixed in-range sixth case. If minimum0 is supported, replace the first N=1 case by N=0,K=9. No result-driven extra cases.',
        unknown_interface='If six meaningful cases cannot be bound without inventing semantics, record material insufficiency; source can still execute safely. No host algorithm or adapter edits.',
        references=str(Path(origin.reference.__file__).resolve()),
        source_plus_maximum_parameter_ablation_compile_workers_per_attempt=9))
    immutable(RUN/'Initialization.json', dict(run_id=RUN.name,source='omni-row-1216',
        archived_deliveries=3,distinct_archived_contents=1,old_754_reexecutions=0,new_api_calls=0,
        new_worker_calls=0,created_utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    return verify_initial()


def verify_initial():
    origin.verify();transfer.verify()
    for rel,h in read(RUN/'Preservation.json').items():
        if sha(REPO/rel)!=h:raise ValueError('OLD_RUN_CHANGED:'+rel)
    assert len(base())==5
    for card in base():assert sha(card['code_path'])==card['source_sha256']
    return read(RUN/'Initialization.json')


def opportunities():
    """Exposed public material only; future pool registry is metadata, not a scan."""
    dest=RUN/'Task_Opportunity_Clues.json'
    if dest.exists():return read(dest)
    files=[REPO/'runs/natural_failure_acquisition_and_transfer_v1/Train_Public_Tasks.json',
           REPO/'runs/natural_frozen_package_transfer_20261123/Evaluation_Public_Tasks.json']
    rows={x['task_id']:(x,f) for f in files for x in read(f)}
    reviews=[
        ('omni-row-1216','EXACT_EXPOSED_SOURCE',
         'Count n within a bound under a square-LCM predicate. The operation must infer legal exponent classes, their own bounds and the total.',
         'Already the training source; never future independent confirmation.'),
        ('math-train-number_theory-185','ADJACENT_DEMAND_NOT_SAME_OPERATION',
         'Largest perfect-square divisor of1512 needs factor exponents rounded down to even values and a maximum divisor product.',
         'This is not bounded counting of n with square lcm. Do not label applicable without an independently justified reduction; existing factorization also covers part of it.'),
        ('omni-row-3012','ADJACENT_SIMPLE_COUNT_NOT_SAME_PREDICATE',
         'Count squares1^2..20^2 divisible by9, equivalently indices divisible by3. Inclusive bound and divisibility occur, but the computation is simple.',
         'Shared words square/divisible do not make the source-LCM predicate directly applicable or create meaningful headroom.'),
        ('omni-row-619','ADJACENT_CLASSIFICATION_DEMAND_SCOPE_UNCONFIRMED',
         'Existence/count of integer k with (k/2013)(a+b)=lcm(a,b) requires a different coprime/divisor-class feasibility and counting argument.',
         'A bounded square-LCM counter does not directly solve this existential two-variable relation. Candidate scope must be checked later; no automatic applicability.')]
    clues=[]
    for tid,relation,need,limit in reviews:
        task,file=rows[tid]
        clues.append(dict(task_id=tid,public_problem=task['problem'],problem_sha256=fingerprint(task['problem']),
            public_source_file=str(file),source_file_sha256=sha(file),exposure='ALREADY_EXPOSED_TRAIN_OR_DEVELOPMENT',
            relation=relation,actual_computational_need=need,limitation=limit,
            lineage='Local task identity known; original contest/year/item not independently reconstructed here.',
            qualified_future_task=False,sent_to_teacher=tid=='omni-row-1216'))
    registry=[x for x in read(transfer.RUN/'Selection_Rules.json')['sources']
              if x['dataset']=='KbsdJames/Omni-MATH' or x['path'].endswith('number_theory.parquet')]
    result=dict(role='BUDGET_PLANNING_ONLY_NOT_A_LEARNING_GATE',
        exposed_records_reviewed=len(rows),full_text_math_candidates_reviewed=len(clues),clues=clues,
        additional_direct_natural_opportunities_confirmed=0,
        future_source_registry_only=registry,new_future_task_contents_read=False,
        future_policy='After candidate freeze, define one bounded pool/order and exact operation-level applicability review, exclude all exposed/reserved identities and known translated/parameter families. No Actor-result selection, no Teacher access, no unbounded regex expansion or automatic parameter variants.',
        new_future_evaluation_episodes=0,scarcity_is_not_a_prerequisite_for_learning=True)
    immutable(dest,result);return result


def authorization_expected(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',actor_model='deepseek-flash',
        max_teacher_requests=2,max_actor_requests=16,max_total_model_requests=18,
        compiler_model_requests=0,scoring_model_requests=0,max_workers=26,max_learning_workers=18,max_actor_workers=8,
        preparation_workers=0,max_source_score_checks=4,max_actor_score_checks=4,max_cost_microusd=2000000,
        wall_seconds=14400,absolute_deadline_utc=DEADLINE,source_tasks=['omni-row-1216'],
        data_scope='Exposed1216 public problem and actual old Actor trace; three archived candidate identities and their identical full original content; targeted static/contract/adapter feedback, disclosed correct TRAIN references, new candidate and real public validation feedback; current five-tool catalog. Actor gets only public source, fixed catalog and own public feedback. No private reference/scorer code or future tasks.',
        workflow='One targeted revision plus at most one further real-feedback revision; verify immediately. Stop qualified or computationally repeated no-new-evidence delivery. At most6 independent parameter cases per delivery. Only qualified candidate gets four B/R source episodes under the new identical delivery protocol; no754 or hinted reruns.')


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED_USER_SECTION_8')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_NEW_RUN_BUDGET_SCOPE_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=sha(path):
        raise PermissionError('EXPLICIT_MATCHING_USER_GRANT_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')


def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    initialize();opportunities()
    import run_second_error_step_acquisition as r
    accepted=read(RUN/'Offline_Acceptance.json')
    assert accepted['passed'] and accepted['real_api_calls']==accepted['real_workers']==0
    first=r.wire_for(r.messages_for())
    immutable(RUN/'Teacher_Request_Preview.json',first)
    teacher_upper=len(canonical(first).encode())+256+r.PREVIOUS_CAP+r.FEEDBACK_CAP+128
    assert teacher_upper<=r.INPUT_CAP
    with delivery_scope(example()):
        task=PublicMathTask.parse(read(RUN/'Actor_Public_Tasks.json')[0])
        cap=capacity_check(task,p.prior.catalog(base()))
        upper=cap['full_schedule_input_proxy_upper']+2049
        assert upper<=32768
    immutable(RUN/'Capacity_Preview.json',dict(teacher_first_wire_bytes=len(canonical(first).encode()),
        teacher_second_wire_upper=teacher_upper,teacher_input_cap=r.INPUT_CAP,
        actor_baseline=cap,actor_with_one_new_catalog_item_upper=upper,actor_input_cap=32768,
        prospective_item_cap_escaped_bytes=2048,raw_archive_unchanged=True))
    system,instructions=prompt_values(example())
    immutable(RUN/'Shared_Delivery_Protocol.json',dict(version='shared-delivery-refinement-v1',
        system=system,instructions=instructions,controller_mode_unchanged=p.POLICY.mode,
        strict_parser_unchanged=True,no_object_extraction_for_dispatch=True,common_B_R=True,
        activation='Explicit per-episode opt-in scope; original module files/defaults restored afterward. Single concurrent episode.'))
    price=dict(checked_utc_date='2026-11-24',official_url='https://api-docs.deepseek.com/quick_start/pricing/',
        teacher=dict(model='deepseek-v4-pro',documented_version='DeepSeek-V4-Pro-0813',input_peak=1.32,output_peak=3.96),
        actor=dict(model='deepseek-flash',documented_version='DeepSeek-V4.1-Flash-1017',input_peak=.30,output_peak=1.20),
        unit='USD per million tokens',not_an_invoice=True)
    immutable(RUN/'Price_Precheck.json',price)
    budget=dict(teacher_requests=2,actor_requests=16,total_model_requests=18,compiler_model_requests=0,scoring_model_requests=0,
        preparation_workers=0,learning_workers=18,actor_workers=8,total_workers=26,user_worker_ceiling=40,
        worker_derivation='2 deliveries*(1 source+6 parameters+1 return ablation+1 compiled call)+4 Actor episodes*2 calls; preparation0. Unused allowance does not transfer.',
        max_parameter_cases_per_delivery=6,source_scores=4,actor_scores=4,
        teacher_input_cap=r.INPUT_CAP,teacher_output_cap=r.OUTPUT_CAP,actor_input_cap=32768,actor_output_cap=4096,
        max_tokens=2*(r.INPUT_CAP+r.OUTPUT_CAP)+16*36864,max_cost_microusd=2000000,wall_seconds=14400,
        supplier_classified_peak_upper_usd=2*(r.INPUT_CAP*1.32+r.OUTPUT_CAP*3.96)/1e6+16*(32768*.30+4096*1.2)/1e6,
        ledger_conservative_upper_microusd=2*math.ceil((r.INPUT_CAP+r.OUTPUT_CAP)*3.96)+16*math.ceil(36864*1.2),
        absolute_deadline_utc=DEADLINE,no_qualified_artifact_means_actor0=True,unused_budget_nontransferable=True)
    assert budget['ledger_conservative_upper_microusd']<=budget['max_cost_microusd']
    immutable(RUN/'Budget_Preview.json',budget)
    write_protocols(budget)
    fixed={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file() and f.suffix not in {'.log','.lock'}}
    new_sources=['scripts/prepare_second_error_step_acquisition.py','scripts/run_second_error_step_acquisition.py',
        'scripts/report_second_error_step_acquisition.py','scripts/tests/test_second_error_step_acquisition.py',
        'FlowEvo/src/failure_evo/math_delivery_refinement.py']
    old=read(origin.RUN/'Freeze.json')
    inherited=dict(old['inherited'],**old['scripts'])
    plan=dict(version='second-error-step-acquisition-v1',run_id=RUN.name,role='EXPOSED_TRAINING_DEVELOPMENT',
        source_tasks=SOURCES,baseline='C5;754 excluded, old historical L0 preserved',
        source_setting='EARLIER_TWO_TOOL_B; current C5 status is measured only in the conditional new check',
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',
        teacher_config=dict(temperature=0,thinking='disabled',stream=False,response_format='json_object',max_tokens=r.OUTPUT_CAP),
        actor_model='deepseek-flash',actor_policy=asdict(p.POLICY),actor_delivery_version='shared-delivery-refinement-v1',
        provider_seed=old['provider_seed'],network_policy=old['network_policy'],transport_limits=old['transport_limits'],worker=old['worker'],
        budget=budget,deadline=DEADLINE,model_callgraph={'teacher':2,'source_actor':16,'compiler':0,'score':0,'other':0},
        learning='Targeted old-candidate repair plus one actual-feedback revision at most. Source executes before host coverage review when safe. No extra call for repeated computational delivery without new execution evidence.',
        parameter_review='Freeze6 mathematical cases/policy now; bind to the model-declared API before running them. No host algorithm, candidate/adapter change, or candidate-as-reference. Reuse flat lossless normalization only.',
        actor='If and only if qualified, B/R each2 repetitions on1216 with identical refined delivery, four slots/two-call window, no task-specific hints/parameters; source/development evidence only.',
        unknown='Existing total deadline600s, cleanup10s, no resend of SEND_UNKNOWN. Shared ledger, first unknown/identity/accounting issue globally stops; no budget borrowing.',
        future_evaluation=0,skill754_regeneration_or_reruns=0,
        scripts={s:sha(REPO/s) for s in new_sources},inherited=inherited,inputs=fixed,
        documents={str(f.relative_to(REPO)):sha(f) for f in (OUT/'Shared_Delivery_Protocol_Update.md',OUT/'Second_Error_Step_Acquisition_Protocol.md',OUT/'Task_Opportunity_Clues.md')})
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return verify()


def verify():
    verify_initial();plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for name in ('scripts','inherited','documents'):
        for rel,h in plan[name].items():
            if sha(REPO/rel)!=h:raise ValueError('FROZEN_SOURCE_OR_DOCUMENT_DRIFT:'+rel)
    for rel,h in plan['inputs'].items():
        if sha(RUN/rel)!=h:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    return plan


def write_protocols(budget):
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'Shared_Delivery_Protocol_Update.md').write_text('''# 共同交付协议：有限修复

新版本 `shared-delivery-refinement-v1`，只在本轮 B/R 的同一显式作用域启用。旧文件和默认协议不变，旧754的48局及1216旧交付不补执行、不补评分。

读取两条原R调用意图和四条1141最终响应：两条意图有正确函数名/参数片段，但完整消息含正文或多个对象；其中一条自述返回并无Worker。四条最终输出完整接收但finish_reason=length，最终JSON不可接受。它们不是合法调用被调度器遗漏，也不是网络缺失。

只做三项改动：从实际调用schema及旧匹配n=2已验证夹具构造最小合法例子；解释只能放在允许的work/answer字段，调用对象没有explanation字段，提交调用后停止等待真实反馈；FORMAT_ERROR准确说明对象外文字、多对象或不可解析对象，并明确本轮未执行/无真实返回/修正消耗剩余轮次；最终轮只索取action、answer，不再要求长推导。

原严格解析器和拒绝边界不放宽。诊断扫描只提供语法事实，不从正文挑对象执行，不把自述返回放入工具value。原四轮、前两轮最多两次工具调用、32768输入/4096输出上限、公共回放、截止及评分保持一致。没有额外模型、额外续解或新API。

六项有限零API验收通过：归档坏消息拒绝及完整反馈、合法/正文/多对象/截断/自述五种形态、相同四轮控制器和真实最终wire、Teacher完整反馈投影、无合格产物不启动Actor、重复无新证据不再请求。8个Actor响应和1个Teacher响应均为本地替身，真实API0、Worker0；已有旧匹配实际Worker回执直接复用。真实Actor交付能力待本轮条件通过后的1216检查，不能由Mock通过代替。
''')
    (OUT/'Second_Error_Step_Acquisition_Protocol.md').write_text(f'''# 第二类错误职责：1216定向获取

Run `{RUN.name}`；最终协议SHA见Run内Freeze_Receipt.json。来源题为计数正整数n≤1000且lcm(n,9)为完全平方数。保留原题完整投影和全部原轨迹。原轨迹31→43→52→52来自更早两工具B，43只是中途正确值、没有当时的评分确认；不冒充当前五工具已重新失败。

共同基线为实际五工具包，源码/契约/权限已核对并为本Run单独授权调用范围；754保持原受限draft，不进入B。合格后R=C5+本轮单一合格产物。两组统一使用新的共同交付协议，不与旧协议成绩拼接。

Teacher收到完整1216题面、真实轨迹、三份旧交付身份（内容逐字节相同，完整内容无损只附一次）、完整定向反馈和允许的正确训练参考。旧契约路径为operations.count_square_coprime.contract，所需为operations.count_square_coprime；source_arguments旧为列表但接口要求字典；旧来源/参数/编译全未执行。旧helper把各类上界留给调用者，适配器硬写[1000,333,111,12,1]并拟调用五次，与一次来源调用接口冲突。反馈不混淆静态发现与实际执行。

模型提出职责、接口、范围和算法，从公开原始条件在模块内部处理类别、各类有效上界、排除与合并。允许内部辅助函数或有界直接枚举，来源适配器只做原始参数的一次汇总调用及标量转换。宿主不补算法、来源适配器、缺失契约字段或截断JSON。研究说明不设文字匹配门槛。安全、明确的来源调用先执行，之后再判断具体错误是否真的被覆盖。

正确训练参考明确提供：独立逐n检查lcm和整数平方，来源43；类别0/1/2/4/6各21/12/7/2/1，原a=1不能沿用a=0界限。参考实现、私有评分器及未来题不送Teacher，Actor也不接收私有答案。真实设置是失败/中途恢复推理、执行反馈和训练正确参考共同支持。

最多2次Teacher：一次定向修订，真实检查后最多再修订一次。成功即停；旧计算源码/入口/契约/适配器/参数重复且无新增执行证据时不再发送。每次安全来源执行后，按冻结Parameter_Review_Policy绑定六个独立数学案例，覆盖最小值、2/3和8/9边界、类别出现及条件变化；诚实窄范围按预定替代规则登记。绑定在参数执行前完成，不看候选返回挑参考。来源、参数、返回置空、确定性编译绑定依次完成，每交付最多9Worker。正常宿主参数/职责审查属于本授权内的执行阶段，不重复申请。

只有来源、参数、返回依赖、编译调用和错误职责覆盖都通过，才运行1216的B/R各两次，共4局/16请求。固定顺序B0、R0、R1、B1，四轮及同样工具窗口；无函数名提示，无宿主正式参数，无额外轮次。来源示例可能出现在技能卡，故答对不是独立迁移，复述示例不是执行收益。两组锁定后才评分。

上限：Teacher2、Actor16、总模型18；编译/评分/其他模型0。每份交付1来源+6参数+1返回依赖+1编译，2份最多18Worker；Actor最多8，准备0，合计26（低于用户40上限），不转余量。来源宿主评分最多4，Actor评分4。无合格产物则Actor0。

Teacher实际配置deepseek-v4-pro、temperature0、thinking disabled、JSON输出、输入上界131072、输出12288；Actor deepseek-flash，原四轮设置与输出4096不变。模型实际响应身份另核对，不能仅因角色名Teacher就声称效果更强。价格于2026-11-24核验，见[DeepSeek官方定价](https://api-docs.deepseek.com/quick_start/pricing/)及Price_Precheck.json。分类峰值上界${budget['supplier_classified_peak_upper_usd']:.6f}，保守账本上界${budget['ledger_conservative_upper_microusd']/1e6:.6f}，总金额上限$2；两种上界均非实际费用预测。

在线最多4小时，绝对截止北京时间2026-11-28 23:59:59。原600秒整请求和10秒清理规则不改；发送未知保留预留并停机，不自动重发。旧Run余额不继承。本轮新自然评价0、754补跑/点名/重生成0；未取得精确Run/协议/预算授权前新增API保持0。

归档所有失败和版本；得到正确受限产物也不自动开展大规模未来评价。后续机会表只用于预算规划，不把“先证明迁移”变成允许学习的门槛。未来题适用确认必须等新候选冻结后另行固定范围，不向Teacher提供未来题或答案。
''')
    clues=read(RUN/'Task_Opportunity_Clues.json')
    lines=['# 后续任务机会：只作规划','',
        '本次仅审查已曝光的200训练题和37题旧评价中的相关公开材料，没有读取新的未来题内容。字面筛选只定位阅读候选，不等于数学适用。除1216本身，尚未确认可直接承接的新自然机会；这不阻止本次学习。','',
        '| 已曝光任务 | 计算需求 | 对当前目标的限制 |','| --- | --- | --- |']
    for row in clues['clues']:lines.append('| '+row['task_id']+' | '+row['actual_computational_need']+' | '+row['limitation']+' |')
    lines+=['','未来候选来源先登记已固定版本的MATH数论和Omni-MATH池，具体文件/hash见Task_Opportunity_Clues.json。本轮未选新题、未运行B/R筛题。候选冻结后，应按真实契约完成一次有边界的数学适用审查，排除全部曝光/封存及已知同源派生，保留原题谱系不确定性；不把同概念或关键词命中算可用机会，不自动用参数变体填满自然题数。']
    (OUT/'Task_Opportunity_Clues.md').write_text('\n'.join(lines)+'\n')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','verify_initial','opportunities','freeze','verify','run','report'])
    parser.add_argument('--authorization',type=Path);args=parser.parse_args()
    if args.command=='run':
        from run_second_error_step_acquisition import run
        result=run(args.authorization)
    elif args.command=='report':
        from report_second_error_step_acquisition import report
        result=report()
    else:result=globals()[args.command]()
    if args.command in {'freeze','verify'}:result=dict(run_id=RUN.name,protocol_sha256=fingerprint(result),verified=True,budget=result['budget'])
    print(canonical(result))
