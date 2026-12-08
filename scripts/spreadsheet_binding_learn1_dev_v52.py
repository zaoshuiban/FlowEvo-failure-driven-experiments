"""One explicitly authorized Learn revision, then the original conditional Dev40.

New ledger/namespace, shared $10 aggregate ceiling and original absolute clock.
No old record edits, host algorithm repair, further revisions, or Future reads.
"""
import argparse, copy, fcntl, hashlib, json, math, shutil, sys, tempfile, time, types, unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import spreadsheet_binding_dev_v52 as parent
import retry_spreadsheet_binding_dev_v52_once as retry
import spreadsheet_w2_binding_profile_v1 as validation
import test_spreadsheet_binding_dev_v52 as shared_tests
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.spreadsheet_domain import DockerPool,canonical,digest
from failure_evo.runtime import BudgetExhausted
from spreadsheet_w2_fixtures import read,save,BINDING

OUT=ROOT/'runs/spreadsheet_binding_learn1_dev_v52_20261205'
REPORT=ROOT/'reports/spreadsheet_binding_learn1_dev_v52_20261205'
OLD=parent.OUT
PRIOR=retry.OUT/'live/teacher'/BINDING/'learn_0_retry_01'
RID='teacher/'+BINDING+'/learn_1'

def clone(fn,env):
    result=types.FunctionType(fn.__code__,env,fn.__name__,fn.__defaults__,fn.__closure__)
    result.__kwdefaults__=fn.__kwdefaults__
    return result

