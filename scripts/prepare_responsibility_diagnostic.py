"""Two isolated from-scratch acquisition conditions on exposed1216 only."""
import argparse
from dataclasses import asdict
import datetime as dt
import json
import math
from pathlib import Path

import prepare_second_error_step_acquisition as previous
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import IsolatedCodeSandbox
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.math_delivery_refinement import delivery_scope
from failure_evo.math_bounded_protocol import capacity_check
from code_math.no_gold import PublicMathTask
from run_natural_failure_acquisition import copy_library

REPO = previous.REPO
RUN = REPO / 'runs/responsibility_vs_implementation_20261125'
OUT = REPO / 'reports' / RUN.name
LIVE = RUN / 'real_01'
read, sha, p, c = previous.read, previous.sha, previous.p, previous.c
SOURCES = {'A': 'omni-row-1216', 'B': 'omni-row-1216'}
DEADLINE = '2026-11-29T15:59:59+00:00'


def base(): return read(RUN / 'Baseline/Cards.json')
def example(): return read(RUN / 'Actor_Call_Example.json')['object']


def audit_previous():
    path = RUN / 'Previous_Prompt_Audit.json'
    if path.exists(): return read(path)
    wires = []
    for i in (0, 1):
        f = previous.LIVE / 'channel/requests/acquire/lcm_1216/teacher' / str(i + 1) / 'request.json'
        wire = read(f); body = json.loads(wire['messages'][1]['content'])
        assert wire == read(previous.LIVE / 'jobs/lcm_1216' / f'attempt_{i}' / 'Teacher_Wire_Preview.json')
        archived = body['archived_deliveries']
        assert len(archived['identities']) == 3
        assert body['source']['problem'] == read(previous.RUN / 'Source_Manifest.json')['full_original_problem']
        excerpts = {
            'design_permission': 'You choose the computational responsibility, input representation, supported range and algorithm;',
            'host_role': 'The host never edits core code or source adapter.',
            'internal_helpers': 'internal helpers are allowed.',
            'source_binding': 'source_arguments must be a dictionary keyed by entry parameters, while the adapter makes exactly one positional learned_op call.',
            'framing': 'This is one targeted revision of the archived candidate plus at most one further actual-feedback revision;'}
        assert all(value in body['instructions'] for value in excerpts.values())
        generic = body['targeted_feedback']['error_step_coverage']['provenance']
        assert 'after safe execution' in generic and body['targeted_feedback']['source']['executed'] is False
        wires.append(dict(attempt=i,request_ref=str(f),request_sha256=sha(f),wire_sha256=fingerprint(wire),
            excerpts=excerpts,archived_response_identities=archived['identities'],
            complete_old_delivery_copies=1,additional_current_candidate_copy=int('revision' in body),
            single_call_text_present=True,complete_legal_binding_example_present=False,
            contradictory_provenance=generic,explicit_source_executed=False,
            json_output_type=wire['response_format'],max_output_tokens=wire['max_tokens']))
    findings = [
        dict(question=1,classification='EXPLICIT_DESIGN_FREEDOM_BUT_REPLACEMENT_NOT_SPELLED_OUT',
             finding='The actual text permits choosing responsibility, input representation and algorithm; there is no fixed entry-name schema. It does not explicitly say replace the old entry, parameters and adapter.',
             new_action='Explicitly permit a fresh entry, parameters, implementation and source adapter.'),
        dict(question=2,classification='NO_CONFIRMED_PRESERVATION_CONFLICT',
             finding='Neither actual instruction requires keep the old function, minimal changes, or preserve the adapter. Revision framing exists, but it is not a literal preservation constraint.',
             new_action='Use from-scratch framing; do not claim a proven contradictory instruction.'),
        dict(question=3,classification='NO_CONFIRMED_ARCHIVE_TO_CANDIDATE_CONSTRAINT',
             finding='The host-never-edits sentence applies to host behavior; preserve exact JSON concerns syntax. No actual message explicitly forbids the model from changing new code.',
             new_action='State that old archives are immutable but newly generated code can differ freely.'),
        dict(question=4,classification='PRESENTATION_RISK_NOT_CAUSALLY_ESTABLISHED',
             finding='The three old response identities are retained but their identical complete content occurs once per request. The second wire additionally includes the current candidate. This keeps the old helper/adapter salient; no causal anchoring claim follows.',
             new_action='Neither new condition receives the old candidate source or hardcoded adapter; own-condition revision may include its own new draft.'),
        dict(question=5,classification='CONCRETE_EXAMPLE_GAP',
             finding='One positional source call and dictionary source_arguments were described accurately in prose, but no complete legal source-binding example was supplied. The salient old adapter attempted five calls.',
             new_action='Both conditions get the same independently checked old-development contract and single-call adapter example.'),
        dict(question=6,classification='CONFIRMED_PROVENANCE_TEXT_CONFLICT',
             finding='Generic after safe execution text coexists with executed=false/NOT_EXECUTED. Concrete states are correct; the generic wording inaccurately suggests execution.',
             new_action='New feedback derives provenance from actual execution and guard evidence; no blanket execution claim.')]
    result = dict(scope='Only two actual wires, their builder, dynamic delivery contract and checker.',
        wires=wires,findings=findings,explicit_function_preservation_conflicts_found=0,
        provenance_text_conflicts_found=1,causal_old_source_anchoring_established=False,
        templates={str(f.relative_to(REPO)):sha(f) for f in [REPO/'scripts/run_second_error_step_acquisition.py',
            REPO/'scripts/run_error_step_acquisition.py',REPO/'scripts/acquisition_feedback_checks.py']},
        no_old_artifact_changes=True,new_api_calls=0)
    immutable(path,result);return result


