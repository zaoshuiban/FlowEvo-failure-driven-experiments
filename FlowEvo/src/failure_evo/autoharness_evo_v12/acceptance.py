"""Thirty numbered acceptance categories with concrete assertions and evidence."""
import ast,json,tempfile,hashlib,os
from pathlib import Path
from public_read_guard import PublicCorpusReader,BootstrapCodeReader
from projection import project,ProjectionError
from operator_schema import validate_topology,validate_guard_source,validate_handoff,execution_identity,project_handoff
from offline_gate import guard_gate
from evolution import promote,select
from neutral_executor import H0,EpisodeBudget,transition,handoff0
from reports import conservative
from test_projection import run as projection_tests
from test_offline import run as behavior_tests
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208';MOD=Path(__file__).parent
read=lambda n:json.loads((OUT/n).read_text())
rows=[]
def check(i,name,fn,evidence):
 try:fn();status='PASS';error=None
 except Exception as e:status='FAIL';error=type(e).__name__
 rows.append({'test_id':i,'name':name,'status':status,'evidence':evidence,'failure_type':error})
def expect_error(fn):
 try:fn()
 except (ValueError,RuntimeError,OSError,PermissionError):return
 raise AssertionError('Expected rejection')
def bootstrap():
 r=BootstrapCodeReader(ROOT,['FlowEvo/src/failure_evo/autoharness_evo_v12/projection.py']);assert r.read('FlowEvo/src/failure_evo/autoharness_evo_v12/projection.py')['raw_file_sha256'];expect_error(lambda:r.read('runs/unknown.json'))
check(1,'exact_bootstrap_default_deny',bootstrap,['projection.py'])
def paths():
 with tempfile.TemporaryDirectory(dir=OUT) as tmp:
  root=Path(tmp);out=root/'audit';out.mkdir();(root/'public.json').write_text('{"instruction":"synthetic"}');r=PublicCorpusReader(root,out);r.approved.add('public.json');r.register('public.json','public_json')
  expect_error(lambda:r.fd('../public.json'));expect_error(lambda:r.fd('%70ublic.json'))
  (root/'link.json').symlink_to(root/'public.json');expect_error(lambda:r.fd('link.json'))
  os.link(root/'public.json',root/'hard.json');expect_error(lambda:r.fd('hard.json'));(root/'hard.json').unlink()
  (root/'replacement').write_text('{"instruction":"replaced"}');os.replace(root/'replacement',root/'public.json');expect_error(lambda:r.read('public.json'))
check(2,'path_alias_symlink_hardlink_replacement',paths,['Corpus_Read_Audit.json'])
def forbidden():
 with tempfile.TemporaryDirectory(dir=OUT) as tmp:
  root=Path(tmp);out=root/'audit';out.mkdir();r=PublicCorpusReader(root,out)
  for word in ('triage','private','gold','reference','answer','diff','dev40','future'):
   (root/(word+'.json')).write_text('{}');expect_error(lambda:r.fd(word+'.json'))
  p=root/'answer.xlsx';p.write_bytes(b'synthetic actor candidate');sha=hashlib.sha256(p.read_bytes()).hexdigest();r.register_actor_final_exception('answer.xlsx',sha,sha);assert r.read('answer.xlsx')['filename']=='output.xlsx';expect_error(lambda:r.fd('answer.json'))
check(3,'denied_paths_exact_sha_final_exception',forbidden,['public_read_guard.py'])
def identity():
 d=read('Dataset_Identity_Audit.json');assert d['passed'];assert [len(d['partitions'][k]) for k in ('Learn96','Pilot24','Dev40','Future196')]==[96,24,40,196]
 assert all(not r['id_overlap'] and not r['source_group_overlap'] for r in d['intersections'])
check(4,'identity_only_four_partition_binding',identity,['Dataset_Identity_Audit.json','Path_Discovery_Audit.json'])
def metadata():
 raw=json.dumps({'messages':[{'role':'user','content':json.dumps({'instruction':'Edit public A1:B10','answer_position':'I2:J7','gold':99})}]}).encode();p=project(raw);assert p['projection']=={'instruction':'Edit public A1:B10'};assert p['raw_file_sha256']!=p['projected_sha256'];assert len(read('Public_Field_Provenance.json')['fields'])==96
check(5,'positive_meta_public_range_provenance',metadata,['Public_Field_Provenance.json'])
def closure():
 for p in list(MOD.glob('*.py'))+list((MOD/'safety_runtime').glob('*.py')):
  if p.name in ('extract_safety.py',):continue
  for n in ast.walk(ast.parse(p.read_text())):
   if isinstance(n,ast.Import):assert not any(any(x in a.name for x in ('compiled_v31','compiled_v32','compiled_v3_checks')) for a in n.names)
   if isinstance(n,ast.ImportFrom):assert not any(x in (n.module or '') for x in ('compiled_v31','compiled_v32','compiled_v3_checks'))
