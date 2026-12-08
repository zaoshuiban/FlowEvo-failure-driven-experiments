"""Zero-provider acceptance: existing fixtures only; no Dev/Future body reads.

Run pure checks first; --workers also dispatches the bounded Docker fixtures.
Every physical/logical dispatch is retained, including failures and loop blocks.
"""
import argparse,copy,hashlib,json,shutil,sys,tempfile,types,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import spreadsheet_binding_dev_v52 as run
import test_spreadsheet_w2_recovery_v2 as oracle_tests
from failure_evo import spreadsheet_domain_v23 as common
from failure_evo import workflow_interface_v52 as policy
from failure_evo.spreadsheet_domain import canonical,digest,DockerPool
from spreadsheet_w2_fixtures import read,save,BINDING,FORMULA
OUT=run.OUT;ZERO=OUT/'zero_api'

def sha(s):return hashlib.sha256(s.encode()).hexdigest()
def state(script=None,body='print(1)\n',book='book1',other=None):
    files=[{'path':'/workspace/input.xlsx','scheme':'sheet-cell-value-type-formula-v1','content_sha256':book}]
    if script:files.append({'path':'/workspace/'+script,'scheme':'raw-bytes','content_sha256':sha(body)})
    if other:files.append({'path':'/workspace/data.txt','scheme':'raw-bytes','content_sha256':other})
    return {'status':'COMPLETE','files':files,'fingerprint':sha(canonical(files))}
def cmd(name,body='print(1)'):
    return "cd /workspace && cat > "+name+" <<'EOF'\n"+body+"\nEOF\npython "+name
RESULT={'status':'COMPLETED','exit_code':0,'stdout_sha256':sha('1\n'),'stderr_sha256':sha('')}