def initialize():
    if (RUN/'Initialization.json').exists(): return verify_initial()
    previous.verify()
    assert read(previous.RUN/'postrun/Closure.json')['review_complete']
    protected={str(f.relative_to(REPO)):sha(f) for root in (previous.RUN,previous.OUT)
               for f in root.rglob('*') if f.is_file() and f.suffix!='.lock'}
    immutable(RUN/'Preservation.json',protected)
    cards=copy_library(previous.base(),RUN/'Baseline');immutable(RUN/'Baseline/Cards.json',cards)
    assert len(cards)==5 and p.prior.catalog(cards)==p.prior.catalog(previous.base())
    assert all(x['source_sha256']!=previous.transfer.CODE_SHA for x in cards)
    immutable(RUN/'Baseline_Manifest.json',dict(role='CURRENT_FIVE_TOOLS_NO_754',cards=cards,
        catalog=p.prior.catalog(cards),scope=p.prior.permission(cards,['omni-row-1216'],2,'training_support',RUN.name)))
    event=read(previous.RUN/'sources/lcm_1216.json')
    for condition in SOURCES: immutable(RUN/'sources'/f'{condition}.json',event)
    immutable(RUN/'Source_Manifest.json',dict(read(previous.RUN/'Source_Manifest.json'),
        conditions=['A','B'],role='EXPOSED_TRAINING_DEVELOPMENT',old37_excluded_from_independent_confirmation=True))
    immutable(RUN/'Full_Actor_Record.json',read(previous.RUN/'sources/lcm_1216_Full_Actor_Record.json'))
    immutable(RUN/'Allowed_Training_References.json',read(previous.RUN/'Allowed_Training_References.json'))
    fact=read(previous.RUN/'private/Independent_Reference_Facts.json')['lcm_1216']
    immutable(RUN/'private/Independent_Reference_Facts.json',{condition:fact for condition in SOURCES})
    immutable(RUN/'Training_Reference_Disclosure.json',dict(
        actual_information_condition='Identical public source, real failure/intermediate recovery, correct TRAIN answer and explanation, currentC5 catalog and legal interface example. B additionally receives the whole-count responsibility specification.',
        reference_implementation_or_private_scoring_code_sent=False,future_questions_sent=False,
        old_candidate_or_hardcoded_adapter_sent=False,conditions_share_new_candidates_or_feedback=False,
        actor_role='Source-development only; selected candidate may contain training usage examples, which is not independent transfer.'))
    immutable(RUN/'Actor_Call_Example.json',read(previous.RUN/'Shared_Call_Example.json'))
    immutable(RUN/'Actor_Public_Tasks.json',[dict(task_id='omni-row-1216',problem=event['public_source']['problem'])])
    policy=read(previous.RUN/'Parameter_Review_Policy.json')
    immutable(RUN/'Validation_Policy.json',dict(full_predicate_policy=policy,
        whole_case_role='Already-exposed development cases, never independent evaluation.',
        per_delivery_worker_cap=9,per_delivery_parameter_cap=6,
        local_helper_policy='If the6 whole-predicate cases cannot map, record all as NOT_MAPPED and run up to3 independently referenced local cases within the declared helper scope. Local correctness cannot qualify a whole-error capability. Never compare a local count directly with43.',
        local_case_selection='Before local execution, bind public small integers/boundaries by declared semantics. For a prime-coprime-square helper the fixed local cases are limit1,p3; limit3,p3; limit10,p3. Other helper meanings require an explicit independent enumeration/arithmetic reference and at most3 cases. Unclear semantics are material insufficiency, not invented mapping.',
        local_reference_permission='User section6.2 explicitly permits local diagnostics. Known correct TRAIN mathematical references may be sent with provenance; candidate-generated expected is never the reference.',
        execution_before_value_review=True,no_text_match_gate=True,
        admission='Source complete and correct;6 declared full-policy cases including predeclared narrow-scope alternatives; concrete coverage inside module; return dependency and compiled call. Local-only success never qualifies.',
        actor_selection_priority=['A','B'],actor_no_qualified_means0=True,
        no_multicall_source_executor_change=True))
    # A real old operation supplies schema and one-call syntax; no1216 code is given.
    card=next(x for x in cards if x['helper_name']=='count_perfect_matchings_2xn')
    candidate=dict(code=Path(card['code_path']).read_text(),entry_point=card['helper_name'],
        operations=card['operation_contracts'],source_arguments={'n':2},
        source_adapter_code='from flowevo_skills import learned_op\n\ndef recover_source():\n    return str(learned_op(2))\n',
        usage_guide={'applicability':'Old development2-by-2 matching fixture only.'})
    immutable(RUN/'preparation/Binding_Fixture_Candidate.json',candidate)
    immutable(RUN/'Binding_Example.json',dict(role='OLD_DEVELOPMENT_INTERFACE_EXAMPLE_NOT_CURRENT_TASK_SOLUTION',
        public_fixture='Count one-direction perfect matchings of the2-by-2 grid.',
        entry_point=candidate['entry_point'],operations=candidate['operations'],
        source_arguments=candidate['source_arguments'],source_adapter_code=candidate['source_adapter_code'],
        explanation='The JSON dictionary is keyed by the real entry parameters. recover_source makes exactly one positional learned_op(2) call. The exported module may internally call its own helpers any number of times within resources. No need to preserve this example entry or parameters in your candidate.',
        origin_model_source_sha256=card['source_sha256'],example_has_no_1216_parameters=True))
    audit_previous()
    immutable(RUN/'Initialization.json',dict(run_id=RUN.name,created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        models_sent=0,source='omni-row-1216',conditions=2))
    return verify_initial()


