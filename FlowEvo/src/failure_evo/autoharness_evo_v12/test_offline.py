import json,tempfile
from pathlib import Path
from neutral_executor import transition,handoff0,clear_output,direct_batch,EpisodeBudget
from evolution import promote
from accounting import EnvelopeLedger
from offline_gate import guard_gate
from teacher_packet import send
from scorer_bridge import score
from reports import conservative

def run():
 results=[]
 def check(name,fn):
  try:fn();results.append({'name':name,'status':'PASS'})
  except Exception as e:results.append({'name':name,'status':'FAIL','error_type':type(e).__name__})
 def transitions():
  for event in ('GUARD_REJECT','WORKLOAD_ERROR','NO_OUTPUT'):
   assert [transition(event,repair_available=x,fallback_available=True,fallback_on=[event]) for x in (True,True,False)]==['REPAIR','REPAIR','FALLBACK']
   assert transition(event,global_available=False,repair_available=True)=='STOP'
  for event in ('ERROR','TIMEOUT','OOM','INVALID'):assert transition(event,fallback_available=True)=='GUARD_EXECUTION_FAILURE'
 check('repair_priority_and_guard_fault',transitions)
 def handoff():
  x=handoff0('GUARD_REJECT','中'*3000);assert len(x['public_feedback'].encode())<=2048 and x['truncated'] and 'script' not in x
 check('handoff0',handoff)
 def stale():
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'output.xlsx';p.write_bytes(b'old');h=clear_output(p,Path(t)/'archive');assert not p.exists() and (Path(t)/'archive'/h).read_bytes()==b'old'
 check('old_output_removed',stale)
 def tools():
  events=[]
  def bash(x):events.append('bash');return {'exit_code':0}
  def finish(x):events.append('finish');return 'done'
  calls=[{'name':'finish'},{'name':'bash'},{'name':'bash'}];direct_batch(calls,bash,finish,2);assert events==['bash','bash','finish']
  events.clear();direct_batch(calls,lambda x:{'exit_code':1},finish,2);assert not events
 check('direct_order_and_failed_finish_cancelled',tools)
 def promotions():
  assert promote(15,18,13,100,100)
  assert not promote(15,16,13,100,100)
  assert promote(15,15,14,100,85) and not promote(15,15,14,100,86)
  assert not promote(15,14,14,100,1)
  assert promote(0,1,0,1,1) and not promote(0,0,0,1,0)
  assert not promote(15,18,13,100,100,False)
 check('pilot_tiers',promotions)
 def ledger():
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'ledger.json';l=EnvelopeLedger(p,clock=lambda:100);deadline=l.snapshot()['deadline'];l.admit('batch');assert l.snapshot()['remaining']==10000000
   l.open_episode('e');assert l.snapshot()['remaining']==9901600;l.reserve('e','q',20000);assert l.snapshot()['remaining']==9901600
   l.reconcile_usage('q',12000,'0'*64);l.close_episode('e');assert l.snapshot()['remaining']==9988000
   l=EnvelopeLedger(p,clock=lambda:200);assert l.snapshot()['deadline']==deadline
   l.open_episode('f');l.reserve('f','q2',97900)
   try:l.reserve('f','q3',1000)
   except ValueError:pass
   else:raise AssertionError()
   l.unknown('q2')
   try:l.close_episode('f')
   except ValueError:pass
   else:raise AssertionError()
 check('envelope_no_double_count_restart_and_unknown',ledger)
 def gate():
  p=[{'source_group_id':str(i),'status':'PASS'} for i in range(4)];f=[{'source_group_id':str(i),'status':'REJECT'} for i in range(3)]
  assert guard_gate(p,f,4)['status']=='PASS'
  p[0]['status']=p[1]['status']='REJECT';assert guard_gate(p,f,4)['status']=='FAIL'
  assert guard_gate([],f,0)['status']=='INSUFFICIENT_PASS_CORPUS'
  f[0]['status']='TIMEOUT';assert guard_gate(p,f,4)['status']=='EXECUTION_FAILURE'
 check('synthetic_guard_statistics',gate)
 def disabled():
  for fn in (send,score):
   try:fn()
   except PermissionError:pass
   else:raise AssertionError()
 check('zero_api_capabilities',disabled)
 def budget():
  b=EpisodeBudget(clock=lambda:0)
  for i in range(32):b.request(1,1,43200,43200)
  try:b.request(1,1,43200,43200)
  except ValueError:pass
  else:raise AssertionError()
  b=EpisodeBudget(clock=lambda:0);b.deadline=80
  try:b.request(1,1,43200,43200)
  except ValueError:pass
  else:raise AssertionError()
 check('request_limit_and_episode_window',budget)
 return results
if __name__=='__main__':
 import sys
 p=Path(sys.argv[1]);results=run();p.write_text(json.dumps(results,indent=2));print(json.dumps({'passed':sum(r['status']=='PASS' for r in results),'failed':sum(r['status']=='FAIL' for r in results),'evidence':str(p)}))
