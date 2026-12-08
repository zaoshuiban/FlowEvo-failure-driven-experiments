"""Synthetic-only local acceptance. No API, scoring, or Future task reads."""
import argparse,contextlib,copy,hashlib,io,json,os,shlex,subprocess,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo import compiled_v32 as v,compiled_v32_executor as e
from failure_evo.spreadsheet_domain import DockerPool,canonical,digest
from spreadsheet_w2_fixtures import read,save

OUT=ROOT/'runs/compiled_v32_resilience_20261208'
IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'
# Old synthetic fixture only. No historical task workbook, no Future access.
FIXTURE=ROOT/'runs/compiled_v3_router_dev_20261207/zero_api_retry01/fixtures/correct.xlsx'
PUBLIC=dict(id='synthetic-timeout',group_id='synthetic',instruction='Set a value in Sheet!A1 and save output.xlsx.',
            instruction_type='Cell-Level Manipulation',answer_position='A1',input_sha256='synthetic')


def response(value):
    return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[
        {'id':'mock','type':'function','function':{'name':'deliver_workflow','arguments':canonical(value)}}]}}],
        'usage':{'prompt_tokens':10,'completion_tokens':10}}


class FakeDocker:
    def __init__(self,*,old_present=False,remove_works=True,echo_ok=True,server_ok=True):
        self.old_present=old_present;self.remove_works=remove_works;self.echo_ok=echo_ok;self.server_ok=server_ok;self.calls=[]
    def __call__(self,argv,**kw):
        self.calls.append(argv);code=0;out=err=b''
        if argv[:3]==['docker','container','ls']:
            if 'name=^/old$' in argv and self.old_present:out=b'123 running\n'
        elif argv[:3]==['docker','rm','-f'] and argv[-1]=='old':
            if self.remove_works:self.old_present=False
            else:code=1;err=b'removal failed\n'
        elif argv[:2]==['docker','run']:
            if self.echo_ok:out=shlex.split(argv[-1])[1].encode()
            else:code=125;err=b'echo worker unavailable\n'
        elif argv[:2]==['docker','version']:
            if self.server_ok:out=b'27.0\n'
            else:code=1;err=b'cannot connect to Docker daemon\n'
        return subprocess.CompletedProcess(argv,code,out,err)