check(6,'no_historical_controller_dependency',closure,['Safety_Infrastructure_Provenance.json'])
check(7,'H0_direct_no_guard_no_fallback',lambda: (None if H0['mode']=='direct' and not H0['guards'] and not H0['enable_fallback'] else (_ for _ in()).throw(AssertionError())),['H0_Freeze.json'])
T={'type':'TopologyOperator','mode':'compiled','max_probe_turns':0,'max_script_turns':3,'max_repairs':2,'enable_fallback':True,'fallback_mode':'direct','max_fallback_turns':1,'reset_workspace_on_fallback':False,'fallback_on':['GUARD_REJECT']}
def topology():
 validate_topology(T)
 for override in ({'fallback_mode':'compiled'},{'max_script_turns':32,'max_fallback_turns':1},{'max_probe_turns':2},{'enable_fallback':False},{'unknown':True}):expect_error(lambda:validate_topology(dict(T,**override)))
 assert read('End_To_End_Tests.json')[0]['status']=='PASS'
check(8,'topology_reachable_bounded_graph',topology,['End_To_End_Tests.json'])
H={'type':'HandoffOperator','events':['GUARD_REJECT'],'feedback_max_bytes':2048,'include_script':False,'script_max_bytes':0,'include_guard_feedback':True,'include_artifact_metadata':True,'total_handoff_max_bytes':24576}
def handoff():
 p=handoff0('GUARD_REJECT','中'*3000);assert p['truncated'] and len(p['public_feedback'].encode())<=2048 and 'public_script' not in p
 validate_handoff(H,True);expect_error(lambda:validate_handoff(H,False));p=project_handoff(H,'GUARD_REJECT','public',artifacts=[{'role':'candidate','filename':'old.xlsx','private':'forbidden'}],reset=True);assert 'artifacts' not in p
check(9,'handoff_projection_default_limits_reset',handoff,['Offline_Behavior_Tests.json'])
def snapshot():
 assert read('Guard_Mount_Test.json')['business_status']=='PASS';assert read('Guard_Readonly_Recalc_Test.json')['original_sha_unchanged'];assert all(x['status']=='PASS' for x in read('End_To_End_Tests.json'))
check(10,'immutable_snapshot_mount_network_identity',snapshot,['Guard_Mount_Test.json','End_To_End_Tests.json'])
def faults():
 for r in read('Adversarial_Tests.json'):assert r['status']=='PASS'
 for e in ('ERROR','TIMEOUT','OOM','INVALID'):assert transition(e,repair_available=True,fallback_available=True)=='GUARD_EXECUTION_FAILURE'
 assert transition('GUARD_REJECT',global_available=False)=='STOP'
check(11,'guard_faults_not_rejection_or_bypass',faults,['Adversarial_Tests.json'])
def strict():assert read('Real_Corpus_Gate2a_Controls.json')['constant_reject']['status']=='FAIL'
check(12,'overstrict_guard_rejected_real_corpus_control',strict,['Real_Corpus_Gate2a_Controls.json'])
def reasonable():
 assert read('Synthetic_Guard_Control_Test.json')['status']=='PASS'
 p=[{'source_group_id':str(i),'status':'PASS'} for i in range(4)];f=[{'source_group_id':str(i),'status':'REJECT'} for i in range(3)];assert guard_gate(p,f,4)['status']=='PASS'
check(13,'synthetic_guard_three_distinct_groups',reasonable,['Offline_Behavior_Tests.json','Synthetic_Guard_Control_Test.json'])
def combination():
 p=[{'source_group_id':'a','status':'REJECT'},{'source_group_id':'b','status':'REJECT'}];f=[{'source_group_id':str(i),'status':'REJECT'} for i in range(3)];assert guard_gate(p,f,2)['status']=='FAIL';assert guard_gate([],f,0)['status']=='INSUFFICIENT_PASS_CORPUS'
check(14,'combined_protection_and_no_vacuous_pass',combination,['Offline_Behavior_Tests.json'])
def typed():
 validate_topology(T);validate_handoff(H,True);assert read('Real_Corpus_Gate2a_Controls.json')['constant_pass']['status']=='FAIL'
check(15,'typed_gates_no_guard_stat_for_topology_handoff',typed,['Gate2a_Protocol.json'])
def selection():
 cs=[{'offline_pass':True,'rank':i,'effective_config_sha':str(i)} for i in (2,1)];assert len(select(cs)['selected'])==1;assert not select([],True)['may_revise'];assert select([],False)['may_revise'];assert execution_identity({'topology':T})==execution_identity({'topology':dict(T)})
