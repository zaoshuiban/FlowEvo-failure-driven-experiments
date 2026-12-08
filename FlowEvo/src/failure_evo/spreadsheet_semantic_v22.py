"""Deterministic cell-content fingerprint, not a full workbook equivalence proof."""
import json,hashlib,zipfile,math
from datetime import datetime,date,time,timedelta
from pathlib import Path

def encoded(value):
 if value is None or isinstance(value,(str,bool,int)):return value
 if isinstance(value,float):return {'float':repr(value)}
 if isinstance(value,(datetime,date,time)):return {'type':type(value).__name__,'iso':value.isoformat()}
 if isinstance(value,timedelta):return {'timedelta':value.total_seconds()}
 # openpyxl 3.1 array/data-table formula objects expose stable XML attributes.
 if value.__class__.__name__ in ('ArrayFormula','DataTableFormula'):
  return {'formula_object':value.__class__.__name__,'attributes':{k:encoded(v) for k,v in sorted(vars(value).items())}}
 raise ValueError('UNSUPPORTED_CELL_VALUE_TYPE')

def workbook_hash(path):
 import openpyxl
 with zipfile.ZipFile(path) as z:
  if sum(i.file_size for i in z.infolist())>33554432:raise ValueError('EXPANDED_WORKBOOK_LIMIT')
 h=hashlib.sha256();count=0
 wb=openpyxl.load_workbook(path,read_only=True,data_only=False,keep_links=False)
 try:
  def add(x):h.update(json.dumps(x,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8'));h.update(b'\n')
  for ws in wb:
   add({'sheet':ws.title})
   for row in ws.iter_rows():
    for cell in row:
     count+=1
     if count>200000:raise ValueError('WORKBOOK_CELL_SCAN_LIMIT')
     if cell.value is not None:add({'coordinate':cell.coordinate,'data_type':cell.data_type,'value':encoded(cell.value)})
  return h.hexdigest()
 finally:wb.close()

def workspace_state(directory='/workspace'):
 import os,stat
 files=[];total=0;complete=True
 for root,dirs,names in os.walk(directory,followlinks=False):
  dirs[:]=sorted(d for d in dirs if not d.startswith('.') and not Path(root,d).is_symlink())
  for n in sorted(names):
   if n.startswith('.'):continue
   p=Path(root,n);s=p.lstat()
   if not stat.S_ISREG(s.st_mode):continue
   total+=s.st_size
   if len(files)>=200 or total>33554432:complete=False;break
   try:
    if p.suffix.lower()=='.xlsx':fh=workbook_hash(p);scheme='sheet-cell-value-type-formula-v1'
    else:fh=hashlib.sha256(p.read_bytes()).hexdigest();scheme='raw-bytes'
   except Exception as e:return {'status':'UNAVAILABLE','error_type':type(e).__name__,'fingerprint':None}
   files.append({'path':str(p),'bytes':s.st_size,'content_sha256':fh,'scheme':scheme})
  if not complete:break
 # Deliberately omit compressed XLSX byte size and metadata from loop identity.
 identity=[{k:f[k] for k in ('path','content_sha256','scheme')} for f in files]
 fp=hashlib.sha256(json.dumps(identity,sort_keys=True,separators=(',',':')).encode()).hexdigest() if complete else None
 return {'files':files,'status':'COMPLETE' if complete else 'TRUNCATED','fingerprint':fp}
if __name__=='__main__':print(json.dumps(workspace_state()))
