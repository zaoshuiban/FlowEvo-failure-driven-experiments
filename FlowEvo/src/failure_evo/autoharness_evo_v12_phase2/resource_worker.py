"""Trusted Dev-only record reader. Preparation uses metadata checks, never this CLI."""
import json,sys,hashlib,time
from pathlib import Path
from .binding import read_dev_record
from .projection import project
from .state import digest
def permit(config):
    root=Path(config['run_root']);stage=json.loads((root/'Phase2_Deadline.json').read_text());cap=json.loads((root/'Run_Capability.json').read_text())
    if (root/'Run_Closed.json').exists() or stage['mock'] or stage['stopped'] or time.time()>=stage['deadline'] or cap['config_sha']!=digest(config) or cap['freeze_sha']!=stage['freeze_sha']:raise PermissionError('DEV_LIVE_CAPABILITY_REQUIRED')
def public_task(config,tid):
    permit(config);v=read_dev_record(config,tid,live_permit=True)
    public=project(json.dumps({'instruction':v['instruction']}).encode())['projection']
    if set(public)!={'instruction'}:raise ValueError('PUBLIC_INSTRUCTION_SCHEMA')
    p=Path(v['input_path']);sha=hashlib.sha256(p.read_bytes()).hexdigest()
    if sha!=v['input_sha256']:raise ValueError('DEV_INPUT_SHA')
    return {'input_path':str(p),'input_sha':sha,'public_meta':{'public_instruction':public['instruction'],'public_input_roles':['input.xlsx'],'public_output_contract':{'output_file':'output.xlsx'}}}
def main():
    try:
        config=json.loads(Path(sys.argv[1]).read_text());value=public_task(config,sys.argv[2]);print(json.dumps(value,ensure_ascii=False))
    except Exception:raise SystemExit(2) from None
if __name__=='__main__':main()
