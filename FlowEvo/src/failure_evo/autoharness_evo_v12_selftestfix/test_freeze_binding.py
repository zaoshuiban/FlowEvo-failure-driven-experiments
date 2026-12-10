"""Zero-network freeze, authorization and series budget checks."""
import json,sys,time,tempfile,hashlib
from pathlib import Path
from .launcher import verify_freeze,check_authorization
from .accounting import TEACHER_CAP,TEACHER_CALLS,ACTOR_CAP
from .state import atomic,digest
from .mock_transport import seal_network

def main():
 out=Path(sys.argv[1]);seal_network();manifest=verify_freeze(out/'Phase1_Execution_Freeze.json');sha=manifest['freeze_sha'];rows=[]
 def check(name,fn):
  try:fn();rows.append({'test':name,'status':'PASS'})
  except Exception as e:rows.append({'test':name,'status':'FAIL','error_type':type(e).__name__})
 def denied(fn,code):
  try:fn()
  except (ValueError,PermissionError) as exc:assert str(exc)==code;return
  raise AssertionError('UNEXPECTED_ACCEPT')
 auth={'confirmed_sha':sha,'ignition':'正式点火启动','absolute_deadline':int(time.time())+50000,'teacher_cap_microusd':1840000,'actor_cap_microusd':9365969,'max_teacher_requests':6,'max_rounds':3,'new_independent_phase1':True,'reuse_round1_response':False,'synthetic_fixture':True}
 check('matching_new_scope_schema_no_ignition',lambda:check_authorization(auth,sha))
 check('old_frozen_sha_denied',lambda:denied(lambda:check_authorization(dict(auth,confirmed_sha='1f57c69af707cbf65b9132452f01531c00b0ac1d3753d3afcd5f0cf3f18f34e8'),sha),'AUTHORIZATION_SHA_MISMATCH'))
 check('old_budget_scope_denied',lambda:denied(lambda:check_authorization(dict(auth,teacher_cap_microusd=2034228),sha),'AUTHORIZATION_SCOPE'))
 check('unconfirmed_template_denied',lambda:denied(lambda:check_authorization(dict(auth,ignition='NOT_AUTHORIZED'),sha),'EXPLICIT_IGNITION_REQUIRED'))
 def series():
  assert TEACHER_CAP==1840000 and TEACHER_CALLS==6 and ACTOR_CAP==9365969
  assert 649598+TEACHER_CAP==2489598<2500000
  assert 535835+98196+ACTOR_CAP==10000000
  assert ACTOR_CAP>=48*98400
  assert 6*((100000*1320000+32768*3960000+999999)//1000000)<=TEACHER_CAP
 check('series_settled_hold_caps_six_teacher_reservations_and_first_Pilot48',series)
 def drift():
  folder=Path(tempfile.mkdtemp(prefix='freeze_drift_synthetic_',dir=out));p=folder/'fixture.txt';p.write_text('synthetic original')
  m={'version':'phase1-freeze-v1','config_sha':'a'*64,'files':[{'path':str(p.resolve()),'sha256':hashlib.sha256(p.read_bytes()).hexdigest()}]};m['freeze_sha']=digest(m);f=folder/'freeze.json';atomic(f,m);verify_freeze(f);p.write_text('synthetic changed');denied(lambda:verify_freeze(f),'FROZEN_FILE_DRIFT')
 check('frozen_file_drift_denied_synthetic_only',drift)
 def no_live_clock():
  c=json.loads((out/'Live_Config.json').read_text());assert not Path(c['phase1_run_root']).exists();p=json.loads((out/'dry_run/Preflight.json').read_text());assert p['status']=='DRY_RUN_PASS' and not p['deadline_created'] and p['model_api']==0
 check('dry_run_no_new_live_directory_or_deadline',no_live_clock)
 result={'status':'PASS' if all(r['status']=='PASS' for r in rows) else 'FAIL','freeze_sha':sha,'tests':rows,'new_model_api':0,'official_scoring':0,'authorization_created':False};atomic(out/'Freeze_And_Authorization_Check.json',result);print(json.dumps({'status':result['status'],'tests':len(rows),'failed':[r['test'] for r in rows if r['status']!='PASS'],'evidence':str(out/'Freeze_And_Authorization_Check.json')}))
 if result['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
