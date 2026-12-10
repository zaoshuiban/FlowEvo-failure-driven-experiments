"""Zero API, real Docker fixtures, serialized mock HTTP + persistent journals."""
import copy,json,sys,time,tempfile,hashlib,subprocess
from pathlib import Path
from .state import Stage,atomic,digest
from .accounting import Accounts,CAP,TEACHER_CAP,ACTOR_CAP
from .baseline import h0_config
from .transport_adapter import ModelTransport
from .actor_fault_mock import factory
from .mock_transport import seal_network
from .paired_runner import PilotRunner
from .neutral_executor import execute,Actor
from .execution_errors import DeliveryFormatError
from .scorer_bridge import ScorerBridge
from .evolution import Evolution
from .local_dispatch import configure
from .run_summary import terminal_summary
from .safety_runtime.network_transport import SendUnknown
ROOT=Path(__file__).resolve().parents[4]
def main():
 out=Path(sys.argv[1]);config=json.loads((out/'Live_Config.json').read_text());image=config['image'];fixture=Path(config['synthetic_input']);inputsha=hashlib.sha256(fixture.read_bytes()).hexdigest();seal_network();work=Path(tempfile.mkdtemp(prefix='executor_regression_',dir=out));configure(work/'Local_Dispatch.jsonl');rows=[]
 def check(name,fn):
  try:fn();rows.append({'test':name,'status':'PASS'})
  except BaseException as exc:rows.append({'test':name,'status':'FAIL','error_type':type(exc).__name__})
 def rejected(fn):
  try:fn()
  except (ValueError,RuntimeError,PermissionError,OSError):return
  raise AssertionError('EXPECTED_REJECTION')
 def setup(name):
  folder=work/name;folder.mkdir();auth={'confirmed_sha':'e'*64,'ignition':'正式点火启动','absolute_deadline':int(time.time())+50000};stage=Stage(folder/'Phase1_Deadline.json','e'*64,auth,ignite=True,mock=True);a=Accounts(folder/'ledgers',stage);t=ModelTransport(a,folder,mock_factory=factory);return folder,stage,a,t
 h0=h0_config(image);cand=copy.deepcopy(h0);cand['topology'].update(mode='compiled',max_script_turns=32,max_repairs=31)
 queue=[{'task_id':'synthetic_'+str(i),'arm':arm} for i in range(24) for arm in ('champion','candidate')]
 def loader(markers):
  def load(tid):return {'input_path':str(fixture),'input_sha':inputsha,'public_meta':{'public_instruction':markers.get(tid,'Synthetic fixture: copy input to output.xlsx'),'public_input_roles':['input.xlsx'],'public_output_contract':{'output_file':'output.xlsx'}},'mock_label':'PASS'}
  return load
 def full_batch():
  folder,stage,a,t=setup('full_batch');p=PilotRunner(t,queue,loader({'synthetic_0':'SYNTHETIC_FORMAT_ONCE','synthetic_1':'SYNTHETIC_NO_OUTPUT','synthetic_2':'SYNTHETIC_FORMAT_ALWAYS'}),image,folder/'pilot',mock=True);result=p.run(1,h0,cand)
  assert result['complete'] and len(result['results'])==48 and result['p0']==24 and result['p1']==22
  recovered=result['results'][1]['result'];no_output=result['results'][3]['result'];failed=result['results'][5]['result']
  assert recovered['state']=='COMPLETED' and a.totals('r1_episode_01')['requests']==2 and recovered['workload_tool_dispatches']==1
  assert any(e['event']=='DELIVERY_FORMAT_ERROR' and e['action']=='REPAIR' for e in recovered['events'])
  assert failed['state']=='EXECUTION_FAILURE' and failed['official_outcome']=='NOT_SCORED' and failed['workload_tool_dispatches']==0
  assert a.totals('r1_episode_05')['requests']==32 and failed['envelope_closure']['released_unused_envelope_microusd']==CAP-a.used('r1_episode_05')
  assert no_output['official_outcome']=='NOT_SCORED' and no_output['state']=='FAILED' and no_output['workload_tool_dispatches']==32
  assert a.totals('r1_episode_03')['requests']==32 and sum(e['event']=='NO_OUTPUT' and e['action']=='REPAIR' for e in no_output['events'])==31
  assert result['results'][6]['result']['state']==result['results'][7]['result']['state']=='COMPLETED'
  assert all(e['state']=='CLOSED' for e in stage.reload()['episodes'].values()) and stage.data['batch'] is None and stage.data['stopped'] is None
  costs=sum(x['cost'] for x in result['results']);assert a.occupied()==costs and len(a.requests('actor'))==135
  snap=a.budget_snapshot();assert snap['active_episode_count']==0 and snap['request_unresolved_reserved_microusd']=={'actor':0,'teacher':0}
  before=a.occupied();again=a.close_episode('r1_episode_05');assert again['already_closed'] and a.occupied()==before
  atomic(folder/'Pilot_Regression_Result.json',{'status':'PASS','episodes':48,'mock_actor_requests':135,'actual_model_api':0,'official_scoring':0,'invalid_format_clean_close':True,'continued_after_episode6':True,'NO_OUTPUT_exactly32_no_intervention':True,'no_double_release':True,'budget':snap})
  evo=Evolution(t,None,None,[],h0,folder/'summary');evo.freeze_result(h0,[],'TEST_ONLY',False);summary=terminal_summary(json.loads((folder/'summary/H_auto.json').read_text()),folder,'e'*64);assert summary['model_api']==0 and summary['budget_status']['active_episode_count']==0
 check('48_episode_batch_format_retry_exhaustion_NO_OUTPUT_continue_exact_release',full_batch)
 def one(name,marker,topology,requests,dispatches):
  folder,stage,a,t=setup(name);a.batch_admit('one');a.open_episode('e');r=execute(topology,t,'e',{'public_instruction':marker},fixture,image,folder/'episode',None,ScorerBridge(folder/'score',mock=True));receipt=a.finalize_episode('e',r['state']);assert receipt['closed'] and r['state']=='COMPLETED' and a.totals('e')['requests']==requests and r['workload_tool_dispatches']==dispatches;atomic(folder/'Result.json',r)
 check('malformed_tool_arguments_local_INVALID_JSON',lambda:one('bad_args','SYNTHETIC_BAD_ARGUMENTS',cand['topology'],2,1))
 check('Direct_shape_error_local_same_tool_contract',lambda:one('direct_bad','SYNTHETIC_FORMAT_ONCE DIRECT_FORMAT_ONCE',h0['topology'],3,1))
 probe=dict(cand['topology'],max_probe_turns=1,max_script_turns=2,max_repairs=1)
 check('probe_tool_calls_readonly_then_script',lambda:one('probe_ok','Synthetic probe fixture',probe,2,2))
 check('probe_format_consumes_only_probe_slot_no_bonus',lambda:one('probe_bad','SYNTHETIC_PROBE_FORMAT',probe,2,1))
 def no_gift():
  folder,stage,a,t=setup('one_attempt');a.batch_admit('one');a.open_episode('e');top=dict(cand['topology'],max_script_turns=1,max_repairs=0);r=execute(top,t,'e',{'public_instruction':'SYNTHETIC_FORMAT_ALWAYS'},fixture,image,folder/'episode',None,ScorerBridge(folder/'score',mock=True));assert r['state']=='EXECUTION_FAILURE' and a.totals('e')['requests']==1 and r['workload_tool_dispatches']==0;assert a.finalize_episode('e',r['state'])['closed']
 check('format_does_not_override_max_repairs_or_stage_limit',no_gift)
 def stopped(name,marker,is_unknown):
  folder,stage,a,t=setup(name);p=PilotRunner(t,queue,loader({'synthetic_0':marker}),image,folder/'pilot',mock=True)
  try:p.run(1,cand,cand)
  except BaseException as e:
   assert isinstance(e,SendUnknown) if is_unknown else isinstance(e,RuntimeError) and str(e)=='WORKLOAD_NOT_QUIESCENT'
  else:raise AssertionError('SAFETY_FAILURE_NOT_STOPPED')
  d=stage.reload();assert len(d['episodes'])==1 and d['episodes']['r1_episode_00']['state']=='ACTIVE' and d['stopped']==('SEND_UNKNOWN' if is_unknown else 'ISOLATION_FAILURE')
  snap=a.budget_snapshot();assert snap['active_episode_count']==1 and a.occupied()==CAP
  assert (snap['request_unresolved_reserved_microusd']['actor']>0) is is_unknown
  assert not (folder/'pilot/r1_episode_01').exists()
  closure=json.loads((folder/'pilot/r1_episode_00/Envelope_Closure.json').read_text());assert closure['closed'] is False
  evo=Evolution(t,None,None,[],h0,folder/'summary');evo.freeze_result(h0,[],d['stopped'],True);cost=json.loads((folder/'summary/Cost_Summary.json').read_text());assert cost['active_episode_full_envelopes_microusd']==CAP and cost['active_episode_additional_unused_microusd']==snap['active_episode_additional_unused_microusd']
  atomic(folder/'Safety_Result.json',{'status':'PASS','stopped':d['stopped'],'budget':snap,'stage_advanced':False,'new_api':0})
 check('SEND_UNKNOWN_stops_batch_preserves_request_and_episode',lambda:stopped('unknown','SYNTHETIC_SEND_UNKNOWN',True))
 check('real_background_process_isolation_failure_stops_and_holds',lambda:stopped('isolation','SYNTHETIC_ISOLATION',False))
 def settled_before_feedback():
  folder,stage,a,t=setup('settlement');a.batch_admit('one');a.open_episode('e');actor=Actor(t,'e',{'public_instruction':'SYNTHETIC_FORMAT_ALWAYS'})
  try:actor.call('compiled')
  except DeliveryFormatError as exc:
   r=a.requests('actor')['e_request_0'];assert r['status']=='settled' and exc.feedback()['event']=='DELIVERY_FORMAT_ERROR';assert not any(m['role']=='assistant' for m in actor.messages)
  else:raise AssertionError('FORMAT_ACCEPTED')
  assert a.finalize_episode('e','EXECUTION_FAILURE')['closed']
 check('usage_settled_before_format_feedback_no_malformed_history',settled_before_feedback)
 def old_state_readonly():
  from .run_summary import disk_budget_status
  old=ROOT/'runs/autoharness_evo_v12_contract_phase1_PENDING_AUTH';stage=json.loads((old/'Phase1_Deadline.json').read_text());b=disk_budget_status(old/'ledgers',stage);assert b['request_unresolved_reserved_microusd']=={'actor':0,'teacher':0} and b['active_episode_additional_unused_microusd']==98196 and b['active_episode_count']==1
  atomic(out/'Old_Run_Budget_Readonly_Audit.json',{'old_state_modified':False,'budget':b})
 check('old_active_envelope_disclosed_without_mutating_old_run',old_state_readonly)
 def known_not_sent():
  from .actor_fault_mock import no_send_factory
  from .safety_runtime.network_transport import DefinitelyNotSent
  folder,stage,a,_=setup('known_not_sent');t=ModelTransport(a,folder,mock_factory=no_send_factory);p=PilotRunner(t,queue,loader({}),image,folder/'pilot',mock=True)
  try:p.run(1,cand,cand)
  except DefinitelyNotSent:pass
  else:raise AssertionError('TRANSPORT_FAILURE_DOWNGRADED')
  assert stage.reload()['stopped']=='NOT_SENT_NO_AUTOMATIC_RETRY' and stage.data['episodes']['r1_episode_00']['state']=='CLOSED'
  assert a.occupied()==0 and a.budget_snapshot()['active_episode_count']==0
  assert len(a.requests('actor'))==1 and next(iter(a.requests('actor').values()))['status']=='not_sent'
 check('known_NOT_SENT_stops_transport_but_releases_unused_episode',known_not_sent)
 def unknown_usage():
  folder,stage,a,t=setup('usage_unknown');p=PilotRunner(t,queue,loader({'synthetic_0':'SYNTHETIC_USAGE_UNKNOWN'}),image,folder/'pilot',mock=True)
  try:p.run(1,cand,cand)
  except RuntimeError as exc:assert str(exc)=='USAGE_UNKNOWN'
  else:raise AssertionError('UNSETTLED_USAGE_DOWNGRADED')
  assert stage.reload()['stopped']=='USAGE_UNKNOWN' and len(stage.data['episodes'])==1
  snap=a.budget_snapshot();assert snap['active_episode_count']==1 and snap['request_unresolved_reserved_microusd']['actor']>0 and a.occupied()==CAP
 check('HTTP200_unknown_usage_remains_fatal_and_reserved',unknown_usage)

 atomic(out/'Actor_Executor_Fix_Tests.json',{'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','tests':rows,'evidence_dir':str(work),'actual_teacher_api':0,'actual_actor_api':0,'official_scoring':0})
 print(json.dumps({'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','tests':len(rows),'failed':[r['test'] for r in rows if r['status']!='PASS'],'evidence':str(out/'Actor_Executor_Fix_Tests.json')}))
 if any(x['status']!='PASS' for x in rows):raise SystemExit(1)
if __name__=='__main__':main()
