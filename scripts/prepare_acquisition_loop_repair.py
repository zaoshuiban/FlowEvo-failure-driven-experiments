"""Freeze and authorize the follow-up without borrowing a closed run's budget."""
import argparse
import json
import math
from pathlib import Path
import repair_acquisition_loop as p
import acquisition_loop_revision as rev
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import write_json

FILES=['scripts/acquisition_feedback_checks.py','scripts/repair_acquisition_loop.py',
       'scripts/acquisition_loop_revision.py','scripts/prepare_acquisition_loop_repair.py',
       'scripts/tests/test_acquisition_loop_repair.py']
DEADLINE='2026-11-26T15:59:59+00:00'


def authorization_expected(plan):
    return dict(run_id=p.RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',
        max_new_teacher_requests=6,max_compile_model_requests=0,max_total_new_model_requests=6,
        max_actor_requests=0,max_new_validation_workers=60,archive_workers_used=12,
        max_total_workers=72,max_cost_microusd=4000000,wall_seconds=14400,
        absolute_deadline_utc=DEADLINE,source_tasks=list(p.SOURCES.values()),
        public_data_scope='Exposed three training problems, real bounded Actor history, full old candidate responses, allowed independently documented TRAIN references/counterexamples/recovery steps, new candidates/contracts and public validation feedback. No future tasks, private scorer code, secrets or unrelated data.',
        completion_scope='At most two new attempts per source, validate before any revision, stop successful job. Deterministic compiler0. No future screening or evaluation in this run.')


