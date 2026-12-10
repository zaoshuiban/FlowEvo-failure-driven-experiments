"""Generate parent-bound JSON Schema and independent unsent Teacher messages."""
import copy,json
from .state import canonical,digest
from .contract_rules import RULES,NEUTRALITY,system_constraints,diagnostic,project_selftest_error,SELFTEST_ERROR_KEYS
from .teacher_decode import OUTPUT_INSTRUCTION
EVENTS=['WORKLOAD_ERROR','NO_OUTPUT','GUARD_REJECT','STAGE_EXHAUSTED']
TYPES=['TopologyOperator','GuardOperator','HandoffOperator']
BASE_SYSTEM='Propose at most two patches in the supplied frozen typed operator DSL. Use only public training evidence. Do not modify budgets, isolation, scoring or read permissions. Return original complete code, evidence references and two synthetic tests. Do not branch on task identity or historical labels. Teacher has no tools or filesystem access.'
SUMMARY_KEYS={'round','rank','rule_id','offending_fields','expected_constraint_explanation','parent_sha'}
def obj(properties):return {'type':'object','properties':properties,'required':list(properties),'additionalProperties':False}
def prop(**values):return {'properties':{k:{'const':v} for k,v in values.items()},'required':list(values)}
def typed(t):return prop(type=t)
def contains(test):return {'contains':test,'minContains':1}
def operator_schema(parent):
 from .offline_gate import effective
 integer=lambda low,high:{'type':'integer','minimum':low,'maximum':high}
 topology=obj({'type':{'const':'TopologyOperator'},'mode':{'enum':['direct','compiled']},'max_probe_turns':integer(0,1),'max_script_turns':integer(1,32),'max_repairs':integer(0,32),'enable_fallback':{'type':'boolean'},'fallback_mode':{'enum':[None,'direct','compiled']},'max_fallback_turns':integer(0,32),'reset_workspace_on_fallback':{'type':'boolean'},'fallback_on':{'type':'array','items':{'enum':EVENTS}}})
 topology['allOf']=[
  {'if':prop(mode='direct'),'then':prop(max_repairs=0)},
  {'if':prop(mode='compiled'),'then':{'anyOf':[{'properties':{'max_script_turns':{'const':n},'max_repairs':{'maximum':n-1}}} for n in range(1,33)]}},
  {'if':prop(enable_fallback=True),'then':{'allOf':[{'properties':{'max_fallback_turns':{'minimum':1},'fallback_on':{'minItems':1}}},{'if':prop(mode='direct'),'then':prop(fallback_mode='compiled'),'else':prop(fallback_mode='direct')}]},'else':prop(fallback_mode=None,max_fallback_turns=0,reset_workspace_on_fallback=False,fallback_on=[])},
 ]
 for probe in (0,1):
  topology['allOf'].append({'if':prop(max_probe_turns=probe),'then':{'anyOf':[{'properties':{'max_script_turns':{'const':n},'max_fallback_turns':{'maximum':32-probe-n}}} for n in range(1,33)]}})
 guards=parent.get('guards',[]);ids=[g['guard_id'] for g in guards]
 guard=obj({'type':{'const':'GuardOperator'},'operation':{'enum':['add','replace']},'guard_id':{'type':'string'},'source':{'type':'string','description':RULES['GUARD_SOURCE_SIZE'][1]+' '+RULES['GUARD_INTERFACE'][1]}})
 guard['allOf']=[{'if':prop(operation='replace'),'then':{'properties':{'guard_id':{'enum':ids}}} if ids else False},{'if':prop(operation='add'),'then':False if len(guards)>=3 else ({'properties':{'guard_id':{'not':{'enum':ids}}}} if ids else True)}]
 handoff=obj({'type':{'const':'HandoffOperator'},'events':{'type':'array','items':{'enum':EVENTS}},'feedback_max_bytes':integer(0,6144),'include_script':{'type':'boolean'},'script_max_bytes':integer(0,16384),'include_guard_feedback':{'type':'boolean'},'include_artifact_metadata':{'type':'boolean'},'total_handoff_max_bytes':integer(0,24576)})
 handoff['allOf']=[{'if':prop(include_script=False),'then':prop(script_max_bytes=0)}]
 operators={'type':'array','minItems':1,'maxItems':2,'items':{'oneOf':[topology,guard,handoff]},'allOf':[{'contains':typed(t),'minContains':0,'maxContains':1} for t in TYPES]}
 # A replacement topology overrides the parent. No new topology means inheritance.
 receiver={'if':contains(typed('TopologyOperator')),'then':contains(prop(type='TopologyOperator',enable_fallback=True)),'else':bool(parent['topology']['enable_fallback'])}
 if parent.get('handoff'):operators['allOf'].append(receiver)
 else:operators['allOf'].append({'if':contains(typed('HandoffOperator')),'then':receiver})
 unchanged_replacements=[{'const':{'type':'GuardOperator','operation':'replace','guard_id':g['guard_id'],'source':g['source']}} for g in guards]
 changed_guard={'allOf':[typed('GuardOperator'),{'not':{'anyOf':unchanged_replacements}}]} if unchanged_replacements else typed('GuardOperator')
 operators['allOf'].append(contains({'anyOf':[{'allOf':[typed('TopologyOperator'),{'not':{'const':parent['topology']}}]},{'allOf':[typed('HandoffOperator'),{'not':{'const':parent.get('handoff')}}]},changed_guard]}))
 schema=obj({'schema_version':{'const':'v1.2'},'parent_harness_sha':{'const':effective(parent)},'operators':operators,'mechanism_claim':{'type':'string'},'evidence_refs':{'type':'array','items':{'type':'string'}},'synthetic_tests':{'type':'array','minItems':2,'maxItems':2,'items':{'type':'object','required':['python'],'properties':{'python':{'type':'string','description':RULES['SELFTEST_FAILED'][1]}}}},'rank':{'type':'integer','enum':[1,2]}})
 schema.update({'$schema':'https://json-schema.org/draft/2020-12/schema','title':'Parent-bound neutral operator legality','description':NEUTRALITY,'x-runtime-legality':{k:v[1] for k,v in sorted(RULES.items())},'x-parent-state':{'parent_sha':effective(parent),'fallback_enabled':parent['topology']['enable_fallback'],'active_guard_count':len(guards),'inherited_handoff_present':bool(parent.get('handoff'))}})
 return schema