def prepare():
    parent_sha=parent.verify(); retry_sha=retry.verify()
    assert not OUT.exists() and not (OLD/'live/dev').exists() and not (retry.OUT/'live/dev').exists()
    OUT.mkdir();REPORT.mkdir()
    rows=retry.ledger_rows();states,_=UsageUpperBudget._state(rows)
    known=sum(r['usage_upper']['cost_upper_microusd'] for r in states.values() if 'usage_upper' in r)
    unknown=sum(r['cost_upper_microusd'] for r in states.values() if r['status']=='unknown')
    assert known==220097 and unknown==429513
    deadline=rows[0]['payload']['deadline'];assert deadline-time.time()>640
    protocol=copy.deepcopy(read(OLD/'Protocol.json'))
    protocol.update(run_id=OUT.name,teacher_max=1,local_probe_total_max=18,
        preparation_worker_max=0,candidate_validation_worker_max=18,
        usd_cap=(10000000-known-unknown)/1000000,
        deadline=datetime.fromtimestamp(deadline,ZoneInfo('Asia/Shanghai')).isoformat(),
        online_wall_seconds=math.floor(deadline-time.time()),
        validation='Same 13 matrix dispatches +4 public scoped source probes +1 compiled binding; profile type mismatch is explicit FAIL.',
        validation_version=validation.VERSION,
        acquisition_failure='Stop after the single learn_1. No further Teacher and no formula-only Dev.',
        all_miss_full_token_upper_usd=None,
        accounting={'aggregate_parent_and_supplement_cap_microusd':10000000,
            'prior_known_upper_microusd':known,'prior_unknown_reserved_microusd':unknown,
            'prior_ledger':str((OLD/'live/budget.jsonl').relative_to(ROOT)),
            'prior_ledger_sha256':digest(OLD/'live/budget.jsonl'),'original_deadline_epoch':deadline,
            'new_ledger_cap_microusd':10000000-known-unknown,
            'clock_reset':False,'prior_unknown_released':False},
        user_authorized_scope='2026-12-05 user explicitly requests one learn_1 revision with the 17 real feedback records, then conditional original Dev40; retain original $10 aggregate ceiling.',
        ancestry={'parent_sha256':parent_sha,'retry_sha256':retry_sha})
    for section in ('fixtures','source_checks'):shutil.copytree(OLD/section,OUT/section)
    for name in ('Formula_Candidate.json','Schedule.json','Dev_Metadata.json','Dev_Record_Index.json','Exit_Gate.json'):
        shutil.copyfile(OLD/name,OUT/name)
    audit=[]
    val=read(PRIOR/'validation/Validation.json')
    feedback=copy.deepcopy(val)
    for group,cases in val['public_case_feedback'].items():
        for case in cases:
            receipt=Path(case['receipt']);record=read(receipt.parent/'Candidate_Result.json')
            result=record.get('result',{}); profile=result.get('profile')
            if profile is not None:
                parsed=json.loads(profile) if isinstance(profile,str) else profile
                audit.append({'group':group,'test_id':case['test_id'],'actual_type':type(profile).__name__,
                    'is_complete_json_object_text':isinstance(profile,str) and isinstance(parsed,dict),
                    'decoded_object_keys_for_inspection_only':list(parsed) if isinstance(parsed,dict) else None,
                    'raw_profile_utf8_sha256':hashlib.sha256(profile.encode()).hexdigest() if isinstance(profile,str) else None,
                    'original_result_path':str((receipt.parent/'Candidate_Result.json').relative_to(ROOT)),
                    'original_result_sha256':digest(receipt.parent/'Candidate_Result.json'),
                    'original_score_not_changed':True,'candidate_not_normalized':True})
    save(OUT/'Profile_Inspection.json',audit)
    save(OUT/'Profile_Return_Structure.json',validation.PROFILE_STRUCTURE)
    feedback['new_revision_guidance']={
        'provenance':'17 archived actual Worker receipts plus explicit host return-type diagnosis; no private gold or future tasks.',
        'profile_structure':validation.PROFILE_STRUCTURE,
        'profile_observed':'Both profile returns are JSON object text, not free prose. Return that structure as a dict, without json.dumps; do not change the original archived files.',
        'oracle_exception':'profile_ambiguity original ORACLE_NOT_EVALUABLE is a host .get-on-string exception, NOT a candidate math failure. New oracle explicitly rejects that type before field checks.',
        'source_50811':'Dependent reference mismatch messages followed the wrong profile type; do not assume independent mathematical errors in all reported fields.',
        'duplicate_off':'Actual guard-on correctly DECLINEd. Guard-off wrote only the first duplicate target row, leaving B3 wrong and reporting a matching row as unmatched. Fixed fixture expects B2=10 AND B3=10 and unmatched_rows=[]. Keep the guard-on rejection; guard-off must faithfully perform the frozen diagnostic key mapping for all target rows.',
        'preserve_tests':'All original fixtures, values, references and guards remain. No case deletion, range reduction, or host repairs.',
        'scope':'Submit one complete replacement; no further revision will be sent.'}
    save(OUT/'Archived_Public_Feedback.json',feedback)
    content=(PRIOR/'validation/formal_content.txt').read_text()
    wire=parent.revision_wire(read(OLD/'teacher_previews'/f'{BINDING}.json'),content,feedback)
    save(OUT/'teacher_previews'/f'{BINDING}.json',wire)
    bound=parent.capacity(wire);save(OUT/'Teacher_Capacity.json',bound)
    teacher_upper=math.ceil(bound['wire_bytes_plus_256']*1.32+32768*3.96)
    protocol['all_miss_full_token_upper_usd']=(known+unknown+teacher_upper)/1e6+80*.0984
    assert protocol['all_miss_full_token_upper_usd']<10
    save(OUT/'Protocol.json',protocol)
    pins={}
    for tree in (OLD/'live',OLD/'postrun',retry.OUT):
        for p in tree.rglob('*'):
            if p.is_file() and p.suffix!='.lock':pins[str(p.relative_to(ROOT))]=digest(p)
    save(OUT/'Original_Record_Pins.json',pins)
    shared={}
    for name in ('formula_host','loop_host','two_package_mock'):
        shared[name]=[{'path':str(p.relative_to(ROOT)),'sha256':digest(p)} for p in (OLD/'zero_api'/name).rglob('*') if p.is_file()]
    save(OUT/'Shared_Guardrail_Evidence.json',{'runtime':parent.common.VERSION,'interface':parent.policy.VERSION,
        'stdout_wire_bytes':6144,'new_preparation_workers':0,'reused_previous_preparation_workers':6,
        'formula_model_code_sha256':hashlib.sha256(read(OUT/'Formula_Candidate.json')['code'].encode()).hexdigest(),
        'scope':'Existing common mechanics and deployed receipts reused unchanged, not new task outcomes.',
        'evidence':shared})

def verify():
    parent.verify();retry.verify();f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for p,h in f['files'].items():assert digest(ROOT/p)==h,p
    return f['sha256']

def engine():
    return clone(parent.engine,dict(parent.engine.__globals__,OUT=OUT))()

_env=dict(parent._env,OUT=OUT,validate_candidate=validation.validate_candidate,engine=engine)
_env['validate']=clone(parent.recovery.validate,_env)
_teacher=clone(parent.recovery.teacher,_env)

