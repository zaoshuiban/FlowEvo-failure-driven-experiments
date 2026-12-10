import json,hashlib,tempfile,ast
from .contract_rules import fail,diagnostic,ContractViolation
from pathlib import Path
from .operator_schema import validate_candidate,validate_active_guards
from .guard_sandbox import run_candidate,run_guard
from .state import digest,atomic

def effective(h):return digest({k:h.get(k) for k in ('topology','guards','handoff','execution_binding')})
def apply(parent,candidate):
 validate_candidate(candidate,effective(parent),parent['topology'])
 h=json.loads(json.dumps(parent))
 for op in candidate['operators']:
  if op['type']=='TopologyOperator':h['topology']=op
  elif op['type']=='HandoffOperator':h['handoff']=op
  else:
   old=h.setdefault('guards',[]);matches=[i for i,g in enumerate(old) if g['guard_id']==op['guard_id']]
   if op['operation']=='replace':
    if len(matches)!=1:fail('REPLACE_GUARD_MISSING')
    old[matches[0]]={'guard_id':op['guard_id'],'source':op['source']}
   else:
    if matches:fail('ADD_GUARD_DUPLICATE')
    old.append({'guard_id':op['guard_id'],'source':op['source']})
 validate_active_guards(h.get('guards',[]))
 if h.get('handoff'):
  from .operator_schema import validate_handoff
  validate_handoff(h['handoff'],h['topology']['enable_fallback'])
 if effective(h)==effective(parent):fail('NO_EFFECTIVE_CHANGE')
 return h
class OfflineGate:
 def __init__(self,manifest,corpus_root,public_tasks,image,folder,synthetic_input):
  self.manifest=manifest;self.root=Path(corpus_root);self.public=public_tasks;self.image=image;self.folder=Path(folder);self.synthetic_input=Path(synthetic_input)
  rows=manifest['records'];self.passed=[r for r in rows if r['official_outcome']=='PASS' and r.get('artifact_readable')];self.failed=[r for r in rows if r['official_outcome']=='FAIL' and r.get('artifact_readable')]
  if len(self.passed)!=65 or len(self.failed)!=17:fail('FROZEN_65_17_CORPUS_REQUIRED')
 def evaluate(self,parent,candidate):
  try:
   h=apply(parent,candidate);folder=self.folder/effective(h);folder.mkdir(parents=True,exist_ok=True)
   # Candidate-supplied tests run only in an isolated synthetic container.
   for i,test in enumerate(candidate['synthetic_tests']):
    if not isinstance(test,dict) or not isinstance(test.get('python'),str):fail('EXECUTABLE_SYNTHETIC_TEST_REQUIRED')
    ast.parse(test['python'])
    script=folder/f'selftest_{i}.py';script.write_text(test['python']+"\nimport json;print(json.dumps({'status':'PASS','code':'SELFTEST_COMPLETED','feedback':'','evidence':[],'coverage':{}}))\n")
    meta=folder/'empty_meta.json';meta.write_text('{}');receipt=run_guard(self.image,script,self.synthetic_input,self.synthetic_input,meta)
    if receipt.get('business_status')!='PASS':fail('SELFTEST_FAILED')
   changed=[op for op in candidate['operators'] if op['type']=='GuardOperator']
   if changed:
    false_reject=0;new_groups=set();errors=0;records=[]
    for row in self.passed+self.failed:
     task=row['task_id'];input=self.root/row['input']['copy'];output=self.root/row['candidate']['copy'];instruction=self.public[task].get('instruction','');meta={'public_instruction':instruction,'public_input_roles':['input.xlsx'],'public_output_contract':{'output_file':'output.xlsx'}}
     if hashlib.sha256(input.read_bytes()).hexdigest()!=row['input']['sha256'] or hashlib.sha256(output.read_bytes()).hexdigest()!=row['candidate']['sha256']:fail('CORPUS_SHA_DRIFT')
     sources=h.get('guards',[]) if row['official_outcome']=='PASS' else [{'guard_id':'new','source':changed[0]['source']}];rejected=False
     for j,g in enumerate(sources):
      result=run_candidate(self.image,g['source'],input,output,meta,folder/task/str(j));records.append({'task_id':task,'result':result})
      if result['execution_status']!='RETURNED':errors+=1
      rejected|=result.get('business_status')=='REJECT'
     if rejected:
      if row['official_outcome']=='PASS':false_reject+=1
      else:new_groups.add(row['source_group_id'])
    atomic(folder/'Guard_Gate.json',{'records':records,'false_reject_count':false_reject,'new_fail_groups':len(new_groups),'errors':errors})
    if errors or false_reject>1 or len(new_groups)<3:fail('GUARD_GATE_FAILED')
   return {'offline_pass':True,'rank':candidate['rank'],'effective_config_sha':effective(h),'harness':h,'candidate':candidate}
  except Exception as e:
   d=e.diagnostic if isinstance(e,ContractViolation) else diagnostic('GATE_EXECUTION_FAILURE')
   return {'offline_pass':False,'rank':candidate.get('rank',99),'error_code':d['rule_id'],'diagnostic':d}
