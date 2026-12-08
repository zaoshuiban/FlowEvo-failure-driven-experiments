"""Isolated Qwen3-8B INT8 conversion and loopback-only non-streaming inference.

Uses the existing CUDA Python environment plus a deployment-local bitsandbytes
directory. Does not load experiment data, score tasks or schedule probe runs.
"""
import argparse
from collections import Counter
import datetime as dt
import hashlib
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import importlib.metadata as metadata
import json
import os
from pathlib import Path
import threading
import time
import uuid

os.environ.update(HF_HUB_OFFLINE='1', TRANSFORMERS_OFFLINE='1', TOKENIZERS_PARALLELISM='false')
MODEL_ID = 'qwen3-8b-int8'


def sha(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(8 * 1024**2), b''):
            h.update(block)
    return h.hexdigest()


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(path.suffix + '.tmp')
    with temporary.open('w') as f:
        json.dump(value, f, ensure_ascii=False, indent=2)
        f.flush()
        os.fsync(f.fileno())
    temporary.replace(path)


def versions():
    return {p: metadata.version(p) for p in ['torch', 'transformers', 'accelerate', 'bitsandbytes', 'safetensors']}


def inspect_model(model):
    import torch
    import bitsandbytes as bnb
    modules = [m for m in model.modules() if isinstance(m, bnb.nn.Linear8bitLt)]
    assert model.is_loaded_in_8bit and len(modules) == 252, 'EXPECTED_252_INT8_LINEAR_MODULES'
    assert all(m.weight.dtype == torch.int8 for m in modules), 'UNQUANTIZED_LINEAR_WEIGHT'
    assert all(p.device.type == 'cuda' for p in model.parameters()), 'CPU_OFFLOAD_NOT_ALLOWED'
    return dict(linear8bit_modules=len(modules), int8_linear_weights=True,
                parameter_dtypes=dict(Counter(str(p.dtype) for p in model.parameters())),
                parameter_devices=sorted({str(p.device) for p in model.parameters()}),
                model_memory_bytes=model.get_memory_footprint(),
                allocated_bytes=torch.cuda.memory_allocated(), reserved_bytes=torch.cuda.memory_reserved())


def quantize(args):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, BitsAndBytesConfig
    assert (args.source / 'Source_Verification.json').is_file(), 'SOURCE_VERIFICATION_REQUIRED'
    assert not args.model.exists(), 'DO_NOT_OVERWRITE_CHECKPOINT'
    staging = args.model.with_name(args.model.name + '.building')
    assert args.finalize_saved or not staging.exists(), 'INSPECT_EXISTING_PARTIAL_CONVERSION'
    if args.finalize_saved:
        assert (staging/'config.json').is_file() and (staging/'model.safetensors.index.json').is_file()
        assert not (staging/'Quantization_Receipt.json.tmp').exists(), 'PRESERVE_FAILED_METADATA_OUTSIDE_MODEL_FIRST'
    torch.set_num_threads(4)
    began = time.monotonic()
    print('VERIFYING_SAVED_INT8' if args.finalize_saved else 'LOADING_AND_QUANTIZING', flush=True)
    extra = {} if args.finalize_saved else dict(quantization_config=BitsAndBytesConfig(load_in_8bit=True,
            llm_int8_threshold=6.0, llm_int8_has_fp16_weight=False,
            llm_int8_enable_fp32_cpu_offload=False))
    model = AutoModelForCausalLM.from_pretrained(
        str(staging if args.finalize_saved else args.source), local_files_only=True, trust_remote_code=False,
        dtype=torch.bfloat16, device_map={'': 0}, attn_implementation='sdpa', **extra)
    state = inspect_model(model)
    print(json.dumps(dict(event='INT8_LOADED', **state)), flush=True)
    if not args.finalize_saved:
        model.save_pretrained(str(staging), safe_serialization=True, max_shard_size='2GB')
        AutoTokenizer.from_pretrained(str(args.source), local_files_only=True,
                                     trust_remote_code=False).save_pretrained(str(staging))
    source_receipt = json.loads((args.source / 'Source_Verification.json').read_text())
    files = {p.name: dict(sha256=sha(p), bytes=p.stat().st_size)
             for p in staging.iterdir() if p.is_file()}
    write(staging / 'Quantization_Receipt.json', dict(
        model_id=MODEL_ID, source=source_receipt,
        quantization=(model.config.quantization_config.to_dict() if hasattr(model.config.quantization_config,'to_dict') else model.config.quantization_config),
        source_verification_sha256=sha(args.source/'Source_Verification.json'),
        runtime_versions=versions(), runtime_source_sha256=sha(__file__),
        model_state=state, files=files, operation_seconds=time.monotonic()-began,
        finalized_previously_saved_weights=args.finalize_saved,
        utc=dt.datetime.now(dt.timezone.utc).isoformat()))
    staging.rename(args.model)
    print(json.dumps(dict(event='QUANTIZED_CHECKPOINT_SAVED', path=str(args.model),
                          total_bytes=sum(x['bytes'] for x in files.values()))), flush=True)


