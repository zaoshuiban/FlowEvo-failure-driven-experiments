"""Build independent public previews and freeze; never create live authorization."""
import json,hashlib,ast,sys
from pathlib import Path
from .state import atomic,digest,canonical
from .baseline import h0_config
from .teacher_contract import operator_schema,build_teacher_body
from .contract_rules import RULES,system_constraints,NEUTRALITY
from .accounting import TEACHER_CAP,TEACHER_CALLS,ACTOR_CAP

def main():
 out=Path(sys.argv[1]).resolve();mod=Path(__file__).parent;root=mod.parents[3];old=root/'runs/autoharness_evo_v12_phase0_20261208';config=json.loads((out/'Live_Config.json').read_text());h0=h0_config(config['image'])
 source=old/'Teacher_Request_Preview.json';base=json.loads(source.read_text());atomic(out/'Public_Packet_Base.json',base)
 packets=[];sampling=[]
 for i,p in enumerate(base['packets'],1):
  body=build_teacher_body(p,i,h0);before=json.loads(p['body']['messages'][1]['content']);after=json.loads(body['messages'][1]['content']);packets.append({'round':i,'body':body,'wire_sha':digest(body),'send_enabled':False,'input_bytes_upper':len(canonical(body).encode())+4096})
  sampling.append({'round':i,'source_examples':len(before.get('examples',[])),'retained_examples':len(after.get('examples',[])),'public_script_excerpts_shortened':sum(x.get('public_script_excerpt')!=y.get('public_script_excerpt') for x,y in zip(before.get('examples',[]),after.get('examples',[]))),'all_sample_metadata_instructions_labels_preserved':all({k:v for k,v in x.items() if k not in ('public_script_excerpt','script_truncated')}=={k:v for k,v in y.items() if k not in ('public_script_excerpt','script_truncated')} for x,y in zip(before.get('examples',[]),after.get('examples',[]))),'example_projection_sha256':[digest(x) for x in after.get('examples',[])],'wire_sha':digest(body),'parent_sha':digest(h0)})
 atomic(out/'Teacher_Request_Preview.json',{'version':'selftest-channel-fix-1','send_enabled':False,'current_chat_inherited':False,'packets':packets})
 atomic(out/'Operator_DSL.json',operator_schema(h0));atomic(out/'Operator_Contract_Rules.json',{k:{'offending_fields':v[0],'expected_constraint_explanation':v[1]} for k,v in sorted(RULES.items())});(out/'Teacher_System_Constraints.txt').write_text(system_constraints()+'\n');atomic(out/'H0_Freeze.json',h0)
 atomic(out/'Round_Sampling_Freeze.json',{'source_public_packet_sha256':hashlib.sha256(source.read_bytes()).hexdigest(),'rounds':sampling,'runtime_wire_rule':'Same deterministic builder; preserve all frozen samples, uniformly shorten only public script excerpts if needed; reject rather than exceed 100000-byte conservative input budget.'})
 interface={'version':'actor-tool-calls-v1','direct':{'tools':['bash(command)','finish(output_path)'],'tool_calls_per_response':[1,8],'finish_path':'/workspace/output.xlsx','bash_before_finish_snapshot':True},'compiled':{'tools':['bash(command)'],'tool_calls_per_response':[1,1],'command':'exact decoded tool argument, no extraction from prose'},'probe':{'tools':['bash(command)'],'tool_calls_per_response':[1,1],'read_only':True,'format_error_consumes_probe_opportunity':True},'delivery_failure':{'codes':['INVALID_JSON','CALL_SHAPE'],'event':'DELIVERY_FORMAT_ERROR','precondition':'complete accepted HTTP 200 response with supplier usage settled','feedback':'bounded static contract feedback; no raw invalid message','retry':'within existing stage, repair, request, time, token and monetary limits','exhaustion':'EXECUTION_FAILURE / NOT_SCORED; close known settled envelope; continue fixed Pilot queue'},'unchanged_limits':{'requests':32,'input_tokens':200000,'output_tokens':32000,'wall_seconds':1800,'send_window_seconds':640},'NO_OUTPUT':'unchanged finite repair/fallback mechanism; no duplicate detection, forced probe, or automatic output writing','safety':'SEND_UNKNOWN, unknown usage, and isolation faults retain unresolved holds and stop batch; no transport downgrade'}
 atomic(out/'Actor_Interface_Contract.json',interface)
 protocol={'version':'AutoHarness-Evo-v1.2-selftest-channel-fix-1','mode':'READY_FOR_REVIEW_AWAIT_NEW_AUTHORIZATION','actual_model_api':0,'teacher_api':0,'actor_api':0,'official_scoring':0,'neutrality':NEUTRALITY,'engineering_changes':['separate synthetic selftest machine receipt from stdout/stderr','persist bounded selftest execution receipts','project typed synthetic failures into revision and cross-round feedback','align Teacher selftest contract with debug print support'],'unchanged':'operator space, tiered promotion, NO_OUTPUT finite repair policy, neutral Actor behavior, formal Guard stdout contract and scoring isolation','promotion':{'delta_ge_2':'5*r >= 4*p0','delta_eq_1':'10*r >= 9*p0','delta_eq_0':'10*r >= 9*p0 and 100*c1 <= 85*c0'},'prior_paid_teacher_calls':8,'prior_teacher_settled_microusd':649598,'prior_actor_settled_microusd':535835,'new_teacher_cap_microusd_proposal':TEACHER_CAP,'new_teacher_max_calls_proposal':TEACHER_CALLS,'new_independent_run_requires_explicit_approval':True,'actor_cap_microusd_proposal':ACTOR_CAP,'old_active_unused_envelope_microusd_held':98196,'phase_hours':12,'absolute_deadline':'REQUIRES_NEW_AUTHORIZATION','max_rounds':3,'max_pilot_episodes':144,'batch_admission_microusd':4723200,'batch_admission_seconds':30720,'guard_memory_mib':384,'guard_seconds':30,'fallback_repair_priority_unchanged':True,'neutral_H0_behavior_unchanged':True,'execution_binding_recomputed_for_new_closure':True,'old_runs_and_clocks_immutable':True,'new_live_authorization_issued':False,'new_live_clock_created':False,'phase2_authorized':False,'future_content_authorized':False}
 atomic(out/'Protocol.json',protocol)
 files=list(mod.glob('*.py'))+list((mod/'safety_runtime').glob('*.py'))+[out/n for n in ('Protocol.json','Actor_Interface_Contract.json','Live_Config.json','Trusted_Scorer_Config.json','Operator_DSL.json','Operator_Contract_Rules.json','Teacher_System_Constraints.txt','Teacher_Request_Preview.json','Public_Packet_Base.json','Round_Sampling_Freeze.json','H0_Freeze.json','Budget_Proposal.json','Selftest_Channel_Contract.json')]
 trusted=json.loads((out/'Trusted_Scorer_Config.json').read_text());official=Path(trusted['official_scorer']);files.append(official)
 for key in ('pilot_queue','learn_manifest','public_learn_tasks','pilot_public_catalog'):files.append(Path(config[key]))
 # The separate read-guard fixture uses this exact source; digest it without modifying it.
 files.append(root/'FlowEvo/src/failure_evo/autoharness_evo_v12/public_read_guard.py')
 items=[]
 for p in sorted(set(files)):
  raw=p.read_bytes()
  if p.suffix=='.py' and p!=official:ast.parse(raw)
  items.append({'path':str(p.resolve()),'sha256':hashlib.sha256(raw).hexdigest()})
 manifest={'version':'phase1-freeze-v1','config_sha':digest(config),'files':items};manifest['freeze_sha']=digest(manifest);atomic(out/'Phase1_Execution_Freeze.json',manifest)
 print(json.dumps({'status':'FROZEN_FOR_REVIEW_ONLY','freeze_sha':manifest['freeze_sha'],'files':len(items),'preview_input_bytes_upper':[p['input_bytes_upper'] for p in packets],'retained_examples':[s['retained_examples'] for s in sampling]}))
if __name__=='__main__':main()
