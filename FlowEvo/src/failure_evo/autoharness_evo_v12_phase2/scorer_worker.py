"""Dev-only private bridge. Never invoked during preparation or Mock scoring."""
import sys,json,hashlib,os
from pathlib import Path
from .binding import read_dev_record
from .resource_worker import permit
from .trusted_scorer_entry import DockerPool,score_output
from .state import atomic
def main():
    request,config_path,receipt=map(Path,sys.argv[1:]);r=json.loads(request.read_text());config=json.loads(config_path.read_text());permit(config)
    v=read_dev_record(config,r['task_id'],live_permit=True);p=Path(r['candidate_path'])
    if hashlib.sha256(p.read_bytes()).hexdigest()!=r['candidate_sha']:raise RuntimeError('CANDIDATE_CHANGED')
    if hashlib.sha256(Path(v['golden_path']).read_bytes()).hexdigest()!=v['golden_sha256']:raise RuntimeError('DEV_REFERENCE_SHA')
    vault=request.parent/'trusted_vault';vault.mkdir(mode=0o700,exist_ok=True);os.chmod(vault,0o700)
    pool=DockerPool(r['image'],vault/'slots',limit=1)
    result=score_output(pool,v['golden_path'],p,v,vault/'score',config['official_scorer']);label=result.get('verdict','UNVERIFIED')
    if label not in ('PASS','FAIL','UNVERIFIED'):label='UNVERIFIED'
    atomic(receipt,{'label':label,'candidate_sha':r['candidate_sha']})
if __name__=='__main__':
    try:main()
    except Exception:raise SystemExit(2) from None
