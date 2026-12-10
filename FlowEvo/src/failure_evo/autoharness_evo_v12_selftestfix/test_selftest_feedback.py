"""Synthetic-only Gate evidence and Teacher boundary tests; every socket is blocked."""
import copy,hashlib,json,sys,tempfile
from pathlib import Path
from unittest.mock import patch
from .baseline import h0_config
from .offline_gate import OfflineGate,effective
from .teacher_contract import operator_schema,build_teacher_body,summarize_rejections,SUMMARY_KEYS
from .contract_rules import RULES,SELFTEST_ERROR_KEYS,project_selftest_error,system_constraints
from .mock_transport import seal_network
from .state import atomic


def main():
 out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True);seal_network();rows=[]
 root=Path(tempfile.mkdtemp(prefix='feedback_synthetic_',dir=out));image='sha256:'+'0'*64;parent=h0_config(image)
 manifest={'records':[{'official_outcome':label,'artifact_readable':True} for label,count in [('PASS',65),('FAIL',17)] for _ in range(count)]}
 synthetic=root/'synthetic_input.xlsx';synthetic.write_bytes(b'SYNTHETIC_ONLY_NO_WORKBOOK_READ_BY_MOCK')
 gate=OfflineGate(manifest,root,{},image,root/'gate',synthetic)
 topology=dict(parent['topology'],max_script_turns=31)
 def candidate(source='assert True\nprint("debug")'):
  return {'schema_version':'v1.2','parent_harness_sha':effective(parent),'operators':[topology],'mechanism_claim':'Synthetic contract regression only','evidence_refs':[],'synthetic_tests':[{'python':source},{'python':'assert True'}],'rank':1}
 def receipt(kind=None,stdout='debug\n'):
  return {'status':'PASS' if kind is None else 'SELFTEST_FAILED','execution_status':'RETURNED' if kind is None else ('TIMEOUT' if kind=='TIMEOUT' else ('OOM' if kind=='OOM' else 'ERROR')),'error_type':kind,'exit_code':0 if kind is None else (None if kind=='TIMEOUT' else 1),'stdout':stdout,'stderr':'' if kind is None else 'Traceback (most recent call last):\n  File "/script/selftest.py", line 2, in <module>\nAssertionError: SYNTHETIC_PRIVATE_VALUE\n','stdout_truncated':False,'stderr_truncated':False,'elapsed_seconds':0.01,'public_traceback':'  /script/selftest.py:line 2\n'+(kind or '')}
 def check(name,fn):
  try:fn();rows.append({'name':name,'status':'PASS'})
  except BaseException as exc:rows.append({'name':name,'status':'FAIL','error_type':type(exc).__name__})
 def persisted_success():
  c=candidate();seen=[]
  def run(image,script,**kw):seen.append(Path(script).read_text());return receipt()
  with patch('failure_evo.autoharness_evo_v12_selftestfix.offline_gate.run_selftest',run):a=gate.evaluate(parent,c)
  assert a['offline_pass'] and seen==[x['python'] for x in c['synthetic_tests']]
  before={x:hashlib.sha256((gate.folder/x).read_bytes()).hexdigest() for x in a['selftest_receipts']}
  for x in before:
   r=json.loads((gate.folder/x).read_text());assert r['status']=='PASS' and r['stdout']=='debug\n' and all(k in r for k in ('execution_status','exit_code','stdout','stderr','elapsed_seconds'))
  with patch('failure_evo.autoharness_evo_v12_selftestfix.offline_gate.run_selftest',run):b=gate.evaluate(parent,c)
  assert b['offline_pass'] and set(a['selftest_receipts']).isdisjoint(b['selftest_receipts'])
  assert all(hashlib.sha256((gate.folder/x).read_bytes()).hexdigest()==v for x,v in before.items())
 check('successful_print_receipts_and_repeat_evidence_not_overwritten',persisted_success)
 failure_results=[]
 def failures():
  for kind in ('ASSERTION_ERROR','SYNTAX_ERROR','TIMEOUT','OOM','RUNTIME_ERROR'):
   before=set(gate.folder.rglob('selftest_*_receipt.json'));seen=[]
   def run(image,script,**kw):seen.append(Path(script).read_text());return receipt(kind)
   c=candidate('if )' if kind=='SYNTAX_ERROR' else 'assert False')
   with patch('failure_evo.autoharness_evo_v12_selftestfix.offline_gate.run_selftest',run):result=gate.evaluate(parent,c)
   assert not result['offline_pass'] and result['error_code']=='SELFTEST_FAILED'
   d=result['diagnostic'];assert d['selftest_error']['error_type']==kind and '/script/selftest.py:line 2' in d['selftest_error']['public_traceback']
   assert 'SYNTHETIC_PRIVATE_VALUE' not in json.dumps(d) and len(d['selftest_error']['public_traceback'].encode())<=2048
   created=set(gate.folder.rglob('selftest_*_receipt.json'))-before;assert len(created)==1
   saved=json.loads(next(iter(created)).read_text());assert saved['error_type']==kind and saved['stderr']==receipt(kind)['stderr']
   assert seen==[c['synthetic_tests'][0]['python']];failure_results.append(result)
 check('assertion_syntax_timeout_oom_failure_receipts_and_public_diagnostics',failures)
 def infrastructure_faults():
  from .selftest_sandbox import SelftestInfrastructureError
  for code in ('SELFTEST_ISOLATION_UNCONFIRMED','SELFTEST_CONTROL_UNAVAILABLE','SELFTEST_WORKLOAD_NOT_QUIESCENT','ORIGINAL_MUTATION_STOP'):
   before=set(gate.folder.rglob('selftest_*_receipt.json'));saved_receipt=receipt('ISOLATION_ERROR');saved_receipt['host_failure_code']=code
   with patch('failure_evo.autoharness_evo_v12_selftestfix.offline_gate.run_selftest',side_effect=SelftestInfrastructureError(code,saved_receipt)):
    try:gate.evaluate(parent,candidate())
    except SelftestInfrastructureError as exc:assert str(exc)==code
    else:raise AssertionError('HOST_FAILURE_DOWNGRADED_TO_CANDIDATE_REJECTION')
   created=set(gate.folder.rglob('selftest_*_receipt.json'))-before;assert len(created)==1 and json.loads(next(iter(created)).read_text())==saved_receipt
 check('host_control_isolation_mutation_receipt_persisted_and_exception_propagates',infrastructure_faults)
 def untyped_host_error():
  from .selftest_sandbox import SelftestInfrastructureError
  before=set(gate.folder.rglob('selftest_*_receipt.json'))
  with patch('failure_evo.autoharness_evo_v12_selftestfix.offline_gate.run_selftest',side_effect=OSError('synthetic host failure')):
   try:gate.evaluate(parent,candidate())
   except SelftestInfrastructureError as exc:assert str(exc)=='SELFTEST_HOST_FAILURE' and exc.receipt['diagnostics_unavailable'] is True
   else:raise AssertionError('UNTYPED_HOST_ERROR_DOWNGRADED')
  created=set(gate.folder.rglob('selftest_*_receipt.json'))-before;assert len(created)==1
  r=json.loads(next(iter(created)).read_text());assert r['status']=='SELFTEST_FAILED' and r['diagnostics_unavailable'] is True and 'synthetic host failure' not in json.dumps(r)
 check('untyped_runner_oserror_persisted_and_fatal',untyped_host_error)
 def receipt_storage_error():
  from .selftest_sandbox import SelftestInfrastructureError
  before=set(gate.folder.rglob('selftest_*_receipt.json'))
  for runner_error in (False,True):
   options={'side_effect':OSError('synthetic host failure')} if runner_error else {'return_value':receipt()}
   with patch('failure_evo.autoharness_evo_v12_selftestfix.offline_gate.run_selftest',**options),patch('failure_evo.autoharness_evo_v12_selftestfix.offline_gate.atomic',side_effect=OSError('synthetic storage failure')):
    try:gate.evaluate(parent,candidate())
    except SelftestInfrastructureError as exc:assert str(exc)=='SELFTEST_RECEIPT_PERSISTENCE_FAILURE' and isinstance(exc.receipt,dict)
    else:raise AssertionError('RECEIPT_STORAGE_ERROR_DOWNGRADED')
  assert set(gate.folder.rglob('selftest_*_receipt.json'))==before
 check('receipt_storage_oserror_is_fatal_for_success_and_failure_receipts',receipt_storage_error)
 def projection():
  bad={'test_index':True,'execution_status':'SECRET','error_type':'SECRET','exit_code':True,'public_traceback':'SECRET\nFile "/Users/SECRET/input.py", line 3\n  /script/selftest.py:line 17\n'+'SECRET'*3000,'stdout':'SECRET','answer_position':'SECRET'}
  r=project_selftest_error(bad);assert set(r)==SELFTEST_ERROR_KEYS and r['test_index']==0 and r['exit_code'] is None and r['execution_status']=='INVALID' and r['error_type']=='UNKNOWN_ERROR'
  assert 'SECRET' not in json.dumps(r) and '/Users' not in json.dumps(r) and '/script/selftest.py:line 17' in r['public_traceback'] and len(r['public_traceback'].encode())<=2048
 check('strict_positive_failure_projection_drops_values_and_unknown_fields',projection)
 def packets():
  assert failure_results
  summaries=summarize_rejections(1,effective(parent),failure_results)
  assert all(set(x)==SUMMARY_KEYS|{'selftest_error'} and set(x['selftest_error'])==SELFTEST_ERROR_KEYS for x in summaries)
  packet={'body':{'messages':[{'role':'system','content':'synthetic'},{'role':'user','content':json.dumps({'examples':[]})}]}}
  revision=build_teacher_body(packet,1,parent,revision=True,feedback={'candidate':candidate(),'machine_errors':summaries})
  round2=build_teacher_body(packet,2,parent,prior_rejections=summaries)
  rv=json.loads(revision['messages'][1]['content']);r2=json.loads(round2['messages'][1]['content'])
  assert rv['offline_feedback']['machine_errors']==summaries and r2['previous_gate2a_rejections']==summaries
  assert all(x['round']==1 and x['parent_sha']==effective(parent) for x in r2['previous_gate2a_rejections'])
  assert 'SYNTHETIC_PRIVATE_VALUE' not in json.dumps([rv,r2]) and all('stderr' not in x['selftest_error'] and 'stdout' not in x['selftest_error'] for x in summaries)
  poisoned=copy.deepcopy(summaries);poisoned[0]['selftest_error']['private_unknown']='SECRET';poisoned[0]['selftest_error']['public_traceback']+='\nSECRET'
  b=build_teacher_body(packet,2,parent,prior_rejections=poisoned);assert 'SECRET' not in json.dumps(b)
  polluted=copy.deepcopy(summaries);polluted[0]['private_unknown']='SECRET'
  try:build_teacher_body(packet,2,parent,prior_rejections=polluted)
  except ValueError:pass
  else:raise AssertionError('UNKNOWN_SUMMARY_PASSED_THROUGH')
  atomic(out/'Synthetic_Revision_Feedback_Preview.json',{'scope':'synthetic_only_unsent','send_enabled':False,'body':revision})
  atomic(out/'Synthetic_Round2_Feedback_Preview.json',{'scope':'synthetic_only_unsent','send_enabled':False,'body':round2})
 check('revision_and_round2_carry_exact_structured_failure_diagnostics',packets)
 def contract():
  text=RULES['SELFTEST_FAILED'][1];schema=operator_schema(parent)
  assert 'debug print' in text and 'exit code 0' in text and '65536' in text and '384 MiB' in text and '30 second' in text
  assert text in system_constraints() and schema['properties']['synthetic_tests']['items']['properties']['python']['description']==text
  assert 'formal business Guard requirement of exactly one JSON object on stdout' in text
  package=Path(__file__).parent;old=package.with_name('autoharness_evo_v12_actorfix');assert (package/'guard_sandbox.py').read_bytes()==(old/'guard_sandbox.py').read_bytes()
 check('teacher_contract_schema_runtime_aligned_and_formal_guard_unchanged',contract)
 result={'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','scope':'synthetic_mock_receipts_no_docker_no_api','tests':rows,'model_api':0,'teacher_api':0,'actor_api':0,'official_scoring':0}
 atomic(out/'Selftest_Feedback_Tests.json',result);print(json.dumps({'status':result['status'],'tests':len(rows),'failed':[x['name'] for x in rows if x['status']!='PASS'],'evidence':str(out/'Selftest_Feedback_Tests.json')}))
 if result['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
