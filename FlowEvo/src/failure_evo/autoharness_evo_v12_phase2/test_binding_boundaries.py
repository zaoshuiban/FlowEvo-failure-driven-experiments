"""Synthetic span/capability and real Docker isolation boundaries, zero paid calls."""
import json,os,time,tempfile,hashlib,sys,copy
from pathlib import Path
from unittest.mock import patch
from . import binding
from .state import atomic,digest,Stage
from .resource_worker import permit
from .launcher import check_authorization
from .mock_actor import seal_network,factory,Connection
from .phase2_accounts import Accounts
from .actor_transport import ActorTransport
from .paired_runner import PairedRunner
from .local_dispatch import configure

class Background(Connection):
    def getresponse(self):
        response=super().getresponse();v=json.loads(response.raw);f=v['choices'][0]['message']['tool_calls'][0]['function']
        if f['name']=='bash':f['arguments']=json.dumps({'command':'nohup sleep 60 >/tmp/bg.log 2>&1 </dev/null & cp /public/input.xlsx /workspace/output.xlsx'})
        from .mock_actor import Response
        return Response(json.dumps(v).encode())
def background_factory(policy,timeout):return Background(policy,timeout)

def main():
    seal_network();prep=Path(sys.argv[1]).resolve();out=Path(tempfile.mkdtemp(prefix='binding_tests_',dir=prep));configure(out/'Local_Dispatch.jsonl');tests=[]
    def check(name,fn):
        try:fn();tests.append({'name':name,'status':'PASS'})
        except Exception as e:tests.append({'name':name,'status':'FAIL','error_type':type(e).__name__})
    def denied(fn,code):
        try:fn()
        except Exception as e:assert str(e)==code;return
        raise AssertionError('NOT_DENIED')
    def span():
        d=out/'span';d.mkdir();record={'id':'synthetic','split':'Dev','group_id':'synthetic_group','input_path':str(d/'input'),'golden_path':str(d/'golden')};raw=json.dumps(record).encode();prefix=b'SYNTHETIC_NOT_DEV_PREFIX';suffix=b'SYNTHETIC_NOT_DEV_SUFFIX';p=d/'records';p.write_bytes(prefix+raw+suffix);s=p.stat();meta={'path':str(p),'ino':s.st_ino,'dev':s.st_dev,'size':s.st_size,'mtime_ns':s.st_mtime_ns};r={'manifest':meta,'records':{'synthetic':{'span':{'offset':len(prefix),'length':len(raw),'sha256':hashlib.sha256(raw).hexdigest()},'input':{'path':record['input_path']},'golden':{'path':record['golden_path']}}}};q=[{'task_id':'synthetic','source_group_id':'synthetic_group'}];calls=[];pread=os.pread
        def bounded(fd,n,offset):calls.append((offset,n));assert(offset,n)==(len(prefix),len(raw));return pread(fd,n,offset)
        with patch.object(binding,'resource_metadata',return_value=(q,r)),patch.object(os,'pread',bounded):
            assert binding.read_dev_record({'run_root':str(d)},'synthetic',live_permit=True)==record
            denied(lambda:binding.read_dev_record({'run_root':str(d)},'outside',live_permit=True),'DEV_ONLY')
        assert calls==[(len(prefix),len(raw))]
        assert len((d/'Dev_Read_Audit.jsonl').read_text().splitlines())==1
    check('single_registered_span_only_and_outside_identity_no_read',span)
    def capability():
        d=out/'cap';d.mkdir();c={'run_root':str(d)};s={'mock':False,'stopped':None,'deadline':time.time()+1000,'freeze_sha':'a'*64};atomic(d/'Phase2_Deadline.json',s);atomic(d/'Run_Capability.json',{'config_sha':digest(c),'freeze_sha':'a'*64});permit(c)
        for field,value in [('mock',True),('stopped','SEND_UNKNOWN'),('deadline',0)]:
            changed=dict(s);changed[field]=value;atomic(d/'Phase2_Deadline.json',changed);denied(lambda:permit(c),'DEV_LIVE_CAPABILITY_REQUIRED')
        atomic(d/'Phase2_Deadline.json',s);atomic(d/'Run_Closed.json',{'closed':True});denied(lambda:permit(c),'DEV_LIVE_CAPABILITY_REQUIRED')
    check('live_capability_mock_expiry_stop_and_closed_run_denied',capability)
    def auth():
        a={'confirmed_sha':'a'*64,'ignition':'正式点火启动','phase':2,'absolute_deadline':50000,'actor_cap_microusd':8000000,'teacher_cap_microusd':0,'max_teacher_requests':0,'max_episodes':80,'independent_phase2':True,'future196_authorized':False}
        check_authorization(a,'a'*64,now=100);denied(lambda:check_authorization(a,'b'*64,now=100),'AUTHORIZATION_SHA_MISMATCH')
        for field,value in [('teacher_cap_microusd',1),('max_teacher_requests',1),('actor_cap_microusd',8000001),('future196_authorized',True)]:
            changed=dict(a);changed[field]=value;denied(lambda:check_authorization(changed,'a'*64,now=100),'AUTHORIZATION_SCOPE')
    check('new_SHA_and_exact_phase2_scope_authorization',auth)
    def isolation():
        c=json.loads((prep/'Live_Config.json').read_text());q=json.loads(Path(c['queue']).read_text())['queue'];h=binding.harnesses(c);fixture=Path(c['synthetic_input']);d=out/'isolation';d.mkdir();auth={'confirmed_sha':'d'*64,'ignition':'正式点火启动','absolute_deadline':int(time.time())+50000};s=Stage(d/'Phase2_Deadline.json','d'*64,auth,ignite=True,mock=True);a=Accounts(d/'ledgers',s)
        t=ActorTransport(a,d,mock_factory=background_factory);loaded=[]
        def load(tid):loaded.append(tid);return {'input_path':str(fixture),'input_sha':hashlib.sha256(fixture.read_bytes()).hexdigest(),'public_meta':{'public_instruction':'Synthetic isolation test'},'mock_label':'PASS'}
        try:PairedRunner(t,q,load,c['image'],d/'paired',mock=True).run(h)
        except RuntimeError as e:assert str(e)=='WORKLOAD_NOT_QUIESCENT'
        else:raise AssertionError('BACKGROUND_NOT_BLOCKED')
        b=a.budget_snapshot();assert len(loaded)==1 and s.reload()['stopped']=='ISOLATION_FAILURE' and b['active_episode_count']==1 and b['active_episode_additional_unused_microusd']>0
        assert not list((d/'paired').glob('*/scoring/Score_Receipt.json'));atomic(d/'Isolation_Budget.json',b)
    check('real_background_process_blocks_snapshot_stops_batch_preserves_envelope',isolation)
    result={'status':'PASS' if all(x['status']=='PASS' for x in tests) else 'FAIL','tests':tests,'evidence_dir':str(out),'model_api':0,'official_scoring':0,'real_Dev_body_reads':0,'Future_reads':0};atomic(prep/'Binding_Boundary_Tests.json',result);print(json.dumps({'status':result['status'],'tests':len(tests),'evidence':str(prep/'Binding_Boundary_Tests.json')}))
    if result['status']!='PASS':raise SystemExit(1)
if __name__=='__main__':main()
