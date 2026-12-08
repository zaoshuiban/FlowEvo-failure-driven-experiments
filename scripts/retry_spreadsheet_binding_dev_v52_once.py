"""Explicit user-authorized one-send supplement. Never reopen unknown IDs.

Shares the original ledger, price limits and RUN_OPENED deadline. The unknown
first send consumes the first of two Teacher slots; this replacement consumes
the last. Only a qualified replacement can enter the already-authorized Dev40.
"""
import argparse,copy,fcntl,hashlib,json,sys,time,types,unittest,tempfile
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import spreadsheet_binding_dev_v52 as parent
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.spreadsheet_domain import DockerPool,canonical,digest
from failure_evo.contracts import fingerprint
from failure_evo.runtime import BudgetExhausted
from spreadsheet_w2_fixtures import read,save,BINDING
P=parent.OUT;OLD=P/'live';OUT=P/'continuation_retry_01'
OLD_ID='teacher/explicit_binding_layout_guard/learn_0'
ROUND='learn_0_retry_01';NEW_ID='teacher/'+BINDING+'/'+ROUND

def ledger_rows(path=OLD/'budget.jsonl'):
    rows=[];previous='0'*64;raw=Path(path).read_bytes();assert raw.endswith(b'\n')
    for line in raw.splitlines():
        row=json.loads(line);value=dict(row);h=value.pop('record_hash')
        assert value['previous_hash']==previous and fingerprint(value)==h
        rows.append(row);previous=h
    return rows

def budget_config(rows):
    return {k:v for k,v in rows[0]['payload']['config'].items() if k not in ('currency','cost_unit')}

def prepare():
    sha=parent.verify();assert not OUT.exists();rows=ledger_rows();states,_=UsageUpperBudget._state(rows)
    assert states[OLD_ID]['status']=='unknown' and states[OLD_ID]['cost_upper_microusd']==429513
    assert sum(x['kind']=='NETWORK_SEND_STARTED' for x in rows)==1
    assert NEW_ID not in states and not (OLD/'dev').exists()
    assert read(OLD/'teacher'/BINDING/'learn_0/http/Executor_Cleanup.json')['stopped']
    assert rows[0]['payload']['deadline']-time.time()>640
    OUT.mkdir()
    wire=read(OLD/'teacher'/BINDING/'learn_0/request.json')
    assert wire==read(P/'teacher_previews'/f'{BINDING}.json')
    save(OUT/'Request.json',wire)
    for name in ('Schedule.json','Dev_Metadata.json'):save(OUT/name,read(P/name))
    prefix=(OLD/'budget.jsonl').read_bytes()
    supplement={'parent_run':P.name,'parent_sha256':sha,'kind':'EXPLICIT_SINGLE_REPLACEMENT_AFTER_SEND_UNKNOWN',
        'user_instruction':'2026-12-05 本会话：重试一次','new_request_id':NEW_ID,'old_request_id':OLD_ID,
        'new_teacher_sends_max':1,'combined_teacher_sends_max':2,'new_revision_sends':0,
        'payload_sha256':hashlib.sha256(canonical(wire).encode()).hexdigest(),
        'shared_parent_usd_cap':10,'new_independent_budget':0,'old_unknown_reserved_usd':.429513,
        'shared_ledger':str((OLD/'budget.jsonl').relative_to(ROOT)),
        'ledger_prefix_bytes':len(prefix),'ledger_prefix_sha256':hashlib.sha256(prefix).hexdigest(),
        'original_deadline_epoch':rows[0]['payload']['deadline'],
        'original_deadline_beijing':datetime.fromtimestamp(rows[0]['payload']['deadline'],ZoneInfo('Asia/Shanghai')).isoformat(),
        'clock_reset':False,'route_or_transport_or_model_change':False,
        'on_complete':'Validate original matrix/source/compiler; no third Teacher. If qualified, original frozen Dev40 B/R once.',
        'on_invalid_or_unqualified':'Stop without Dev; no extra revision.',
        'on_interruption':'Stop. No automatic resend or additional replacement.',
        'Future':'NOT_AUTHORIZED_NOT_STARTED','old_records':'Immutable except append-only original shared ledger.'}
    save(OUT/'Supplement.json',supplement)
    pins={}
    for f in [P/'Freeze.json',P/'User_Authorization.json',OLD/'Interruption.json',P/'postrun/Completion.json',OLD/'Teacher_Dispatches.json']:
        pins[str(f.relative_to(ROOT))]=digest(f)
    for f in (OLD/'teacher'/BINDING/'learn_0').rglob('*'):
        if f.is_file():pins[str(f.relative_to(ROOT))]=digest(f)
    save(OUT/'Original_Record_Pins.json',pins)

