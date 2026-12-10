import json
from pathlib import Path
from guard_sandbox import run_guard
from offline_gate import guard_gate
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208';MOD=Path(__file__).parent
manifest=json.loads((OUT/'Learn96_Public_Corpus_Manifest.json').read_text());image=json.loads((OUT/'Guard_Runtime_Freeze.json').read_text())['image'];meta=OUT/'synthetic/empty_meta.json';meta.write_text('{}');receipts=[]
for r in manifest['records']:
 artifact=r.get('candidate') or r.get('preserved',{}).get('saved_candidate')
 if not artifact:continue
 result=run_guard(image,MOD/'readability_fixture.py',OUT/r['input']['copy'],OUT/artifact['copy'],meta)
 result['task_id']=r['task_id'];result['scope']='real public workbook readability via synthetic mock; no formal Guard';receipts.append(result)
 r['artifact_readable']=result.get('business_status')=='PASS' and result['execution_status']=='RETURNED'
 if not r['artifact_readable']:r['guard_eligible']=False
 (OUT/'Real_Corpus_Readability.json').write_text(json.dumps(receipts,indent=2))
pass_rows=[{'source_group_id':r['source_group_id'],'status':'PASS' if r.get('artifact_readable') else 'ERROR'} for r in manifest['records'] if r['official_outcome']=='PASS']
fail_rows=[{'source_group_id':r['source_group_id'],'status':'PASS' if r.get('artifact_readable') else 'ERROR'} for r in manifest['records'] if r['official_outcome']=='FAIL']
result={'scope':'Synthetic constant-status controls on real bound artifacts, not learned diagnosis','constant_pass':guard_gate(pass_rows,fail_rows,65),'constant_reject':guard_gate([{**r,'status':'REJECT'} for r in pass_rows],[{**r,'status':'REJECT'} for r in fail_rows],65),'readable_count':sum(r.get('artifact_readable',False) for r in manifest['records']),'container_dispatches':len(receipts),'official_scoring':0}
manifest['status']='BOUND_AND_READABILITY_CHECKED';manifest['counts']['N_pass_artifact']=sum(r['official_outcome']=='PASS' and r.get('artifact_readable',False) for r in manifest['records']);manifest['counts']['N_fail_artifact']=sum(r['official_outcome']=='FAIL' and r.get('artifact_readable',False) for r in manifest['records']);manifest['counts']['N_fail_no_finish_saved']=sum(r['official_outcome']=='FAIL_NO_FINISH' and r.get('artifact_readable',False) for r in manifest['records'])
(OUT/'Learn96_Public_Corpus_Manifest.json').write_text(json.dumps(manifest,indent=2));(OUT/'Real_Corpus_Gate2a_Controls.json').write_text(json.dumps(result,indent=2));print(json.dumps({'counts':manifest['counts'],'real_container_checks':len(receipts)}))
