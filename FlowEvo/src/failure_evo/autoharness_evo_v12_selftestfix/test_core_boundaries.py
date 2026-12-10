"""Re-executed isolation and accounting boundaries, synthetic data only."""
import json,sys,time,tempfile,hashlib,importlib.util,copy,ast,os
from pathlib import Path
from .projection import project
from . import projection
from .state import Stage,atomic
from .accounting import Accounts,TEACHER_CAP,TEACHER_CALLS,ACTOR_CAP
from .baseline import h0_config
from .operator_schema import validate_guard_source,default_handoff
from .guard_sandbox import run_guard,GuardCache
from .scorer_bridge import ScorerBridge
from .execution_session import Session,CLEANUP
from .local_dispatch import configure,run
from .mock_transport import seal_network
from .safety_runtime.network_transport import DEFAULT_POLICY
from .run_summary import request_counts
from .evolution import promote
ROOT=Path(__file__).resolve().parents[4]
def main():
 out=Path(sys.argv[1]);config=json.loads((out/'Live_Config.json').read_text());folder=Path(tempfile.mkdtemp(prefix='core_boundaries_',dir=out));configure(folder/'Local_Dispatch.jsonl');seal_network();rows=[]
 def check(name,fn):
  try:fn();rows.append({'test':name,'status':'PASS'})
  except BaseException as e:rows.append({'test':name,'status':'FAIL','error_type':type(e).__name__})
 def rejected(fn):
  try:fn()
  except (ValueError,RuntimeError,PermissionError,OSError):return
  raise AssertionError('ACCEPTED')
 def nested():
  x={'instruction':'synthetic public','answer_position':'I2:J7','gold':99,'private':'synthetic secret'};raw=json.dumps({'messages':[{'role':'user','content':json.dumps(json.dumps(x))}]}).encode();p=project(raw);assert p['projection']=={'instruction':'synthetic public'} and p['raw_file_sha256']!=p['projected_sha256'];probe=project(raw,True);assert set(probe['projection'])=={'matched_safe_keys','dropped_non_allowlist_count'} and probe['projection']['matched_safe_keys']==['instruction']
  rejected(lambda:project(b'{"instruction":"a","instruction":"b"}'))
 check('nested_projection_probe_duplicate_rejection',nested)
 def paths():
  sys.modules['projection']=projection;path=ROOT/'FlowEvo/src/failure_evo/autoharness_evo_v12/public_read_guard.py';spec=importlib.util.spec_from_file_location('frozen_read_guard_test',path);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod)
  p=folder/'reader';p.mkdir();audit=p/'audit';audit.mkdir();(p/'public.json').write_text('{"instruction":"synthetic"}');r=mod.PublicCorpusReader(p,audit);r.approved.add('public.json');r.register('public.json','public_json');assert r.read('public.json')=={'instruction':'synthetic'}
  for n in ('../public.json','%70ublic.json','private.json','gold.json','future.json'):rejected(lambda n=n:r.fd(n))
  (p/'link.json').symlink_to(p/'public.json');rejected(lambda:r.fd('link.json'));os.link(p/'public.json',p/'hard.json');rejected(lambda:r.fd('hard.json'));(p/'hard.json').unlink();(p/'new').write_text('{}');os.replace(p/'new',p/'public.json');rejected(lambda:r.read('public.json'))
 check('exact_read_guard_path_and_identity_isolation',paths)
 def ast_guard():
  for s in ['import os\ndef check_artifact(a,b,c):return os.system("x")','def check_artifact(a,b,c):return open("/tmp/x","w")','def check_artifact(a,b,c):return eval("1")','def check_artifact(a,b,c):return ().__class__','import socket\ndef check_artifact(a,b,c):return 1']:
   rejected(lambda s=s:validate_guard_source(s))
 check('guard_AST_write_network_reflection_denied',ast_guard)
 def static():
  for p in list(Path(__file__).parent.glob('*.py'))+list((Path(__file__).parent/'safety_runtime').glob('*.py')):
   for node in ast.walk(ast.parse(p.read_text())):
    if isinstance(node,ast.Import):assert all(not any(x in a.name for x in ('compiled_v31','compiled_v32','compiled_v3_checks')) for a in node.names)
    if isinstance(node,ast.ImportFrom):assert not any(x in (node.module or '') for x in ('compiled_v31','compiled_v32','compiled_v3_checks'))
  h=h0_config(config['image']);assert h['topology']['mode']=='direct' and not h['topology']['enable_fallback'] and not h['guards'] and h['handoff'] is None
 check('no_legacy_strategy_import_and_neutral_H0',static)
 def accounts(name):
  now=int(time.time());auth={'confirmed_sha':'d'*64,'ignition':'正式点火启动','absolute_deadline':now+50000};stage=Stage(folder/(name+'_phase.json'),'d'*64,auth,ignite=True,mock=True);return Accounts(folder/(name+'_ledgers'),stage)
 def envelopes():
  a=accounts('envelope');a.check_batch_admission();assert a.occupied()==0;a.batch_admit('b');assert a.occupied()==0;a.open_episode('e');assert a.occupied()==98400;a.reserve('actor','e','q',100,20,'a'*64,DEFAULT_POLICY);assert a.occupied()==98400;a.reconcile('actor','q',{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120},'b'*64);assert a.occupied()==98400;a.close_episode('e');assert a.occupied()==54;a.batch_close();deadline=a.stage.data['deadline'];restarted=Stage(a.stage.path,'d'*64,{'confirmed_sha':'d'*64,'ignition':'正式点火启动','absolute_deadline':a.stage.data['absolute_deadline']},mock=True);assert restarted.data['deadline']==deadline
  deadlines=[json.loads((a.folder/('phase1_'+role+'_ledger.jsonl')).read_text().splitlines()[0])['payload']['deadline'] for role in ('teacher','actor')];assert deadlines==[deadline,deadline]
 check('atomic_envelope_no_double_count_shared_restart_deadline',envelopes)
 def limits():
  a=accounts('limits');a.batch_admit('b');a.open_episode('e')
  for i in range(32):a.reserve('actor','e',str(i),1,1,'a'*64,DEFAULT_POLICY);a.reconcile('actor',str(i),{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2},'b'*64)
  rejected(lambda:a.reserve('actor','e','33',1,1,'a'*64,DEFAULT_POLICY));a.close_episode('e')
  for name,ins,outs in [('inputs',200001,1),('per_reply_output',1,8193)]:
   b=accounts(name);b.batch_admit('b');b.open_episode('e');rejected(lambda:b.reserve('actor','e','q',ins,outs,'a'*64,DEFAULT_POLICY))
  b=accounts('total_output');b.batch_admit('b');b.open_episode('e')
  for i in range(4):b.reserve('actor','e',str(i),1,8000,'a'*64,DEFAULT_POLICY);b.reconcile('actor',str(i),{'prompt_tokens':1,'completion_tokens':8000,'total_tokens':8001},'b'*64)
  rejected(lambda:b.reserve('actor','e','excess',1,1,'a'*64,DEFAULT_POLICY))
  b=accounts('time');b.batch_admit('b');b.open_episode('e');d=b.stage.reload();d['episodes']['e']['deadline']=time.time()+639;atomic(b.stage.path,d);rejected(lambda:b.reserve('actor','e','late',1,1,'a'*64,DEFAULT_POLICY))
 check('episode_requests_tokens_output_640s_limits',limits)
 def cap():
  a=accounts('teacher_cap')
  for i in range(TEACHER_CALLS):a.reserve('teacher','teacher',str(i),1,1,'a'*64,DEFAULT_POLICY);a.reconcile('teacher',str(i),{'prompt_tokens':1,'completion_tokens':1,'total_tokens':2},'b'*64)
  rejected(lambda:a.reserve('teacher','teacher','excess',1,1,'a'*64,DEFAULT_POLICY));assert a.books['teacher'].config['max_cost_microusd']==1840000
 check('proposed_teacher_cap_six_calls_without_historical_double_debit',cap)
 def counts():
  c=request_counts({'sent':{'status':'reserved','network_send_started':True},'unsent':{'status':'reserved'},'not_sent':{'status':'not_sent'}},{'done':{'status':'settled'}},False);assert c['teacher_api']==1 and c['actor_api']==1 and c['model_api']==2
 check('summary_counts_started_not_only_settled_requests',counts)
 def tiers():
  for p0,p1,r,c1 in ((10,12,8,100),(10,11,9,100),(10,10,9,85)):assert promote(p0,p1,r,100,c1)
  assert not promote(10,11,8,100,100) and not promote(10,10,9,100,86)
  h=default_handoff('GUARD_REJECT','x'*5000);assert len(h['public_feedback'].encode())==2048 and 'public_script' not in h
 check('unchanged_promotion_tiers_and_Handoff0',tiers)
 fixture=Path(config['synthetic_input']);meta=folder/'empty_meta.json';meta.write_text('{}');image=config['image']
 def container(name,source,expected,seconds=30):
  p=folder/(name+'.py');p.write_text(source);r=run_guard(image,p,fixture,fixture,meta,seconds);assert r['execution_status']==expected and ('business_status' not in r if expected!='RETURNED' else r['business_status']=='PASS');assert r['original_sha_unchanged'];atomic(folder/(name+'_receipt.json'),r)
 for name,source,seconds,expected in [('timeout','import time;time.sleep(60)',5.3,'TIMEOUT'),('oom','a=bytearray(700*1024*1024)',30,'ERROR'),('invalid','print("not-json")',30,'INVALID'),('write_denied','open("/candidate/output.xlsx","wb").write(b"x")',30,'ERROR'),('network_denied','import socket;socket.create_connection(("1.1.1.1",443),timeout=1)',30,'ERROR')]:check('sandbox_'+name,lambda n=name,s=source,t=seconds,e=expected:container(n,s,e,t))
 def lo():
  source=(Path(__file__).parent/'recalc_runtime.py').read_text()+'''\nimport openpyxl,json,hashlib
p=Path('/candidate/output.xlsx');before=hashlib.sha256(p.read_bytes()).hexdigest();r=recalc_copy(p,time.monotonic()+25)
assert r['status']=='RECALCULATED'
assert before==hashlib.sha256(p.read_bytes()).hexdigest()
w=openpyxl.load_workbook(r['diagnostic_path'],data_only=True);w.close()
print(json.dumps({'status':'PASS','code':'SYNTHETIC_LO','feedback':'','evidence':[],'coverage':{}}))
'''
  container('lo',source,'RETURNED')
 check('real_384MiB_network_none_30s_LO_copy_readonly',lo)
 def cache():
  c=GuardCache();runtime={k:'frozen' for k in ('image','lo_version','launcher_sha','macro_policy','external_policy','locale','timezone','profile_sha')};key=c.key('g','i','o','m',runtime,True);c.put(key,{'execution_status':'RETURNED','business_status':'PASS'});assert c.get(key) and c.get(c.key('g','i','changed','m',runtime,True)) is None and c.key('g','i','o','m',runtime,False) is None
 check('guard_cache_identity_and_nondeterministic_bypass',cache)
 def snapshot():
  with Session(image,fixture,folder/'snapshots') as s:
   assert s.bash('cp /public/input.xlsx /workspace/output.xlsx')['exit_code']==0
   s.clear_output();rejected(s.snapshot);assert s.bash('cp /public/input.xlsx /workspace/output.xlsx')['exit_code']==0
   s.exec(['bash','-lc','nohup sleep 30 >/tmp/bg.out 2>&1 </dev/null &']);rejected(s.snapshot)
   cleanup=s.exec(['python','-c',CLEANUP]);assert cleanup.returncode==0 and not json.loads(cleanup.stdout)['remaining'];assert s.quiescent();snap=s.snapshot();sc=ScorerBridge(folder/'mock_score',mock=True);rejected(lambda:sc.score(dict(snap,episode='synthetic')));result=sc.score(dict(snap,episode='synthetic',guard_passed=True));assert result['candidate_sha']==snap['candidate_sha'];rejected(lambda:sc.score(dict(snap,episode='synthetic',guard_passed=True)))
 check('stale_cleanup_background_quiescence_single_score_shared_sha',snapshot)
 atomic(out/'Core_Boundary_Tests.json',{'status':'PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL','tests':rows,'evidence_dir':str(folder),'new_model_api':0,'official_scoring':0})
 print(json.dumps({'status':'PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL','tests':len(rows),'failed':[r['test'] for r in rows if r['status']!='PASS'],'evidence':str(out/'Core_Boundary_Tests.json')}))
 if any(r['status']!='PASS' for r in rows):raise SystemExit(1)
if __name__=='__main__':main()
