"""Read-only, SHA-bound reuse of one paid and completely settled Teacher receipt."""
import json,hashlib
from pathlib import Path
from .state import digest
from .projection import decode
from .teacher_decode import decode_candidates
from .offline_gate import effective
from .safety_runtime.teacher_sse_transport_v2 import receipt_at
from .safety_runtime.spreadsheet_budget_v2 import UsageUpperBudget
from .safety_runtime.contracts import fingerprint

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()

class ImportedProposal:
 def __init__(self,manifest_path,current_h0):
  self.manifest=json.loads(Path(manifest_path).read_text());m=self.manifest
  if m['version']!='settled-teacher-reuse-v1':raise ValueError('REUSE_MANIFEST_VERSION')
  for item in m['source_files']:
   if sha(item['path'])!=item['sha256']:raise ValueError('REUSE_SOURCE_DRIFT')
  for item in m['unchanged_execution_modules']:
   if sha(item['old_path'])!=item['sha256'] or sha(item['new_path'])!=item['sha256']:raise ValueError('REUSE_EXECUTION_BEHAVIOR_DRIFT')
  self.source_h0=m['source_h0'];self.current_h0=current_h0
  if any(self.source_h0[k]!=current_h0[k] for k in ('topology','guards','handoff')):raise ValueError('REUSE_PARENT_BEHAVIOR_MISMATCH')
  if effective(self.source_h0)!=m['source_parent_harness_sha']:raise ValueError('REUSE_PARENT_IDENTITY')
  log=json.loads(Path(m['source_evolution_log']).read_text())
  if len(log)!=1 or log[0]['champion_before']!=effective(self.source_h0) or log[0].get('revision_calls')!=0:raise ValueError('REUSE_SOURCE_ROUND_STATE')
  stage=json.loads(Path(m['source_phase_state']).read_text())
  if stage['mock'] or stage['stopped']!='ProjectionError' or stage['episodes']:raise ValueError('REUSE_SOURCE_NOT_CLOSED_INITIAL_PROPOSAL')
  rows=[json.loads(x) for x in Path(m['source_teacher_ledger']).read_text().splitlines()];previous='0'*64
  for row in rows:
   if row['previous_hash']!=previous or fingerprint({k:v for k,v in row.items() if k!='record_hash'})!=row['record_hash']:raise ValueError('REUSE_LEDGER_HASH_CHAIN')
   previous=row['record_hash']
  requests,_=UsageUpperBudget._state(rows);request=requests.get(m['request_id'])
  if len(requests)!=1 or not request or request['status']!='settled':raise ValueError('REUSE_REQUIRES_SETTLED_SINGLE_REQUEST')
  recovered=receipt_at(Path(m['source_transport']),m['request_id'],m['wire_sha256'])
  if not recovered:raise ValueError('REUSE_COMPLETE_RECEIPT_REQUIRED')
  receipt,raw=recovered
  if receipt['body_sha256']!=m['source_response_sha256']:raise ValueError('REUSE_RESPONSE_IDENTITY')
  if receipt['http_status']!=200 or not receipt['delivery_complete'] or not receipt['done_received'] or not receipt['usage_received']:raise ValueError('REUSE_TRUNCATED_OR_INCOMPLETE')
  settled=request['usage_upper'];self.acquisition_cost=settled['cost_upper_microusd']
  if settled['response_sha256']!=receipt['body_sha256'] or self.acquisition_cost!=m['acquisition_cost_microusd']:raise ValueError('REUSE_COST_OR_RESPONSE_BINDING')
  response=decode(raw);usage=response['usage'];choice=response['choices'][0]
  if response.get('model') not in ('deepseek-v4-pro','DeepSeek-V4-Pro-0813') or choice['finish_reason']!='stop':raise ValueError('REUSE_MODEL_OR_FINISH')
  if usage['prompt_tokens']!=settled['input_tokens'] or usage['completion_tokens']!=settled['output_tokens']:raise ValueError('REUSE_USAGE_BINDING')
  self.candidates,self.decode_audit=decode_candidates(choice['message'].get('content',''))
  self.receipt={'source_request_id':m['request_id'],'source_response_sha256':receipt['body_sha256'],'source_parent_harness_sha':effective(self.source_h0),'continuation_parent_harness_sha':effective(current_h0),'candidate_package_sha256':digest({'candidates':self.candidates}),'acquisition_cost_microusd':self.acquisition_cost,'charged_to_new_ledger':False,'new_model_request':False,'candidate_field_values_changed':False,'execution_behavior_verified_unchanged':True}
 def proposals(self):return json.loads(json.dumps(self.candidates))
 def evaluate(self,gate,parent,candidate):
  if effective(parent)!=effective(self.current_h0):raise ValueError('REUSE_ONLY_FOR_INITIAL_H0_ROUND')
  if digest(candidate) not in {digest(c) for c in self.candidates}:raise ValueError('REUSE_CANDIDATE_MUTATION')
  # Validate the original unmodified parent field against its actual historical parent.
  result=gate.evaluate(self.source_h0,candidate)
  result['receipt_import_provenance']=dict(self.receipt)
  if result['offline_pass']:
   # Only host execution provenance changes; all Teacher fields and operator values stay intact.
   harness=json.loads(json.dumps(result['harness']));harness['execution_binding']=parent['execution_binding']
   result['harness']=harness;result['effective_config_sha']=effective(harness)
  return result
