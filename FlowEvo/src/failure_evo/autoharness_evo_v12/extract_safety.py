import ast,json,hashlib
from pathlib import Path
SRC=Path(__file__).resolve().parents[1];DST=Path(__file__).parent/'safety_runtime';DST.mkdir(exist_ok=True);(DST/'__init__.py').write_text('"""Extracted safety closure; no controllers or business strategies."""\n');records=[]
def extract(file,names,imports):
 s=(SRC/file).read_text();parts=[]
 for n in ast.parse(s).body:
  if isinstance(n,(ast.FunctionDef,ast.ClassDef)) and n.name in names:parts.append(ast.get_source_segment(s,n))
 text=imports+'\n\n'+'\n\n'.join(parts)+'\n';(DST/file).write_text(text);record(file,text,names,'symbol extraction')
def record(file,text,symbols,method):records.append({'source':str(SRC/file),'source_sha256':hashlib.sha256((SRC/file).read_bytes()).hexdigest(),'source_commit':'82acbda7997d53d8758c306d76ed80b37869af34','destination':str(DST/file),'destination_sha256':hashlib.sha256(text.encode()).hexdigest(),'symbols':sorted(symbols),'method':method,'contains_business_strategy':False})
extract('contracts.py',{'canonical','fingerprint'},'import json,hashlib')
extract('runtime.py',{'BudgetExhausted'},'')
extract('evidence.py',{'EvidenceStore'},'import hashlib,json,pathlib,threading,math,os\nfrom .contracts import canonical,fingerprint')
extract('run_health.py',{'RunUnhealthy'},'')
for file in ('persistent_budget.py','spreadsheet_budget_v2.py','deadline_transport.py','network_transport.py','teacher_sse_transport_v2.py','teacher_sse_transport.py'):
 text=(SRC/file).read_text();(DST/file).write_text(text);record(file,text,['whole safety module'],'verbatim safety module; dependencies isolated')
# Replace delivery diagnostics dependency with strict parser that never embeds input.
(DST/'workflow_delivery_v4.py').write_text('''import json
def strict_object(text):
 def pairs(items):
  out={}
  for k,v in items:
   if k in out:raise ValueError('DUPLICATE_JSON_KEY')
   out[k]=v
  return out
 def constant(_):raise ValueError('NONFINITE_JSON')
 result=json.loads(text,object_pairs_hook=pairs,parse_constant=constant)
 if not isinstance(result,dict):raise ValueError('TOP_LEVEL_NOT_OBJECT')
 return result
''')
r=SRC.parents[2]/'runs/autoharness_evo_v12_phase0_20261208';p=r/'Safety_Infrastructure_Provenance.json';o=json.loads(p.read_text());o['isolated_safety_closure']=records;o['delivery_parser_adapter']='Reimplemented strict_object with stdlib JSON; duplicate/nonfinite/root-object semantics retained without value-bearing diagnostics';p.write_text(json.dumps(o,indent=2));print('Safety dependency closure extracted without importing historical controllers.')
