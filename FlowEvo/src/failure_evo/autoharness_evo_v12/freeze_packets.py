import json,hashlib
from pathlib import Path
from bind_corpus import Boundary,ROOT,OUT,save
from trace_projection import request,response
b=Boundary();manifest=json.loads((OUT/'Learn96_Public_Corpus_Manifest.json').read_text());tasks={x['task_id']:x for x in json.loads((OUT/'Projected_Public_Tasks.json').read_text())};traces={};field_sources=[]
for row in manifest['records']:
 tid=row['task_id'];root=ROOT/'runs/spreadsheet_learn96_v22_20261202/learn_result'/tid/'episode';records=[]
 for i in range(32):
  for kind,parser in [('request',request),('response',response)]:
   p=root/(kind+'_'+str(i)+'.json')
   if not p.exists():continue
   try:
    projection,receipt=b.consume(p,'public_'+kind,tid,parser);records.append({'kind':kind,'index':i,'projection':projection,'source_sha':receipt['raw_file_sha256'],'projected_sha':receipt['projected_sha256']})
   except Exception:records.append({'kind':kind,'index':i,'status':'PROJECTION_REJECTED'})
 traces[tid]=records
 if tid in tasks and tasks[tid]['public'].get('instruction'):
  field_sources.append({'task_id':tid,'field':'public_instruction','source':tasks[tid]['source']['path'],'raw_sha':tasks[tid]['source']['raw_file_sha256'],'pointer':'/messages/user/content/instruction (strict recursive JSON decode)','transform':'positive instruction extraction; all private siblings discarded'})
 b.flush()
save('Projected_Public_Traces.json',traces);save('Public_Field_Provenance.json',{'fields':field_sources,'private_target_region_used':False,'public_input_roles_source':'writer-verified readonly /input mount receipt; image binding','output_contract_source':'common neutral output.xlsx protocol'})
# Freeze IDs first, then truncate message content. Same deterministic order in all rounds with rotation.
passed=sorted([r for r in manifest['records'] if r['official_outcome']=='PASS' and r['guard_eligible']],key=lambda r:(r['source_group_id'],r['task_id']))
failed=sorted([r for r in manifest['records'] if r['official_outcome']=='FAIL' and r['guard_eligible']],key=lambda r:(r['source_group_id'],r['task_id']))
rounds=[];packets=[]
for round_id in range(1,4):
 chosen=[]
 for pool,maximum in ((failed,12),(passed,4)):
  rotated=pool[(round_id-1)*5%len(pool):]+pool[:(round_id-1)*5%len(pool)];seen=set()
  for r in rotated:
   if r['source_group_id'] in seen:continue
   seen.add(r['source_group_id']);chosen.append(r)
   if len(seen)==maximum:break
 rounds.append({'round':round_id,'task_ids':[r['task_id'] for r in chosen],'source_groups':[r['source_group_id'] for r in chosen]})
 examples=[]
 for index,r in enumerate(chosen):
  tid=r['task_id'];public=tasks.get(tid,{}).get('public',{});scripts=[s for rec in traces[tid] for s in rec.get('projection',{}).get('public_scripts',[])]
  txt='\n\n'.join(scripts);raw=txt.encode();bounded=raw[:8192]+(b'\n[TRUNCATED]\n'+raw[-8192:] if len(raw)>16384 else raw[8192:])
  examples.append({'evidence_ref':f'learn_public_{round_id}_{index+1}','public_instruction':public.get('instruction',''),'public_input_roles':['input.xlsx'],'public_output_contract':{'output_file':'output.xlsx'},'historical_outcome':r['official_outcome'],'public_script_excerpt':bounded.decode('utf-8','ignore'),'script_truncated':len(raw)>16384,'terminal_artifact_readable':r.get('artifact_readable',False)})
 system='Propose at most two patches in the supplied frozen typed operator DSL. Use only public training evidence. Do not modify budgets, isolation, scoring or read permissions. Return original complete code, evidence references and two synthetic tests. Do not branch on task identity or historical labels. Teacher has no tools or filesystem access.'
 schema=json.loads((OUT/'Operator_DSL.schema.json').read_text())
 body={'model':'deepseek-v4-pro','thinking':{'type':'enabled'},'reasoning_effort':'high','stream':True,'stream_options':{'include_usage':True},'max_tokens':32768,'messages':[{'role':'system','content':system},{'role':'user','content':json.dumps({'operator_schema':schema,'examples':examples,'current_harness':{'mode':'direct','guards':[],'enable_fallback':False},'budget':{'requests':32,'input_tokens':200000,'output_tokens':32000,'episode_seconds':1800}},ensure_ascii=False,sort_keys=True)}]}
 wire=json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
 # Fixed deterministic truncation/removal, independent of any Teacher response.
 while len(wire)+4096>100000 and examples:
  examples.pop();payload=json.loads(body['messages'][1]['content']);payload['examples']=examples;body['messages'][1]['content']=json.dumps(payload,ensure_ascii=False,sort_keys=True);wire=json.dumps(body,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
 packets.append({'round':round_id,'body':body,'wire_sha256':hashlib.sha256(wire).hexdigest(),'input_byte_upper_plus_reserve':len(wire)+4096,'retained_examples':len(examples),'send_enabled':False})
save('Round_Sampling_Freeze.json',{'rounds':rounds,'policy':'lexicographic source_group/task ordering, rotate by five each round, deduplicate groups, first 12 formal FAIL and 4 PASS; fixed sample before deterministic length trimming','no_finish_diagnostics_excluded_from_formal_fail_pool':True,'repeated_records_across_rounds':True,'seed':20261208})
save('Teacher_Request_Preview.json',{'status':'FROZEN_PUBLIC_NON_SENDING_PREVIEW','packets':packets,'teacher_requests':0,'phase_note':'Round 2/3 preview uses H0 placeholder for future champion; actual phase1 messages must be refrozen with then-current champion before sending; samples fixed now'})
print(json.dumps({'trace_task_count':len(traces),'public_instruction_count':len(field_sources),'frozen_rounds':len(rounds),'packet_count':len(packets)}))
