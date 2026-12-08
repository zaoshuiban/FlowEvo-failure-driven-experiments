"""Run-scoped Qwen3-8B INT8 adapter of the existing bounded SSH worker."""
import os
os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
import datetime as dt
import hashlib
import importlib.metadata as metadata
import json
from pathlib import Path
import signal
import sys
import time

def canonical(x):return json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def fingerprint(x):return hashlib.sha256(canonical(x).encode()).hexdigest()
def sha(p):
    h=hashlib.sha256()
    with Path(p).open('rb') as f:
        for block in iter(lambda:f.read(8*1024*1024),b''):h.update(block)
    return h.hexdigest()
def save(p,x):
    p=Path(p);p.parent.mkdir(parents=True,exist_ok=True)
    with p.open('x') as f:f.write(canonical(x)+'\n');f.flush();os.fsync(f.fileno())
def emit(kind,**payload):print(canonical(dict(kind=kind,**payload)),flush=True)

def main(root):
    root=Path(root);deployment=json.loads((root/'Deployment.json').read_text())
    if sha(__file__)!=deployment['worker_sha256']:raise ValueError('WORKER_SOURCE_DRIFT')
    if (root/'Ready.json').exists():raise RuntimeError('CONSUMED_RUN_NO_AUTO_RESTART')
    emit('BOOT',pid=os.getpid(),run_id=deployment['run_id'],worker_sha256=sha(__file__))
    model_dir=Path(deployment['model_identity']['model_path'])
    for name,info in deployment['model_identity']['files'].items():
        if sha(model_dir/name)!=info['sha256']:raise ValueError('MODEL_IDENTITY_DRIFT:'+name)
    for name,v in deployment['model_identity']['versions'].items():
        if metadata.version(name)!=v:raise ValueError('RUNTIME_VERSION_DRIFT:'+name)
    import torch
    from transformers import AutoTokenizer,AutoModelForCausalLM,GenerationConfig
    torch.set_num_threads(4);torch.manual_seed(0)
    tokenizer=AutoTokenizer.from_pretrained(str(model_dir),local_files_only=True,trust_remote_code=False)
    model=AutoModelForCausalLM.from_pretrained(str(model_dir),local_files_only=True,trust_remote_code=False,
        dtype=torch.bfloat16,device_map='cuda:0',attn_implementation='sdpa').eval()
    import bitsandbytes as bnb
    modules=[m for m in model.modules() if isinstance(m,bnb.nn.Linear8bitLt)]
    if not model.is_loaded_in_8bit or len(modules)!=252 or any(m.weight.dtype!=torch.int8 for m in modules):raise ValueError('INT8_IDENTITY_REQUIRED')
    if any(p.device.type!='cuda' for p in model.parameters()):raise ValueError('NO_CPU_OFFLOAD')
    config=GenerationConfig(max_new_tokens=4096,do_sample=False,use_cache=True,
        eos_token_id=model.generation_config.eos_token_id,pad_token_id=tokenizer.pad_token_id)
    effective,_=model._prepare_generation_config(config,use_model_defaults=False,do_sample=False)
    if effective.do_sample or effective.max_new_tokens!=4096:raise ValueError('DECODING_DRIFT')
    ready=dict(run_id=deployment['run_id'],protocol_sha256=deployment['protocol_sha256'],pid=os.getpid(),
        worker_sha256=sha(__file__),model_identity_sha256=fingerprint(deployment['model_identity']),
        gpu=torch.cuda.get_device_name(0),parameter_count=sum(x.numel() for x in model.parameters()),
        effective_generation_config=effective.to_dict(),linear8bit_modules=len(modules),context_cap=8192,utc=dt.datetime.now(dt.timezone.utc).isoformat())
    save(root/'Ready.json',ready);emit('READY',payload=ready)
    used=set();counts={'integration':0,'train':0};allowed=deployment['allowed_request_ids']
    for line in sys.stdin:
        if len(line.encode())>300000:raise ValueError('INPUT_LINE_CAP')
        req=json.loads(line)
        if req=={'command':'close'}:emit('CLOSED',counts=counts);return
        if set(req)!={'request_id','request_sha256','body'}:raise ValueError('REQUEST_FIELDS')
        rid=req['request_id'];body=req['body'];stage=allowed.get(rid)
        if stage not in counts or rid in used:raise ValueError('UNREGISTERED_OR_REPEATED_REQUEST')
        if counts[stage]>=deployment['stage_caps'][stage]:raise ValueError('STAGE_CAP')
        if fingerprint(body)!=req['request_sha256']:raise ValueError('REQUEST_HASH')
        expected=dict(deployment['generation']);actual={k:v for k,v in body.items() if k!='messages'}
        if actual!=expected:raise ValueError('FROZEN_GENERATION_FIELDS')
        messages=body['messages']
        if len(messages)!=2 or [m['role'] for m in messages]!=['system','user']:raise ValueError('MESSAGE_ROLES')
        if any(set(m)!={'role','content'} or not isinstance(m['content'],str) for m in messages):raise ValueError('PUBLIC_MESSAGE_FIELDS')
        if len(canonical(body).encode())+2048>32768:raise ValueError('INPUT_PROXY_CAP')
        prompt=tokenizer.apply_chat_template(messages,tokenize=False,add_generation_prompt=True,enable_thinking=False)
        batch=tokenizer([prompt],return_tensors='pt').to(model.device)
        n=batch['input_ids'].shape[1]
        if n+4096>8192:raise ValueError('COMBINED_CONTEXT_CAP')
        folder=root/'requests'/fingerprint(rid)
        save(folder/'Request.json',dict(**req,prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest(),
            input_tokens=n,actual_template=prompt,enable_thinking=False))
        used.add(rid);counts[stage]+=1
        save(folder/'Dispatch.json',dict(request_id=rid,stage=stage,pid=os.getpid(),
            utc=dt.datetime.now(dt.timezone.utc).isoformat(),request_seconds_cap=600))
        # SIGALRM terminates this inference process itself, not a waiting thread.
        signal.alarm(600);began=time.monotonic();torch.cuda.reset_peak_memory_stats()
        with torch.inference_mode():out=model.generate(**batch,generation_config=config,use_model_defaults=False,do_sample=False)
        torch.cuda.synchronize();ids=out[0,n:].tolist();elapsed=time.monotonic()-began
        text=tokenizer.decode(ids,skip_special_tokens=True)
        eos=config.eos_token_id if isinstance(config.eos_token_id,list) else [config.eos_token_id]
        value=dict(request_id=rid,request_sha256=req['request_sha256'],text=text,output_ids=ids,
            usage=dict(prompt_tokens=n,completion_tokens=len(ids),total_tokens=n+len(ids)),
            finish_reason='stop' if ids and ids[-1] in eos else 'length',generation_seconds=elapsed,
            model='local/Qwen3-8B-INT8',model_identity_sha256=ready['model_identity_sha256'],
            worker_sha256=ready['worker_sha256'],do_sample=False,enable_thinking=False,
            gpu_peak_allocated_bytes=torch.cuda.max_memory_allocated(),gpu_peak_reserved_bytes=torch.cuda.max_memory_reserved())
        save(folder/'Response.json',value);signal.alarm(0)
        emit('RESULT',payload=value)
    emit('EOF_CLOSED',counts=counts)

if __name__=='__main__':
    try:main(sys.argv[1])
    except BaseException as exc:
        emit('ERROR',error_type=type(exc).__name__,error=str(exc)[:600]);raise
