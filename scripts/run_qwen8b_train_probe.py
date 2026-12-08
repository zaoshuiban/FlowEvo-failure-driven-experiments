"""Run-local INT8 configuration of the existing bounded SSH Train40 driver."""
import argparse
import json
import shlex
import subprocess
import time
import run_remote_qwen_train_probe as core

PREVIOUS = core.RUN
DEPLOYMENT = core.REPO/'runs/qwen3_8b_int8_deployment_20261130'
SERVICE_ROOT = '/home/gpu/work/flowevo_qwen3_8b_int8'
core.RUN = core.REPO/'runs/remote_qwen8b_int8_train_probe_20261130'
core.LIVE = core.RUN/'real_01'
core.REMOTE = '/home/gpu/work/flowevo_remote_qwen8b_int8_train_probe_20261130'
core.PYTHON = core.REMOTE+'/python_int8.sh'
core.GENERATION = dict(model='local/Qwen3-8B-INT8',enable_thinking=False,
    do_sample=False,use_model_defaults=False,max_new_tokens=4096)
original_prepare = core.prepare_local


def prepare_int8(messages, **kwargs):
    original = original_prepare(messages, **kwargs)
    measures = dict(original.measures,actual_tokenizer_combined_context_cap=8192,
                    actual_prompt_token_cap=4096,quantization='bitsandbytes_llm_int8')
    return core.PreparedRequest(original.wire,original.sha256,original.input_upper,
                                original.output_upper,core.canonical(measures))


core.prepare_local = prepare_int8


def remote_python(code, timeout=30):
    result = subprocess.run(['ssh','-o','BatchMode=yes','-o','ConnectTimeout=12',core.HOST,
        shlex.join(['/home/gpu/venvs/gpu312/bin/python','-B','-c',code])],
        capture_output=True,text=True,timeout=timeout)
    if result.returncode:
        raise RuntimeError('SERVICE_LIFECYCLE:'+result.stderr[-2000:])
    return json.loads(result.stdout)


def stop_idle_service():
    expected = core.read(core.RUN/'Service_Identity.json')
    code = '''import urllib.request,json,pathlib,hashlib,subprocess,sys
root=pathlib.Path(%r)
expected=json.loads(%r)
with urllib.request.urlopen('http://127.0.0.1:8008/health',timeout=3) as response:health=json.load(response)
assert not health['busy'],'SERVICE_BUSY_DO_NOT_INTERRUPT'
for k,v in expected['health_identity'].items():assert health[k]==v,'SERVICE_IDENTITY:'+k
for n,h in expected['files'].items():assert hashlib.sha256((root/n).read_bytes()).hexdigest()==h,'SERVICE_SOURCE:'+n
stopped=subprocess.run([sys.executable,str(root/'stop.py')],capture_output=True,text=True,timeout=15,check=True)
assert not (pathlib.Path('/proc')/str(health['pid'])/'cmdline').exists() or not (pathlib.Path('/proc')/str(health['pid'])/'cmdline').read_bytes()
print(json.dumps({'health_before':health,'stop_output':stopped.stdout,'stopped':True}))
''' % (SERVICE_ROOT,json.dumps(expected))
    record = remote_python(code)
    core.immutable(core.RUN/'Service_Pause.json',record)


def restore_service():
    code = '''import subprocess,pathlib,json,socket
root=pathlib.Path(%r)
s=socket.socket();s.settimeout(2);assert s.connect_ex(('127.0.0.1',8008))!=0,'PORT_ALREADY_USED';s.close()
with (root/'server.log').open('ab') as log:
 p=subprocess.Popen(['/bin/bash',str(root/'start.sh')],stdin=subprocess.DEVNULL,stdout=log,stderr=subprocess.STDOUT,start_new_session=True)
print(json.dumps({'pid':p.pid,'started':True}))
''' % SERVICE_ROOT
    launched = remote_python(code)
    core.immutable(core.RUN/'Service_Restore_Launch.json',launched)
    # Health polling is read-only; generation and the experimental clock are over.
    for _ in range(12):
        try:
            health=remote_python("import json,urllib.request; print(json.dumps(json.load(urllib.request.urlopen('http://127.0.0.1:8008/health',timeout=3))))",timeout=18)
            expected=core.read(core.RUN/'Service_Identity.json')['health_identity']
            if any(health[k]!=v for k,v in expected.items()):raise ValueError('RESTORED_IDENTITY_MISMATCH')
            core.immutable(core.RUN/'Service_Restored.json',health)
            return
        except Exception:
            time.sleep(2)
    raise RuntimeError('SERVICE_RESTORE_NOT_READY')


def run():
    core.verify()
    if (core.LIVE/'Completion.json').exists():return core.read(core.LIVE/'Completion.json')
    if (core.LIVE/'budget.jsonl').exists():raise RuntimeError('NO_AUTOMATIC_RESTART')
    stop_idle_service()
    try:
        return core.run()
    finally:
        cleaned=core.read(core.LIVE/'Executor_Cleanup.json') if (core.LIVE/'Executor_Cleanup.json').exists() else None
        if cleaned is not None and cleaned['stopped']:
            restore_service()
        else:
            core.immutable(core.RUN/'Service_Restore_Blocked.json',dict(reason='PROBE_EXECUTOR_STOP_NOT_CONFIRMED'))


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['verify','run']);args=parser.parse_args()
    value=run() if args.command=='run' else dict(status='VERIFIED',protocol_sha256=core.fingerprint(core.verify()))
    print(core.canonical(value))