def verify_initial():
    previous.verify()
    for rel,h in read(RUN/'Preservation.json').items():
        if sha(REPO/rel)!=h: raise ValueError('OLD_RUN_CHANGED:'+rel)
    for card in base():
        if sha(card['code_path'])!=card['source_sha256']: raise ValueError('BASELINE_CODE_CHANGED')
    return read(RUN/'Initialization.json')


def fixture():
    initialize()
    if (RUN/'preparation/Binding_Fixture_Result.json').exists(): return read(RUN/'preparation/Binding_Fixture_Result.json')
    import acquisition_feedback_checks as checks
    import acquisition_loop_revision as old
    candidate=read(RUN/'preparation/Binding_Fixture_Candidate.json');checked=checks.inspect_candidate(candidate)
    assert checked['source_execution_allowed']
    root=RUN/'preparation/execution'
    budget=PersistentBudget(RUN/'preparation/budget.jsonl',run_id=RUN.name+'/preparation',
        protocol_hash=fingerprint(read(RUN/'Binding_Example.json')),max_calls=0,max_tokens=0,max_tools=1,
        max_cost_microusd=0,token_rate_microusd_per_million=0,tool_cost_upper_microusd=0,
        max_tool_milliseconds=15000,tool_milliseconds_upper=15000,wall_seconds=600)
    image=read(previous.RUN/'Freeze.json')['worker']['image']
    box=IsolatedCodeSandbox(image=image,budget=budget,root=root,timeout_seconds=5,absolute_deadline=DEADLINE)
    box.root.mkdir(parents=True,exist_ok=True)
    validator=old.ScopedSourceValidator(sandbox=box,private_reference=lambda tid:'2',root=root)
    event=dict(problem_id='old-development-matching-n2')
    result=validator.source(event,checked['candidate'],checked['identity'],'binding_fixture',RUN/'preparation')
    assert result['passed'] and result['source_answer']=='2' and result['source_argument_mapping_verified']
    immutable(RUN/'preparation/Binding_Fixture_Result.json',dict(passed=True,worker_calls=1,model_calls=0,
        example_sha256=sha(RUN/'Binding_Example.json'),candidate_identity=checked['identity'],source=result,
        budget=budget.snapshot(),only_interface_wiring_not_new_algorithm_test=True))
    return read(RUN/'preparation/Binding_Fixture_Result.json')