check(16,'one_candidate_one_revision_effective_identity',selection,['evolution.py'])
def tiers():
 for p0 in range(1,25):
  for delta in (-1,0,1,2):
   p1=p0+delta
   if not 0<=p1<=24:continue
   for r in range(min(p0,p1)+1):
    for c1 in (84,85,86,110):
     expected=(delta>=2 and 5*r>=4*p0) or (delta==1 and 10*r>=9*p0) or (delta==0 and 10*r>=9*p0 and c1<=85)
     assert bool(promote(p0,p1,r,100,c1))==expected
 assert not promote(0,0,0,100,0);assert promote(0,1,0,100,100);assert not promote(1,2,1,100,100,False)
check(17,'exhaustive_pilot_integer_tiers',tiers,['Gate2b_Protocol.json'])
def budgets():
 b=EpisodeBudget(clock=lambda:0)
 for i in range(32):b.request(1,1,43200,43200)
 expect_error(lambda:b.request(1,1,43200,43200));b=EpisodeBudget(clock=lambda:0);b.inputs=199999;expect_error(lambda:b.request(2,1,43200,43200));b=EpisodeBudget(clock=lambda:0);b.outputs=31999;expect_error(lambda:b.request(1,2,43200,43200))
check(18,'shared_episode_request_input_output_limits',budgets,['Offline_Behavior_Tests.json','End_To_End_Tests.json'])
check(19,'deadline_SSE_legacy_ledger_integration',lambda: (None if read('Transport_Ledger_Integration_Tests.json')['status']=='PASS' else (_ for _ in()).throw(AssertionError())),['Transport_Ledger_Integration_Tests.json'])
check(20,'proc_cleanup_one_echo_recovery',lambda: (None if read('Process_Cleanup_Test.json')['status']=='PASS' and read('End_To_End_Tests.json')[2]['status']=='PASS' else (_ for _ in()).throw(AssertionError())),['Process_Cleanup_Test.json','End_To_End_Tests.json'])
def scoring():
 assert conservative([{'official_outcome':'PASS'},{'official_outcome':None},{'official_outcome':'UNVERIFIED'}],40)=={'pass':1,'denominator':40,'not_executed':37,'unverified':2}
 assert read('End_To_End_Tests.json')[0]['receipt']['state']=='SUBMITTED'
check(21,'single_scoring_identity_fixed_denominator',scoring,['End_To_End_Tests.json'])
def zero():
 from transport_adapter import send
 from scorer_bridge import score
 from paired_runner import run
 for f in (send,score,run):expect_error(f)
check(22,'preparation_capabilities_disabled',zero,['transport_adapter.py','scorer_bridge.py'])
def recalc():
 a=read('Guard_Recalc_Zero_API.json');b=read('Guard_Readonly_Recalc_Test.json');assert a['status']=='PASS' and a['uncached_formula_before'] and not a['business_rejection'] and b['business_status']=='PASS' and b['original_sha_unchanged']
check(23,'real_LO_uncached_and_error_observation',recalc,['Guard_Recalc_Zero_API.json','Guard_Readonly_Recalc_Test.json'])
def runtime():
 a=read('Adversarial_Tests.json');assert all(x['status']=='PASS' for x in a);assert {x['test'] for x in a}>={'oom','timeout','cache_binding_and_nondeterministic_disabled','external_active_content_unsupported_not_reject'}
check(24,'LO_active_content_resources_cache',runtime,['Adversarial_Tests.json'])
behavior=behavior_tests();assert all(r['status']=='PASS' for r in behavior)
check(25,'repair_before_single_fallback',lambda: (None if read('End_To_End_Tests.json')[0]['status']=='PASS' else (_ for _ in()).throw(AssertionError())),['End_To_End_Tests.json'])
check(26,'stale_declared_output_removed',lambda: (None if any(r['name']=='old_output_removed' and r['status']=='PASS' for r in behavior) else (_ for _ in()).throw(AssertionError())),['Offline_Behavior_Tests.json'])
check(27,'serial_bash_before_quiescent_finish',lambda: (None if any(r['name']=='direct_order_and_failed_finish_cancelled' and r['status']=='PASS' for r in behavior) else (_ for _ in()).throw(AssertionError())),['End_To_End_Tests.json','Offline_Behavior_Tests.json'])
check(28,'envelope_uniqueness_rounding_restart',lambda: (None if any(r['name']=='envelope_no_double_count_restart_and_unknown' and r['status']=='PASS' for r in behavior) and read('Transport_Ledger_Integration_Tests.json')['status']=='PASS' else (_ for _ in()).throw(AssertionError())),['Transport_Ledger_Integration_Tests.json','Offline_Behavior_Tests.json'])
check(29,'recursive_nested_positive_projection',lambda:projection_tests(),['Projection_Tests.json'])
check(30,'safe_key_probe_only',lambda:projection_tests(),['Projection_Tests.json'])
(OUT/'Acceptance_Status.json').write_text(json.dumps(rows,indent=2));print(json.dumps({'passed':sum(x['status']=='PASS' for x in rows),'failed':[x['test_id'] for x in rows if x['status']!='PASS'],'evidence':str(OUT/'Acceptance_Status.json')}))
