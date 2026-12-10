import json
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