def authorization_expected(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',actor_model='deepseek-flash',
        source_tasks=['omni-row-1216'],teacher_conditions=['A_AUTONOMOUS_RESPONSIBILITY','B_GIVEN_RESPONSIBILITY'],
        max_teacher_requests=4,max_teacher_requests_per_condition=2,max_actor_requests=16,max_model_requests=20,
        max_formal_workers=44,preparation_workers=1,max_all_workers=45,max_source_scores=8,max_actor_scores=4,
        preparation_host_scores=1,max_all_host_scores=13,
        compiler_model_requests=0,max_cost_microusd=3000000,wall_seconds=14400,absolute_deadline_utc=DEADLINE,
        data_scope='Identical exposed1216 public problem, original actual Actor trace, disclosed correct TRAIN references, current five-tool catalog and old-development legal contract/source-call example. B adds only target responsibility. Each condition sees only its own new candidates and public verification feedback. Actor sees public source, fixed catalog and own public transcript. No old1216 code/adapter, future tasks, reference implementation or private scorer code.',
        workflow='A thenB, draft then at most one actual-check revision each; validate before revision and stop qualified. SelectA if qualified elseB, otherwise Actor0; four source B0/R episodes if selected, no hints or extra rounds. No754/new natural evaluation.')


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve(): raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED_USER_SECTION_8')
    if read(path)!=authorization_expected(plan): raise PermissionError('EXACT_NEW_RUN_SCOPE_REQUIRED')
    rec=read(RUN/'Authorization_Record.json')
    if not rec.get('user_authorized') or rec.get('protocol_sha256')!=fingerprint(plan) or rec.get('authorization_sha256')!=sha(path): raise PermissionError('EXPLICIT_MATCHING_GRANT_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE): raise PermissionError('AUTHORIZATION_EXPIRED')


def freeze():
    if (RUN/'Freeze.json').exists(): return verify()
    initialize()
    import run_responsibility_diagnostic as r
    assert read(RUN/'Offline_Acceptance.json')['passed']
    assert read(RUN/'preparation/Binding_Fixture_Result.json')['passed']
    wires={condition:r.wire_for(r.messages_for(condition)) for condition in SOURCES}
    for condition,wire in wires.items(): immutable(RUN/f'Teacher_{condition}_Request_Preview.json',wire)
    a,b=[json.loads(wires[k]['messages'][1]['content']) for k in ('A','B')]
    differences=[k for k in a if a[k]!=b[k]]
    assert differences==['condition','responsibility_instruction'] or set(differences)=={'condition','responsibility_instruction'}
    immutable(RUN/'Condition_Difference.json',dict(differing_fields=differences,A=a['responsibility_instruction'],B=b['responsibility_instruction'],
        shared_payload_sha256=fingerprint({k:v for k,v in a.items() if k not in differences}),
        B_adds_algorithm_or_math_reference=False,old_candidate_in_either=False))
    teacher_bounds={key:len(canonical(wire).encode())+256+r.PREVIOUS_CAP+r.FEEDBACK_CAP+128 for key,wire in wires.items()}
    assert max(teacher_bounds.values())<=r.INPUT_CAP
    with delivery_scope(example()):
        cap=capacity_check(PublicMathTask.parse(read(RUN/'Actor_Public_Tasks.json')[0]),p.prior.catalog(base()))
        assert cap['full_schedule_input_proxy_upper']+2049<=32768
    immutable(RUN/'Capacity_Preview.json',dict(teacher_full_revision_wire_upper=teacher_bounds,
        teacher_input_cap=r.INPUT_CAP,actor_baseline=cap,actor_with_new_item_upper=cap['full_schedule_input_proxy_upper']+2049,
        bounded_feedback_cap=r.FEEDBACK_CAP,previous_record_cap=r.PREVIOUS_CAP))
    price=dict(verified_client_date='2026-11-25',url='https://api-docs.deepseek.com/quick_start/pricing/',
        teacher=dict(model='deepseek-v4-pro',version='DeepSeek-V4-Pro-0813',input_peak=1.32,output_peak=3.96),
        actor=dict(model='deepseek-flash',version='DeepSeek-V4.1-Flash-1017',input_peak=.30,output_peak=1.20),unit='USD per million tokens')
    immutable(RUN/'Price_Precheck.json',price)
    budget=dict(teacher_requests=4,actor_requests=16,total_model_requests=20,compiler_model_requests=0,
        teacher_per_condition=2,learning_workers=36,learning_workers_per_condition=18,actor_workers=8,
        preparation_workers=1,formal_workers=44,all_workers=45,user_worker_ceiling=48,
        source_scores=8,actor_scores=4,preparation_host_scores=1,all_host_scores=13,
        teacher_input_cap=r.INPUT_CAP,teacher_output_cap=r.OUTPUT_CAP,
        actor_input_cap=32768,actor_output_cap=4096,max_tokens=4*(r.INPUT_CAP+r.OUTPUT_CAP)+16*36864,
        supplier_classified_peak_upper_usd=4*(r.INPUT_CAP*1.32+r.OUTPUT_CAP*3.96)/1e6+16*(32768*.3+4096*1.2)/1e6,
        ledger_conservative_upper_microusd=4*math.ceil((r.INPUT_CAP+r.OUTPUT_CAP)*3.96)+16*math.ceil(36864*1.2),
        max_cost_microusd=3000000,wall_seconds=14400,absolute_deadline_utc=DEADLINE,
        unused_budget_nontransferable=True,no_qualified_means_actor0=True)
    assert budget['ledger_conservative_upper_microusd']<=budget['max_cost_microusd']
    immutable(RUN/'Budget_Preview.json',budget)
    write_protocol(budget)
    old=read(previous.RUN/'Freeze.json')
    scripts=['scripts/prepare_responsibility_diagnostic.py','scripts/run_responsibility_diagnostic.py','scripts/tests/test_responsibility_diagnostic.py']
    fixed={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file() and f.suffix not in {'.lock','.log'}}
    inherited=dict(old['inherited'],**old['scripts'])
    plan=dict(run_id=RUN.name,version='responsibility-versus-implementation-v1',role='EXPOSED_TRAINING_DEVELOPMENT',
        source_tasks=SOURCES,condition_order=['A','B'],attempts_per_condition=2,actor_selection_priority=['A','B'],
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',
        teacher_config=dict(temperature=0,thinking='disabled',stream=False,max_tokens=r.OUTPUT_CAP,response_format='json_object'),
        actor_model='deepseek-flash',actor_policy=asdict(p.POLICY),actor_delivery_version='shared-delivery-refinement-v1',
        actor_order=['B0/r0','R/r0','R/r1','B0/r1'],provider_seed=old['provider_seed'],network_policy=old['network_policy'],
        transport_limits=old['transport_limits'],worker=old['worker'],budget=budget,deadline=DEADLINE,
        callgraph={'teacher':4,'actor':16,'compiler':0,'score_model':0,'other':0},
        rules='Fresh candidates only; shared materials and verifier. Local diagnostics separate from full-error qualification. No changes to source-binding executor. Qualified first draft freezes. Each condition sees no other-condition output. First unknown globally stops without resend.',
        scripts={name:sha(REPO/name) for name in scripts},inherited=inherited,inputs=fixed,
        documents={str(f.relative_to(REPO)):sha(f) for f in (OUT/'Prompt_and_Schema_Audit.md',OUT/'Responsibility_Diagnostic_Protocol.md')})
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    return verify()


def verify():
    verify_initial();plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for section in ('scripts','inherited','documents'):
        for rel,h in plan[section].items():
            if sha(REPO/rel)!=h: raise ValueError('FROZEN_SOURCE_DRIFT:'+rel)
    for rel,h in plan['inputs'].items():
        if sha(RUN/rel)!=h: raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    return plan


def write_protocol(budget):
    OUT.mkdir(parents=True,exist_ok=True)
    lines=['# 上轮实际提示与schema：有限审查','',
        '只读取上轮两份实际Teacher请求、构造模板及现有解析/契约检查。旧材料不改。六项发现如下；可能影响生成的呈现方式不是因果结论。','',
        '| 问题 | 证据分类 | 发现与新协议处理 |','| --- | --- | --- |']
    for x in read(RUN/'Previous_Prompt_Audit.json')['findings']:
        lines.append(f"| {x['question']} | {x['classification']} | {x['finding']} {x['new_action']} |")
    lines+=['','未发现明确的保留原函数/最小修改指令冲突。已确认的是缺少完整合法来源示例，以及通用执行provenance措辞冲突。旧源码呈现可能有影响，但本轮不能凭历史对比证明锚定。实际wire路径与哈希见Run内Previous_Prompt_Audit.json。']
    (OUT/'Prompt_and_Schema_Audit.md').write_text('\n'.join(lines)+'\n')
    text=f'''# 职责选择与实现：冻结开发诊断

Run `{RUN.name}`；最终协议SHA见Freeze_Receipt.json。完整原题保持为计数正整数n≤1000且lcm(n,9)为完全平方数，原公开投影的LaTeX标点原样保留。历史31→43→52→52来自更早两工具B；当前五工具不被宣称已经重新失败。旧37题和本题均已曝光，不能用作新版本独立确认。

A自主决定操作职责、输入输出和留给Agent的工作。B收到完全相同的完整题面、真实轨迹、正确训练参考、五工具目录、契约与单次来源调用示例，只额外要求：以公开原始数量条件直接计算整题计数，类别、有效范围、计数与合并在程序内部完成。B没有额外算法、公式、指数或上界列表。两组已有正确参考相同（含43、分类数学解释与小例子），实际信息条件充分披露。

两个独立从头作业，不放入旧1216源码或硬编码适配器。明确允许新入口、新参数、新实现与新适配器；可以复用算法思想并使用内部辅助函数。合法示例来自旧2×2单向匹配开发夹具：真实契约、字典参数、一次位置调用、返回转标量。示例不提供当前题参数或解法。准备使用1次隔离Worker核实，计入总量。

先执行A（最多初稿+修订），再独立执行B；每次交付实际检查后才修订，首次合格即冻结。A/B不获得对方新代码或反馈。输出仍为既有JSON对象和动态operations契约；研究说明不是文字门槛。保留已有无损平铺契约包装，不改Python字节，不补适配器，不拼接截断输出。

安全且绑定明确时，先执行来源再进行职责审查。原单次来源绑定和隔离后端不变。六项整题案例复用此前已曝光的独立参考及原有窄范围预定替代规则；先按模型声明绑定，再执行，不从输出反推参考。如果仍是窄helper，六项整题记录NOT_MAPPED，并允许最多3项合法、独立参考的局部检查，正确局部量绝不直接比较整题43。单交付参数总量≤6、Worker≤9；局部检查成功不能成为职责合格。

分别记录解析/守卫、实际执行、来源完整答案、整题/局部参数、职责覆盖、返回依赖和编译绑定。只在来源、整题参数、职责均通过后进行返回置空与确定性编译真实调用。反馈provenance由真实状态生成；没有执行不使用after safe execution文字，真实局部返回与整题答案分开，不捏造数值反例。两个作业使用完全相同规则。

产物选择先验固定：A合格优先A，否则B合格选B，否则Actor0。两个学习作业均结束后再选，不按Actor成绩换版本。B0=当前五工具，R=同包+选定产物；1216各两次、固定B0/r0→R/r0→R/r1→B0/r1，四轮/前两轮调用/每局最多两次；使用同一已修复协议，不点名新函数，不代填参数，不加免费轮次。来源答对不是新任务迁移，说明和示例效应与代码效应不分离。

Teacher4（每组最多2），条件Actor16，总模型20；编译/评分模型0。准备Worker1，获取验证最多36（每组18），Actor最多8，总45，低于用户48上限，阶段余量不挪用。正式来源宿主评分最多8，Actor评分4，另有准备夹具评分1，总13。Teacher沿用deepseek-v4-pro、131072输入上界/12288输出，Actor deepseek-flash、32768/4096；均temperature0、thinking disabled、非流式。按实际response标识记录模型，不以角色名称推断能力。

按2026-11-25核对的[DeepSeek官方峰值价格](https://api-docs.deepseek.com/quick_start/pricing/)，分类上界${budget['supplier_classified_peak_upper_usd']:.8f}；现有保守账本预留上界${budget['ledger_conservative_upper_microusd']/1e6:.6f}，独立金额上限$3。上界不是实际费用预测。在线4小时，截止北京时间2026-11-29 23:59:59。请求总时限600秒/清理10秒，SEND_UNKNOWN保留预留并停止、不重发。旧余额不继承，未获得匹配新授权前模型请求0。

每条件仅一个学习作业，是开发定位线索，不是方法稳定优劣证据。A成功说明此从头设置能自主形成职责；A失败B成功提示明确职责有帮助；两者失败按解析/映射/实现/范围逐项归因。不凭历史对比宣布旧源码造成锚定。结束后不再修同候选，不换验证题，无754补跑、无新自然评价或大面板。若仍未覆盖职责，结束本轮1216探索。
'''
    (OUT/'Responsibility_Diagnostic_Protocol.md').write_text(text)


def report():
    plan=verify();completion=read(LIVE/'Completion.json') if (LIVE/'Completion.json').exists() else None
    result=dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),
        status='EXECUTION_COMPLETE_REVIEW_REQUIRED' if completion else 'PREPARED_AWAITING_AUTHORIZATION',
        completion=completion,budget=plan['budget'],
        offline_acceptance=str(RUN/'Offline_Acceptance.json'),condition_difference=str(RUN/'Condition_Difference.json'),
        prompt_audit=str(RUN/'Previous_Prompt_Audit.json'),future_evaluation=0,
        paid_requests_sent=sum(x['kind']=='NETWORK_SEND_STARTED' for x in c.rows(LIVE/'budget.jsonl')) if (LIVE/'budget.jsonl').exists() else 0)
    from failure_evo.pilot_runtime import write_json
    write_json(OUT/'Responsibility_Diagnostic_Result.json',result)
    (OUT/'Responsibility_Diagnostic_Result.md').write_text('# 职责选择与实现诊断：阶段记录\n\n'+
        f"状态：`{result['status']}`。协议SHA：`{fingerprint(plan)}`。\n\n"+
        '有限实际提示审查、A/B输入、共同验证计划与预算已冻结。两组算法与职责尚未由本轮模型生成，不能预先判断哪组成功。\n\n'+
        f"本轮已发送真实模型请求：{result['paid_requests_sent']}。准备Worker1，属于旧开发夹具的单调用接口核验。上限Teacher4、条件Actor16、Worker总45、$3。\n\n"+
        '取得匹配授权后连续执行既定正常阶段；真实参数计划绑定与审查在授权范围内，不重复申请。新生成候选先验证，再决定是否用一次修订；两组均完成后按A优先规则选一个产物进行来源检查。\n')
    return result


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['initialize','fixture','freeze','verify','report','run']);ap.add_argument('--authorization',type=Path);args=ap.parse_args()
    if args.command=='run':
        from run_responsibility_diagnostic import run
        result=run(args.authorization)
    else: result=globals()[args.command]()
    if args.command in {'freeze','verify'}: result=dict(run_id=RUN.name,protocol_sha256=fingerprint(result),budget=result['budget'],verified=True)
    if args.command=='fixture':result={k:result[k] for k in ('passed','worker_calls','model_calls','candidate_identity')}
    print(canonical(result))
