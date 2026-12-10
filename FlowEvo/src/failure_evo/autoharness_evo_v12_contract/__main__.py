import argparse,json,re
from pathlib import Path
from .launcher import launch,verify_freeze
from .run_summary import terminal_summary

def main():
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','run-phase1']);p.add_argument('--freeze',required=True);p.add_argument('--config',required=True);p.add_argument('--out',required=True);p.add_argument('--authorization');p.add_argument('--dry-run',action='store_true');args=p.parse_args();sha='UNVERIFIED'
 try:
  sha=verify_freeze(args.freeze)['freeze_sha']
  auth=json.loads(Path(args.authorization).read_text()) if args.authorization else None
  result=launch(args.freeze,args.config,args.out,auth,args.dry_run or args.command=='prepare')
  print(json.dumps(terminal_summary(result,args.out,sha)))
 except Exception as exc:
  code=str(exc) if isinstance(exc,(PermissionError,ValueError)) and re.fullmatch('[A-Z][A-Z0-9_]{0,95}',str(exc)) else type(exc).__name__
  try:summary=terminal_summary({'status':'BLOCKED'},args.out,sha)
  except Exception:summary={'status':'BLOCKED','freeze_sha':sha,'teacher_api':'UNVERIFIED','actor_api':'UNVERIFIED','model_api':'UNVERIFIED'}
  print(json.dumps(dict(summary,reason=code)));raise SystemExit(2)
if __name__=='__main__':main()
