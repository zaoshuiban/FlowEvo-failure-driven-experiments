import sys,json,subprocess
from .local_dispatch import run
class DevLoader:
    def __init__(self,config_path,ids,*,live_permit=False):self.config=config_path;self.ids=frozenset(ids);self.live=live_permit
    def __call__(self,tid):
        if not self.live or tid not in self.ids:raise PermissionError('DEV_PUBLIC_CAPABILITY')
        p=run([sys.executable,'-m',__package__+'.resource_worker',str(self.config),tid],capture_output=True,timeout=30,kind='dev_public_projection')
        if p.returncode or len(p.stdout)>1048576:raise RuntimeError('DEV_PROJECTION_FAILED')
        v=json.loads(p.stdout)
        if set(v)!={'input_path','input_sha','public_meta'} or set(v['public_meta'])!={'public_instruction','public_input_roles','public_output_contract'}:raise RuntimeError('DEV_PROJECTION_SCHEMA')
        return v
