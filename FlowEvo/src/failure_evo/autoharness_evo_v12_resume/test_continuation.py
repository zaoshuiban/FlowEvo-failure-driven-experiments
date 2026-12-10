"""Zero-network regressions. Print only status/counts and evidence paths."""
import json,sys,time,tempfile,hashlib,shutil
from pathlib import Path
from .teacher_decode import decode_candidates,OUTPUT_INSTRUCTION
from .receipt_import import ImportedProposal
from .baseline import h0_config
from .evolution import Evolution
from .offline_gate import OfflineGate
from .operator_schema import validate_candidate
from .state import Stage,atomic,digest
from .accounting import Accounts
from .launcher import check_authorization
from .mock_transport import seal_network
from .local_dispatch import configure
from .safety_runtime.network_transport import DEFAULT_POLICY

def main():
 out=Path(sys.argv[1]);config=json.loads((out/'Live_Config.json').read_text());seal_network();configure(out/'Contract_Test_Dispatch.jsonl');rows=[]
 def check(name,fn):
  try:fn();rows.append({'test':name,'status':'PASS'})
  except BaseException as exc:rows.append({'test':name,'status':'FAIL','error_type':type(exc).__name__})
 def rejected(fn):
  try:fn()
  except (ValueError,RuntimeError,PermissionError):return
  raise AssertionError('EXPECTED_REJECTION')
 h0=h0_config(config['image']);candidate={'schema_version':'v1.2','parent_harness_sha':'synthetic-parent','operators':[],'mechanism_claim':'synthetic','evidence_refs':[],'synthetic_tests':[],'rank':1};raw=json.dumps(candidate);package=json.dumps({'candidates':[candidate]})
 def good(text):
  cs,audit=decode_candidates(text);assert cs==[candidate] and audit['candidate_field_values_changed'] is False
 for name,text in [('plain_package',package),('fenced_package','```json\n'+package+'\n```'),('fenced_single','```json\n'+raw+'\n```'),('bare_fenced_single','```\n'+raw+'\n```'),('plain_single',raw),('crlf_fence','```json\r\n'+raw+'\r\n```')]:check(name,lambda t=text:good(t))
 for name,text in [('truncated_package',package[:-2]),('truncated_object',raw[:-2]),('missing_closing_fence','```json\n'+raw),('extra_prose','prose\n'+raw),('extra_suffix',raw+'\nprose'),('multiple_fences','```json\n'+raw+'\n```\n```json\n'+raw+'\n```'),('wrong_fence_language','```python\n'+raw+'\n```'),('invalid_escape','{"candidates":[{"rank":1,"x":"\\q"}]}'),('duplicate_keys','{"candidates":[],"candidates":[]}'),('nonfinite','{"candidates":[{"rank":1,"x":NaN}]}'),('extra_package_fields',json.dumps({'candidates':[candidate],'extra':1})),('missing_required_single_fields','{"rank":1}'),('top_level_array',json.dumps([candidate]))]:check(name,lambda t=text:rejected(lambda:decode_candidates(t)))
 def extra_unchanged():
  value=dict(candidate,unexpected='must not be deleted');cs,_=decode_candidates(json.dumps(value));assert cs==[value];rejected(lambda:validate_candidate(cs[0],'synthetic-parent',h0['topology']))
 check('extra_candidate_fields_preserved_then_original_schema_rejects',extra_unchanged)
 check('revision_still_at_most_one',lambda:rejected(lambda:decode_candidates(json.dumps({'candidates':[candidate,dict(candidate,rank=2)]}),revision=True)))
 imported=ImportedProposal(config['receipt_import_manifest'],h0)
 manifest=json.loads(Path(config['learn_manifest']).read_text());public={x['task_id']:x['public'] for x in json.loads(Path(config['public_learn_tasks']).read_text())};gate=OfflineGate(manifest,config['corpus_root'],public,config['image'],out/'import_contract_gate',config['synthetic_input'])
 with tempfile.TemporaryDirectory(dir=out) as tmp:
  tmp=Path(tmp)
  class NeverSend:
   def request(self,*args,**kwargs):raise AssertionError('NETWORK_CALLBACK_MUST_NOT_BE_CALLED')
  evolution=Evolution(NeverSend(),gate,None,[],h0,tmp/'evolution',imported=imported)
  def reuse():
   proposals=evolution.propose(1,h0);assert proposals==imported.candidates
   verdicts=evolution.evaluate_unique(h0,proposals,{digest(h0)},imported=True)
   assert len(verdicts)==1 and not verdicts[0]['offline_pass'] and verdicts[0]['error_code']=='DIRECT_REPAIRS'
   assert verdicts[0]['receipt_import_provenance']['candidate_field_values_changed'] is False
  check('real_paid_receipt_reused_without_transport_and_reaches_unchanged_gate2a',reuse)
  changed=dict(imported.candidates[0],rank=2)
  check('reused_candidate_mutation_rejected',lambda:rejected(lambda:imported.evaluate(gate,h0,changed)))
  m=json.loads(Path(config['receipt_import_manifest']).read_text())
  for name,field,value in [('source_hash_drift','source_hash',None),('wire_binding_drift','wire_sha256','0'*64),('acquisition_cost_drift','acquisition_cost_microusd',142427)]:
   altered=json.loads(json.dumps(m))
   if field=='source_hash':altered['source_files'][0]['sha256']='0'*64
   else:altered[field]=value
   path=tmp/(name+'.json');atomic(path,altered);check(name,lambda p=path:rejected(lambda:ImportedProposal(p,h0)))
  # Complete-response markers cannot be downgraded and then replayed.
  incomplete=tmp/'incomplete';incomplete.mkdir();source=Path(m['source_transport'])
  for n in ('Request_Identity.json','Response_Complete.json','response.complete.bin','response.sse.complete.bin'):shutil.copyfile(source/n,incomplete/n)
  receipt=json.loads((incomplete/'Response_Complete.json').read_text());receipt['delivery_complete']=False;atomic(incomplete/'Response_Complete.json',receipt);altered=json.loads(json.dumps(m));altered['source_transport']=str(incomplete)
  for item in altered['source_files']:
   old=Path(item['path'])
   if old.parent==source:item['path']=str(incomplete/old.name);item['sha256']=hashlib.sha256(Path(item['path']).read_bytes()).hexdigest()
  path=tmp/'incomplete_manifest.json';atomic(path,altered);check('incomplete_response_cannot_be_imported',lambda:rejected(lambda:ImportedProposal(path,h0)))
  packets=json.loads(Path(config['teacher_packets']).read_text())['packets']
  class Capture:
   called=False
   def request(self,role,e,q,body):
    self.called=True;assert body['messages'][0]['content'].endswith(OUTPUT_INSTRUCTION);assert body['stream'] is True and body['stream_options']=={'include_usage':True}
    contract=json.loads(body['messages'][1]['content'])['return_contract']['candidates'];assert contract==('array, at most one ranked candidate object' if q.endswith('_revision') else 'array, at most two ranked candidate objects')
    return {'content':json.dumps({'candidates':[candidate]})}
  capture=Capture();fresh=Evolution(capture,None,None,packets,h0,tmp/'fresh')
  def prompt():
   before=digest(packets);fresh.propose(2,h0);assert capture.called and digest(packets)==before
  check('later_teacher_prompt_requires_unfenced_candidates_array',prompt)
  check('revision_prompt_matches_existing_single_candidate_limit',lambda:fresh.propose(1,h0,revision=True,feedback={'machine_errors':[]}))
  now=int(time.time());authorization={'confirmed_sha':'a'*64,'ignition':'正式点火启动','absolute_deadline':now+43200};stage=Stage(tmp/'fresh_clock.json','a'*64,authorization,ignite=True,mock=True);accounts=Accounts(tmp/'fresh_ledgers',stage)
  def accounting():
   assert not accounts.requests('teacher') and not accounts.requests('actor') and accounts.occupied()==0
   for i in range(5):
    accounts.reserve('teacher','teacher',str(i),1,1,'b'*64,DEFAULT_POLICY);accounts.reconcile('teacher',str(i),{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2},'c'*64)
   rejected(lambda:accounts.reserve('teacher','teacher','sixth',1,1,'b'*64,DEFAULT_POLICY))
   rows_=json.loads((tmp/'fresh_ledgers/phase1_teacher_ledger.jsonl').read_text().splitlines()[0]);assert rows_['payload']['config']['max_cost_microusd']==2350000
   assert sum(r['usage_upper']['cost_upper_microusd'] for r in accounts.requests('teacher').values())==30
  check('new_teacher_cap_five_calls_and_import_cost_not_debited',accounting)
  auth=dict(authorization,teacher_cap_microusd=2350000,actor_cap_microusd=10000000,max_rounds=3,max_teacher_requests=5,reuse_round1_response=True)
  check('new_authorization_exact_caps',lambda:check_authorization(auth,'a'*64))
  check('old_teacher_cap_authorization_rejected',lambda:rejected(lambda:check_authorization(dict(auth,teacher_cap_microusd=2500000),'a'*64)))
  check('old_phase_state_and_ledgers_unchanged',lambda:ImportedProposal(config['receipt_import_manifest'],h0))
 atomic(out/'Continuation_Contract_Tests.json',{'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','tests':rows,'new_model_api':0,'teacher_retransmissions':0,'official_scoring':0})
 print(json.dumps({'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','tests':len(rows),'failed':[r['test'] for r in rows if r['status']!='PASS'],'evidence':str(out/'Continuation_Contract_Tests.json')}))
 if any(x['status']!='PASS' for x in rows):raise SystemExit(1)
if __name__=='__main__':main()
