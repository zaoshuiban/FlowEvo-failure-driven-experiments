"""Trusted-only official evaluator. Never invoked by readiness or mock mode."""
import sys,json,hashlib,os
from pathlib import Path
from .trusted_scorer_entry import DockerPool,score_output
from .state import atomic

def main():
 if len(sys.argv)==3 and sys.argv[1]=='--probe':
  c=json.loads(Path(sys.argv[2]).read_text());tasks=json.loads(Path(c['task_catalog']).read_text());gold=json.loads(Path(c['gold_catalog']).read_text());byid={str(t['id']):t for t in tasks}
  if not Path(c['official_scorer']).is_file():raise ValueError('SCORER_SOURCE_MISSING')
  for tid in c['pilot_ids']:
   t=byid[tid]
   if not all(k in t for k in ('instruction_type','answer_position','input_sha256')) or not Path(gold[tid]['golden_path']).is_file():raise ValueError('SCORER_INPUT_MISSING')
  return
 request,config,receipt=map(Path,sys.argv[1:]);r=json.loads(request.read_text());candidate=Path(r['candidate_path'])
 if hashlib.sha256(candidate.read_bytes()).hexdigest()!=r['candidate_sha']:raise RuntimeError('CANDIDATE_CHANGED')
 c=json.loads(config.read_text())
 if r['task_id'] not in c['pilot_ids']:raise PermissionError('SCORER_PILOT_ONLY')
 tasks=json.loads(Path(c['task_catalog']).read_text());matches=[x for x in tasks if str(x.get('id'))==r['task_id']]
 if len(matches)!=1:raise ValueError('SCORER_TASK_IDENTITY')
 gold=json.loads(Path(c['gold_catalog']).read_text());task={'golden':gold[r['task_id']]['golden_path'],'metadata':matches[0],'official_scorer':c['official_scorer']};vault=request.parent/'trusted_vault';vault.mkdir(mode=0o700,parents=True,exist_ok=True);os.chmod(vault,0o700)
 out=vault/(request.parent.name+'_'+r['candidate_sha'][:12]);pool=DockerPool(r['image'],vault/'slots',limit=1)
 result=score_output(pool,task['golden'],candidate,task['metadata'],out,task['official_scorer'])
 label=result.get('verdict','UNVERIFIED')
 if label not in ('PASS','FAIL','UNVERIFIED'):label='UNVERIFIED'
 atomic(receipt,{'label':label,'candidate_sha':r['candidate_sha']})
if __name__=='__main__':main()
