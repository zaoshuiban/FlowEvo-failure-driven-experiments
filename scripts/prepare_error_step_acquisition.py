"""Two exposed training sources; freeze error responsibility, not an algorithm."""
import argparse
from dataclasses import asdict
import datetime as dt
import json
import math
from pathlib import Path

import prepare_zero_call_development as prior
from code_math.no_gold import PublicMathTask
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable,source_event
from failure_evo.math_bounded_protocol import capacity_check
from run_natural_failure_acquisition import copy_library
import error_step_references as reference

p=prior.p;c=prior.c;REPO=p.REPO
RUN=REPO/'runs/natural_error_step_acquisition_20261124'
OUT=REPO/'reports'/RUN.name;LIVE=RUN/'real_01'
SOURCES={'layout_754':'omni-row-754','lcm_1216':'omni-row-1216'}
DEADLINE='2026-11-26T15:59:59+00:00'
read,sha=p.read,p.sha
FILES=['scripts/error_step_references.py','scripts/prepare_error_step_acquisition.py',
       'scripts/run_error_step_acquisition.py','scripts/tests/test_error_step_acquisition.py']


def base():return read(RUN/'Baseline/Cards.json')


def initialize():
    if (RUN/'Source_Manifest.json').exists():return read(RUN/'Source_Manifest.json')
    prior.verify()
    report=prior.OUT/'Zero_Call_Development_Final_Result.md'
    assert read(prior.RUN/'postrun/Closure.json')['review_complete']
    tasks={x['task_id']:x for x in read(p.RUN/'Evaluation_Public_Tasks.json')}
    metadata={x['task_id']:x for x in read(p.RUN/'Evaluation_Metadata.json')}
    baseline=copy_library(p.enhanced(),RUN/'Baseline')
    immutable(RUN/'Baseline/Cards.json',baseline)
    assert p.prior.catalog(baseline)==p.prior.catalog(p.enhanced()) and len(baseline)==5
    protected={}
    def keep(path):
        path=Path(path)
        if path.is_file():protected[str(path.relative_to(REPO))]=sha(path)
    for root in (prior.RUN,prior.OUT):
        for path in root.rglob('*'):
            if path.is_file() and not path.name.endswith('.lock'):keep(path)
    for card in p.enhanced():keep(card['code_path'])
    for path in [p.RUN/'Freeze.json',p.RUN/'Evaluation_Public_Tasks.json',p.RUN/'Evaluation_Metadata.json',
                 p.RUN/'private/Evaluation_Scoring.json',p.RUN/'private/Evaluation_Labels.json',
                 p.RUN/'L0/Cards.json',p.RUN/'Enhanced/Cards.json',c.RUN/'Continuation_Freeze.json',
                 c.OUT/'Continuation_Final_Result.md']:
        keep(path)
    origins=[]
    for sequence,(job,tid) in enumerate(SOURCES.items()):
        old=prior.LIVE/'episodes'/tid/'A' if job=='layout_754' else c.episode_folder(c.LIVE,tid,1,'B')
        lock=read(old/'Locked.json');score=read(old/'score.json')
        assert score['math_verdict']=='FAIL'
        localmeta=dict(metadata[tid],data_role='train',sequence=sequence)
        event=source_event(PublicMathTask.parse(tasks[tid]),localmeta,lock,score,
            controller_journal=old/'controller.jsonl',score_path=old/'score.json')
        immutable(RUN/'sources'/f'{job}.json',event)
        for path in old.rglob('*'):
            if path.is_file() and not path.name.endswith('.lock'):keep(path)
        reqs=[r['payload'] for r in c.rows(old/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
        raw=[r['payload']['response'] for r in c.rows(old/'requests.jsonl') if r['kind']=='RAW_RESPONSE']
        actual_catalog=json.loads(reqs[0]['wire']['messages'][1]['content'])['catalog']
        expected=p.enhanced() if job=='layout_754' else p.base()
        assert actual_catalog==p.prior.catalog(expected)
        oldsetting='CURRENT_FIVE_TOOL_ORIGINAL_R' if job=='layout_754' else 'EARLIER_TWO_TOOL_B'
        record=dict(job_id=job,task_id=tid,source_folder=str(old),source_setting=oldsetting,
            source_catalog=actual_catalog,source_catalog_sha256=fingerprint(actual_catalog),
            source_current_five_tool_failure_confirmed=job=='layout_754',
            current_five_tool_failure_retested=False,new_data_role='exposed_training_development',
            prior_role=metadata[tid]['data_role'],prior_result_unchanged=True,
            source_lock_sha256=lock['locked_sha256'],score_sha256=sha(old/'score.json'),
            full_response_refs=[dict(path=str(old/'http'/fingerprint(r['request_id'])/'response.complete.bin'),
                                     request_id=r['request_id']) for r in reqs])
        immutable(RUN/'sources'/f'{job}_Origin.json',record)
        public_raw=[dict(slot=i,model=x['model'],finish_reason=x['choices'][0]['finish_reason'],
            provider_response_sha256=fingerprint(x),content=x['choices'][0]['message']['content']) for i,x in enumerate(raw)]
        supplement={}
        if job=='layout_754':
            recovery=prior.LIVE/'episodes'/tid/'B';rlock=read(recovery/'Locked.json')
            supplement=dict(condition='EXPOSED_NAMED_FUNCTION_DEVELOPMENT; tool-name hint was supplied, not autonomous transfer',
                full_actor_responses=[dict(slot=i,text=x['text'],finish_reason=x['finish_reason']) for i,x in enumerate(rlock['responses'])],
                public_tool_records=rlock['operator_events'],final_submission=rlock['final_answer'],
                final_verdict=read(recovery/'score.json')['math_verdict'])
        immutable(RUN/'sources'/f'{job}_Full_Actor_Record.json',dict(
            primary=public_raw,source_setting=oldsetting,recovery=supplement,
            private_material=False,no_request_credentials=True))
        origins.append(record)
    facts=reference.reference_facts()
    immutable(RUN/'private/Independent_Reference_Facts.json',facts)
    public_refs={job:{k:v for k,v in values.items() if k!='source_members'} for job,values in facts.items()}
    immutable(RUN/'Allowed_Training_References.json',dict(
        permission='Current user sections5 and6 explicitly allow documented training correct references/counterexamples.',
        reference_module=str(Path(reference.__file__).resolve()),reference_source_sha256=sha(reference.__file__),
        public_facts=public_refs,private_scoring_code_included=False,candidate_used_as_reference=False))
    immutable(RUN/'Training_Reference_Disclosure.json',dict(
        actual_information_condition='REAL_FAILURE_AND_RECOVERY_TRAJECTORIES_PLUS_CORRECT_TRAINING_REFERENCES_AND_REAL_EXECUTION_FEEDBACK',
        source_answers_visible_to_teacher=True,reference_code_sent=False,private_scorer_sent=False,
        teacher_seen_correct_answers={j:f['source_answer'] for j,f in public_refs.items()},
        actor_visibility='Unchanged public task + fixed whole catalog + own records/public returns only. No task-specific function hint or host arguments.',
        reference_callback_visibility_note='Inherited source receipt host_reference_visible_to_model=false refers only to private callback projection; public TRAIN correct references ARE sent explicitly.',
        future_material_read=False,old_37_not_independent_again=True))
    immutable(RUN/'Baseline_Manifest.json',dict(name='CURRENT_FIVE_TOOL_BASELINE_C5',
        origin=str(p.RUN/'Enhanced/Cards.json'),origin_sha256=sha(p.RUN/'Enhanced/Cards.json'),
        catalog=p.prior.catalog(baseline),old_historical_L0_not_redefined=True,
        exact_program_count=5,new_acquisition_start=True))
    schedule=[]
    for repeat in range(2):
        for i,(job,tid) in enumerate(SOURCES.items()):
            for group in (['B','R'] if (repeat+i)%2==0 else ['R','B']):
                schedule.append(dict(sequence=len(schedule),job_id=job,task_id=tid,repeat=repeat,group=group,
                    episode_id=f'{RUN.name}/{tid}/r{repeat}/{group}'))
    immutable(RUN/'Actor_Schedule_All.json',schedule)
    immutable(RUN/'Actor_Public_Tasks.json',[tasks[tid] for tid in SOURCES.values()])
    immutable(RUN/'Preservation.json',protected)
    result=dict(run_id=RUN.name,role='EXPOSED_TRAINING_ERROR_STEP_ACQUISITION',sources=origins,
        requested_report_name='Zero_Call_Development_Final_Result(1).md',
        report_resolution='The (1) filename was not found in workspace/Downloads/attachments. Used the repository original from the preceding completed run, with complete matching source records.',
        actual_report=str(report),actual_report_sha256=sha(report),
        other_sources_replacement_allowed=False,omni_1790='Efficiency clue only; no new factorization job or final-score relabeling.',
        independent_future_tasks=0,initial_model_requests=0,initial_workers=0)
    immutable(RUN/'Source_Manifest.json',result)
    return result


def authorization_expected(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',actor_model='deepseek-flash',
        max_teacher_requests=6,max_actor_requests=32,max_total_model_requests=38,
        compiler_model_requests=0,max_workers=70,max_learning_workers=54,max_actor_workers=16,
        max_source_score_checks=12,max_actor_score_checks=8,max_cost_microusd=5000000,
        wall_seconds=14400,absolute_deadline_utc=DEADLINE,source_tasks=list(SOURCES.values()),
        data_scope='Two exposed public training problems; real old Actor failure/recovery texts and public calls; current five-tool public contracts and the relevant old module; declared correct TRAIN references and structural counterexamples; new model code/contracts and public execution/coverage feedback. Actor receives only original problems, fixed whole catalog and own public records. No future tasks or private reference/scoring code.',
        workflow='At most initial+two real-feedback revisions per job. Host parameter/reference review is included, not another user approval. Stop successful job. Source Actor comparisons only for qualified directions; both conditions twice, no function-name hints; no independent evaluation.')


def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():
        raise PermissionError('NEW_RUN_AUTHORIZATION_REQUIRED_USER_SECTION_8')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_RUN_SCOPE_BUDGET_AUTHORIZATION_REQUIRED')
    record=read(RUN/'Authorization_Record.json')
    if not record.get('user_authorized') or record.get('protocol_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=sha(path):
        raise PermissionError('EXPLICIT_USER_GRANT_RECORD_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')


def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    initialize()
    import run_error_step_acquisition as r
    accept=read(RUN/'Offline_Acceptance.json')
    assert accept['passed'] and accept['new_api_calls']==accept['new_workers']==0
    previews={job:r.wire_for(r.messages_for(job)) for job in SOURCES}
    immutable(RUN/'Teacher_Request_Previews.json',previews)
    capacities=[]
    for job in SOURCES:
        plain=r.base_payload(job);plain['revision']=dict(previous_delivery={},actual_feedback={})
        worst=len(canonical(r.wire_for([dict(role='system',content=r.SYSTEM),dict(role='user',content=canonical(plain))])).encode())+256+r.PREVIOUS_CAP+r.FEEDBACK_CAP
        assert worst<=r.INPUT_CAP
        capacities.append(dict(job_id=job,first_wire_bytes=len(canonical(previews[job]).encode()),revision_upper=worst,input_cap=r.INPUT_CAP))
    actor=[]
    for row in read(RUN/'Actor_Public_Tasks.json'):
        cap=capacity_check(PublicMathTask.parse(row),p.prior.catalog(base()))
        worst=cap['full_schedule_input_proxy_upper']+2*(2048+1)
        assert worst<=32768
        actor.append(dict(task_id=row['task_id'],base=cap,up_to_two_new_catalog_items_wire_bound=4098,
                          enhanced_full_schedule_input_upper=worst,input_limit=32768))
    immutable(RUN/'Capacity_Preview.json',dict(teacher=capacities,actor=actor,
        raw_response_archival='Full bytes archived; continuation mechanically bounded without a summary model.'))
    price=dict(checked_utc_date='2026-11-24',official_url='https://api-docs.deepseek.com/quick_start/pricing/',
        teacher=dict(model='deepseek-v4-pro',version='DeepSeek-V4-Pro-0813',input_peak=1.32,output_peak=3.96),
        actor=dict(model='deepseek-flash',version='DeepSeek-V4.1-Flash-1017',input_peak=.30,output_peak=1.20),unit='USD per million tokens')
    immutable(RUN/'Price_Precheck.json',price)
    budget=dict(jobs=2,attempts_per_job=3,teacher_requests=6,actor_requests=32,total_model_requests=38,
        compiler_model_requests=0,learning_workers_per_job=27,learning_workers=54,actor_workers=16,total_workers=70,
        preparation_workers=0,source_scores=12,actor_scores=8,independent_parameter_cases=36,
        teacher_input_cap=r.INPUT_CAP,teacher_output_cap=r.OUTPUT_CAP,actor_input_cap=32768,actor_output_cap=4096,
        max_tokens=6*(r.INPUT_CAP+r.OUTPUT_CAP)+32*36864,
        max_cost_microusd=5000000,wall_seconds=14400,absolute_deadline_utc=DEADLINE,
        supplier_classified_peak_upper_usd=6*(r.INPUT_CAP*1.32+r.OUTPUT_CAP*3.96)/1e6+32*(32768*.30+4096*1.2)/1e6,
        ledger_conservative_upper_microusd=6*math.ceil((r.INPUT_CAP+r.OUTPUT_CAP)*3.96)+32*math.ceil(36864*1.2),
        conditional_actor_scale='16 requests / 8 Worker / 4 episodes per qualified source; zero if no qualified new artifact.',
        unused_attempts_or_jobs_nontransferable=True,old_closed_balance_reused=False)
    immutable(RUN/'Budget_Preview.json',budget)
    oldplan=read(p.RUN/'Freeze.json')
    fixed_files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    inherited={name:sha(REPO/name) for name in ['scripts/acquisition_loop_revision.py','scripts/acquisition_feedback_checks.py',
        'scripts/run_natural_failure_acquisition.py']}
    inherited.update({str(f.relative_to(REPO)):sha(f) for f in (REPO/'FlowEvo/src').rglob('*.py')})
    plan=dict(version='error-step-acquisition-v1',run_id=RUN.name,role='EXPOSED_TRAINING_ERROR_STEP_ACQUISITION',
        sources=SOURCES,current_baseline='C5 current five tools; original historical L0 unchanged',
        actual_learning_information=read(RUN/'Training_Reference_Disclosure.json')['actual_information_condition'],
        source_settings={'layout_754':'CURRENT_FIVE_TOOLS_FAILED','lcm_1216':'EARLIER_TWO_TOOLS_FAILED; CURRENT_FIVE_TOOL_STATUS_NOT_ASSUMED'},
        endpoint=oldplan['endpoint'],teacher_model='deepseek-v4-pro',teacher_config=dict(temperature=0,thinking='disabled',max_output_tokens=r.OUTPUT_CAP),
        actor_model='deepseek-flash',actor_policy=asdict(p.POLICY),provider_seed=oldplan['provider_seed'],
        network_policy=oldplan['network_policy'],transport_limits=r.LIMITS,worker=oldplan['worker'],
        learning_worker_script=str(REPO/'FlowEvo/src/failure_evo/code_worker.py'),
        budget=budget,deadline=DEADLINE,
        learning='Initial + at most two revisions per job, immediate real validation between. Decline permitted. No new-generation request without new complete public feedback. Stop qualified job.',
        responsibility='Teacher chooses API, scope and algorithm. Short research note is archived, not a text gate. Safe candidates execute first. Qualification additionally requires specific original-error coverage based on actual computation, source use, independent structural cases, no hidden host modeling or source-answer bypass.',
        validation='Reuse strict checker, bound source Worker, 4..6 independent declared-scope parameter checks, return-null ablation and deterministic compiler/library call. At most9 Worker per delivery. Unsupported structures can be explicitly refused; unclaimed generality is not a failure.',
        reference_review='After source executes, host binds 4..6 cases to model interface and records independent reference/provenance + concrete error coverage. This normal review resumes under the same grant. No candidate code/adapter editing.',
        actor='Only qualified sources; joint frozen B=C5 and R=C5+all qualified new drafts; two repeats, same four slots/two-call window, original public problem only, no function-name hint or host parameter. No update after handoff.',
        missing='First unknown send or accounting/identity/executor problem stops globally; no automatic resend, substitute source or extra repetition. Preserve all attempted costs.',
        interpretation='Training/source development only. Source examples may be in cards. Explanation-only gains are not execution gains. Old37 cannot independently confirm new versions; future0.',
        model_callgraph={'teacher':6,'actor':32,'compiler':0,'other':0},
        scripts={name:sha(REPO/name) for name in FILES},inherited=inherited,inputs=fixed_files)
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan))
    write_protocol(plan)
    return verify()


def verify():
    prior.verify();plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for key in ('scripts','inherited'):
        for rel,digest in plan[key].items():
            if sha(REPO/rel)!=digest:raise ValueError('SOURCE_DRIFT:'+rel)
    for rel,digest in plan['inputs'].items():
        if sha(RUN/rel)!=digest:raise ValueError('INPUT_DRIFT:'+rel)
    for rel,digest in read(RUN/'Preservation.json').items():
        if sha(REPO/rel)!=digest:raise ValueError('OLD_RECORD_DRIFT:'+rel)
    for card in base():
        if sha(card['code_path'])!=card['source_sha256']:raise ValueError('BASELINE_MODULE_DRIFT')
    return plan


def write_protocol(plan):
    OUT.mkdir(parents=True,exist_ok=True)
    b=plan['budget']
    content=f'''# 错误步骤技能获取：训练侧有界试验

新 Run：`{RUN.name}`。协议 SHA：`{fingerprint(plan)}`。

本轮固定两个已曝光训练/开发来源，不筛新题，不执行独立自然评价。754 使用最新五工具 A 设置的真实 FAIL（89），1216 使用较早两工具 B/r1 的 FAIL（52），不称后者已在五工具基线重新失败。1790 仅保留效率线索，不生成新分解程序。

共同基线 C5 为当前实际可调用的五项完整技能包，源码/契约/依赖/入口均保持身份。旧实验的 L0、评分、原响应和结案原样保护。用户提及的 `(1).md` 副本未找到，本轮核对仓库原始结案报告及完整源记录，身份见 Source_Manifest。

Teacher 自行提出职责、参数和实现；附带说明具体错误、接管部分、公开输入、输出、Agent 剩余工作、原错误是否还会保留。说明不设逐字匹配和模糊执行前审核。安全且契约明确就进入真实执行。

754 的目标是覆盖布局与组合计数，不再只给单向89或把两个预先算好数相乘。1216 的目标是覆盖条件变化、每类范围和去重合并，不再只分解9或累加由 Actor 已算好的分类数。允许有限范围及明确拒绝；不要求新算法、两个独立来源或迁移先验。

训练材料包括完整题面、真实失败全文、允许的恢复记录、当前目录及相关旧源码、带出处的正确训练参考/结构反例；准确标为失败/恢复与正确参考共同支持。独立参考代码、私有评分器及未来题不送模型。候选与模型适配器逐字节保留，宿主不拼算法或代建模。

每作业最多初稿1次、真实反馈修订2次。收到交付后先校验并执行来源，再依声明范围绑定4–6个独立结构/边界检查，随后返回依赖与确定性编译绑定。来源/参数通过仍须审查“原错误→实际计算→返回→来源使用→消除的错误”；只修相关辅助量的候选不算对症。正常宿主参考审查属于已授权流程，不再逐项询问。

最多6次 Teacher（deepseek-v4-pro，temperature0，thinking disabled，输入{b['teacher_input_cap']}、输出{b['teacher_output_cap']}）；编译模型0。当前真实模型及 Worker 均为0。沿用既有请求总限600秒/清理10秒和隔离执行，不修改通用传输或绑定。

有合格产物才运行来源端 B/R：B=C5，R=C5+全部本轮合格产物；对应来源各两次、每局四轮/前两轮最多两次调用，最多8局/32 Actor/16 Worker。没有逐题函数名提示，没有代填参数，没有额外免费轮次。仅一方向合格则4局/16 Actor/8 Worker；都不合格则Actor0。任务顺序预定并交错，各局独立状态。

Worker 按实际调用图收紧为70（每交付至多9次，6份共54次学习验证，加16次 Actor调用），低于用户建议80；准备Worker0。来源评分最多12（含返回置空），Actor评分最多8。全量模型最多38。余量不得转为版本、来源或重复。

独立费用上限USD5，在线4小时，截止北京时间2026-11-26 23:59:59。按[官方价格](https://api-docs.deepseek.com/quick_start/pricing/)核算，分类峰值上界USD{b['supplier_classified_peak_upper_usd']:.8f}，账本保守预留上界USD{b['ledger_conservative_upper_microusd']/1e6:.6f}，均非费用预测或账单。未知发送保留预留并停止，不重发。旧已结案额度不复用。

报告分别回答职责覆盖、剩余外部推理、真实执行、源端自主调用及完整答案/成本；仅说明或训练例子改善，不能算程序执行收益。所有产物只保存在本 Run 受限 draft；旧37题不再用于新版本独立确认。完成即停，不追加指定函数提示诊断。
'''
    (OUT/'Error_Step_Acquisition_Protocol.md').write_text(content)
    (OUT/'Error_Step_Acquisition_Result.md').write_text('# 错误步骤技能获取：准备状态\n\n'
        '已固定754布局组合错误和1216分类界限错误；五工具共同基线、完整来源、独立参考、调用图与预算已冻结。'
        '尚未生成新候选，因此职责是否覆盖错误、验证是否通过、Actor是否接上、两组差异均为 NOT_EXECUTED。新增模型0、Worker0。\n\n'
        f'协议SHA：`{fingerprint(plan)}`。零API准备完成，等待本Run匹配的新授权（USD5）。旧额度不适用。\n')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['initialize','freeze','verify','run'])
    ap.add_argument('--authorization',type=Path);args=ap.parse_args()
    if args.command=='initialize':result=initialize()
    elif args.command=='freeze':result=dict(status='FROZEN',protocol_sha256=fingerprint(freeze()))
    elif args.command=='verify':result=dict(status='VERIFIED',protocol_sha256=fingerprint(verify()))
    else:
        from run_error_step_acquisition import run
        result=run(args.authorization)
    print(canonical(result))