class Tests(unittest.TestCase):
    def test_full_cleanup_streams_and_return_code(self):
        with tempfile.TemporaryDirectory() as d:
            stdout=b'x'*20000+b'\xff';stderr=b'AttributeError: synthetic\n'*1000
            rec=e.logged_process(['synthetic'],Path(d)/'record',timeout=5,
                runner=lambda *a,**kw:subprocess.CompletedProcess(a[0],23,stdout,stderr))
            self.assertEqual(rec['exit_code'],23);self.assertFalse(rec['truncated'])
            self.assertEqual(Path(rec['stdout_path']).read_bytes(),stdout);self.assertEqual(Path(rec['stderr_path']).read_bytes(),stderr)
            self.assertEqual(rec['stdout_sha256'],hashlib.sha256(stdout).hexdigest())

    def test_cleanup_timeout_partial_is_not_success(self):
        def fail(*a,**kw):raise subprocess.TimeoutExpired(a[0],5,output=b'partial',stderr=b'error partial')
        with tempfile.TemporaryDirectory() as d:
            rec=e.logged_process(['synthetic'],Path(d)/'record',timeout=5,runner=fail)
            self.assertIsNone(rec['exit_code']);self.assertEqual(rec['exception']['type'],'TimeoutExpired')
            self.assertFalse(rec['output_complete'])
            self.assertEqual(Path(rec['stdout_path']).read_bytes(),b'partial')

    def test_cleanup_disappearing_proc_not_fatal(self):
        with patch('os.listdir',return_value=['1','999']),patch('os.stat',side_effect=FileNotFoundError),patch('os.kill') as kill,contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as raised:exec(e.CLEANUP,{})
        self.assertEqual(raised.exception.code,0);kill.assert_not_called()
        self.assertIn(999,json.loads(out.getvalue())['vanished'])

    def test_cleanup_permission_error_remains_failure(self):
        with patch('os.listdir',return_value=['999']),patch('os.stat',side_effect=PermissionError('denied')),patch('os.kill') as kill,contextlib.redirect_stdout(io.StringIO()) as out:
            with self.assertRaises(SystemExit) as raised:exec(e.CLEANUP,{})
        self.assertEqual(raised.exception.code,1);kill.assert_not_called();self.assertTrue(json.loads(out.getvalue())['errors'])

    def test_healthy_daemon_isolates_only_failed_episode(self):
        with tempfile.TemporaryDirectory() as d:
            fake=FakeDocker(old_present=True);r=e.recover_episode(['old'],IMAGE,Path(d)/'recovery',runner=fake)
            self.assertEqual(r['batch_action'],'CONTINUE');self.assertTrue(r['old_container_absent']['old'])
            self.assertEqual(sum(c[:2]==['docker','run'] for c in fake.calls),1)
            run=next(c for c in fake.calls if c[:2]==['docker','run'])
            self.assertIn('never',run);self.assertNotIn('--mount',run)
            incomplete={'status':'INCOMPLETE','score':{'verdict':'INCOMPLETE'},'executor_recovery':r}
            executed=[];recorded=[]
            def execute(i):executed.append(i);return incomplete if i==1 else {'status':'FAIL'}
            verdict=e.run_batch([1,2],execute,lambda i,r:recorded.append((i,r)))
            self.assertEqual(executed,[1,2]);self.assertEqual(len(recorded),2);self.assertEqual(verdict['batch_action'],'COMPLETED')
            self.assertEqual(recorded[0][1]['status'],'INCOMPLETE')

    def test_daemon_unavailable_breaks_batch(self):
        with tempfile.TemporaryDirectory() as d:
            rec=e.recover_episode(['old'],IMAGE,Path(d)/'recovery',runner=FakeDocker(echo_ok=False,server_ok=False))
            self.assertEqual(rec['batch_action'],'STOP_DOCKER_UNAVAILABLE')
            seen=[]
            result=e.run_batch([1,2],lambda i:{'status':'INCOMPLETE','executor_recovery':rec},lambda i,r:seen.append(i))
            self.assertEqual(seen,[1]);self.assertEqual(result['batch_action'],'STOP_DOCKER_UNAVAILABLE')

    def test_healthy_but_isolation_unknown_does_not_continue(self):
        with tempfile.TemporaryDirectory() as d:
            rec=e.recover_episode(['old'],IMAGE,Path(d)/'recovery',runner=FakeDocker(old_present=True,remove_works=False))
            self.assertTrue(rec['daemon_available']);self.assertEqual(rec['batch_action'],'PAUSE_ISOLATION_OR_HEALTH_UNCONFIRMED')
        with tempfile.TemporaryDirectory() as d:
            rec=e.recover_episode(['old'],IMAGE,Path(d)/'recovery',runner=FakeDocker(echo_ok=False,server_ok=True))
            self.assertEqual(rec['batch_action'],'PAUSE_ISOLATION_OR_HEALTH_UNCONFIRMED')

    def test_unrelated_unknown_send_not_swallowed_or_retried(self):
        seen=[]
        def execute(i):seen.append(i);raise ConnectionError('SEND_UNKNOWN')
        with self.assertRaises(ConnectionError):e.run_batch([1,2],execute,lambda *a:None)
        self.assertEqual(seen,[1]);self.assertEqual(e.batch_action({'status':'INCOMPLETE','reason':'GLOBAL_BUDGET_EXHAUSTED'}),'STOP_UNRESOLVED')
        self.assertEqual(e.batch_action({'status':'LOCKED_UNSCORED','score':{'verdict':'UNVERIFIED'}}),'STOP_UNRESOLVED')
        self.assertEqual(e.batch_action({'status':'NOT_STARTED'}),'STOP_UNRESOLVED')

    def test_timeout_isolation_precedes_probe_contract_fallback(self):
        with tempfile.TemporaryDirectory() as d:
            session=types.SimpleNamespace(timeout_cleanup_failure={'container':'old'})
            with patch.object(v,'_run_compiled',return_value=({'status':'FAIL','reason':'PROBE_READONLY_CONTRACT'},[])):
                result,_=v.run_compiled(PUBLIC,session,None,Path(d),None,None,None)
            self.assertEqual(result['status'],'INCOMPLETE');self.assertEqual(result['reason'],'EXECUTOR_TERMINAL')

    def test_complete_probe_example_actual_parser_and_wire(self):
        lock=v.old.VerifiedCheckLock(PUBLIC['instruction'],{})
        normalized,changes=v.old.normalize_delivery(copy.deepcopy(v.PROBE_EXAMPLE),0,lock)
        self.assertEqual(changes,[]);self.assertEqual(normalized,v.PROBE_EXAMPLE)
        # Run the exact example source with a small fake openpyxl object. No
        # workbook data or external process is needed for its syntax/interface.
        workbook=types.SimpleNamespace(worksheets=[types.SimpleNamespace(title='Synthetic',max_row=2,max_column=1)],close=lambda:None)
        with patch.dict(sys.modules,{'openpyxl':types.SimpleNamespace(load_workbook=lambda *a,**kw:workbook)}),contextlib.redirect_stdout(io.StringIO()) as out:
            exec(v.PROBE_EXAMPLE['script'],{})
        self.assertIn('Synthetic',out.getvalue())
        for index in [0,1]:
            w,b=v.build_compiled_request(PUBLIC,[],index,0,0,200000,32000,[])
            plan=w['tools'][0]['function']['parameters']['properties']['plan']
            self.assertEqual(plan['type'],'object');self.assertIn('inspection',plan['properties'])
            self.assertEqual(b['input_token_upper'],len(canonical(w).encode())+256)
            if index==0:self.assertIn(canonical(v.PROBE_EXAMPLE),w['messages'][0]['content'])
            else:self.assertEqual(w['tools'][0]['function']['parameters']['properties']['kind']['enum'],['workflow'])
        with self.assertRaises(v.old.v2.DeliveryError):v.old.normalize_delivery(v.PROBE_EXAMPLE,1,lock)
        wrong={**v.PROBE_EXAMPLE,'plan':'read metadata'}
        with self.assertRaises(v.old.v2.DeliveryError) as err:v.old.normalize_delivery(wrong,0,lock)
        self.assertEqual(err.exception.detail['error_code'],'PLAN_TYPE')

    def test_v31_globals_and_no_future_loader(self):
        core=v.old.v2.CompiledEpisode;builder=v.old.build_compiled_request
        v.build_compiled_request(PUBLIC,[],0,0,0,200000,32000,[])
        self.assertIs(v.old.v2.CompiledEpisode,core);self.assertIs(v.old.build_compiled_request,builder)
        self.assertEqual(v.old.VERSION,'compiled-v3.1-router-1')
        for module in [v,e]:
            txt=Path(module.__file__).read_text()
            self.assertNotIn('Future196',txt);self.assertNotIn('configured_api_key',txt)

    def test_real_router_mock_timeout_then_next_task(self):
        class FakeSession(e.CompiledEpisode):
            def __enter__(self):
                self.name='old';self.calls=0;self.archive.mkdir(parents=True);return self
            def __exit__(self,*a):pass
            def workspace_state(self):return {'status':'COMPLETE','files':[],'fingerprint':'empty'}
            def execute_workflow(self,script,*a):
                if script=='# synthetic timeout':
                    self.timeout_cleanup_failure={'container':self.name,'script_exit_code':124,'cleanup_evidence':'mock'}
                    return {'status':'TIMEOUT','exit_code':124,'terminal':True},{'fresh':False}
                return {'status':'COMPLETED','exit_code':0},{'fresh':True,'cleared_before_execution':True,'script_exit_code':0}
            def artifact(self,*a):return FIXTURE
        class Guard:
            def __init__(self,*a):pass
            def check(self,*a):return {'status':'PASS','candidate_sha256':digest(FIXTURE),'evidence_path':'mock'}
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);source=root/'source';source.mkdir();(source/'input.xlsx').write_bytes(FIXTURE.read_bytes());seen=[];recorded=[];metered=[]
            def execute(i):
                def req(w,b,k,stage):
                    seen.append((i,k,stage))
                    return response({'kind':'workflow','plan':{'output_file':'/workspace/output.xlsx'},'script':'# synthetic timeout' if i==1 else 'pass','public_checks':[]})
                def meter(cap,ident,fn):metered.append(cap);return fn()
                return v.run_router({**PUBLIC,'id':str(i)},source,types.SimpleNamespace(image=IMAGE),req,root/str(i),meter)
            with patch.object(e,'CompiledEpisode',FakeSession),patch.object(v.old,'GuardService',Guard),patch.object(e.subprocess,'run',side_effect=FakeDocker()):
                result=v.run_batch([1,2],execute,lambda i,x:recorded.append(x))
            self.assertEqual(result['batch_action'],'COMPLETED');self.assertEqual(len(seen),2)
            self.assertEqual(recorded[0]['status'],'INCOMPLETE');self.assertEqual(recorded[0]['batch_action'],'CONTINUE')
            self.assertEqual(recorded[1]['status'],'LOCKED_UNSCORED');self.assertEqual(metered,['executor_recovery'])