class Runtime(parent.Runtime):
    def __init__(self,authorization):
        sha=verify();p=read(OUT/'Protocol.json');a=read(authorization)
        assert a['approved'] is True and a['protocol_sha256']==sha and a['run_id']==OUT.name
        for k in ('teacher_max','usd_cap','deadline','gate_actor_requests_max','local_probe_total_max'):
            assert a[k]==p[k],k
        assert a['user_approval_reference']
        self.parent_lock=(OLD/'live/runner.lock').open('a+');fcntl.flock(self.parent_lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.live=OUT/'live';self.live.mkdir(exist_ok=False)
        self.lock=(self.live/'runner.lock').open('a+');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        self.deadline=p['accounting']['original_deadline_epoch']
        remaining=math.floor(self.deadline-time.time());assert remaining>=640,'NOT_SENT_TIME_BUDGET'
        self.budget=UsageUpperBudget(self.live/'budget.jsonl',run_id=OUT.name,protocol_hash=sha,
            max_calls=2561,max_tokens=393216+32768+80*232000,max_tools=18+80*129,
            max_cost_microusd=p['accounting']['new_ledger_cap_microusd'],
            token_rate_microusd_per_million=3960000,model_rates={'teacher':[1320000,3960000],'actor':[300000,1200000]},
            tool_cost_upper_microusd=0,max_tool_milliseconds=(18+80*129)*120000,
            tool_milliseconds_upper=120000,wall_seconds=remaining)
        self.pool=DockerPool(parent.base.IMAGE,OUT/'global_slots',1)
        self.local_cap=18;self.local_used=0;self.local_records=[];self.teacher_records=[]
    def send(self,wire,role,rid,*args,**kwargs):
        if role=='teacher':
            assert rid==RID and len(self.teacher_records)==1
            assert wire==read(OUT/'teacher_previews'/f'{BINDING}.json')
        return super().send(wire,role,rid,*args,**kwargs)

def acquire(rt):
    if rt.teacher_records:raise RuntimeError('ONE_REVISION_ONLY_NO_RESEND')
    result,_,folder=_teacher(rt,BINDING,'learn_1',read(OUT/'teacher_previews'/f'{BINDING}.json'))
    qualified=[]
    if result['qualified_local']:
        qualified=[{'candidate':str(folder/'validation/Candidate.json'),'skill_id':BINDING,
                    'source_sha256':result['compiled_binding']['source_sha256']}]
    save(rt.live/'Qualified_Local_Drafts.json',qualified)
    save(rt.live/'Acquisition_Complete.json',{'qualified':len(qualified),'new_teacher_requests':1,
        'combined_parent_teacher_attempts':3,'old_unknown_retained':True,'further_revision_allowed':False})
    return qualified

def formula_candidate():return read(OUT/'Formula_Candidate.json')
dev_tasks=clone(parent.dev_tasks,dict(parent.dev_tasks.__globals__,OUT=OUT))
def run():
    env=dict(parent.run.__globals__,OUT=OUT,Runtime=Runtime,acquire=acquire,
             formula_candidate=formula_candidate,dev_tasks=dev_tasks)
    clone(parent.run,env)(OUT/'User_Authorization.json')
def summarize():clone(parent.summarize,dict(parent.summarize.__globals__,OUT=OUT,verify=verify))()

class Checks(unittest.TestCase):
    def test_old_record_identity_and_profile_contents(self):
        for p,h in read(OUT/'Original_Record_Pins.json').items():self.assertEqual(digest(ROOT/p),h)
        audit=read(OUT/'Profile_Inspection.json');self.assertEqual(len(audit),2)
        self.assertTrue(all(x['is_complete_json_object_text'] for x in audit))
    def test_real_profile_type_rejection_and_other_verdicts_unchanged(self):
        import spreadsheet_w2_validation_v3 as old
        audit=[]
        for group,section in [('counterfactual','fixtures'),('source','source_checks')]:
            specs=read(OUT/section/'Matrix.json')['specifications']
            archived=read(PRIOR/'validation'/group/'Validation.json')
            for row in archived:
                spec=next(s for s in specs if s['test_id']==row['test_id'] and s['variant']==row['variant'])
                output=Path(row['receipt']).parent
                verdict=validation.oracle(spec,OUT/section/spec['fixture'],output,row['guard'])
                if row['test_id'] in ('profile_ambiguity_and_handoff','learn_50811'):
                    self.assertFalse(verdict['passed']);self.assertEqual(verdict['status'],'FAIL')
                    self.assertEqual(verdict['errors'][0]['error_code'],'PROFILE_TYPE_MISMATCH')
                    self.assertEqual(verdict['errors'][0]['expected_path'],'/result/profile')
                else:self.assertEqual(verdict,old.amended_oracle(spec,OUT/section/spec['fixture'],output,row['guard']))
                audit.append({'test_id':row['test_id'],'variant':row['variant'],'guard':row['guard'],
                    'new_local_oracle_verdict':verdict,'new_Worker_executions':0,'original_verdict_unchanged':True})
        save(OUT/'zero_api/Oracle_Replay.json',audit)
    def test_profile_nested_types_and_legitimate_object(self):
        spec=next(s for s in read(OUT/'fixtures/Matrix.json')['specifications'] if s['test_id']=='profile_ambiguity_and_handoff')
        old=PRIOR/'validation/counterfactual/workers/profile_ambiguity_and_handoff/mixed/on'
        with tempfile.TemporaryDirectory() as tmp:
            target=Path(tmp)/'output';shutil.copytree(old,target)
            record=read(target/'Candidate_Result.json');profile=json.loads(record['result']['profile'])
            for value,code in [(None,'PROFILE_TYPE_MISMATCH'),([],'PROFILE_TYPE_MISMATCH'),({},'PROFILE_SHEETS_TYPE'),({'sheets':['x']},'PROFILE_SHEET_TYPE')]:
                record['result']['profile']=value;save(target/'Candidate_Result.json',record)
                self.assertEqual(validation.oracle(spec,OUT/'fixtures'/spec['fixture'],target,True)['errors'][0]['error_code'],code)
            record['result']['profile']=profile;save(target/'Candidate_Result.json',record)
            self.assertTrue(validation.oracle(spec,OUT/'fixtures'/spec['fixture'],target,True)['passed'])
            # Synthetic oracle fixture only. This is not a repaired candidate or new official PASS.
    def test_wire_and_budgets_and_selection(self):
        wire=read(OUT/'teacher_previews'/f'{BINDING}.json');payload=json.loads(wire['messages'][1]['content'])
        self.assertEqual(payload['revision']['previous_formal_content'],(PRIOR/'validation/formal_content.txt').read_text())
        feed=payload['revision']['public_validation_feedback']
        self.assertEqual(sum(len(x) for x in feed['public_case_feedback'].values()),17)
        self.assertIn('PROFILE_TYPE_MISMATCH',(ROOT/'scripts/spreadsheet_w2_binding_profile_v1.py').read_text())
        self.assertEqual(read(OUT/'Schedule.json'),read(OLD/'Schedule.json'))
        self.assertEqual(read(OUT/'Exit_Gate.json'),read(OLD/'Exit_Gate.json'))
        p=read(OUT/'Protocol.json');self.assertLess(p['all_miss_full_token_upper_usd'],10)
        self.assertEqual(p['teacher_max'],1);self.assertEqual(p['local_probe_total_max'],18)
        parent.check_boundary(wire);parent.capacity(wire)
        with self.assertRaisesRegex(RuntimeError,'ONE_REVISION_ONLY'):acquire(types.SimpleNamespace(teacher_records=[1]))

def accept_freeze():
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
    # Pure checks only, plus read-only verification of already archived six Worker dispatches.
    for name in ('test_completed_worker_evidence_and_deployed_identity','test_feedback_cap_preserves_status_and_raw_input',
                 'test_renamed_script_warning_block_and_real_change','test_shared_protocol_identity_and_limits'):
        suite.addTest(shared_tests.PureChecks(name))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    save(OUT/'zero_api/Acceptance.json',{'status':'PASS' if result.wasSuccessful() else 'FAIL',
        'tests':result.testsRun,'model_requests':0,'worker_calls':0,'prior_Worker_evidence_reused':6})
    assert result.wasSuccessful()
    files=dict(read(OUT/'Original_Record_Pins.json'))
    files.update(read(OLD/'Freeze.json')['files'])
    paths=[Path(__file__),Path(validation.__file__)]+[p for p in OUT.rglob('*') if p.is_file()]
    files.update({str(p.relative_to(ROOT)):digest(p) for p in paths})
    sha=hashlib.sha256(canonical(files).encode()).hexdigest();save(OUT/'Freeze.json',{'sha256':sha,'files':files})
    p=read(OUT/'Protocol.json')
    save(OUT/'User_Authorization.json',{'approved':True,'run_id':OUT.name,'protocol_sha256':sha,
        **{k:p[k] for k in ('teacher_max','usd_cap','deadline','gate_actor_requests_max','local_probe_total_max')},
        'user_approval_reference':p['user_authorized_scope'],'shared_cap_microusd':10000000,'Future_authorized':False})
    print(verify())

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['prepare','freeze','verify','run','summarize']);a=ap.parse_args()
    if a.command=='prepare':prepare()
    elif a.command=='freeze':accept_freeze()
    elif a.command=='verify':print(verify())
    elif a.command=='run':run()
    else:summarize()
