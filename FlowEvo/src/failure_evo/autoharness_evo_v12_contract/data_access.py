"""Pilot public data stays unopened until an explicitly ignited live run."""
import json,hashlib,os,stat
from pathlib import Path
from .projection import decode,project
class PilotLoader:
 def __init__(self,catalog,input_root,ids,live_permit=False):self.catalog=Path(catalog);self.root=Path(input_root);self.ids=frozenset(ids);self.live=live_permit
 def __call__(self,task_id):
  if not self.live or task_id not in self.ids:raise PermissionError('PILOT_PUBLIC_CAPABILITY')
  if self.catalog.is_symlink():raise ValueError('CATALOG_SYMLINK')
  raw=self.catalog.read_bytes();obj=decode(raw)
  if not isinstance(obj,list):raise ValueError('PUBLIC_CATALOG_SCHEMA')
  matches=[x for x in obj if isinstance(x,dict) and str(x.get('id'))==task_id]
  if len(matches)!=1:raise ValueError('PUBLIC_TASK_IDENTITY')
  projection=project(json.dumps(matches[0]).encode())['projection']
  if not projection.get('instruction'):raise ValueError('PUBLIC_INSTRUCTION_REQUIRED')
  p=self.root/task_id/'input.xlsx'
  if p.is_symlink() or p.parent.is_symlink() or not p.is_file():raise ValueError('PUBLIC_INPUT_PATH')
  actual=hashlib.sha256(p.read_bytes()).hexdigest()
  expected=matches[0].get('input_sha256')
  if not isinstance(expected,str) or expected!=actual:raise ValueError('FROZEN_PUBLIC_INPUT_SHA_MISMATCH')
  return {'public_meta':{'public_instruction':projection['instruction'],'public_input_roles':['input.xlsx'],'public_output_contract':{'output_file':'output.xlsx'}},'input_path':str(p),'input_sha':actual}
