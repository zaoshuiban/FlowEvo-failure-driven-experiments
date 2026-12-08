"""Freeze a new local INT8 rerun of the original exposed Train40, without inference."""
import datetime as dt
import os
import shutil
import subprocess
import sys
from dataclasses import asdict
import run_qwen8b_train_probe as adapter

r=adapter.core

def main():
    run=r.RUN;source=adapter.PREVIOUS
    if run.exists():raise RuntimeError('PREPARATION_EXISTS_DO_NOT_OVERWRITE')
    original=r.read(source/'Freeze.json')
    run.mkdir(parents=True);(run/'Train').mkdir();(run/'private').mkdir(mode=0o700)
    for name in ['Train/Probe_Tasks.json','Format_Fixtures.json','private/Probe_Scoring.json']:
        if r.sha(source/name)!=original['files'][name]:raise ValueError('SOURCE_ASSET_HASH:'+name)
        shutil.copyfile(source/name,run/name)
    os.chmod(run/'private/Probe_Scoring.json',0o600)
    schedule=[dict(x,episode_id=f'{run.name}/train/{x["task_id"]}/r0/TEXT') for x in r.read(source/'Train/Probe_Schedule.json')]
    r.immutable(run/'Train/Probe_Schedule.json',schedule)
    quant=r.read(adapter.DEPLOYMENT/'Quantization_Receipt.json')
    identity=dict(model_path='/home/gpu/work/budget-rl/models/Qwen3-8B-INT8',files=quant['files'],
        versions=quant['runtime_versions'],quantization=quant['quantization'],
        original_model_id=quant['source']['model_id'],hf_revision=quant['source']['hf_revision'],
        quantization_receipt_sha256=r.sha(adapter.DEPLOYMENT/'Quantization_Receipt.json'))
    r.immutable(run/'Model_Identity.json',identity)
    health=r.read(adapter.DEPLOYMENT/'Service_Ready.json')
    keys=['model','context_cap','max_output_tokens','enable_thinking','do_sample','use_model_defaults',
        'cpu_offload','runtime_versions','runtime_source_sha256','quantization_receipt_sha256',
        'linear8bit_modules','int8_linear_weights','parameter_devices']
    r.immutable(run/'Service_Identity.json',dict(health_identity={k:health[k] for k in keys},files={
        'start.sh':r.sha(adapter.DEPLOYMENT/'start.sh'),'stop.py':r.sha(adapter.DEPLOYMENT/'stop.py'),
        'qwen3_8b_int8_runtime.py':r.sha(r.REPO/'scripts/qwen3_8b_int8_runtime.py')}))
    (run/'python_int8.sh').write_text('#!/usr/bin/env bash\nset -euo pipefail\nexport PYTHONPATH=/home/gpu/work/flowevo_qwen3_8b_int8/runtime\nexec /home/gpu/venvs/gpu312/bin/python "$@"\n')
    actor=r.old.base.actor_manifest()
    actor.update(version='ssh-local-qwen8b-int8-same-train40-v1',actor=r.GENERATION,
        actual_combined_context_cap=8192,actual_prompt_token_cap=4096,
        model_identity_sha256=r.fingerprint(identity),provider='SSH_LOCAL_OWNED_GPU')
    actor.pop('actor_protocol_sha256',None);actor['actor_protocol_sha256']=r.fingerprint(actor)
    r.immutable(run/'Actor_Protocol.json',actor)
    r.immutable(run/'Data_Reuse_Manifest.json',dict(source_run=source.name,
        source_protocol_sha256=r.read(source/'Freeze_Receipt.json')['protocol_sha256'],
        original_dataset_size=280,train_size=140,future_size=140,train_probe_size=40,
        task_text_bytes_unchanged=True,task_order_unchanged=True,old_scores_unchanged=True,
        already_exposed_train_probe=True,future_material_access=False,future_not_copied_or_stat_scanned=True))
    capacity=[]
    with r.scope():
        for task in r.read(run/'Train/Probe_Tasks.json'):
            t=r.PublicMathTask.parse(task);capacity.append(dict(task_id=t.task_id,**r.old.bp.capacity_check(t,[])))
    # Tokenize only the already-exposed previous probe's public requests; no model is loaded.
    code='''import os,json,pathlib,hashlib
os.environ.update(HF_HUB_OFFLINE='1',TRANSFORMERS_OFFLINE='1')
from transformers import AutoTokenizer
t=AutoTokenizer.from_pretrained('/home/gpu/work/budget-rl/models/Qwen3-8B-INT8',local_files_only=True,trust_remote_code=False)
rows=[]
for p in sorted(pathlib.Path('/home/gpu/work/flowevo_remote_qwen_train_probe_20261130/requests').glob('*/Request.json')):
 d=json.loads(p.read_text());ids=t.apply_chat_template(d['body']['messages'],tokenize=True,add_generation_prompt=True,enable_thinking=False)
 rows.append(dict(request_id=d['request_id'],request_sha256=d['request_sha256'],prompt_tokens=len(ids)))
assert len(rows)==172 and max(x['prompt_tokens'] for x in rows)+4096<=8192
print(json.dumps(dict(reference_requests=rows,maximum_prompt_tokens=max(x['prompt_tokens'] for x in rows),model_inference_calls=0)))
'''
    tokenizer=adapter.remote_python(code,timeout=60)
    r.immutable(run/'Capacity_Preflight.json',dict(tasks=capacity,previous_public_wire_tokenization=tokenizer,
        actual_tokenizer_check_before_every_generation=True,output_reserved=4096,combined_cap=8192,
        limitations='Past trajectories do not guarantee future output length; actual tokenizer enforces 4096 prompt tokens before each inference, without truncation.',
        scope='Original exposed Train40 and old synthetic integration only; no inference or Future reads'))
    tests=subprocess.run([sys.executable,'-B',str(r.REPO/'scripts/test_qwen8b_train_probe.py')],capture_output=True,text=True)
    r.immutable(run/'Acceptance.json',dict(returncode=tests.returncode,output=tests.stdout+tests.stderr,
        experimental_model_calls=0,worker_calls=0))
    if tests.returncode:raise RuntimeError('OFFLINE_ACCEPTANCE_FAILED')
    protocol='''# Qwen3-8B INT8：原40道Train重跑

用户直接授权“重跑40题”，使用已部署且逐文件固定的 Qwen3-8B INT8。独立 Run，旧 1.7B 和 DeepSeek 成绩保持原样。这是已曝光 Train 上的模型配置探针，不是未来独立评价。Train140/Future140和原40题、顺序、原提示、严格解析、四轮协议及 exact-scalar-v2 均不变；数学为空目录的纯文本，不加载 C5，不调用工具、Teacher 或外部模型 API。

先复用原有限接通：4个旧格式夹具各两轮，以及原NoGold控制器17×23夹具四轮，共12次。然后40题各4轮，共160次。接通格式成绩单列；只有基础设施、身份、容量、账本硬故障阻断整批，不能按数学或格式成绩筛题。格式夹具仅使用明确标注的FORMAT_STUB_RETURN，真实Worker为0。每题第四轮锁定后才读取本题本地Train评分；参考不复制到远端。

实际模型为Qwen3-8B本地LLM.int8检查点，252个Linear8bitLt，矩阵权重int8、其余BF16，无CPU offload。enable_thinking=False、do_sample=False、use_model_defaults=False、seed=0，每次最多4096生成tokens。贪心不承诺跨硬件确定性。保留32768输入字节代理；本部署实际上下文8192，tokenizer强制实际输入+4096<=8192，不能截题、缩输出或偷偷扩上下文。本地离线复核上一轮172份公开请求均容纳，实际新请求仍逐次检查。

复用原有600秒请求硬截止、10秒清理和持久化账本，使用run独占SSH进程读取同一INT8检查点。暂时停止闲置8008服务，结束并确认探针进程退出后恢复同一冻结服务。此为执行边界适配，不改变Actor题面或求解轮数。正式计时从RUN_OPENED起，最多7200秒，绝对截止2026-12-03T15:59:59UTC；发送前至少剩640秒，否则NOT_SENT_TIME_BUDGET。未知发送保存预留并全局停止，不自动重发或重置时钟。完整响应远端、本地先落盘再消费；只有同身份已结算回执可重放。

本轮最多172次本地生成，12接通与160Train不挪用；输出上限704512tokens，供应商API费用$0，GPU时间/token单列，电力和硬件成本未定价。Teacher、技能Worker、其他模型和Future访问均0。部署阶段已有4次生成属于旧部署记录，不混入本轮。

准确率以全部40题为分母，14–26题PASS落在35%–65%操作区间，附Wilson区间而不称稳定性已证。最终非法交付UNVERIFIED，不能据解释替换答案。严格B必须有适用思路和具体计算/枚举/验证错误证据；模型交付失败不算数学B。离线报告B/明确FAIL及B/全部非PASS，两者均>=35%且至少1条；未知和混合保留原类。格式门禁4个合法调用及正确续答全部通过；实际成绩如何均不追加修正、换题或重复。最终只回答新Actor是否达到原预定门禁，不启动学习和Future。
'''
    (run/'Protocol.md').write_text(protocol)
    sources={**original['sources']}
    for name in ['scripts/run_qwen8b_train_probe.py','scripts/qwen8b_local_probe_worker.py',
                 'scripts/prepare_qwen8b_train_probe.py','scripts/test_qwen8b_train_probe.py',
                 'scripts/qwen3_8b_int8_runtime.py']:
        sources[name]=r.sha(r.REPO/name)
    plan=dict(version='remote-qwen8b-int8-train40-v1',run_id=run.name,
        classification='EXPOSED_TRAIN_MODEL_CONFIGURATION_PROBE',
        files={str(p.relative_to(run)):r.sha(p) for p in run.rglob('*') if p.is_file()},sources=sources,
        actor=r.GENERATION,model_identity_sha256=r.fingerprint(identity),policy=asdict(r.old.POLICY),
        budget=dict(integration=12,train=160,total_model_calls=172,worker=0,teacher=0,
            output_tokens=4096,input_proxy=32768,actual_context=8192,vendor_cost_microusd=0,wall_seconds=7200),
        absolute_deadline_utc='2026-12-03T15:59:59+00:00',future_access=False,
        format_semantics_gate_train=False,only_engineering_gate_train=True,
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
        worker_sha256=r.sha(r.REPO/'scripts/qwen8b_local_probe_worker.py'),generation=r.GENERATION,
        allowed_request_ids=allowed,stage_caps={'integration':12,'train':160})
    r.immutable(run/'Deployment.json',deployment)
    r.immutable(run/'Authorization_Record.json',dict(user_authorized=True,protocol_sha256=h,
        deployment_sha256=r.sha(run/'Deployment.json'),authorization_basis='Current direct user instruction',
        user_text='重跑40题',remote=r.HOST,local_gpu_only=True,new_paid_api_authorized=False,
        external_vendor_cost_cap_usd=0,limits=plan['budget'],no_future_access=True))
    r.verify();print(r.canonical(dict(status='PREPARED_AND_AUTHORIZED',protocol_sha256=h,requests=172)))

if __name__=='__main__':main()
