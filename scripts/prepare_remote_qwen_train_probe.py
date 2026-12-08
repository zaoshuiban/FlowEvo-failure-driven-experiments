"""Freeze the already-authorized local-only integration + original Train40 probe."""
import datetime as dt
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
from dataclasses import asdict
import run_remote_qwen_train_probe as r

def main():
    run=r.RUN
    if run.exists():raise RuntimeError('PREPARATION_EXISTS_DO_NOT_OVERWRITE')
    run.mkdir(parents=True);(run/'Train').mkdir();(run/'private').mkdir(mode=0o700)
    source=r.old.RUN
    original=r.read(source/'Freeze.json')
    for name in ['Train/Probe_Tasks.json','Format_Fixtures.json','private/Probe_Scoring.json']:
        if r.sha(source/name)!=original['files'][name]:raise ValueError('SOURCE_ASSET_HASH:'+name)
        shutil.copyfile(source/name,run/name)
    os.chmod(run/'private/Probe_Scoring.json',0o600)
    previous=r.read(source/'Train/Probe_Schedule.json')
    schedule=[dict(x,episode_id=f'{run.name}/train/{x["task_id"]}/r0/TEXT') for x in previous]
    r.immutable(run/'Train/Probe_Schedule.json',schedule)
    identity=r.read(r.REPO/'runs/remote_qwen_readiness_20261130/attempt_02/Model_Identity.json')
    r.immutable(run/'Model_Identity.json',identity)
    actor=r.old.base.actor_manifest()
    actor.update(version='ssh-local-qwen-same-train40-v1',actor=r.GENERATION,
        actual_combined_context_cap=32768,actual_prompt_token_cap=28672,
        model_identity_sha256=r.fingerprint(identity),provider='SSH_LOCAL_OWNED_GPU')
    actor.pop('actor_protocol_sha256',None);actor['actor_protocol_sha256']=r.fingerprint(actor)
    r.immutable(run/'Actor_Protocol.json',actor)
    r.immutable(run/'Data_Reuse_Manifest.json',dict(source_run=source.name,
        source_protocol_sha256=r.read(source/'Freeze_Receipt.json')['protocol_sha256'],
        original_dataset_size=280,train_size=140,future_size=140,train_probe_size=40,
        task_text_bytes_unchanged=True,task_order_unchanged=True,
        old_scores_unchanged=True,already_exposed_train_probe=True,
        future_material_access=False,future_not_copied_or_stat_scanned=True))
    capacity=[]
    with r.scope():
        for task in r.read(run/'Train/Probe_Tasks.json'):
            t=r.PublicMathTask.parse(task);info=r.old.bp.capacity_check(t,[])
            capacity.append(dict(task_id=t.task_id,**info))
    r.immutable(run/'Capacity_Preflight.json',dict(tasks=capacity,
        actual_tokenizer_check_before_every_generation=True,output_reserved=4096,
        scope='Text-only fixed40; no model invocation, gold or Future read'))
    tests=subprocess.run([sys.executable,'-B',str(r.REPO/'scripts/test_remote_qwen_train_probe.py')],capture_output=True,text=True)
    r.immutable(run/'Acceptance.json',dict(returncode=tests.returncode,output=tests.stdout+tests.stderr,
        experimental_model_calls=0,worker_calls=0))
    if tests.returncode:raise RuntimeError('OFFLINE_ACCEPTANCE_FAILED')
    protocol='''# 远程 Qwen3-1.7B 协议接入与原 Train40 探针

本轮由用户“先完成一次有限的协议接入检查，再运行原40道Train探针”直接授权。只调用用户自己的 gpu@100.70.150.104，不调用外部模型API、不下载权重、不训练模型。采用已有原始模型目录，不加载其他项目的adapter。此前6次接通生成是历史开发证据，单独保留。

固定 BF16、enable_thinking=False、use_model_defaults=False、do_sample=False，seed=0；每请求最大4096新tokens。贪心不构成跨硬件确定性保证。使用原system、四轮时机、严格parser、有界公共回放与exact-scalar-v2评分。保持原全部40题、原顺序、Train140/Future140划分。数学为空工具目录，不接入C5或执行器。Source/Teacher、Worker、其他模型请求均0。

先按固定顺序执行4个旧合成JSON夹具各2轮，要求产生真实call、类型正确参数及使用实际FORMAT_STUB_RETURN续答；只有合法call才有模拟返回，绝不宣称真实Worker调用。再经实际NoGold控制器执行1个合成算术流程夹具的4轮，确认时机、公共投影、锁定和计账。共12次接入请求，不修改提示、剥围栏、换action或追加修正轮次。

接入门禁只要求完整响应、匹配身份、预算和真实四轮控制链正常。模型是否答对、格式是否合规分别报告，均不筛掉之后的数学题。因用户要求先检查再运行，数学测试仍按完整40题进行；接入若发现基础设施、身份、账本或容量硬故障则停止。本轮不宣称模型格式门禁已通过才测试数学。

随后40题各4轮，最多160次生成，最后一轮锁定后才能读取本题私有Train参考。参考、评分器和Future均不复制到服务器；仅逐请求发送当前公开题面、共同提示及本局公共记录。错误和截断照常计数，非法最终提交记UNVERIFIED，不用解释替代提交。评分不控制后续题目、预算或提示。

本轮总上限172次本地生成，其中接入12、数学160，额度不挪用。全程最多7200秒，从账本RUN_OPENED开始，准备与等待不占该时钟；绝对截止2026-12-03T15:59:59UTC。单请求总限600秒，本地清理最多10秒，发送前至少剩640秒；不足记NOT_SENT_TIME_BUDGET。不自动重发未知状态、不重置时钟。响应先在远端和本地归档，再结算token并供控制器消费。断连或超时保存预留并停止。模型文件及执行版本固定；测试结束释放GPU，不启动公共服务。

仍保留32768输入字节代理与4096输出上限；另在实际tokenizer层强制input_tokens+4096<=32768，不能用模型配置中的更大值默认扩大原生上下文。若不能容纳则停止，不截题或偷偷缩预算。

供应商API费用上限$0，GPU时间与token独立计账，电力/设备成本未定价。原OpenRouter授权、3次403费用预留与旧DeepSeek成绩不修改，不借用旧额度。

准确率以全部40题为分母；14–26题PASS为35%–65%操作区间，另给Wilson区间，不称稳定性已证明。严格B按原定义离线核查；模型交付问题不计作数学错误或B。报告严格B/最终FAIL和严格B/全部非PASS，均需>=35%且至少1条。四个格式夹具另报严格call和续答成绩；部分格式通过不算整体通过。未知错因保留UNDETERMINED，不能为达到门禁强行归B。不新增模型审计、Teacher或Future评价，不按成绩换模型或重复抽样。
'''
    (run/'Protocol.md').write_text(protocol)
    files={str(p.relative_to(run)):r.sha(p) for p in run.rglob('*') if p.is_file()}
    sources={**original['sources']}
    for name in ['scripts/qwen_local_probe_worker.py','scripts/run_remote_qwen_train_probe.py','scripts/test_remote_qwen_train_probe.py','scripts/prepare_remote_qwen_train_probe.py']:
        sources[name]=r.sha(r.REPO/name)
    plan=dict(version='remote-qwen-train40-protocol1',run_id=run.name,
        classification='EXPOSED_TRAIN_MODEL_CONFIGURATION_PROBE',files=files,sources=sources,
        actor=r.GENERATION,model_identity_sha256=r.fingerprint(identity),policy=asdict(r.old.POLICY),
        budget=dict(integration=12,train=160,total_model_calls=172,worker=0,teacher=0,
            output_tokens=4096,input_proxy=32768,actual_context=32768,vendor_cost_microusd=0,wall_seconds=7200),
        absolute_deadline_utc='2026-12-03T15:59:59+00:00',
        future_access=False,format_semantics_gate_train=False,only_engineering_gate_train=True,
        strict_math_and_format_gates_inherited=True,external_model_api_requests=0)
    r.immutable(run/'Freeze.json',plan);h=r.fingerprint(plan)
    r.immutable(run/'Freeze_Receipt.json',dict(protocol_sha256=h,utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    allowed={}
    for f in r.read(run/'Format_Fixtures.json')['fixtures']:
        for n in range(2):allowed[f'{run.name}/integration/{f["id"]}/s{n}']='integration'
    for n in range(4):allowed[f'{run.name}/integration/controller/s{n}']='integration'
    for x in schedule:
        for n in range(4):allowed[x['episode_id']+f'/s{n}']='train'
    deployment=dict(run_id=run.name,protocol_sha256=h,model_identity=identity,
        worker_sha256=r.sha(r.REPO/'scripts/qwen_local_probe_worker.py'),generation=r.GENERATION,
        allowed_request_ids=allowed,stage_caps={'integration':12,'train':160})
    r.immutable(run/'Deployment.json',deployment)
    r.immutable(run/'Authorization_Record.json',dict(user_authorized=True,protocol_sha256=h,
        deployment_sha256=r.sha(run/'Deployment.json'),authorization_basis='Current direct user instruction',
        user_text='先完成一次有限的协议接入检查，再运行原 40 道 Train 探针',
        remote= r.HOST,local_gpu_only=True,new_paid_api_authorized=False,external_vendor_cost_cap_usd=0,
        limits=plan['budget'],no_future_access=True))
    r.verify();print(r.canonical(dict(status='PREPARED_AND_AUTHORIZED',protocol_sha256=h,requests=172)))

if __name__=='__main__':main()
