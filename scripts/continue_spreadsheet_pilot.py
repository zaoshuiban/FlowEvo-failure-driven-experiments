"""Explicit continuation of unstarted Pilot units; never replay a partial task.
Creates a new linked ledger. Original frozen code and records remain untouched.
"""
import argparse,json,shutil,sys
from pathlib import Path
import run_spreadsheet_pilot as base
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.contracts import fingerprint

ORIGINAL=base.LIVE
PREP=base.PREP

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('--execute',action='store_true')
 p.add_argument('--max-cost-usd',type=int,default=1000,help='explicit continuation reservation ceiling; default 1000, not a spending estimate')
 p.add_argument('--accept-partial-remains-incomplete',action='store_true',required=True)
 a=p.parse_args()
 if a.max_cost_usd<1:raise ValueError('positive cost ceiling required')
 base.verify()
 tasks=json.loads((PREP/'Pilot24.json').read_text())
 completed=[t['id'] for t in tasks if (ORIGINAL/t['id']/'Result.json').exists()]
 partial=[t['id'] for t in tasks if (ORIGINAL/t['id']).exists() and t['id'] not in completed]
 todo=[t for t in tasks if not (ORIGINAL/t['id']).exists()]
 root=ORIGINAL.parent/'spreadsheet_pilot_unstarted_continuation_20261202'
 protocol={'original_run':str(ORIGINAL),'original_freeze':json.loads((PREP/'Freeze.json').read_text())['protocol_sha256'],'completed_reused':completed,'partial_not_restarted':partial,'tasks':[t['id'] for t in todo],'max_cost_usd':a.max_cost_usd,'model_requests_max':len(todo)*32,'teacher':0,'future':0,'rule':'Only original unstarted tasks, original relative order; partial remains INCOMPLETE. New explicit continuation clock and ledger; not original normal completion.'}
 print(json.dumps(protocol,ensure_ascii=False,indent=2))
 if not a.execute:return
 root.mkdir(exist_ok=True)
 frozen=root/'Continuation.json'
 if frozen.exists() and json.loads(frozen.read_text())!=protocol:raise RuntimeError('CONTINUATION_IDENTITY_CHANGED')
 frozen.write_text(json.dumps(protocol,ensure_ascii=False,indent=2))
 prepared=root/'prepared';prepared.mkdir(exist_ok=True)
 for name in ['Freeze.json','Pilot_Authorization.json']:
  shutil.copyfile(PREP/name,prepared/name)
 (prepared/'Pilot24.json').write_text(json.dumps(todo))
 for name in ['pilot_public','.private','upstream']:
  link=prepared/name
  if not link.exists():link.symlink_to(PREP/name,target_is_directory=True)
 # Reuse the frozen loop and transport; isolate only the stage's manifest/ledger.
 base.PREP=prepared;base.LIVE=root/'execution';base.RUN_ID=root.name
 sha=json.loads((prepared/'Freeze.json').read_text())['protocol_sha256']
 auth=json.loads((prepared/'Pilot_Authorization.json').read_text());auth['run_id']=base.RUN_ID
 auth['user_approval_reference']='User requested continuation entry; explicit terminal --execute invocation'
 (prepared/'Pilot_Authorization.json').write_text(json.dumps(auth))
 class ContinuationBudget(PersistentBudget):
  def __init__(self,*args,**kw):
   kw.update(protocol_hash=fingerprint(protocol),max_calls=len(todo)*32,max_tokens=len(todo)*232000,max_tools=len(todo)*129,max_cost_microusd=a.max_cost_usd*1000000)
   super().__init__(*args,**kw)
 base.PersistentBudget=ContinuationBudget
 base.run(prepared/'Pilot_Authorization.json')
 # The inherited loop's nominal24 summary is not the joint panel result.
 results=[json.loads(x.read_text()) for x in (root/'execution').glob('*/Result.json')]
 joint={'planned':len(tasks),'original_complete':len(completed),'continuation_complete':len(results),'partial_original':partial,'still_unstarted':[t['id'] for t in todo if not (root/'execution'/t['id']).exists()],'all_episodes_complete':len(completed)+len(results)==len(tasks),'original_ledger_preserved':True}
 (root/'Joint_State.json').write_text(json.dumps(joint,indent=2));print(json.dumps(joint))
if __name__=='__main__':main()