def validate_request(body):
    if not isinstance(body, dict) or set(body)-{'model','messages','max_tokens','temperature','stream'}:
        raise ValueError('SUPPORTED_FIELDS: model,messages,max_tokens,temperature,stream')
    if body.get('model') != MODEL_ID:
        raise ValueError('MODEL_ID_MISMATCH')
    if body.get('stream', False) is not False or body.get('temperature', 0) != 0:
        raise ValueError('ONLY_NONSTREAMING_GREEDY_SUPPORTED')
    tokens = body.get('max_tokens', 4096)
    if type(tokens) is not int or not 1 <= tokens <= 4096:
        raise ValueError('MAX_TOKENS_MUST_BE_1_TO_4096')
    messages = body.get('messages')
    if not isinstance(messages, list) or not 1 <= len(messages) <= 128:
        raise ValueError('MESSAGES_REQUIRED')
    for m in messages:
        if (not isinstance(m, dict) or set(m) != {'role','content'} or
            m['role'] not in {'system','user','assistant'} or not isinstance(m['content'], str)):
            raise ValueError('TEXT_MESSAGES_ONLY')
    return messages, tokens


def serve(args):
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer, GenerationConfig
    receipt = json.loads((args.model/'Quantization_Receipt.json').read_text())
    for name, entry in receipt['files'].items():
        assert sha(args.model/name) == entry['sha256'], 'CHECKPOINT_IDENTITY_DRIFT:'+name
    torch.set_num_threads(4)
    torch.manual_seed(0)
    tokenizer = AutoTokenizer.from_pretrained(str(args.model), local_files_only=True, trust_remote_code=False)
    model = AutoModelForCausalLM.from_pretrained(str(args.model), local_files_only=True,
        trust_remote_code=False, dtype=torch.bfloat16, device_map={'':0}, attn_implementation='sdpa').eval()
    state = inspect_model(model)
    lock = threading.Lock()
    ready = dict(model=MODEL_ID, pid=os.getpid(), host='127.0.0.1', port=args.port,
        context_cap=args.context, max_output_tokens=4096, enable_thinking=False,
        do_sample=False, use_model_defaults=False, cpu_offload=False,
        runtime_versions=versions(), runtime_source_sha256=sha(__file__),
        quantization_receipt_sha256=sha(args.model/'Quantization_Receipt.json'),
        utc=dt.datetime.now(dt.timezone.utc).isoformat(), **state)

    class Handler(BaseHTTPRequestHandler):
        def setup(self):
            super().setup()
            self.connection.settimeout(30)

        def reply(self, status, value):
            payload = json.dumps(value, ensure_ascii=False).encode()
            self.send_response(status)
            self.send_header('Content-Type','application/json; charset=utf-8')
            self.send_header('Content-Length',str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == '/health':
                return self.reply(200, dict(status='ready', busy=lock.locked(), **ready))
            if self.path == '/v1/models':
                return self.reply(200, dict(object='list',data=[dict(id=MODEL_ID,object='model',owned_by='local')]))
            self.reply(404,dict(error='NOT_FOUND'))

        def do_POST(self):
            if self.path != '/v1/chat/completions':
                return self.reply(404,dict(error='NOT_FOUND'))
            try:
                length = int(self.headers.get('Content-Length','0'))
                if not 0 < length <= 262144:
                    raise ValueError('REQUEST_BYTE_CAP')
                raw = self.rfile.read(length)
                if len(raw) != length:
                    raise ValueError('INCOMPLETE_BODY')
                body = json.loads(raw)
                messages, output_cap = validate_request(body)
                prompt = tokenizer.apply_chat_template(messages, tokenize=False,
                    add_generation_prompt=True, enable_thinking=False)
                batch = tokenizer([prompt], return_tensors='pt')
                input_count = batch['input_ids'].shape[1]
                if input_count + output_cap > args.context:
                    raise ValueError('COMBINED_CONTEXT_CAP')
            except (ValueError, TypeError, KeyError) as exc:
                return self.reply(400,dict(error=dict(type='invalid_request_error',message=str(exc))))
            if not lock.acquire(blocking=False):
                return self.reply(429,dict(error='MODEL_BUSY_NO_REQUEST_QUEUED'))
            rid = 'chatcmpl-' + uuid.uuid4().hex
            folder = args.state/'requests'/rid
            try:
                write(folder/'Request.json',dict(body=body,request_id=rid,
                    input_tokens=input_count,model_identity=ready['quantization_receipt_sha256'],
                    prompt_sha256=hashlib.sha256(prompt.encode()).hexdigest()))
                batch = batch.to('cuda:0')
                config = GenerationConfig(max_new_tokens=output_cap,do_sample=False,use_cache=True,
                    pad_token_id=tokenizer.pad_token_id,eos_token_id=model.generation_config.eos_token_id)
                effective,_ = model._prepare_generation_config(config,use_model_defaults=False,do_sample=False)
                assert effective.do_sample is False and effective.max_new_tokens == output_cap
                torch.cuda.reset_peak_memory_stats()
                began = time.monotonic()
                with torch.inference_mode():
                    output = model.generate(**batch,generation_config=config,use_model_defaults=False,do_sample=False)
                torch.cuda.synchronize()
                ids = output[0,input_count:].tolist()
                eos = config.eos_token_id if isinstance(config.eos_token_id,list) else [config.eos_token_id]
                response = dict(id=rid,object='chat.completion',created=int(time.time()),model=MODEL_ID,
                    choices=[dict(index=0,message=dict(role='assistant',content=tokenizer.decode(ids,skip_special_tokens=True)),
                        finish_reason='stop' if ids and ids[-1] in eos else 'length')],
                    usage=dict(prompt_tokens=input_count,completion_tokens=len(ids),total_tokens=input_count+len(ids)))
                write(folder/'Response.json',dict(response=response,output_ids=ids,
                    generation_seconds=time.monotonic()-began,
                    peak_allocated_bytes=torch.cuda.max_memory_allocated(),peak_reserved_bytes=torch.cuda.max_memory_reserved()))
                self.reply(200,response)
            except (BrokenPipeError, ConnectionResetError):
                pass  # A complete response, if generated, remains in this request's archive.
            except Exception as exc:
                write(folder/'Error.json',dict(type=type(exc).__name__,message=str(exc)))
                self.reply(500,dict(error=dict(type=type(exc).__name__,message=str(exc))))
            finally:
                lock.release()

    server = ThreadingHTTPServer(('127.0.0.1',args.port),Handler)
    server.daemon_threads = True
    write(args.state/'Service_Ready.json',ready)
    print(json.dumps(dict(event='SERVICE_READY',**ready)),flush=True)
    server.serve_forever()


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='command',required=True)
    q = sub.add_parser('quantize')
    q.add_argument('--source',type=Path,required=True)
    q.add_argument('--model',type=Path,required=True)
    q.add_argument('--finalize-saved',action='store_true')
    s = sub.add_parser('serve')
    s.add_argument('--model',type=Path,required=True)
    s.add_argument('--state',type=Path,required=True)
    s.add_argument('--port',type=int,default=8008)
    s.add_argument('--context',type=int,default=8192,choices=[4096,8192])
    args = parser.parse_args()
    (quantize if args.command=='quantize' else serve)(args)
