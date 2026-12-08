"""No-network tests for authorization, pre-send deadlines and feedback separation."""
import json
import tempfile
import types
from pathlib import Path
import run_spreadsheet_w2_execution as run
from prepare_spreadsheet_w2_execution import OUT,revision_wire,capacity
from spreadsheet_w2_fixtures import read,save,FORMULA


def main():
    checks=[]
    original=(run.OUT,run.verify,run.configured_api_key)
    def no_key():raise AssertionError('NETWORK_ENTRY_REACHED')
    run.configured_api_key=no_key
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp);fake=tmp/'unauthorized';fake.mkdir()
        save(fake/'Freeze.json',{'sha256':'TEST_ONLY'})
        save(fake/'Protocol.json',{'deadline':'2026-12-10T23:59:59+08:00'})
        save(fake/'Authorization_Template.json',{'approved':False,'run_id':'TEST_ONLY'})
        save(tmp/'denied.json',{'approved':False,'run_id':'TEST_ONLY','user_approval_reference':''})
        run.OUT=fake;run.verify=lambda:None
        try:run.Runtime(tmp/'denied.json')
        except PermissionError:checks.append('unapproved run rejects before budget or network')
        else:raise AssertionError('AUTHORIZATION_BYPASS')
        real_protocol=read(original[0]/'Protocol.json');save(fake/'Protocol.json',real_protocol)
        mismatched={'approved':True,'user_approval_reference':'TEST_ONLY_NO_NETWORK',
            'run_id':real_protocol['run_id'],'protocol_sha256':'TEST_ONLY',
            'endpoint':'https://api.deepseek.com/chat/completions','teacher_max':8,
            'actor_max':5504,'local_probes_max':135,'gate_episodes_max':172,'usd_cap':1,
            'online_wall_seconds':86400,'deadline':real_protocol['deadline']}
        save(fake/'Authorization_Template.json',mismatched);save(tmp/'wrong-cap.json',mismatched)
        try:run.Runtime(tmp/'wrong-cap.json')
        except PermissionError as e:assert str(e)=='AUTHORIZATION_MISMATCH_usd_cap'
        else:raise AssertionError('EDITABLE_TEMPLATE_USED_AS_AUTHORITY')
        checks.append('authorization matches immutable protocol, not editable template')
        run.OUT,run.verify=original[:2]
        class Budget:
            remaining_seconds=639
            def reserve_network(self,*a,**k):raise AssertionError('RESERVED_WITHOUT_TIME')
        rt=object.__new__(run.Runtime);rt.budget=Budget();rt.deadline=10**12
        try:rt.send({'max_tokens':32768},'teacher','time-test',tmp/'http',100)
        except run.BudgetExhausted:pass
        else:raise AssertionError('TIME_GUARD')
        assert read(tmp/'Not_Sent.json')['status']=='NOT_SENT_TIME_BUDGET'
        checks.append('639 seconds remaining stops BEFORE reservation/send')
        # A complete reasoning field must never rescue malformed formal content.
        raw={'choices':[{'finish_reason':'stop','message':{'content':'{"code":',
            'reasoning_content':'{"skill_id":"looks_complete_but_is_reasoning"}'}}]}
        result,formal=run.validate(types.SimpleNamespace(),raw,FORMULA,tmp/'parse')
        assert result['root_error']['type']=='JSONDecodeError'
        assert result['root_error']['position']==8 and result['execution']=='NOT_EXECUTED'
        assert result['matrix']==result['source']==result['compiled_binding']=='NOT_EVALUATED'
        initial=read(OUT/'teacher_previews'/f'{FORMULA}.json')
        revision=revision_wire(initial,formal,result)
        body=json.loads(revision['messages'][1]['content'])['revision']
        assert body['public_validation_feedback']['root_error']==result['root_error']
        assert 'looks_complete_but_is_reasoning' not in revision['messages'][1]['content']
        checks.append('parser root cause survives actual complete Teacher wire; reasoning excluded')
        held=read(OUT/'Gate_Metadata_Freeze.json')['heldout14_order'][0]
        try:run.gate_feedback(types.SimpleNamespace(live=tmp),FORMULA,[held])
        except ValueError as e:assert str(e)=='ONLY_UP_TO_TWO_GATE24_CASES'
        else:raise AssertionError('HELDOUT_LEAK')
        checks.append('heldout14 feedback rejected before reading any task or score')
        try:revision_wire(initial,'"'*70000,{'root_error':'large quoted output'})
        except ValueError:checks.append('nested JSON escaping bounded on final wire before send')
        else:raise AssertionError('NESTED_ESCAPING_CAP')
    run.OUT,run.verify,run.configured_api_key=original
    acceptance=read(OUT/'zero_api/Acceptance.json')
    acceptance['checks'].extend({'check':x,'status':'PASS'} for x in checks)
    save(OUT/'zero_api/Acceptance.json',acceptance)
    print({'status':'PASS','checks':len(checks),'model_requests':0,'worker_dispatches':0})


if __name__=='__main__':main()
