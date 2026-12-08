"""Freeze the user-selected SiliconFlow Actor on the existing Train forty only."""
from dataclasses import asdict
import json
from pathlib import Path
import shutil

import run_siliconflow_qwen35_probe as p


def prepare():
    if (p.RUN/'Freeze.json').exists():
        return dict(status='ALREADY_FROZEN', protocol_sha256=p.fingerprint(p.verify()))
    old=p.REPO/'runs/natural_domain_baseline_probe_aime_20261129'
    readiness=p.REPO/'runs/qwen35_9b_api_readiness_20261130'
    acceptance=p.read(p.RUN/'Acceptance.json')
    assert acceptance['passed'] and acceptance['real_model_requests']==0
    for name,digest in acceptance['sources'].items():
        assert p.sha(p.REPO/name)==digest
    metadata=p.read(readiness/'Provider_Confirmation.json')
    assert metadata['http_status']==200 and len(metadata['selected_entries'])==1
    assert metadata['selected_entries'][0]['id']==p.MODEL
    p.immutable(p.RUN/'Provider_Metadata.json',metadata)
    p.immutable(p.RUN/'Provider_Manifest.json',p.provider_manifest())
    identity=p.actor_manifest()
    p.immutable(p.RUN/'Actor_Protocol.json',identity)
    p.immutable(p.RUN/'Pricing_Reference.json',dict(
        endpoint=p.ENDPOINT,model=p.MODEL,checked_beijing_date='2026-11-30',
        reference='https://www.siliconflow.cn/pricing',
        price_tier='input [0,128k)',input_cny_per_million=0.5,output_cny_per_million=4,
        all_168_requests_maximum_cny=5.505024,cap_cny=6,
        legacy_ledger_guard_cny_per_usd=4,legacy_ledger_guard_not_market_fx=True,
        legacy_ledger_cap_microusd=1500000,actual_bill_known=False,
        maximum_is_reservation_not_cost_prediction=True))
    for name in (p.TASKS_PATH,p.SCORING_PATH,'Train/Task_Manifest.json'):
        assert p.sha(p.RUN/name)==p.sha(old/name)
    old_schedule=p.read(old/p.SCHEDULE_PATH)
    schedule,tasks=p.schedule_and_tasks()
    assert [(x['sequence'],x['task_id']) for x in schedule]==[(x['sequence'],x['task_id']) for x in old_schedule]
    p.immutable(p.RUN/'Data_Reuse_Manifest.json',dict(
        original_run=old.name,original_protocol_sha256=p.read(old/'Freeze_Receipt.json')['protocol_sha256'],
        source_public_tasks_sha256=p.sha(old/p.TASKS_PATH),
        source_train_references_sha256=p.sha(old/p.SCORING_PATH),
        same_order_same_forty=True,already_exposed_train=True,
        frozen_future_payload_reads=0,future_scores_read=0,independent_generalization=False,
        old_runs_unchanged=True,local_service_unchanged=True))
    previews=[]; capacities=[]
    with p.scope():
        for item in schedule:
            task=tasks[item['task_id']]
            capacities.append(dict(task_id=task.task_id,**p.bp.capacity_check(task,[])))
            messages=p.bp.actor_messages(task,[],[],remaining_requests=4)
            rid=item['episode_id']+'/s0'
            p.check_messages(messages,identity,problem=task.problem,request_id=rid,episode_id=item['episode_id'])
            wire=p.prepare_siliconflow(messages)
            previews.append(dict(request_id=rid,body=wire.body,wire_sha256=wire.sha256,sent=False))
    p.immutable(p.RUN/'preparation/Train_Request_Previews.json',previews)
    p.immutable(p.RUN/'preparation/Capacity.json',dict(
        status='PASS',rows=capacities,input_upper=32768,output_upper=4096,
        max_input_upper=max(x['full_schedule_input_proxy_upper'] for x in capacities)))
    fixtures=p.format_fixtures()
    p.immutable(p.RUN/'preparation/Format_Request_Previews.json',[
        dict(fixture_id=f['id'],body=p.prepare_siliconflow(p.format_messages(f,0)).body,
             stage='format_before_train',sent=False) for f in fixtures])
    protocol='''# SiliconFlow Qwen3.5-9B：同一 Train 40 题探针

用户要求将正在进行的 40 题探针切换到 Qwen/Qwen3.5-9B，并提供密钥及 SiliconFlow 官方端点。本轮依此指令继续执行，不继承任何旧 Run 剩余余额。

沿用 SiliconFlow 服务商，仅更换 Actor 及下述新 Run 读取等待上限。公开题面、顺序、纯文本四轮提示、4096 输出上限、32768 输入代理上限、最终答案评分和严格 A/B 错因口径保持一致。无 C5、外部工具、Python 或 Worker；Teacher 0。Future 140 不访问。

先运行现有四个合成格式夹具（每个两次，共八次）。这验证 JSON 调用、参数类型和公开返回续答，不是实际技能调用。八次均通过才运行 Train 40×4=160 次。格式失败停止且不修改提示；数学成绩不决定是否继续，不重采样。

实际 wire：Qwen/Qwen3.5-9B，enable_thinking=false，temperature=0，stream=false，max_tokens=4096。不添加原生工具或 JSON 强制模式，不把 temperature=0 当作确定性保证。必须返回精确模型标识；思考正文或正的思考 token 计数触发停止。服务商权重版本及量化方式未知。

共最多 168 次模型请求、0 Worker、40 次锁定后宿主评分。官方价格为输入 ¥0.50/百万、输出 ¥4/百万；按每次最大输入输出预留总计 ¥5.505024，上限 ¥6。旧美元账本采用固定 4 元/美元的保守预算换算守卫，额度 1.50 账本美元；这是内部守卫，不是实际汇率或美元账单。usage 只用于人民币估算，费用未有账单时不释放预留。

正式开始后总时限两小时，绝对截止北京时间 2026-12-03 23:59:59。读取超时 300 秒（本 Run 新设置；旧 120 秒设置及中断记录不变）、整请求上限 600 秒、清理 10 秒，发送前必须剩余至少 640 秒。最多三次发送前连接尝试；POST 不重试，SEND_UNKNOWN 保留预留并停止。完整响应持久化后可原样重放，不重发。

本轮是同一已曝光 Train 探针的模型替换，不能称独立确认，也不预设新模型一定满足 35%–65% 或严格 B 类≥35%。40 题结果和格式结果分别报告。保留旧 DeepSeek、本地 Qwen 和失败接通结果；不启动任何学习或 Future 评价。
'''
    (p.RUN/'Protocol.md').write_text(protocol)
    sources=dict(p.read(old/'Freeze.json')['sources'])
    for name,digest in sources.items():
        if p.sha(p.REPO/name)!=digest:
            raise ValueError('ORIGINAL_FROZEN_SOURCE_CHANGED:'+name)
    for name in ('scripts/siliconflow_qwen35_probe_provider.py','scripts/run_siliconflow_qwen35_probe.py',
                 'scripts/prepare_siliconflow_qwen35_probe.py','scripts/test_siliconflow_qwen35_probe.py',
                 'scripts/request_time_guard.py'):
        sources[name]=p.sha(p.REPO/name)
    names=[p.TASKS_PATH,p.SCHEDULE_PATH,p.SCORING_PATH,p.FORMAT_PATH,
           'Train/Task_Manifest.json','Gate_Definition.json','Error_Audit_Plan.json',
           'Actor_Protocol.json','Provider_Metadata.json','Provider_Manifest.json',
           'Pricing_Reference.json','Data_Reuse_Manifest.json','Protocol.md','Acceptance.json',
           'preparation/Train_Request_Previews.json','preparation/Format_Request_Previews.json',
           'preparation/Capacity.json']
    plan=dict(version='siliconflow-qwen35-same-train40-v1',run_id=p.RUN.name,
        classification='EXPOSED_TRAIN_ACTOR_REPLACEMENT_PROBE',sources=sources,
        files={name:p.sha(p.RUN/name) for name in names},actor=p.ACTOR,policy=asdict(p.POLICY),
        actor_protocol_sha256=identity['actor_protocol_sha256'],network_policy=p.NETWORK_POLICY,
        stage_order=['format','train'],performance_gate_between_stages=False,
        format_readiness_gate=True,paid_requests_at_freeze=0,
        budget=dict(math_tasks=40,math_requests=160,format_fixtures=4,format_requests=8,
            actor_requests=168,teacher_requests=0,other_model_requests=0,worker_cap=0,
            max_cost_microusd=1500000,max_cost_cny=6,wall_seconds=7200,
            absolute_deadline_utc=p.DEADLINE,request_total_seconds=600,cleanup_seconds=10,
            input_upper=32768,output_upper=4096,before_send_allowance_seconds=640,
            old_balance_reused=False),no_resampling=True,no_automatic_model_switching=True)
    p.immutable(p.RUN/'Freeze.json',plan)
    p.immutable(p.RUN/'Freeze_Receipt.json',dict(protocol_sha256=p.fingerprint(plan),
        freeze_file_sha256=p.sha(p.RUN/'Freeze.json'),real_model_requests=0))
    p.verify()
    return dict(status='FROZEN_ZERO_MODEL_READY',protocol_sha256=p.fingerprint(plan),
                math_tasks=40,format_requests=8,all_request_cap=168,cost_cap_cny=6)


if __name__=='__main__':
    print(json.dumps(prepare(),ensure_ascii=False,indent=2))