def summarize_rejections(round_id,parent_sha,results):
 out=[]
 for r in results:
  if r.get('offline_pass'):continue
  d=r.get('diagnostic') or diagnostic(r.get('error_code'))
  # Rebuild from code-owned explanations only, with bounded generated field paths.
  rule=d.get('rule_id');rule=rule if rule in RULES else 'GATE_EXECUTION_FAILURE'
  import re
  fields=d.get('offending_fields',[])
  safe_fields=[f for f in fields if isinstance(f,str) and re.fullmatch(r'(?:operators\[[01]\]\.)?(?:applied_topology\.)?[a-z_]+',f) and f.split('.')[-1] in {x for fs,_ in RULES.values() for x in fs}]
  expected=d.get('expected_constraint_explanation')
  known={v[1] for v in RULES.values()}|{'The declared fallback_mode equals the primary mode. When enable_fallback is true, fallback_mode must be the other mode (direct or compiled).','The applied harness has no enabled fallback receiver. A HandoffOperator requires enable_fallback=true after applying candidate operations and inheritance.'}
  if expected not in known:expected=RULES[rule][1]
  rank=r.get('rank');rank=rank if type(rank)==int and rank in (1,2) else 0
  row={'round':round_id,'rank':rank,'rule_id':rule,'offending_fields':safe_fields,'expected_constraint_explanation':expected,'parent_sha':parent_sha}
  if rule=='SELFTEST_FAILED' and 'selftest_error' in d:row['selftest_error']=project_selftest_error(d['selftest_error'])
  if row not in out:out.append(row)
 return out

