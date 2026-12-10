import argparse,json,re
from pathlib import Path
from .launcher import launch
def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','run-phase2']);p.add_argument('--freeze',required=True);p.add_argument('--config',required=True);p.add_argument('--out',required=True);p.add_argument('--authorization');p.add_argument('--dry-run',action='store_true');a=p.parse_args()
    try:
        auth=json.loads(Path(a.authorization).read_text()) if a.authorization else None
        r=launch(a.freeze,a.config,a.out,auth,a.dry_run or a.command=='prepare')
        print(json.dumps({k:r.get(k,0) for k in ('status','freeze_sha','teacher_api','actor_api','model_api','official_scoring')}))
    except Exception as exc:
        code=str(exc) if re.fullmatch('[A-Z][A-Z0-9_]{0,95}',str(exc)) else type(exc).__name__
        result=Path(a.out)/'Phase2_Result.json';r=json.loads(result.read_text()) if result.exists() else {}
        print(json.dumps({'status':'BLOCKED','reason':code,'teacher_api':0,'actor_api':r.get('actor_api',0),'model_api':r.get('model_api',0)}));raise SystemExit(2)
if __name__=='__main__':main()