def verify():
    parent_sha=parent.verify();s=read(OUT/'Supplement.json');f=read(OUT/'Freeze.json')
    assert parent_sha==s['parent_sha256']
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for p,h in f['files'].items():assert digest(ROOT/p)==h,p
    with (OLD/'budget.jsonl').open('rb') as stream:prefix=stream.read(s['ledger_prefix_bytes'])
    assert hashlib.sha256(prefix).hexdigest()==s['ledger_prefix_sha256']
    rows=ledger_rows();states,_=UsageUpperBudget._state(rows)
    assert states[OLD_ID]['status']=='unknown' and states[OLD_ID]['cost_upper_microusd']==429513
    assert rows[0]['payload']['deadline']==s['original_deadline_epoch']
    return f['sha256']

class Runtime(parent.Runtime):
    def __init__(self,authorization):
        sha=verify();a=read(authorization);s=read(OUT/'Supplement.json');old=read(P/'User_Authorization.json');p=read(P/'Protocol.json')
        assert a['approved'] is True and a['supplement_sha256']==sha and a['parent_sha256']==s['parent_sha256']
        assert a['new_teacher_sends_max']==1 and a['shared_parent_usd_cap']==10 and a['user_approval_reference']
        expected={'run_id':P.name,'protocol_sha256':s['parent_sha256'],'endpoint':p['provider'],
            'teacher_max':2,'actor_max':2560,'local_probes_max':48,'gate_episodes_max':80,'usd_cap':10,
            'online_wall_seconds':p['online_wall_seconds'],'deadline':p['deadline']}
        assert old['approved'] is True and old['user_approval_reference']
        for k,v in expected.items():assert old[k]==v,k
        self.lock=(OLD/'runner.lock').open('a+');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (OUT/'live/Started.json').exists():raise RuntimeError('SINGLE_REPLACEMENT_ALREADY_STARTED')
        rows=ledger_rows();states,_=UsageUpperBudget._state(rows)
        assert NEW_ID not in states and len([x for x in states.values() if x['kind']=='model'])==1
        self.budget=UsageUpperBudget(OLD/'budget.jsonl',**budget_config(rows))
        self.deadline=datetime.fromisoformat(p['deadline']).timestamp()
        if min(self.deadline-time.time(),self.budget.remaining_seconds)<640:raise BudgetExhausted('NOT_SENT_TIME_BUDGET')
        self.live=OUT/'live';self.live.mkdir(exist_ok=False)
        self.pool=DockerPool(parent.base.IMAGE,P/'global_slots',1);self.local_cap=48
        self.local_used=read(P/'zero_api/Acceptance.json')['worker_calls'];self.local_records=[]
        self.teacher_records=copy.deepcopy(read(OLD/'Teacher_Dispatches.json'))
        assert len(self.teacher_records)==1 and self.teacher_records[0]['request_id']==OLD_ID
        save(self.live/'Continuation_Mapping.json',{'old_request':OLD_ID,'old_actual_ledger_state':'UNKNOWN',
            'new_request':NEW_ID,'shared_budget_before':self.budget.snapshot(),'new_independent_budget':False})

    def send(self,wire,role,rid,folder,bound,episode_remaining=None):
        if role=='teacher':
            assert rid==NEW_ID and hashlib.sha256(canonical(wire).encode()).hexdigest()==read(OUT/'Supplement.json')['payload_sha256']
        return super().send(wire,role,rid,folder,bound,episode_remaining)

def acquire_once(rt):
    result,content,folder=parent._teacher(rt,BINDING,ROUND,read(OUT/'Request.json'))
    qualified=[]
    if result['qualified_local']:
        qualified=[{'candidate':str(folder/'validation/Candidate.json'),'skill_id':BINDING,
                    'source_sha256':result['compiled_binding']['source_sha256']}]
    save(rt.live/'Qualified_Local_Drafts.json',qualified)
    save(rt.live/'Acquisition_Complete.json',{'qualified':len(qualified),'Teacher_combined_attempts':2,
        'old_unknown_retained':True,'new_replacement_sends':1,'additional_revision_permitted':False})
    return qualified