def project_rejection_summary(value):
 import re
 if not isinstance(value,dict) or set(value) not in (SUMMARY_KEYS,SUMMARY_KEYS|{'selftest_error'}):raise ValueError('REJECTION_SUMMARY_SCHEMA')
 if type(value.get('round'))!=int or not 1<=value['round']<=3 or not isinstance(value.get('parent_sha'),str) or not re.fullmatch('[a-f0-9]{64}',value['parent_sha']):raise ValueError('REJECTION_SUMMARY_SCHEMA')
 if 'selftest_error' in value and value.get('rule_id')!='SELFTEST_FAILED':raise ValueError('REJECTION_SUMMARY_SCHEMA')
 # Reconstruct explanations, field names and the optional failure extension once more
 # at the actual packet boundary; caller-owned objects are never passed through.
 projected=summarize_rejections(value['round'],value['parent_sha'],[{'offline_pass':False,'rank':value.get('rank'),'diagnostic':value}])
 if len(projected)!=1:raise ValueError('REJECTION_SUMMARY_SCHEMA')
 return projected[0]

def build_teacher_body(packet,round_id,parent,revision=False,feedback=None,prior_rejections=None,previous_pilot_aggregate=None):
 from .offline_gate import effective
 body=copy.deepcopy(packet['body']);content=json.loads(body['messages'][1]['content'])
 # Only frozen public packet fields are retained. Rebuild changing fields explicitly.
 for k in ('offline_feedback','previous_gate2a_rejections','previous_pilot_aggregate'):content.pop(k,None)
 content.update(parent_harness_sha=effective(parent),current_harness=copy.deepcopy(parent),evolution_round=round_id,operator_schema=operator_schema(parent))
 content['return_contract']={'candidates':'array, at most one ranked candidate object' if revision else 'array, at most two ranked candidate objects','synthetic_tests':RULES['SELFTEST_FAILED'][1]}
 body['messages'][0]['content']=BASE_SYSTEM+'\n'+system_constraints()+'\n'+OUTPUT_INSTRUCTION
 if feedback is not None:
  if not isinstance(feedback,dict) or set(feedback)!={'candidate','machine_errors'} or not isinstance(feedback['machine_errors'],list):raise ValueError('REVISION_FEEDBACK_SCHEMA')
  content['offline_feedback']={'candidate':copy.deepcopy(feedback['candidate']),'machine_errors':[project_rejection_summary(x) for x in feedback['machine_errors']]}
 if prior_rejections:
  content['previous_gate2a_rejections']=[project_rejection_summary(x) for x in prior_rejections]
 if previous_pilot_aggregate is not None:content['previous_pilot_aggregate']=copy.deepcopy(previous_pilot_aggregate)
 body['messages'][1]['content']=json.dumps(content,ensure_ascii=False,sort_keys=True)
 # Preserve all frozen sample identities, labels and instructions. Fit added contract
 # text with one uniform byte cap on public script excerpts, independent of labels.
 if len(canonical(body).encode())+4096>100000 and content.get('examples'):
  original=copy.deepcopy(content['examples'])
  def bounded(cap):
   examples=copy.deepcopy(original)
   for item in examples:
    raw=item.get('public_script_excerpt','').encode()
    if len(raw)>cap:
     half=cap//2;tail=cap-half
     item['public_script_excerpt']=raw[:half].decode('utf-8','ignore')+'\n[TRUNCATED_FOR_CONTRACT_WIRE_BUDGET]\n'+(raw[-tail:].decode('utf-8','ignore') if tail else '')
     item['script_truncated']=True
   content['examples']=examples;body['messages'][1]['content']=json.dumps(content,ensure_ascii=False,sort_keys=True)
   return len(canonical(body).encode())+4096<=100000
  lo,hi=0,max(len(x.get('public_script_excerpt','').encode()) for x in original)
  if not bounded(0):raise ValueError('TEACHER_PACKET_BUDGET')
  while lo<hi:
   mid=(lo+hi+1)//2
   if bounded(mid):lo=mid
   else:hi=mid-1
  bounded(lo)
 if len(canonical(body).encode())+4096>100000:raise ValueError('TEACHER_PACKET_BUDGET')
 return body