def check_authorization(plan,path):
    if not path or Path(path).resolve()==(p.RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_RUN_EXPLICIT_AUTHORIZATION_REQUIRED')
    if p.read(path)!=authorization_expected(plan):
        raise PermissionError('RUN_HASH_MODEL_SCOPE_BUDGET_MISMATCH')
    receipt=p.read(p.RUN/'Authorization_Record.json')
    if not (receipt.get('user_authorized') is True and receipt.get('protocol_sha256')==fingerprint(plan)
            and receipt.get('authorization_sha256')==p.sha(path) and receipt.get('exact_user_answer')
            and receipt.get('question_item_id')):
        raise PermissionError('MATCHING_USER_AUTHORIZATION_RECORD_REQUIRED')


def freeze():
    if (p.RUN/'Freeze.json').exists():return verify()
    p.preserve()
    acceptance=p.read(p.RUN/'Acceptance.json')
    if acceptance.get('passed') is not True or acceptance.get('real_new_api_requests')!=0:
        raise ValueError('ZERO_API_ACCEPTANCE_REQUIRED')
    diagnostic=p.read(p.RUN/'Archive_Diagnostics.json')
    if diagnostic['worker_calls']!=12 or diagnostic['distinct_candidates_executed']!=2:
        raise ValueError('REAL_ARCHIVE_DIAGNOSTICS_REQUIRED')
    previews=[];capacity=[]
    for job in p.SOURCES:
        wire=rev.wire_for(rev.messages_for(job))
        path=p.RUN/'Teacher_Request_Previews'/f'{job}.json';immutable(path,wire);previews.append(path)
        empty=rev.base_payload(job);empty['revision']=dict(previous_delivery={},actual_feedback={})
        msg=[dict(role='system',content=rev.SYSTEM),dict(role='user',content=canonical(empty))]
        upper=len(canonical(rev.wire_for(msg)).encode())+256+rev.PREVIOUS_CAP+rev.FEEDBACK_CAP
        if upper>rev.INPUT_CAP:raise ValueError('REVISION_CAPACITY_UNPROVEN')
        capacity.append(dict(job_id=job,first_wire_bytes=len(canonical(wire).encode()),
            revision_wire_input_upper=upper,input_proxy_limit=rev.INPUT_CAP))
    immutable(p.RUN/'Capacity_Preview.json',dict(rows=capacity,
        previous_public_record_cap=rev.PREVIOUS_CAP,feedback_cap=rev.FEEDBACK_CAP,
        raw_response='Full output always archived. Continuation uses bounded public projection, never a summary model.',
        actual_error_context='Parse root type/position/context preserved independently in feedback.'))
    immutable(p.RUN/'Price_Precheck.json',dict(teacher_input_peak=1.32,teacher_output_peak=3.96,
        unit='USD per million tokens',checked_utc_date='2026-11-23',
        source='https://api-docs.deepseek.com/quick_start/pricing/',
        documented_model_version='DeepSeek-V4-Pro-0813',
        actual_model_identity='Response model and system_fingerprint recorded; alias does not prove immutable provider weights.'))
    budget=dict(new_teacher_requests=6,attempts_per_job=2,compile_model_requests=0,
        unused_optional_compile_slots=3,unused_slots_nontransferable=True,total_new_model_requests=6,
        actor_requests=0,archive_workers=12,new_validation_workers=60,total_workers=72,
        new_workers_per_job=20,checks_per_delivery=[4,6],parameter_reference_items_max=36,
        host_source_scores_max=12,teacher_input_proxy_cap=rev.INPUT_CAP,teacher_output_tokens=rev.OUTPUT_CAP,
        max_cost_microusd=4000000,online_wall_seconds=14400,absolute_deadline_utc=DEADLINE,
        supplier_classified_peak_upper_usd=6*(rev.INPUT_CAP*1.32+rev.OUTPUT_CAP*3.96)/1e6,
        conservative_ledger_reservation_upper_usd=6*math.ceil((rev.INPUT_CAP+rev.OUTPUT_CAP)*3.96)/1e6,
        actual_fee_not_predicted=True,old_balance_reuse=False)
    immutable(p.RUN/'Budget_Preview.json',budget)
    parent=p.read(p.parent.RUN/'Freeze.json')
    sealed=[p.RUN/name for name in ('Preservation.json','Archive_Replay.json','Archive_Diagnostics.json',
        'Offline_Plan.json','Training_References.json','Capacity_Preview.json','Price_Precheck.json','Budget_Preview.json','Acceptance.json')]
    sealed+=previews
    sealed+=[path for root in (p.RUN/'archive',p.RUN/'sources',p.RUN/'offline') for path in root.rglob('*.json')]
    sealed+=[p.RUN/'offline/budget.jsonl']
    worker=dict(parent['worker'])
    worker_path=p.REPO/'FlowEvo/src/failure_evo/code_worker.py'
    worker.update(worker_script=str(worker_path),worker_sha256=p.sha(worker_path),child_wall_timeout_seconds=5)
    plan=dict(version='acquisition-loop-repair-v1',run_id=p.RUN.name,classification='BOUNDED_TRAINING_FEEDBACK_REVISION',
        parent_protocol_sha256=fingerprint(parent),source_tasks=p.SOURCES,
        teacher_model='deepseek-v4-pro',teacher_config=dict(temperature=0,thinking='disabled',max_output_tokens=rev.OUTPUT_CAP),
        endpoint=parent['endpoint'],network_policy=parent['network_policy'],worker=worker,
        deadline=DEADLINE,budget=budget,
        workflow='Validate each new delivery immediately. Complete host reference/scope review before second request; normal host review is covered by run authorization. Stop job at qualified compiled draft.',
        source_guard='Strict parse -> independent safety/entry/contract -> per-call schema/range -> Worker. No guide sentence equality gate.',
        scoped_integer_policy='Existing Python/JSON integer transport proven. Explicit candidate range required. Factor job: integers <=10^32-1, <=10^6 trials, 5s/256MB; others <=10^12 numeric magnitudes. No global guard override.',
        admission='Full source, independent parameters, accurate narrow scope, return dependence, deterministic compiler and real library call. Draft only.',
        training_feedback='Newly authorized exposed-training references, counterexamples and recovery steps; provenance required. Private verifier executed code, future data and scorer code excluded.',
        reference_review='4..6 independent justified tests per delivery. Host binds interface, never edits candidate code/adapter or trusts candidate expected values. Unsupported inputs remain unsupported.',
        unknown_request_policy='Persist reservation and wire before send. Sent/unknown/pending stops; no automatic reissue. Pre-send attempts logged by frozen transport. No unused-slot transfer.',
        hamilton='Previous diagnostic retained; no new run.',evaluation_actor_requests=0,future_screening_started=False,
        scripts={name:p.sha(p.REPO/name) for name in FILES},
        shared_core={str(path.relative_to(p.REPO)):p.sha(path) for path in (p.REPO/'FlowEvo/src').rglob('*.py')},
        sealed_inputs={str(path.relative_to(p.REPO)):p.sha(path) for path in sealed})
    immutable(p.RUN/'Freeze.json',plan);immutable(p.RUN/'Authorization_Template.json',authorization_expected(plan))
    p.OUT.mkdir(parents=True,exist_ok=True)
    (p.OUT/'Acquisition_Loop_Repair_Protocol.md').write_text(
        '# 获取闭环修复与有界修订协议\n\n'+f'新 Run：{p.RUN.name}。协议 SHA：{fingerprint(plan)}。\n\n'
        '三个来源固定：omni-row-709、omni-row-457、omni-row-2363。旧 Run、源码、适配器、响应及评分保持原样。'
        '已完成六份交付回放、两个不同程序的真实诊断及整数传输验证；不重跑训练题或 Hamilton，不读取未来题。\n\n'
        '只拆分执行与说明准入检查，并保留准确 JSON 根因。完整原响应归档；解析失败后的依赖字段均 NOT_EVALUATED。'
        '每份新交付先校验、执行来源和独立小参数，聚合新增反馈后才可使用第二次请求。宿主提供接口、独立参考与评分，不补写算法或来源适配。\n\n'
        '新训练反馈权限允许带出处的正确参考、反例及恢复步骤。教师不接收未来材料、私有评分器或其 executed_code；'
        '编译轨迹只含程序、公开契约和验证回执说明。两项旧逐字匹配规则不再阻挡诊断。语义实质矛盾通过明确的来源结果与范围核查处理；没有语义裁判模型。\n\n'
        '可执行、来源及参数通过、准入受限 draft 分别记录。酒店可保留单向 2×n 特例。'
        '仅质因子作业的新契约可明确声明最大 10^32−1、最多 10^6 次试除；其他作业数字范围不超过 10^12。'
        '每 Worker 5 秒、256 MB、无网络。不扩大旧契约，不全局修改守卫。\n\n'
        '最多 6 次 deepseek-v4-pro 获取／修订，每来源 2 次；确定性编译模型调用 0，建议的 3 个编译槽不转用。'
        'Actor 0。Worker 已用 12，新增最多 60（每作业 20），总计 72。每份交付 4–6 项必要参数检查。\n\n'
        f'输入 wire 字节代理上限 {rev.INPUT_CAP}，输出 {rev.OUTPUT_CAP} tokens。'
        '按[官方峰值价格](https://api-docs.deepseek.com/quick_start/pricing/)计算，分类费用上界为 USD '
        f'{budget["supplier_classified_peak_upper_usd"]:.6f}，账本保守预留上界为 USD {budget["conservative_ledger_reservation_upper_usd"]:.6f}。'
        '新授权上限 $4，在线最多 4 小时，截止北京时间 2026-11-26 23:59:59。旧授权已结案，不能借用。\n\n'
        '已发送未知请求保留预留并停止，不自动重试。通过即停该作业，失败最多第二次，不换来源、不转用余量。'
        '合格 draft 接回后续评价准备，按实际机制缩减规模；未来筛选和 Actor 评价另行冻结，本轮不启动。\n')
    return plan


def verify():
    plan=p.read(p.RUN/'Freeze.json');p.preserve()
    for key in ('scripts','shared_core','sealed_inputs'):
        for rel,digest in plan[key].items():
            if p.sha(p.REPO/rel)!=digest:raise ValueError('FROZEN_IDENTITY_DRIFT:'+rel)
    if p.read(p.RUN/'Authorization_Template.json')!=authorization_expected(plan):raise ValueError('AUTH_TEMPLATE_DRIFT')
    return plan


def report():
    completion=p.read(p.LIVE/'Completion.json') if (p.LIVE/'Completion.json').exists() else None
    sent=list((p.LIVE/'channel/requests').glob('*/*/teacher/*/receipt.json'))
    requested=list((p.LIVE/'channel/requests').glob('*/*/teacher/*/request.json'))
    result=dict(status=completion['status'] if completion else 'ZERO_API_COMPLETE_AWAITING_NEW_AUTHORIZATION',
        archival_responses=6,complete_json=4,invalid_json=2,distinct_programs_executed=2,
        archive_worker_calls=12,archive_source_passes=0,new_model_requests=len(requested),settled_receipts=len(sent),
        json_root_cause_wire_preflight_verified=True,
        json_root_cause_actually_delivered=any('/job_3/' in str(x) for x in sent),
        new_qualified_skills=completion['qualified_skills'] if completion else 0,
        old_python_bytes_unchanged=True,evaluation_actor_requests=0,future_screening_started=False,
        diagnostic_ref=str(p.RUN/'Archive_Diagnostics.json'),
        freeze_sha256=fingerprint(p.read(p.RUN/'Freeze.json')) if (p.RUN/'Freeze.json').exists() else None,
        completion=completion,preservation=p.preserve())
    write_json(p.OUT/'Acquisition_Loop_Repair_Result.json',result)
    body=('# 获取闭环修复与归档候选真实验证\n\n'
        '**两个完整归档程序均已真实执行；新增模型请求为 '+str(result['new_model_requests'])+'；新增合格技能为 '+str(result['new_qualified_skills'])+'。**\n\n'
        '六份响应逐一保留身份：4 份完整 JSON 对应 2 个不同程序，2 份无效 JSON 没有提取或拼接源码。'
        '去重包括源码、契约、适配器、来源参数、依赖与来源身份；原始响应引用全部保留。旧 Python、适配器字节、评分和结案状态未改变。\n\n'
        '| 候选 | 真实执行 | 来源验证 | 当前问题 |\n|---|---|---|---|\n'
        '| 质因子分解 | 6 次合法小参数；4 次完整结果正确，2 次按契约报错 | 未执行：来源超出旧默认范围 | bound=200000 小于六个真实因子；目录因子列表错误；新候选需明确范围并修正来源参数 |\n'
        '| 酒店分配 | n=0、1、2、8 和原来源适配器，共 5 次 | 提交 55，完整参考 1156，FAIL | n=2 应为 2、实际 3；n=8 单向应为 34、实际 55；还需组合两个方向 |\n'
        '| 吸收概率 | 0 次，仍为不可解析交付 | 未执行 | 精确 JSON 根因保留，未被下游缺项覆盖 |\n\n'
        '另有 1 次工程 Worker 验证 32 位整数 JSON 往返无损，总计 **12 次**，不等于来源分解成功。'
        '质因子返回均独立检查素性与乘积；14/bound5、143/bound5 分别为上限外素因子和剩余合数，按契约报 ValueError，'
        '未误计为完整分解成功或普通正例算法失败。\n\n'
        '独立来源参考：质因子为 200131、200153、200159、200171、200177、200183，和 1200974；'
        '酒店通过目的地单射枚举得到 1156，也等于两方向 34²；吸收概率由首次跳跃与精确赌徒破产公式得到 20/31。'
        '这些是新协议允许的训练侧参考；参考代码不进入模型或编译材料。酒店可保留真实的 2×n 单向匹配范围。\n\n'
        '两份解析错误为 JSONDecodeError: Expecting value（行 63、列 30、偏移 8528）与 '
        'Expecting property name enclosed in double quotes（行 70、列 27、偏移 9321）。'
        '位置及上下文进入完整 Teacher wire；依赖解析结果的字段为 NOT_EVALUATED。\n\n'
        '**工程验收：** 针对性测试通过实际 PilotTransport 序列化路径离线拦截最终请求，核对原文、根因和位置，'
        '并检查独立问题汇总、入口/参数/安全拒绝、最大后续记录容量。拦截测试没有外部请求，不计为已送达真实模型。\n\n')
    if completion:
        body+='修订已结案；逐作业结果见机器记录。实际送达以 channel 请求、响应和 Feedback_Delivery_Receipt 为准。\n\n'
    else:
        body+='**尚未发生真实模型修订，不能宣称模型已收到根因或闭环已全部完成。** 零 API 工作和执行准备已完成。'
        body+='旧 $53 授权不覆盖新 Run；待一次 $4 新授权后，连续执行每来源最多两次的真实反馈修订。\n\n'
    body+=f'新 Run：{p.RUN.name}；协议 SHA：{result["freeze_sha256"]}。Actor 0，未来筛选 0，Hamilton 复跑 0。\n'
    (p.OUT/'Acquisition_Loop_Repair_Result.md').write_text(body)
    return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['freeze','verify','run','report'])
    parser.add_argument('--authorization');args=parser.parse_args()
    if args.command=='run':result=rev.run(args.authorization);report()
    elif args.command=='freeze':result=freeze();report()
    elif args.command=='report':result=report()
    else:result=verify()
    print(json.dumps(dict(status=result.get('status','VERIFIED'),
        protocol_sha256=fingerprint(result) if args.command in {'freeze','verify'} else None),ensure_ascii=False))
