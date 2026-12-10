"""Zero-API, synthetic-only complete Phase 2 tests with real isolated Docker."""
import json,sys,time,hashlib,tempfile,importlib,math,copy
from pathlib import Path
from .state import Stage,atomic,digest
from .binding import harnesses,validate_queue,resource_metadata,read_dev_record
from .phase2_accounts import Accounts
from .actor_transport import ActorTransport
from .paired_runner import PairedRunner
from .mock_actor import factory,seal_network
from .scorer_bridge import ScorerBridge
from .statistics import summarize,mcnemar_exact,cluster_bootstrap
from .local_dispatch import configure
from .launcher import freeze_result,check_authorization
from .safety_runtime.network_transport import DEFAULT_POLICY

def main():
    prep=Path(sys.argv[1]).resolve();c=json.loads((prep/'Live_Config.json').read_text());out=Path(tempfile.mkdtemp(prefix='zero_api_',dir=prep));configure(out/'Local_Dispatch.jsonl');seal_network();rows=[]
    # Preparation must never open real Dev inputs/references or the mixed body manifest.
    resources=json.loads(Path(c['resources']).read_text());forbidden={resources['manifest']['path']}|{v[k]['path'] for v in resources['records'].values() for k in ('input','golden')};reads=[]
    def audit(event,args):
        if event=='open' and args and isinstance(args[0],(str,bytes)):
            p=str(Path(args[0]).resolve());reads.append(p)
            if p in forbidden or '/Future/' in p or '/Future196/' in p:raise PermissionError('PREPARATION_FORBIDDEN_BODY_OPEN')
    sys.addaudithook(audit)
    q=json.loads(Path(c['queue']).read_text())['queue'];h=harnesses(c);fixture=Path(c['synthetic_input']);input_sha=hashlib.sha256(fixture.read_bytes()).hexdigest()
    def check(name,fn):
        try:detail=fn();rows.append({'test':name,'status':'PASS','detail':detail})
        except Exception as exc:rows.append({'test':name,'status':'FAIL','error_type':type(exc).__name__})
    def denied(fn,code=None):
        try:fn()
        except (PermissionError,ValueError,RuntimeError) as exc:
            if code:assert str(exc)==code
            return
        raise AssertionError('NOT_REJECTED')
    def setup(name):
        d=out/name;d.mkdir();auth={'confirmed_sha':'b'*64,'ignition':'正式点火启动','absolute_deadline':int(time.time())+50000};s=Stage(d/'Phase2_Deadline.json','b'*64,auth,ignite=True,mock=True);a=Accounts(d/'ledgers',s);t=ActorTransport(a,d,mock_factory=factory);return d,s,a,t
    def loader(tid):return {'input_path':str(fixture),'input_sha':input_sha,'public_meta':{'public_instruction':'Synthetic workbook copy','public_input_roles':['input.xlsx'],'public_output_contract':{'output_file':'output.xlsx'}},'mock_label':'PASS'}
    def teacher():
        d,s,a,t=setup('teacher_disabled');denied(lambda:t.request('teacher','x','x',{}),'PHASE2_TEACHER_DISABLED');denied(lambda:a.requests('teacher'),'PHASE2_TEACHER_DISABLED');denied(lambda:a.reserve('teacher','x','x',1,1,'x',{}),'PHASE2_TEACHER_DISABLED')
        for name in ('teacher_sse_transport_v2','teacher_sse_transport','evolution'):
            denied(lambda n=name:importlib.import_module('failure_evo.autoharness_evo_v12_selftestfix.'+n),'PHASE2_TEACHER_EVOLUTION_DISABLED')
        assert not any('teacher' in p.name for p in (d/'ledgers').iterdir());assert set(a.books)=={'actor'}
    check('teacher_transport_imports_roles_and_ledger_physically_disabled',teacher)
    def time_limits():
        d,s,a,t=setup('time');start=s.data['start'];s.clock=lambda:start+7200;a.check_batch_admission();s.clock=lambda:start+7201;denied(a.check_batch_admission,'PHASE2_WINDOW_36000');s.clock=lambda:start;a.batch_admit('one');a.open_episode('e');s.clock=lambda:start+1161
        denied(lambda:t.request('actor','e','q',{}),'SEND_WINDOW_640');assert not a.requests('actor')
        s.clock=lambda:start+43200-639;denied(lambda:t.request('actor','e','q',{}),'SEND_WINDOW_640')
        auth={'confirmed_sha':'c'*64,'ignition':'正式点火启动','phase':2,'absolute_deadline':100+35999,'actor_cap_microusd':8000000,'teacher_cap_microusd':0,'max_teacher_requests':0,'max_episodes':80,'independent_phase2':True,'future196_authorized':False};denied(lambda:check_authorization(auth,'c'*64,now=100),'PHASE2_WINDOW_36000');auth['absolute_deadline']=36100;check_authorization(auth,'c'*64,now=100)
    check('36000_inclusive_and_both_640_guards_before_send',time_limits)
    def accounting():
        d,s,a,t=setup('accounting');a.check_batch_admission();assert a.occupied()==0;a.batch_admit('b');assert a.occupied()==0;a.open_episode('e');assert a.occupied()==98400
        a.reserve('actor','e','q',100,20,'a'*64,DEFAULT_POLICY);assert a.occupied()==98400;a.reconcile('actor','q',{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120},'c'*64);assert a.occupied()==98400;v=a.finalize_episode('e');assert v['released_unused_envelope_microusd']==98346 and a.occupied()==54;assert a.finalize_episode('e')['already_closed']
        assert a.budget_snapshot()['available_microusd']['actor']==8000000-54
        deadline=s.data['deadline'];again=Stage(s.path,'b'*64,{'confirmed_sha':'b'*64,'ignition':'正式点火启动','absolute_deadline':s.data['absolute_deadline']},mock=True);assert again.data['deadline']==deadline
        assert a.books['actor'].config['max_cost_microusd']==8000000
    check('independent_8USD_atomic_envelopes_no_double_debit_no_restart_extension',accounting)
    def unknown():
        d,s,a,t=setup('unknown');calls=[]
        def load(tid):
            calls.append(tid);v=loader(tid);v['public_meta']['public_instruction']='SIMULATE_SEND_UNKNOWN';return v
        try:PairedRunner(t,q,load,c['image'],d/'paired',mock=True).run(h)
        except Exception as exc:assert type(exc).__name__=='SendUnknown'
        else:raise AssertionError('SEND_UNKNOWN_NOT_STOPPED')
        assert len(calls)==1 and s.reload()['stopped']=='SEND_UNKNOWN';b=a.budget_snapshot();assert b['active_episode_count']==1 and b['request_unresolved_reserved_microusd']['actor']>0 and a.occupied()==98400
        atomic(d/'Unknown_Result.json',b)
    check('SEND_UNKNOWN_stops_80_queue_and_preserves_both_reservations',unknown)
    def identity():
        resource_metadata(c);assert len(q)==80 and validate_queue(q)==set(resources['records'])
        denied(lambda:read_dev_record(c,q[0]['task_id']), 'DEV_BODY_REQUIRES_LIVE_AUTHORIZATION')
        denied(lambda:read_dev_record(c,'outside_dev_identity',live_permit=True),'DEV_ONLY')
        bad=copy.deepcopy(q);bad[1]['arm']=bad[0]['arm'];denied(lambda:validate_queue(bad),'PHASE2_PAIR_IDENTITY')
    check('Dev_identity_only_preparation_and_nonDev_read_denied',identity)
    def stats():
        assert mcnemar_exact(0,0)==1 and mcnemar_exact(5,0)==.0625 and mcnemar_exact(1,5)==.21875
        synthetic=[]
        ids=[q[i]['task_id'] for i in range(0,80,2)]
        for x in q:
            i=ids.index(x['task_id']);yes=i<20 if x['arm']=='H0' else i<25
            synthetic.append({**x,'result':{'state':'COMPLETED','official_outcome':'PASS' if yes else 'FAIL'},'cost':100 if x['arm']=='H0' else 60})
        integrity={'no_leakage':True,'no_unresolved_cost':True,'all_isolated':True};r=summarize(q,synthetic,integrity=integrity,draws=1000)
        assert r['paired_table']=={'both_pass':20,'H0_only':0,'H_auto_only':5,'neither_pass':15};assert r['mcnemar_exact_two_sided_p']==.0625 and r['net_gain_tasks']==5 and r['joint_engineering_success']
        assert r['delta_percentage_points']==12.5
        changed=copy.deepcopy(synthetic);changed[0]['result']={'state':'COMPLETED','official_outcome':'UNVERIFIED'};assert not summarize(q,changed,integrity=integrity,draws=100)['joint_engineering_success']
        onegroup=[{'source_group_id':'same','H0':{'pass':i<20,'cost':100},'H_auto':{'pass':i<25,'cost':60}} for i in range(40)]
        boot=cluster_bootstrap(onegroup,200,17);assert boot['groups']==1 and boot['intervals']['delta_rate']['low']==boot['intervals']['delta_rate']['high']==.125
        assert boot==cluster_bootstrap(onegroup,200,17)
        atomic(out/'Statistics_Fixture_Result.json',r)
    check('exact_McNemar_cluster_resampling_and_four_joint_targets',stats)
    def full80():
        d,s,a,t=setup('full80');ids=[q[i]['task_id'] for i in range(0,80,2)]
        def load(tid):
            v=loader(tid)
            if tid==ids[0]:v['public_meta']['public_instruction']='SIMULATE_INVALID_JSON'
            if tid==ids[1]:v['public_meta']['public_instruction']='SIMULATE_TIMEOUT'
            return v
        def options(task,item):return {'script_seconds':.2} if 'SIMULATE_TIMEOUT' in task['public_meta']['public_instruction'] and item['arm']=='H_auto' else None
        results=PairedRunner(t,q,load,c['image'],d/'paired',mock=True,session_options=options).run(h)
        assert len(results)==80 and all(e['state']=='CLOSED' for e in s.reload()['episodes'].values()) and not s.data['stopped'] and s.data['batch'] is None
        auto=[x for x in results if x['arm']=='H_auto'];recovered=next(x for x in auto if x['task_id']==ids[0]);timeout=next(x for x in auto if x['task_id']==ids[1]);assert recovered['result']['official_outcome']=='PASS' and any(e.get('event')=='DELIVERY_FORMAT_ERROR' for e in recovered['result']['events'])
        assert timeout['result']['state']=='INCOMPLETE' and timeout['result']['recovery_dispatches']==1 and timeout['result']['isolation_confirmed']
        b=a.budget_snapshot();assert b['active_episode_count']==0 and b['request_unresolved_reserved_microusd']=={'actor':0} and b['settled_microusd']['actor']==sum(x['cost'] for x in results)==len(a.requests('actor'))*54
        scores=list((d/'paired').glob('*/scoring/Score_Receipt.json'));assert len(scores)==79
        for x in results:
            if x['result']['state']=='COMPLETED':assert x['result']['candidate_sha']==x['result']['scorer_receipt']['candidate_sha']
        result=freeze_result(d,c,{'freeze_sha':'b'*64,'h0_sha':'ab49e193c6f0e928836012265f7829d85167bda49a1cc2ed6e5bccc55b396cdc','h_auto_sha':'ccaf19463fde194a26de45aee1f447b3143931d42387aa6e38b367b8e651b879'},h,q,a,results)
        assert result['model_api']==result['official_scoring']==0 and result['executed_episodes']==80
        # Scorer's durable single-use intent must reject a second call on same candidate.
        done=next(x for x in results if x['result']['state']=='COMPLETED');idx=results.index(done);ep=d/'paired'/f'phase2_episode_{idx:02d}';snap=next((ep/'snapshots').glob('*.xlsx'))
        scorer=ScorerBridge(ep/'scoring',mock=True);denied(lambda:scorer.score({'path':str(snap),'candidate_sha':hashlib.sha256(snap.read_bytes()).hexdigest(),'guard_passed':True,'episode':'synthetic'}),'OFFICIAL_SCORE_ALREADY_CONSUMED')
        return {'episodes':80,'mock_actor_requests':len(a.requests('actor')),'mock_scoring_calls':len(scores),'recovery_plus_one':1,'all_envelopes_closed':True,'budget':b,'evidence':str(d/'Phase2_Result.json')}
    check('full80_real_Docker_mock_HTTP_invalidJSON_timeout_echo_single_score',full80)
    assert not any(p in forbidden or '/Future/' in p or '/Future196/' in p for p in reads)
    result={'status':'PASS' if all(x['status']=='PASS' for x in rows) else 'FAIL','tests':rows,'evidence_dir':str(out),'Dev_body_reads':0,'private_reference_reads':0,'Future_reads':0,'real_model_api':0,'teacher_api':0,'actor_api':0,'official_scoring':0};atomic(prep/'Phase2_Zero_API_Tests.json',result)
    print(json.dumps({'status':result['status'],'tests':len(rows),'failed':[x['test'] for x in rows if x['status']!='PASS'],'evidence':str(prep/'Phase2_Zero_API_Tests.json')}))
    if result['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