def unit():
    with patch('subprocess.run',side_effect=AssertionError('NO_EXTERNAL_EXECUTION')),patch('subprocess.check_output',side_effect=AssertionError('NO_EXTERNAL_EXECUTION')):
        r=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(Tests))
    save(OUT/'Unit_Acceptance.json',dict(passed=r.wasSuccessful(),tests=r.testsRun,failures=len(r.failures),errors=len(r.errors),
        model_requests=0,worker_calls=0,official_scores=0,future_task_files_opened=0))
    return r.wasSuccessful()


def docker(label='local_docker'):
    assert label.replace('_','').isalnum()
    target=OUT/label;target.mkdir(parents=True,exist_ok=False)
    source=target/'public_empty';source.mkdir()
    pool=DockerPool(IMAGE,target/'slots',1)
    class Fast(e.CompiledEpisode):script_seconds=.2
    class Failed(Fast):cleanup_code="import sys; print('injected cleanup stdout'); print('injected cleanup stderr', file=sys.stderr); sys.exit(23)"
    with Fast(pool,source,target/'recoverable',skill_package=None,run_id=OUT.name,episode_id='synthetic_recoverable',arm='fixture') as session:
        r1=session.bash('sleep 5');r2=session.bash('printf still_alive')
    assert r1['exit_code']==124 and r1['cleanup_completed'] and not r1['terminal']
    assert r2['exit_code']==0 and r2['stdout']=='still_alive'
    with Failed(pool,source,target/'isolated',skill_package=None,run_id=OUT.name,episode_id='synthetic_failed_cleanup',arm='fixture') as session:
        r3=session.bash('sleep 5');name=session.name
    assert r3['terminal'] and not r3['cleanup_completed']
    cleanup=read(Path(r3['cleanup_evidence']))
    assert cleanup['exit_code']==23 and cleanup['stdout']=='injected cleanup stdout\n' and cleanup['stderr']=='injected cleanup stderr\n'
    recovery=e.recover_episode([name],IMAGE,target/'health_recovery')
    assert recovery['batch_action']=='CONTINUE' and recovery['old_container_absent'][name]
    save(target/'Acceptance.json',dict(passed=True,model_requests=0,official_scores=0,
        synthetic_episode_containers=2,health_probe_containers=1,container_starts=3,script_dispatches=3,
        health_dispatches=1,future_task_files_opened=0,script_timeout_for_test_seconds=.2,
        production_script_timeout_seconds=e.CompiledEpisode.script_seconds,
        source_sha256={str(Path(m.__file__).relative_to(ROOT)):digest(Path(m.__file__)) for m in [v,e]},
        shortened_limits_only_in_test_subclasses=True,cleanup_nonzero=cleanup['exit_code'],recovery=recovery))
    print('Local Docker acceptance passed: 2 synthetic episode containers + 1 echo health container; no API/scoring/Future.')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['unit','docker']);ap.add_argument('--label',default='local_docker');a=ap.parse_args()
    if a.command=='unit':raise SystemExit(not unit())
    docker(a.label)