def run():
    namespace=dict(parent.run.__globals__);namespace.update(Runtime=Runtime,acquire=acquire_once)
    fn=types.FunctionType(parent.run.__code__,namespace)
    fn(OUT/'User_Authorization.json')

class Checks(unittest.TestCase):
    def test_exact_wire_new_identity_and_remaining_slot(self):
        s=read(OUT/'Supplement.json');self.assertNotEqual(OLD_ID,NEW_ID)
        self.assertEqual(read(OUT/'Request.json'),read(P/'teacher_previews'/f'{BINDING}.json'))
        self.assertEqual(s['combined_teacher_sends_max'],2);self.assertEqual(s['new_teacher_sends_max'],1)
        self.assertEqual(s['new_revision_sends'],0);self.assertFalse(s['clock_reset'])
    def test_original_records_and_plan(self):
        for p,h in read(OUT/'Original_Record_Pins.json').items():self.assertEqual(digest(ROOT/p),h)
        self.assertEqual(read(OUT/'Schedule.json'),read(P/'Schedule.json'))
        self.assertEqual(len(read(OUT/'Schedule.json')['episodes']),80)
        self.assertFalse((OLD/'dev').exists());self.assertEqual(read(OUT/'Supplement.json')['Future'],'NOT_AUTHORIZED_NOT_STARTED')
    def test_same_ledger_unknown_reserve_deadline_and_no_third_send(self):
        rows=ledger_rows();config=budget_config(rows);old_deadline=rows[0]['payload']['deadline']
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'budget.jsonl';path.write_bytes((OLD/'budget.jsonl').read_bytes())
            b=UsageUpperBudget(path,**config);self.assertEqual(b.snapshot()['charged_or_reserved_cost_microusd'],429513)
            b.reserve_network(227084,32768,job_id=NEW_ID,capability='teacher',request_id=NEW_ID,request_hash='test',wire_hash='test',policy=parent.base.DEFAULT_POLICY)
            b.start_connection_attempt(NEW_ID);b.mark_network_send(NEW_ID);b.settle(NEW_ID)
            self.assertEqual(b.snapshot()['charged_or_reserved_cost_microusd'],859026)
            after=ledger_rows(path);self.assertEqual(after[0]['payload']['deadline'],old_deadline)
            self.assertEqual(sum(x['kind']=='RUN_OPENED' for x in after),1)
            with self.assertRaises(ValueError):b.reserve_network(227084,32768,job_id=NEW_ID,capability='teacher',request_id=NEW_ID,request_hash='test',wire_hash='test',policy=parent.base.DEFAULT_POLICY)
            fake=types.SimpleNamespace(teacher_records=[{'skill':BINDING},{'skill':BINDING}])
            with self.assertRaises(BudgetExhausted):parent._teacher(fake,BINDING,'forbidden_third',{})

def freeze_and_authorize():
    tests=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Checks))
    assert tests.wasSuccessful()
    save(OUT/'Acceptance.json',{'status':'PASS','tests':tests.testsRun,'model_requests':0,'Worker':0})
    files=dict(read(OUT/'Original_Record_Pins.json'));files[str(Path(__file__).relative_to(ROOT))]=digest(__file__)
    files.update({str(p.relative_to(ROOT)):digest(p) for p in OUT.iterdir() if p.is_file()})
    sha=hashlib.sha256(canonical(files).encode()).hexdigest();save(OUT/'Freeze.json',{'sha256':sha,'files':files})
    save(OUT/'User_Authorization.json',{'approved':True,'supplement_sha256':sha,'parent_sha256':read(OUT/'Supplement.json')['parent_sha256'],
        'new_teacher_sends_max':1,'shared_parent_usd_cap':10,'user_approval_reference':'2026-12-05 本会话用户明确要求：重试一次。保留原授权条件性 Dev40，不扩费、不重置时间、不增加第三次 Teacher。'})
    print(verify())

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['prepare','verify','run']);a=ap.parse_args()
    if a.command=='prepare':prepare();freeze_and_authorize()
    elif a.command=='verify':print(verify())
    else:run()
