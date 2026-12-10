import argparse,json
from pathlib import Path
from .launcher import launch

def main():
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','run-phase1']);p.add_argument('--freeze',required=True);p.add_argument('--config',required=True);p.add_argument('--out',required=True);p.add_argument('--authorization');p.add_argument('--dry-run',action='store_true');args=p.parse_args()
 auth=json.loads(Path(args.authorization).read_text()) if args.authorization else None
 try:
  result=launch(args.freeze,args.config,args.out,auth,args.dry_run or args.command=='prepare');print(json.dumps({'status':result.get('status'),'freeze_sha':result.get('freeze_sha'),'model_api':result.get('model_api',None)}))
 except Exception as exc:print(json.dumps({'status':'BLOCKED','reason':str(exc) if isinstance(exc,(PermissionError,ValueError)) else type(exc).__name__}));raise SystemExit(2)
if __name__=='__main__':main()
