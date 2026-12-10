import json,hashlib,tempfile,time
from .contract_rules import fail,diagnostic,ContractViolation,project_selftest_error
from pathlib import Path
from .operator_schema import validate_candidate,validate_active_guards
from .guard_sandbox import run_candidate
from .selftest_sandbox import run_selftest,SelftestInfrastructureError
from .state import digest,atomic

def persist_selftest_receipt(path,receipt):
 try:atomic(path,receipt)
 except Exception:
  # A missing durable result is a host integrity failure, never a candidate failure.
  raise SelftestInfrastructureError('SELFTEST_RECEIPT_PERSISTENCE_FAILURE',receipt) from None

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
   # Each evaluation gets its own evidence directory, even for identical configs.
   attempts=folder/'selftest_runs';attempts.mkdir(exist_ok=True);attempt=0
   while True:
    test_folder=attempts/('attempt_'+str(attempt).zfill(4))
    try:test_folder.mkdir();break
    except FileExistsError:attempt+=1
   receipt_paths=[]
   for i,test in enumerate(candidate['synthetic_tests']):
    if not isinstance(test,dict) or not isinstance(test.get('python'),str):fail('EXECUTABLE_SYNTHETIC_TEST_REQUIRED')
    # Source is saved unmodified. Syntax errors are sandbox outcomes, not lost host exceptions.
    script=test_folder/f'selftest_{i}.py';script.write_text(test['python'])
    receipt_path=test_folder/f'selftest_{i}_receipt.json';started=time.monotonic()
    try:receipt=run_selftest(self.image,script,input_file=self.synthetic_input,remaining_seconds=30)
    except Exception as exc:
     # Preserve a terminal receipt even when trusted control/cleanup itself fails.
     receipt=getattr(exc,'receipt',None)
     if not isinstance(receipt,dict):receipt={'status':'SELFTEST_FAILED','execution_status':'ERROR','error_type':'ISOLATION_ERROR','exit_code':None,'stdout':'','stderr':'','stdout_truncated':False,'stderr_truncated':False,'elapsed_seconds':time.monotonic()-started,'diagnostics_unavailable':True,'public_traceback':'ISOLATION_ERROR'}
     persist_selftest_receipt(receipt_path,receipt)
     if isinstance(exc,(SelftestInfrastructureError,ContractViolation)):raise
     raise SelftestInfrastructureError('SELFTEST_HOST_FAILURE',receipt) from None
    persist_selftest_receipt(receipt_path,receipt);receipt_paths.append(str(receipt_path.relative_to(self.folder)))
    if receipt.get('status')!='PASS':
     exc=ContractViolation('SELFTEST_FAILED')
     exc.diagnostic['selftest_error']=project_selftest_error(dict(receipt,test_index=i))
     raise exc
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
   return {'offline_pass':True,'rank':candidate['rank'],'effective_config_sha':effective(h),'harness':h,'candidate':candidate,'selftest_receipts':receipt_paths}
  except Exception as e:
   if isinstance(e,SelftestInfrastructureError):raise
   d=e.diagnostic if isinstance(e,ContractViolation) else diagnostic('GATE_EXECUTION_FAILURE')
   return {'offline_pass':False,'rank':candidate.get('rank',99),'error_code':d['rule_id'],'diagnostic':d}