class PureChecks(unittest.TestCase):
    def test_selected_record_loading_does_not_decode_future_bodies(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/'manifest.json'
            # Synthetic future text is deliberately not valid JSON. Indexing it
            # must not decode its body; only the known metadata ID is inspected.
            path.write_text('{\n  "records": [\n    {\n      "id": "dev",\n      "instruction": "public"\n    },\n    {\n      "id": "future",\n      "instruction": "BAD\\q_DO_NOT_DECODE"\n    }\n  ],\n  "extra": []\n}\n')
            idx=run.dev_record_index(path,['dev']);self.assertEqual(set(idx['records']),{'dev'})
            loc=idx['records']['dev'];raw=path.read_bytes()[loc['offset']:loc['offset']+loc['length']]
            self.assertEqual(json.loads(raw)['instruction'],'public')

    def test_result_denominator_keeps_missing_and_exposed_tasks(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);ids=[str(i) for i in range(40)]
            save(root/'Schedule.json',{'ids':ids,'episodes':[{'task_id':i,'group':g} for i in ids for g in ('B','R')]})
            save(root/'Dev_Metadata.json',{'known_exposed_ids':ids[:3]})
            (root/'live/dev/R/0').mkdir(parents=True)
            with patch.object(run,'OUT',root),patch.object(run,'verify',return_value='TEST_ONLY'):run.summarize()
            result=read(root/'postrun/Result.json');self.assertEqual(result['unresolved_episodes'],80)
            self.assertEqual(result['strata']['all40']['tasks'],40);self.assertEqual(result['strata']['not_known_exposed37']['tasks'],37)
            self.assertEqual(result['missing_result_net_bounds'],[-40,40]);self.assertEqual(result['groups']['R']['states']['INCOMPLETE'],1)
            self.assertFalse(result['Future_started']);self.assertEqual(result['exit_gate'],'INCOMPLETE_NOT_ADVANCE')

    def test_completed_worker_evidence_and_deployed_identity(self):
        if not (ZERO/'two_package_mock/episode/Locked.json').exists():self.skipTest('Worker evidence is tested after its bounded dispatch')
        folder=ZERO/'formula_host';rows=read(folder/'execution/Test_Results.json')
        self.assertEqual([r['result']['status'] for r in rows],['DECLINE','DECLINE','DECLINE','OK'])
        self.assertEqual([r['executed'] for r in rows],[True,True,False,True])
        self.assertTrue(rows[-1]['result']['decline_reset_on_semantic_change'])
        self.assertEqual((folder/'deployment/host_interface_v52.py').read_text(),policy.HELPER)
        self.assertEqual((folder/'deployment/invoke.py').read_text(),policy.invoker())
        self.assertFalse((folder/'execution/check_diagnostics.json').exists())
        loop=ZERO/'loop_host/container'
        feedback=[read(loop/f'tool_{n:03}/Public_Feedback.json') for n in range(1,5)]
        self.assertIn('Warning',feedback[1]['system_notice']);self.assertFalse(feedback[2]['executed']);self.assertTrue(feedback[3]['executed'])
        self.assertTrue(all(len(canonical(f).encode())<=6144 for f in feedback))
        self.assertEqual(read(ZERO/'two_package_mock/episode/Locked.json')['status'],'LOCKED_UNSCORED')
        dispatches=read(ZERO/'Worker_Dispatches.json');self.assertEqual(len(dispatches),6)
        self.assertTrue(all(Path(r['receipt']).is_file() for r in dispatches))
    def test_feedback_cap_preserves_status_and_raw_input(self):
        raw={'status':'EXECUTION_ERROR','executed':True,'exit_code':2,'stdout':'汉字\\\"\n'*15000,
             'stderr':'RuntimeError: public failure\n'*2000,'system_notice':'Loop Warning',
             'command':'print(a)','stdout_sha256':'raw-original-hash'}
        before=copy.deepcopy(raw);out=common.bounded_feedback(raw)
        self.assertLessEqual(len(canonical(out).encode()),6144);self.assertEqual(raw,before)
        self.assertEqual(out['status'],'EXECUTION_ERROR');self.assertEqual(out['stdout_sha256'],'raw-original-hash')
        self.assertNotIn('command',out);self.assertIn('Loop Warning',out['system_notice'])

    def test_renamed_script_warning_block_and_real_change(self):
        m=common.LoopMonitor()
        self.assertIsNone(m.before(cmd('look3.py'),state()))
        self.assertIsNone(m.observe(cmd('look3.py'),RESULT,state('look3.py')))
        self.assertIsNone(m.before(cmd('look4.py'),state('look3.py')))
        self.assertIn('Warning',m.observe(cmd('look4.py'),RESULT,state('look4.py')))
        self.assertIn('Blocked',m.before(cmd('look5.py'),state('look4.py')))
        self.assertIsNone(m.before(cmd('look5.py'),state('look4.py',book='changed')))
        for change in [cmd('look6.py','print(2)'), 'python look4.py extra']:
            m=common.LoopMonitor();m.observe(cmd('look4.py'),RESULT,state('look4.py'));m.observe(cmd('look4.py'),RESULT,state('look4.py'))
            self.assertIsNone(m.before(change,state('look4.py')))
        m=common.LoopMonitor();m.observe(cmd('look3.py'),RESULT,state('look3.py'))
        self.assertIsNone(m.observe(cmd('look4.py'),{**RESULT,'stdout_sha256':'different'},state('look4.py')))
        self.assertIsNone(common.python_identity("python look3.py && rm a",state('look3.py')))
        self.assertIsNone(common.python_identity(cmd('x.py','print(__file__)'),state()))

    def test_archived_32337_loop_evidence(self):
        root=ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/live/gate/R/32337/container'
        monitor=common.LoopMonitor();records=[]
        for folder in sorted(root.glob('tool_*')):
            receipt=read(folder/'Receipt.json');command=receipt['command']
            before=read(folder/'Workspace_Before.json');after=read(folder/'Workspace_After.json')
            notice=monitor.before(command,before)
            # Counterfactual classifier only; archived actions are never replayed.
            feedback=read(folder/'Public_Feedback.json')
            warning=None if notice else monitor.observe(command,feedback,after)
            records.append({'tool':folder.name,'new_would_block':bool(notice),'warning':warning,
                'receipt_sha256':digest(folder/'Receipt.json'),'actual_new_execution':False})
        self.assertTrue(any(r['new_would_block'] for r in records))
        save(ZERO/'Archived_32337_Reclassification.json',{'scope':'OFFLINE_RULE_CHECK_NOT_NEW_TASK_RESULT','records':records})

    def test_shared_protocol_identity_and_limits(self):
        candidate=run.formula_candidate();code=candidate['code'].encode();pkg=policy.Package(candidate,OUT.name)
        public={'id':'old_fixture','instruction':'Inspect the synthetic workbook','instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'fixture','input_sha256':'fixture'}
        b,bb=policy.Actor([]).build_request(public,[],{'files':[]})
        r,rb=policy.Actor([pkg]).build_request(public,[],{'files':[]})
        for key in ('model','temperature','max_tokens','tools','tool_choice','thinking'):
            self.assertEqual(b.get(key),r.get(key),key)
        self.assertEqual(b['messages'][1:],r['messages'][1:]);self.assertIn(policy.SHARED,b['messages'][0]['content'])
        self.assertIn(policy.SHARED,r['messages'][0]['content']);self.assertIn('semantic hash',r['messages'][0]['content'])
        self.assertNotIn('> /workspace/check_diagnostics.json',r['messages'][0]['content'])
        self.assertEqual(pkg.candidate['code'].encode(),code)
        self.assertEqual(pkg.source_sha256,'a651876273afeaa08d6c6c92df6e8d9bc207b29e9620ccac8a755b4abe5c3138')
        self.assertEqual(bb['tool_feedback_wire_cap'],rb['tool_feedback_wire_cap'])
        for text in [policy.HELPER,policy.invoker()]:compile(text,'generated_interface','exec')

    def test_freeze_scope_authorization_and_no_data_reads(self):
        p=read(OUT/'Protocol.json');meta=read(OUT/'Dev_Metadata.json');schedule=read(OUT/'Schedule.json')['episodes']
        self.assertEqual(len(schedule),80);self.assertEqual(len({(x['task_id'],x['group']) for x in schedule}),80)
        self.assertEqual(meta['known_exposed_ids'],['13-1','17-35','22-47'])
        self.assertFalse(meta['Dev_body_read_in_preparation']);self.assertEqual(meta['Future_count'],196)
        self.assertEqual(read(OUT/'Exit_Gate.json')['min_R_minus_B_PASS'],2)
        self.assertEqual(p['teacher_max'],2);self.assertEqual(p['local_probe_total_max'],48)
        # A previous authorization cannot reach Docker, network or task loading.
        a={'approved':True,'user_approval_reference':'old','run_id':'old_run'}
        def reader(path):
            name=Path(path).name
            return a if name=='auth' else p if name=='Protocol.json' else {'sha256':'TEST_ONLY'}
        with patch.dict(run._env,{'verify':lambda:'TEST_ONLY','read':reader}):
            with self.assertRaisesRegex(PermissionError,'AUTHORIZATION_MISMATCH_run_id'):run.Runtime('auth')
        self.assertFalse((OUT/'live').exists())
        # No qualified binding => neither Dev nor Future data access/send.
        with tempfile.TemporaryDirectory() as tmp:
            fake=types.SimpleNamespace(live=Path(tmp))
            with patch.object(run,'Runtime',return_value=fake),patch.object(run,'acquire',return_value=[]),patch.object(run,'dev_tasks',side_effect=AssertionError('Dev accessed')):
                run.run('not-used')
            self.assertEqual(read(Path(tmp)/'Complete.json')['Dev_episodes'],0)

    def test_teacher_actual_wire_capacity_and_schema(self):
        wire=read(OUT/'teacher_previews'/f'{BINDING}.json');payload=json.loads(wire['messages'][1]['content'])
        self.assertEqual(wire['model'],'deepseek-v4-pro');self.assertEqual(wire['max_tokens'],32768)
        self.assertTrue(wire['stream']);self.assertEqual(wire['stream_options'],{'include_usage':True})
        self.assertEqual(payload['delivery_schema']['contract']['operations'],['profile_workbook','guarded_write'])
        self.assertEqual(len(payload['public_source_operation_checks']),4)
        self.assertNotIn('prior_archived_candidate',payload)
        bound=run.capacity(wire);self.assertLess(bound['official_chat_template_tokens']+32768+4096,1000000)
        revision=run.revision_wire(wire,'x'*60000,{'public':'f'*60000})
        revised=run.capacity(revision);self.assertLessEqual(revised['wire_bytes_plus_256'],393216)
        save(ZERO/'Revision_Capacity_Reserve.json',{'synthetic_capacity_only':True,'prior_content_bytes':60000,'feedback_bytes':60000,'measurement':revised})
        with self.assertRaisesRegex(ValueError,'TEACHER_INPUT_CAPACITY_NO_SEND'):run.revision_wire(wire,'x'*393216,{})

# Reuse the independently built oracle without rewriting the fixture reference.
_oracle_env=dict(oracle_tests.__dict__);_oracle_env['OUT']=OUT
_oracle_fn=oracle_tests.FinalChecks.test_binding_all_eight_tests_and_four_sources_with_negative_oracles
PureChecks.test_binding_oracle=types.FunctionType(_oracle_fn.__code__,_oracle_env)

def dispatch(label):
    path=ZERO/'Worker_Dispatches.json';rows=read(path) if path.exists() else []
    if len(rows)>=12:raise RuntimeError('PREPARATION_WORKER_LIMIT')
    rows.append({'index':len(rows)+1,'label':label,'status':'RESERVED'});save(path,rows)
    return len(rows)
def settled(index,record):
    path=ZERO/'Worker_Dispatches.json';rows=read(path);rows[index-1].update(status='RETURNED',receipt=record);save(path,rows)

class WorkerChecks(unittest.TestCase):
    def test_two_package_registration_decline_continues_actor(self):
        folder=ZERO/'two_package_mock';folder.mkdir(exist_ok=False)
        stub=run.skeleton(BINDING)
        stub['version']='TEST_ONLY_NOT_LEARNED'
        stub['l1_index']='TEST ONLY binding placeholder; not a learned or qualified candidate.'
        stub['code']='def run(request, semantic_guard=True):\n    return {"status":"DECLINE","issues":["TEST_ONLY"],"committed":False,"task_complete_claim":False}\n'
        packages=[policy.Package(run.formula_candidate(),OUT.name),policy.Package(stub,OUT.name)]
        self.assertNotIn('consecutive_decline_limit',packages[1].candidate['contract']['host_interface_policy'])
        deployment=folder/'deployment';policy.export(packages,deployment)
        source=OUT/'fixtures'/BINDING/'keyed_write_positive/base'
        pool=DockerPool(run.base.IMAGE,ZERO/'slots',1)
        public={'id':'old_fixture','instruction':'Protocol fixture only; submit unchanged input after mock DECLINE.',
            'instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'fixture','input_sha256':digest(source/'input.xlsx')}
        wires=[]
        def mock(wire,bound,i):
            wires.append(wire)
            if i==0:
                name='bash';arguments={'command':'cp /input/input.xlsx /workspace/input.xlsx; cp /input/Request.json /workspace/call.json; python /skills/invoke.py explicit_binding_layout_guard /workspace/call.json'}
            else:
                self.assertIn('DECLINE',canonical(wire['messages']));name='finish';arguments={'output_path':'/workspace/input.xlsx'}
            return {'choices':[{'finish_reason':'tool_calls','message':{'role':'assistant','content':None,'tool_calls':[{'id':f'test{i}','type':'function','function':{'name':name,'arguments':canonical(arguments)}}]}}],
                'usage':{'prompt_tokens':100,'completion_tokens':10}}
        class Counted(common.PreservingEpisode):
            def bash(self,command):
                index=dispatch('two_package_mock_decline_actor');result=super().bash(command)
                settled(index,str(self.archive/f'tool_{self.calls:03}'/'Receipt.json'));return result
        with Counted(pool,source,folder/'container',skill_package=deployment) as session:
            locked=policy.Actor(packages).run(public,session,mock,folder/'episode')
        self.assertEqual(locked['status'],'LOCKED_UNSCORED');self.assertEqual(locked['requests'],2)
        self.assertEqual(locked['output_sha256'],digest(source/'input.xlsx'))
        self.assertTrue(all(BINDING in w['messages'][0]['content'] and FORMULA in w['messages'][0]['content'] for w in wires))
        save(folder/'Scope.json',{'model_requests':0,'mock_actor_requests':2,'binding_is_test_stub':True,
            'task_correctness_not_scored':True,'learned_binding_status':'NOT_YET_GENERATED'})

    def test_formula_semantic_reset_and_stdout(self):
        folder=ZERO/'formula_host';folder.mkdir(exist_ok=False)
        source=ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/fixtures/legal_example'
        deployment=folder/'deployment';policy.export([policy.Package(run.formula_candidate(),OUT.name)],deployment)
        staged=folder/'input';shutil.copytree(source,staged)
        script="""import json,subprocess,pathlib,zipfile
from openpyxl import load_workbook
req=json.loads(pathlib.Path('/input/Request.json').read_text())
results=[]
def invoke(expected):
 req['assertions'][0]['expected']=expected
 pathlib.Path('/workspace/call.json').write_text(json.dumps(req))
 old=set(pathlib.Path('/workspace/.workflow_skill_calls').glob('*.json'))
 p=subprocess.run(['python','/skills/invoke.py','formula_recalc_public_checks','/workspace/call.json'],capture_output=True,text=True)
 assert p.returncode==0,(p.stdout,p.stderr)
 fresh=set(pathlib.Path('/workspace/.workflow_skill_calls').glob('*.json'))-old
 assert len(fresh)==1
 record=json.loads(fresh.pop().read_text());assert json.loads(p.stdout)==record['result']
 results.append(record)
invoke(999);invoke(998)
# Rewrite only ZIP timestamps: semantic workbook must remain unchanged.
p=pathlib.Path('/workspace/input.xlsx')
with zipfile.ZipFile(p) as z:parts=[(i.filename,z.read(i.filename)) for i in z.infolist()]
with zipfile.ZipFile(p,'w') as z:
 for name,data in parts:
  i=zipfile.ZipInfo(name,(2020,1,1,0,0,0));z.writestr(i,data)
invoke(998)
# An actual formula change is progress, unlike changing assertion arguments.
w=load_workbook(p);w['Data']['D2']='=998';w.save(p);w.close()
invoke(998)
pathlib.Path('/workspace/Test_Results.json').write_text(json.dumps(results))
assert not pathlib.Path('/workspace/check_diagnostics.json').exists()
"""
        (staged/'check.py').write_text(script)
        pool=DockerPool(run.base.IMAGE,ZERO/'slots',1);index=dispatch('formula_semantic_reset_stdout')
        receipt=pool.run(staged,'cp /input/input.xlsx /workspace/input.xlsx; python /input/check.py',folder/'execution',skill_package=deployment)
        settled(index,str(folder/'execution/Receipt.json'));self.assertEqual(receipt['status'],'COMPLETED',receipt)
        rows=read(folder/'execution/Test_Results.json')
        self.assertEqual([x['result']['status'] for x in rows],['DECLINE','DECLINE','DECLINE','OK'])
        self.assertEqual([x['executed'] for x in rows],[True,True,False,True])
        self.assertEqual(rows[2]['result']['issues'][0]['code'],'TWO_DECLINE_HANDOFF_LOCKED')
        self.assertTrue(rows[3]['result']['decline_reset_on_semantic_change'])
        self.assertEqual({x['source_sha256'] for x in rows},{policy.Package(run.formula_candidate(),OUT.name).source_sha256})

    def test_real_renamed_script_loop_and_full_output_archive(self):
        folder=ZERO/'loop_host';folder.mkdir(exist_ok=False)
        source=ROOT/'runs/spreadsheet_formula_v51_gate14_20261204/fixtures/legal_example'
        pool=DockerPool(run.base.IMAGE,ZERO/'slots',1)
        with common.PreservingEpisode(pool,source,folder/'container') as session:
            feedback=[]
            for command in [cmd('look3.py',"print('x'*20000)"),cmd('look4.py',"print('x'*20000)"),cmd('look5.py',"print('x'*20000)"),cmd('look5.py',"print('changed')")]:
                index=dispatch('shared_python_body_loop');feedback.append(session.bash(command));settled(index,str(session.archive/f'tool_{session.calls:03}'/'Receipt.json'))
        self.assertIn('Warning',feedback[1]['system_notice']);self.assertEqual(feedback[2]['status'],'LOOP_BLOCKED')
        self.assertFalse(feedback[2]['executed']);self.assertTrue(feedback[3]['executed'])
        self.assertTrue(all(len(canonical(f).encode())<=6144 for f in feedback))
        self.assertGreater((folder/'container/tool_001/stdout').stat().st_size,20000)
        self.assertTrue((folder/'container/workspace.final.tar').exists())

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('--workers',action='store_true');ap.add_argument('--test');ap.add_argument('--accept-existing-worker-evidence',action='store_true');args=ap.parse_args()
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(PureChecks)
    if args.workers:
        suite.addTests(unittest.defaultTestLoader.loadTestsFromName(args.test,WorkerChecks) if args.test else unittest.defaultTestLoader.loadTestsFromTestCase(WorkerChecks))
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    workers=read(ZERO/'Worker_Dispatches.json') if (ZERO/'Worker_Dispatches.json').exists() else []
    output={'status':'PASS' if result.wasSuccessful() else 'FAIL','tests_run':result.testsRun,
        'failures':[str(t) for t,_ in result.failures],'errors':[str(t) for t,_ in result.errors],
        'real_model_requests':0,'worker_calls':len(workers),'local_candidate_invocations':'See raw per-call records; dispatch count includes one blocked command.',
        'Dev_body_read':False,'Future_body_read':False,'binding_candidate_status':'NOT_YET_GENERATED',
        'oracle_scope':'TEST_ONLY witnesses and mutants, not a learned binding candidate'}
    if args.accept_existing_worker_evidence:
        assert len(workers)==6 and (ZERO/'two_package_mock/episode/Locked.json').exists()
        output['worker_evidence_rechecked_without_new_dispatch']=True
    save(ZERO/('Acceptance.json' if args.workers or args.accept_existing_worker_evidence else 'Pure_Acceptance.json'),output)
    sys.exit(0 if result.wasSuccessful() else 1)
