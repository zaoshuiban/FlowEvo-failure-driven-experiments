import json,sys,time,hashlib,tempfile,subprocess
from pathlib import Path
from .state import Stage,atomic
from .accounting import Accounts
from .transport_adapter import ModelTransport
from .mock_transport import factory,seal_network
from .offline_gate import OfflineGate
from .paired_runner import PilotRunner
from .evolution import Evolution
from .execution_session import Session
from .local_dispatch import configure,run
from .baseline import h0_config
ROOT=Path(__file__).resolve().parents[4];PREP=ROOT/'runs/autoharness_evo_v12_phase0_20261208'
def main():
 out=Path(sys.argv[1]);out.mkdir(parents=True,exist_ok=True);configure(out/'Local_Dispatch.jsonl');seal_network()
 import socket
 try:socket.create_connection(('127.0.0.1',9))
 except PermissionError:pass
 else:raise AssertionError('network socket was not blocked')
 image=json.loads((PREP/'Guard_Runtime_Freeze.json').read_text())['image'];fixture=PREP/'synthetic/input.xlsx';inputsha=hashlib.sha256(fixture.read_bytes()).hexdigest()
 auth={'confirmed_sha':'a'*64,'ignition':'正式点火启动','absolute_deadline':int(time.time())+43200};stage=Stage(out/'mock_phase.json','a'*64,auth,ignite=True,mock=True);accounts=Accounts(out/'ledgers',stage);transport=ModelTransport(accounts,out,mock_factory=factory)
 manifest={'records':[{'task_id':'synthetic_pass_'+str(i),'official_outcome':'PASS','artifact_readable':True} for i in range(65)]+[{'task_id':'synthetic_fail_'+str(i),'official_outcome':'FAIL','artifact_readable':True} for i in range(17)]};public={};gate=OfflineGate(manifest,PREP,public,image,out/'offline',fixture)
 queue=[{'task_id':'synthetic_'+str(i),'arm':arm} for i in range(24) for arm in ('champion','candidate')]
 def loader(tid):return {'input_path':str(fixture),'input_sha':inputsha,'public_meta':{'public_instruction':'Synthetic fixture: copy the input workbook to output.xlsx','public_input_roles':['input.xlsx'],'public_output_contract':{'output_file':'output.xlsx'}},'mock_label':'PASS'}
 pilot=PilotRunner(transport,queue,loader,image,out/'pilot',mock=True)
 h0=h0_config(image)
 packets=[{'body':{'model':'deepseek-v4-pro','stream':True,'stream_options':{'include_usage':True},'thinking':{'type':'enabled'},'reasoning_effort':'high','max_tokens':32768,'messages':[{'role':'system','content':'Synthetic protocol rehearsal only'},{'role':'user','content':json.dumps({'examples':[],'scope':'synthetic fixtures only'})}]}} for _ in range(3)];imported=None;evo=Evolution(transport,gate,pilot,packets,h0,out/'evolution',imported=imported);result=evo.run();log=json.loads((out/'evolution/Evolution_Log.json').read_text())
 assert len(log)==3 and log[0]['revision_calls']==1 and log[0]['promoted']
 receipts=[json.loads(p.read_text()) for p in (out/'offline').rglob('selftest_*_receipt.json')]
 assert receipts and all(r['status']=='PASS' and 'debug' in r['stdout'] for r in receipts)
 assert all(r['aggregate']['complete'] for r in log);assert len(accounts.requests('teacher'))==(3 if imported else 4);assert len(accounts.requests('actor'))==168
 if imported:
  assert 'teacher_r1_initial' not in accounts.requests('teacher')
  assert log[0]['initial_proposal_source']=='IMPORTED_PAID_RECEIPT' and log[0]['candidates'][0]['error_code']=='DIRECT_REPAIRS'
 # Stage restart in a separate interpreter reads same epoch without extending it.
 code='from '+__package__+'.state import Stage;import json,sys; a=json.loads(sys.argv[2]);s=Stage(sys.argv[1],"a"*64,a,mock=True);print(s.data["deadline"])'
 p=run([sys.executable,'-c',code,str(stage.path),json.dumps(auth)],capture_output=True,text=True,timeout=20,kind='restart_test');assert p.returncode==0 and int(p.stdout)==stage.data['deadline']
 # Independent fault branch must stop and keep the entire uncertain reservation.
 fault=out/'unknown';fault.mkdir();s=Stage(fault/'phase.json','a'*64,auth,ignite=True,mock=True);a=Accounts(fault/'ledgers',s);a.batch_admit('fault');a.open_episode('unknown_episode');t=ModelTransport(a,fault,mock_factory=factory)
 body={'model':'deepseek-flash','thinking':{'type':'disabled'},'temperature':0,'max_tokens':8192,'stream':False,'messages':[{'role':'user','content':'SIMULATE_SEND_UNKNOWN'}]}
 try:t.request('actor','unknown_episode','unknown_q',body)
 except Exception as exc:assert type(exc).__name__=='SendUnknown'
 else:raise AssertionError('unknown did not stop')
 assert s.reload()['stopped']=='SEND_UNKNOWN' and a.occupied()==98400
 try:a.close_episode('unknown_episode')
 except ValueError:pass
 else:raise AssertionError('unknown envelope released')
 # HTTP -> neutral compiled executor -> real timeout -> one physical echo recovery.
 from .neutral_executor import execute
 from .scorer_bridge import ScorerBridge
 recovery_dir=out/'recovery';recovery_dir.mkdir();rs=Stage(recovery_dir/'phase.json','a'*64,auth,ignite=True,mock=True);ra=Accounts(recovery_dir/'ledgers',rs);ra.batch_admit('recovery');ra.open_episode('timeout_episode');rt=ModelTransport(ra,recovery_dir,mock_factory=factory)
 topology=dict(h0['topology'],mode='compiled',max_script_turns=1)
 recovered=execute(topology,rt,'timeout_episode',{'public_instruction':'SYNTHETIC_TIMEOUT_WORKLOAD'},fixture,image,recovery_dir/'episode',None,ScorerBridge(recovery_dir/'score',mock=True),session_options={'script_seconds':.1})
 assert recovered['state']=='INCOMPLETE' and recovered['recovery_dispatches']==1
 assert not (recovery_dir/'score/Score_Intent.json').exists()
 ra.close_episode('timeout_episode');atomic(recovery_dir/'Recovery_Result.json',recovered)
 atomic(out/'Mock_Readiness_Result.json',{'status':'PASS','rounds':3,'pilot_episodes':144,'synthetic_only_no_real_task_bodies':True,'selftests_allow_print':True,'persisted_selftest_receipts':len(receipts),'mock_teacher_requests':3 if imported else 4,'reused_round1_receipt':bool(imported),'reused_acquisition_cost_microusd':imported.acquisition_cost if imported else 0,'round1_initial_send_absent':'teacher_r1_initial' not in accounts.requests('teacher') if imported else False,'mock_actor_requests':168,'actual_model_api':0,'actual_teacher_api':0,'official_scoring':0,'socket_network':'DENIED_IN_PARENT_AND_SPAWNED_PEERS','restart_deadline_unchanged':True,'unknown_reservation_retained':True,'recovery_plus_one':True,'h_auto':result,'teacher_spend_microusd_simulated':sum(a_['usage_upper']['cost_upper_microusd'] for a_ in accounts.requests('teacher').values()),'actor_spend_microusd_simulated':sum(a_['usage_upper']['cost_upper_microusd'] for a_ in accounts.requests('actor').values())});print('PASS three-round socket-blocked execution-closure rehearsal')
if __name__=='__main__':main()
