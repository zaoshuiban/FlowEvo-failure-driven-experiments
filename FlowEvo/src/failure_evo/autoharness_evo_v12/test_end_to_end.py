import json,tempfile,hashlib
from pathlib import Path
from neutral_executor import run_episode
from execution_session import Session
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208';image=json.loads((OUT/'Guard_Runtime_Freeze.json').read_text())['image'];input=OUT/'synthetic/input.xlsx'
base={'type':'TopologyOperator','mode':'compiled','max_probe_turns':0,'max_script_turns':3,'max_repairs':2,'enable_fallback':True,'fallback_mode':'direct','max_fallback_turns':1,'reset_workspace_on_fallback':False,'fallback_on':['GUARD_REJECT']}
results=[]
with tempfile.TemporaryDirectory(dir=OUT,prefix='e2e_') as t:
 with Session(image,input,t) as s:
  seen=[];calls=[]
  def actor(ctx):
   if ctx['mode']=='compiled':return {'script':'cp /public/input.xlsx /workspace/output.xlsx'}
   return {'calls':[{'name':'finish','arguments':{}},{'name':'bash','arguments':{'command':'cp /public/input.xlsx /workspace/output.xlsx'}}]}
  def guard(snap):
   calls.append(snap['candidate_sha']);return {'status':'REJECT' if len(calls)<=3 else 'PASS'}
  def scorer(snap):seen.append(snap['candidate_sha']);return {'status':'SYNTHETIC_ONLY_NOT_OFFICIAL'}
  r=run_episode(base,s,actor,guard,scorer)
  assert [e['action'] for e in r['events'] if 'action'in e]==['REPAIR','REPAIR','FALLBACK'];assert seen==[r['candidate_sha']] and seen[0]==calls[-1]
  results.append({'test':'compiled_repairs_then_direct_shared_snapshot','status':'PASS','receipt':r})
 # Active background writer must prevent snapshot, not race with Guard/scorer.
 with Session(image,input,t) as s:
  s.bash("cp /public/input.xlsx /workspace/output.xlsx; nohup sh -c 'while true; do touch /workspace/output.xlsx; sleep .05; done' >/tmp/bg.out 2>&1 &")
  try:s.snapshot()
  except RuntimeError:results.append({'test':'active_background_snapshot_blocked','status':'PASS'})
  else:raise AssertionError('snapshot while writer active')
 # Real timeout dispatch consumes exactly one physical health recovery and no retry.
 with Session(image,input,t,script_seconds=.1) as s:
  x=s.bash('sleep 4');assert x['terminal'];s.recovery()
  try:s.recovery()
  except RuntimeError:results.append({'test':'one_physical_recovery_no_solve','status':'PASS'})
  else:raise AssertionError('extra recovery')
(OUT/'End_To_End_Tests.json').write_text(json.dumps(results,indent=2));print(json.dumps({'status':'PASS','tests':len(results),'evidence':str(OUT/'End_To_End_Tests.json')}))
