"""No null counters: actual send counts from persistent request states."""
import json
from pathlib import Path
from .safety_runtime.spreadsheet_budget_v2 import UsageUpperBudget
from .safety_runtime.contracts import fingerprint

def request_counts(teacher,actor,mock=False):
 def count(rows):return sum(r.get('status')!='not_sent' and (bool(r.get('network_send_started')) or r.get('status') in ('settled','unknown')) for r in rows.values())
 t,a=count(teacher),count(actor)
 return {'teacher_api':0 if mock else t,'actor_api':0 if mock else a,'model_api':0 if mock else t+a,'mock_teacher_requests':t if mock else 0,'mock_actor_requests':a if mock else 0}
def disk_counts(folder,mock=False):
 books=[]
 for role in ('teacher','actor'):
  p=Path(folder)/('phase1_'+role+'_ledger.jsonl');rows=[];previous='0'*64
  if p.exists():
   for line in p.read_text().splitlines():
    row=json.loads(line)
    if row['previous_hash']!=previous or fingerprint({k:v for k,v in row.items() if k!='record_hash'})!=row['record_hash']:raise ValueError('LEDGER_INTEGRITY')
    rows.append(row);previous=row['record_hash']
  books.append(UsageUpperBudget._state(rows)[0])
 return request_counts(*books,mock)
def terminal_summary(result,out,freeze_sha):
 phase=Path(out)/'Phase1_Deadline.json';mock=False
 if phase.exists():
  d=json.loads(phase.read_text());mock=d['mock']
  if d['freeze_sha']!=freeze_sha:raise ValueError('SUMMARY_FREEZE_MISMATCH')
 summary={'status':result['status'],'freeze_sha':freeze_sha,**disk_counts(Path(out)/'ledgers',mock)}
 if phase.exists():summary['budget_status']=disk_budget_status(Path(out)/'ledgers',d)
 return summary


def disk_budget_status(folder,stage):
 from .accounting import summarize_budget
 books={};caps={}
 for role in ('teacher','actor'):
  rows=[json.loads(line) for line in (Path(folder)/('phase1_'+role+'_ledger.jsonl')).read_text().splitlines()];previous='0'*64
  for row in rows:
   if row['previous_hash']!=previous or fingerprint({k:v for k,v in row.items() if k!='record_hash'})!=row['record_hash']:raise ValueError('LEDGER_INTEGRITY')
   previous=row['record_hash']
  books[role]=UsageUpperBudget._state(rows)[0];caps[role]=rows[0]['payload']['config']['max_cost_microusd']
 return summarize_budget(books,stage['episodes'],caps)
