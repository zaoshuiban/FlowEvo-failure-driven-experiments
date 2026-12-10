"""Offline preparation orchestration. No paid phase capability is enabled."""
import sys,argparse,json
from pathlib import Path
MOD=Path(__file__).resolve().parent
sys.path.insert(0,str(MOD))
from local_dispatch import run
ROOT=MOD.parents[3];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208'
def main():
 p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','run-phase1','run-phase2','report'],default='prepare',nargs='?');a=p.parse_args()
 if a.command.startswith('run-phase'):raise SystemExit('PREPARATION_ONLY: paid phase requires a new explicit authorization and frozen phase launcher')
 if a.command=='report':print((OUT/'Preparation_Result.md').read_text());return
 for script in ('acceptance.py',):
  result=run([sys.executable,str(MOD/script)],capture_output=True,timeout=60,kind='offline_acceptance_entry')
  if result.returncode:raise SystemExit('PREPARATION_TEST_FAILURE; inspect acceptance artifacts')
 print('Offline acceptance refreshed. No model or scoring request was sent.')
if __name__=='__main__':main()
