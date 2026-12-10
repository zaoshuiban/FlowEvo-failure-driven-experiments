"""Socket-blocked schema/runtime parity; no real candidate code is executed."""
import copy,json,sys,tempfile,hashlib,itertools,time
from pathlib import Path
from jsonschema import Draft202012Validator
from .baseline import h0_config
from .teacher_contract import operator_schema,build_teacher_body,summarize_rejections,SUMMARY_KEYS
from .contract_rules import RULES,system_constraints,ContractViolation
from .offline_gate import apply,OfflineGate,effective
from .evolution import Evolution
from .state import Stage,atomic,digest
from .accounting import Accounts
from .mock_transport import seal_network
from .teacher_decode import decode_candidates
from .run_summary import terminal_summary
ROOT=Path(__file__).resolve().parents[4]
GUARD="def check_artifact(a,b,c):\n return {'status':'PASS','code':'SYNTHETIC_ONLY','feedback':'','evidence':[],'coverage':{}}"
def guard(id='g',operation='add'):return {'type':'GuardOperator','operation':operation,'guard_id':id,'source':GUARD}
def handoff():return {'type':'HandoffOperator','events':['GUARD_REJECT'],'feedback_max_bytes':2048,'include_script':False,'script_max_bytes':0,'include_guard_feedback':True,'include_artifact_metadata':False,'total_handoff_max_bytes':24576}
def candidate(parent,ops):return {'schema_version':'v1.2','parent_harness_sha':effective(parent),'operators':ops,'mechanism_claim':'Synthetic legality fixture only','evidence_refs':[],'synthetic_tests':[{'python':'assert True'},{'python':'assert True'}],'rank':1}
def main():
 out=Path(sys.argv[1]);config=json.loads((out/'Live_Config.json').read_text());seal_network();h0=h0_config(config['image']);rows=[];matrix=[]
 def check(name,fn):
  try:fn();rows.append({'name':name,'status':'PASS'})
  except BaseException as e:rows.append({'name':name,'status':'FAIL','error_type':type(e).__name__})
 def parity(name,parent,c,expected,rule=None):
  schema=operator_schema(parent);Draft202012Validator.check_schema(schema);schema_ok=Draft202012Validator(schema).is_valid(c)
  try:apply(parent,c);runtime_ok=True;d=None
  except ContractViolation as e:runtime_ok=False;d=e.diagnostic
  assert schema_ok==runtime_ok==expected
  if rule:
   assert d['rule_id']==rule and set(d)=={'rule_id','offending_fields','expected_constraint_explanation'} and d['offending_fields'] and d['expected_constraint_explanation']
   assert rule in system_constraints() and RULES[rule][1] in system_constraints()
  matrix.append({'case':name,'schema_valid':schema_ok,'runtime_valid':runtime_ok,'expected_valid':expected,'diagnostic':d})
 def case(name,parent,ops,expected,rule=None):check(name,lambda:parity(name,parent,candidate(parent,ops),expected,rule))
 topo=lambda **kw:dict(h0['topology'],**kw)
 case('legal_direct_guard_only',h0,[guard()],True)
 case('legal_compiled_without_fallback',h0,[topo(mode='compiled',max_script_turns=3,max_repairs=2)],True)
 combo=topo(mode='compiled',max_script_turns=3,max_repairs=2,enable_fallback=True,fallback_mode='direct',max_fallback_turns=1,fallback_on=['GUARD_REJECT'])
 case('legal_compiled_heterogeneous_fallback_handoff',h0,[combo,handoff()],True)
 opposite=topo(max_script_turns=3,enable_fallback=True,fallback_mode='compiled',max_fallback_turns=1,fallback_on=['NO_OUTPUT'])
 case('legal_direct_heterogeneous_fallback_handoff',h0,[opposite,handoff()],True)
 case('direct_repairs',h0,[topo(max_repairs=1)],False,'DIRECT_REPAIRS')
 case('compiled_repairs_exceeds_script_limit',h0,[topo(mode='compiled',max_script_turns=3,max_repairs=3)],False,'REPAIRS')
 case('fallback_same_mode',h0,[dict(combo,fallback_mode='compiled')],False,'FALLBACK')
 case('fallback_empty_events_explicit_new_requirement',h0,[dict(combo,fallback_on=[])],False,'FALLBACK')
 case('fallback_zero_turns',h0,[dict(combo,max_fallback_turns=0)],False,'FALLBACK')
 case('inactive_fields_not_cleared',h0,[dict(combo,enable_fallback=False)],False,'INACTIVE_FIELDS')
 case('handoff_without_receiver',h0,[handoff()],False,'HANDOFF_SCHEMA_OR_NO_RECEIVER')
 inherited=copy.deepcopy(h0);inherited['topology']=combo
 case('inherited_receiver_allows_handoff_only',inherited,[handoff()],True)
 inherited_h=copy.deepcopy(inherited);inherited_h['handoff']=handoff()
 case('disabling_receiver_with_inherited_handoff',inherited_h,[topo(mode='compiled',max_script_turns=3)],False,'HANDOFF_SCHEMA_OR_NO_RECEIVER')
 case('handoff_inactive_script_bytes',inherited,[dict(handoff(),script_max_bytes=1)],False,'INACTIVE_SCRIPT')
 case('turn_sum_exceeds_32',h0,[dict(combo,max_script_turns=31,max_repairs=0,max_probe_turns=1,max_fallback_turns=1)],False,'SHARED_BUDGET')
 case('two_guard_operations_rejected',h0,[guard('a'),guard('b')],False,'DUPLICATE_OPERATOR_TYPE')
 case('three_operations_rejected',h0,[combo,handoff(),guard()],False,'OPERATOR_COUNT')
 full=copy.deepcopy(h0);full['guards']=[{'guard_id':str(i),'source':GUARD} for i in range(3)]
 case('fourth_active_guard_rejected',full,[guard()],False,'ACTIVE_GUARD_LIMIT')
 case('replace_existing_third_guard_allowed',full,[dict(guard('2','replace'),source=GUARD+'\n# synthetic changed source')],True)
 case('identical_guard_replace_no_effect',full,[guard('2','replace')],False,'NO_EFFECTIVE_CHANGE')
 case('identical_topology_no_effect',h0,[dict(h0['topology'])],False,'NO_EFFECTIVE_CHANGE')
 case('replace_missing_guard_rejected',full,[guard('missing','replace')],False,'REPLACE_GUARD_MISSING')
 case('add_existing_guard_rejected',full,[guard('2')],False,'ADD_GUARD_DUPLICATE')
 # Different modes and both fallback states receive symmetric validity tests.
 def combinations():
  n=0
  for mode,probe,scripts,repairs,enabled in itertools.product(('direct','compiled'),(0,1),(1,2,16,31,32),(0,1,2),(False,True)):
   t=topo(mode=mode,max_probe_turns=probe,max_script_turns=scripts,max_repairs=repairs,enable_fallback=enabled,fallback_mode=('compiled' if mode=='direct' else 'direct') if enabled else None,max_fallback_turns=1 if enabled else 0,fallback_on=['NO_OUTPUT'] if enabled else [])
   c=candidate(h0,[t,guard()]);schema=Draft202012Validator(operator_schema(h0));s=schema.is_valid(c)
   try:apply(h0,c);r=True
   except ContractViolation:r=False
   expected=(mode!='direct' or repairs==0) and (mode!='compiled' or repairs<=scripts-1) and probe+scripts+(1 if enabled else 0)<=32
   assert s==r==expected;n+=1
  atomic(out/'Cross_Field_Combination_Matrix.json',{'status':'PASS','combinations':n,'modes_symmetric':True})
 check('cross_field_combination_matrix',combinations)
 def real_rejections():
  old=ROOT/'runs/autoharness_evo_v12_phase1_continuation_prepare_20261209';source=json.loads((old/'Receipt_Import_Manifest.json').read_text());pack=json.loads((old/'Recovered_Candidates.json').read_text());audit=json.loads((old/'Real_Receipt_Recovery_Test.json').read_text())
  assert digest(pack)==audit['decoder_audit']['normalized_package_sha256']
  parity('real_original_direct_repairs',source['source_h0'],pack['candidates'][0],False,'DIRECT_REPAIRS')
  live=ROOT/'runs/autoharness_evo_v12_phase1_continuation_live_20261209'
  for q,code in [('teacher_r1_revision','FALLBACK'),('teacher_r2_initial','FALLBACK'),('teacher_r2_revision','HANDOFF_SCHEMA_OR_NO_RECEIVER')]:
   wire=json.loads((live/'evolution'/f'{q}_wire.json').read_text());parent=json.loads(wire['body']['messages'][1]['content'])['current_harness'];cs=json.loads((live/'evolution'/f'{q}_decoded.json').read_text())['candidates']
   for c in cs:parity('real_'+q+'_rank_'+str(c['rank']),parent,c,False,code)
 check('five_real_rejections_offline_no_candidate_execution',real_rejections)
 # Capture actual builder messages through the real evolution loop; every response is invalid.
 def cross_round():
  from .local_dispatch import configure
  configure(out/'Contract_Local_Dispatch.jsonl')
  packets=json.loads((ROOT/'runs/autoharness_evo_v12_phase0_20261208/Teacher_Request_Preview.json').read_text())['packets']
  manifest=json.loads(Path(config['learn_manifest']).read_text());public={r['task_id']:r['public'] for r in json.loads(Path(config['public_learn_tasks']).read_text())};gate=OfflineGate(manifest,config['corpus_root'],public,config['image'],out/'cross_round_gate',config['synthetic_input'])
  folder=Path(tempfile.mkdtemp(prefix='cross_round_mock_',dir=out));auth={'confirmed_sha':'c'*64,'ignition':'正式点火启动','absolute_deadline':time.time()+43200};stage=Stage(folder/'phase.json','c'*64,auth,ignite=True,mock=True);accounts=Accounts(folder/'ledgers',stage)
  captured={}
  class Capture:
   def __init__(self):self.accounts=accounts
   def request(self,role,e,q,body):
    captured[q]=copy.deepcopy(body);parent=json.loads(body['messages'][1]['content'])['current_harness'];bad=dict(parent['topology'],max_script_turns=3,max_repairs=1);return {'content':json.dumps({'candidates':[candidate(parent,[bad])]})}
  class NeverPilot:
   def run(self,*args):raise AssertionError('NO_ELIGIBLE_PILOT')
  result=Evolution(Capture(),gate,NeverPilot(),packets,h0,folder/'evolution').run();assert result['stop_reason']=='TWO_ROUNDS_NO_PROMOTION'
  body=captured['teacher_r2_initial'];content=json.loads(body['messages'][1]['content']);history=content['previous_gate2a_rejections'];assert history and all(set(x)==SUMMARY_KEYS and x['round']==1 and x['parent_sha']==effective(h0) and x['rule_id']=='DIRECT_REPAIRS' for x in history)
  assert 'previous_pilot_aggregate' not in content
  for q in ('teacher_r1_revision','teacher_r2_revision'):
   feedback=json.loads(captured[q]['messages'][1]['content'])['offline_feedback'];assert feedback['machine_errors'] and all(set(x)==SUMMARY_KEYS for x in feedback['machine_errors'])
  atomic(out/'Round2_Rejection_Request_Preview.json',{'scope':'synthetic prior rejections, real projected Learn packet, never sent','send_enabled':False,'body':body,'wire_sha':digest(body)})
  assert result['model_api']==result['teacher_api']==result['actor_api']==0 and result['freeze_sha']=='c'*64
 check('round2_initial_carries_only_actual_previous_rejections',cross_round)
 def summary_old():
  live=ROOT/'runs/autoharness_evo_v12_phase1_continuation_live_20261209';state=json.loads((live/'Phase1_Deadline.json').read_text());h=json.loads((live/'evolution/H_auto.json').read_text());r=terminal_summary(h,live,state['freeze_sha']);assert r['freeze_sha']==state['freeze_sha'] and r['teacher_api']==3 and r['actor_api']==0 and r['model_api']==3
  atomic(out/'Historical_CLI_Summary_Reconstruction.json',{'new_requests_sent':0,'read_only_reconstructed_summary':r})
 check('real_closed_run_summary_sha_and_three_requests',summary_old)
 def strict_decode():
  c=candidate(h0,[guard()]);raw=json.dumps(c)
  for text in (raw,'```json\n'+raw+'\n```',json.dumps({'candidates':[c]}),'```\n'+json.dumps({'candidates':[c]})+'\n```'):
   assert decode_candidates(text)[0]==[c]
  for text in (raw[:-2],'```json\n'+raw,'{"candidates":[],"candidates":[]}',raw+' prose'):
   try:decode_candidates(text)
   except ValueError:pass
   else:raise AssertionError('INVALID_ACCEPTED')
 check('lossless_decoder_and_truncation_rejection',strict_decode)
 def summary_injection():
  fake={'offline_pass':False,'rank':1,'diagnostic':{'rule_id':'FALLBACK','offending_fields':['answer_position','operators[0].mode','source_group_id'],'expected_constraint_explanation':'secret-value'}}
  r=summarize_rejections(1,'f'*64,[fake])[0];assert r['offending_fields']==['operators[0].mode'] and 'secret-value' not in json.dumps(r) and set(r)==SUMMARY_KEYS
 check('rejection_projection_drops_untrusted_fields_and_values',summary_injection)
 def packet_fidelity():
  from .teacher_contract import BASE_SYSTEM
  packets=json.loads((ROOT/'runs/autoharness_evo_v12_phase0_20261208/Teacher_Request_Preview.json').read_text())['packets']
  for i,p in enumerate(packets,1):
   b=build_teacher_body(p,i,h0);before=json.loads(p['body']['messages'][1]['content'])['examples'];after=json.loads(b['messages'][1]['content'])['examples']
   assert len(before)==len(after)==16 and b['messages'][0]['content'].startswith(BASE_SYSTEM)
   for x,y in zip(before,after):assert {k:v for k,v in x.items() if k not in ('public_script_excerpt','script_truncated')}=={k:v for k,v in y.items() if k not in ('public_script_excerpt','script_truncated')}
   assert 'Teacher has no tools or filesystem access.' in b['messages'][0]['content'] and 'Do not branch on task identity or historical labels.' in b['messages'][0]['content']
   from .state import canonical
   assert len(canonical(b).encode())+4096<=100000
 check('all_frozen_samples_instructions_labels_preserved_with_uniform_excerpt_cap',packet_fidelity)

 atomic(out/'Contract_Alignment_Tests.json',{'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','tests':rows,'cases':matrix,'actual_model_api':0,'official_scoring':0})
 print(json.dumps({'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','tests':len(rows),'failed':[x['name'] for x in rows if x['status']!='PASS'],'evidence':str(out/'Contract_Alignment_Tests.json')}))
 if any(x['status']!='PASS' for x in rows):raise SystemExit(1)
if __name__=='__main__':main()
