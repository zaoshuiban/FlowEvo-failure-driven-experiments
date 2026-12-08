"""Local-only static/path mutations and actual loopback SSE fault injection."""
import copy, functools, hashlib, http.client, http.server, json, pathlib, sys, tempfile, threading, time, unittest
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo import workflow_delivery_v4 as v4
from failure_evo import teacher_sse_transport as sse
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.contracts import fingerprint
from failure_evo.network_transport import DEFAULT_POLICY,SendUnknown

FORMULA='formula_recalc_public_checks'
PATH_MUTATIONS=[]
def chunk(delta=None,finish=None,usage=None,**kw):
    return {'id':'local-response','model':'deepseek-v4-pro','choices':[{'index':0,'delta':delta or {},'finish_reason':finish}], 'usage':usage,**kw}
USAGE={'prompt_tokens':10,'completion_tokens':8,'total_tokens':18}
def event(obj):return ('data: '+json.dumps(obj,ensure_ascii=False)+'\r\n\r\n').encode()
def stream(finish='stop',usage=True):
    return event(chunk({'role':'assistant','reasoning_content':'思考不是候选'}))+event(chunk({'content':'{"code":"正式内容"}'}))+event(chunk(finish=finish,usage=USAGE if usage else None))+b'data: [DONE]\n\n'

def local_connection(port,policy,timeout):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=timeout);conn.auto_open=0;return conn

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*a):pass
    def do_POST(self):
        self.server.posts+=1;body=self.rfile.read(int(self.headers['Content-Length']))
        self.server.payloads.append(json.loads(body));self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
        try:
            if self.server.mode=='heartbeat':
                for _ in range(80):self.wfile.write(b': keepalive\n\n');self.wfile.flush();time.sleep(.08)
            elif self.server.mode=='disconnect':self.wfile.write(event(chunk({'reasoning_content':'partial'})));self.wfile.flush()
            elif self.server.mode=='missing_usage':self.wfile.write(stream(usage=False));self.wfile.flush()
            else:
                raw=stream()
                for i in range(0,len(raw),17):self.wfile.write(raw[i:i+17]);self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError):pass

class Checks(unittest.TestCase):
    def test_both_skeletons_and_archive_identity(self):
        for skill in v4.OPERATIONS:
            text=json.dumps(v4.skeleton(skill));self.assertEqual(v4.parse_delivery(text,skill),json.loads(text))
        p=ROOT/'runs/spreadsheet_w2_network_path_diagnostic_20261203/candidates/learn_1/Mapped_Candidate.json'
        text=p.read_text();value=v4.parse_delivery(text,FORMULA)
        self.assertEqual(hashlib.sha256(value['code'].encode()).hexdigest(),'26813d18d82b6967b36e93e5b69ee3b4fa85bfbe1510422280b697b7592039cd')
    def test_every_declared_path_moved(self):
        # All fixed fields in both supported nested output skeletons, not a claim
        # about arbitrary future JSON paths or model generation success.
        for skill in v4.OPERATIONS:
            good=v4.skeleton(skill)
            groups=[([],good),(['contract'],good['contract']),(['contract','resources'],good['contract']['resources']),(['source_examples',0],good['source_examples'][0])]
            for parent,obj in groups:
                for key in obj:
                    if parent==['contract'] and key in v4.CONTRACT_OPTIONAL:continue
                    if parent==['source_examples',0] and key in v4.EXAMPLE_OPTIONAL:continue
                    value=copy.deepcopy(good);target=value
                    for segment in parent:target=target[segment]
                    moved=target.pop(key);value['misplaced']={key:moved}
                    _,audit=v4.audit_delivery(json.dumps(value),skill)
                    expected=''.join('/'+str(s) for s in parent+[key])
                    self.assertTrue(any(e['expected_path']==expected for e in audit['errors']),expected)
                    for e in audit['errors']:self.assertTrue({'error_code','expected_path','expected_rule','actual_path_found','actual_value'}<=set(e))
                    PATH_MUTATIONS.append({'skill':skill,'expected_path':expected,'passed':True})
    def test_network_real_error_and_independent_aggregation(self):
        v=v4.skeleton(FORMULA);del v['contract']['network'];v['contract']['resources']['seconds']=15;v['l2_workflow'][0]=3
        _,a=v4.audit_delivery(json.dumps(v),FORMULA);error=next(e for e in a['errors'] if e['expected_path']=='/contract/network')
        self.assertEqual(error['actual_path_found'],'/contract/resources/network');self.assertEqual(error['actual_value'],'none')
        self.assertTrue({'/contract/resources/seconds','/l2_workflow/0'}<={e['expected_path'] for e in a['errors']})
    def test_parse_duplicates_and_root_cause(self):
        for raw in ['{"contract":{"network":"none","network":"none"}}','{"code":','NaN','[]']:
            with self.assertRaises(v4.DeliveryError) as caught:v4.parse_delivery(raw,FORMULA)
            d=v4.error_feedback(caught.exception);self.assertEqual(d['field_checks'],'NOT_EVALUATED');self.assertTrue(d['errors'])
        try:v4.strict_object('{"x/y":{"~z":1,"~z":2}}')
        except v4.DeliveryError as e:self.assertEqual(e.details['errors'][0]['expected_path'],'/x~1y/~0z')
    def test_static_mutations(self):
        mutations=[('code','def run(request, semantic_guard=True):\n pass','EXECUTABLE_L3_REQUIRED'),('code','def run(:','SOURCE_SYNTAX'),
          ('entry_point','missing','UNIQUE_ENTRY_REQUIRED'),('code','def run(x):\n return 1','ENTRY_SIGNATURE'),
          ('code','import socket\ndef run(request, semantic_guard=True):\n return 1','UNDECLARED_DEPENDENCY'),
          ('code','def run(request, semantic_guard=True):\n return eval("1")','DYNAMIC_CODE_LOADING'),
          ('l1_index','x'*5000,'L1_CAPACITY'),('diagnostic_guard',{},'TEXT_FIELD')]
        for key,val,code in mutations:
            v=v4.skeleton(FORMULA);v[key]=val;_,a=v4.audit_delivery(json.dumps(v),FORMULA)
            self.assertIn(code,[e['error_code'] for e in a['errors']])
    def test_resource_and_optional_field_types(self):
        for key in v4.RESOURCES:
            value=v4.skeleton(FORMULA);value['contract']['resources'][key]={'bad':'nested'}
            _,a=v4.audit_delivery(json.dumps(value),FORMULA)
            self.assertTrue(any(e['expected_path']=='/contract/resources/'+key for e in a['errors']))
        mutations=[(['contract'],[]),(['contract','resources'],[]),(['contract','operations'],['guarded_write','guarded_write']),
            (['contract','network'],'yes'),(['contract','input_semantics'],{}),(['contract','limitations'],[]),
            (['contract','refusal_cases'],[{}]),(['source_examples'],{}),(['source_examples'],[3]),
            (['source_examples',0,'request'],[]),(['source_examples',0,'request','operation'],'wrong'),
            (['source_examples',0,'public_input_state'],3),(['source_examples',0,'public_basis'],{}),(['l2_workflow'],{})]
        for path,wrong in mutations:
            v=v4.skeleton(FORMULA);node=v
            for part in path[:-1]:node=node[part]
            node[path[-1]]=wrong;_,a=v4.audit_delivery(json.dumps(v),FORMULA)
            self.assertTrue(a['errors'],path)
    def test_stream_split_and_nonstop_accounting(self):
        raw=stream()
        for width in [1,2,7,len(raw)]:
            c=sse.Collector()
            for i in range(0,len(raw),width):c.feed(raw[i:i+width])
            r=c.result();self.assertEqual(r['choices'][0]['message']['content'],'{"code":"正式内容"}')
            self.assertEqual(r['usage'],USAGE)
        c=sse.Collector();c.feed(stream(finish='length'));self.assertEqual(c.result()['choices'][0]['finish_reason'],'length')
    def test_stream_integrity_rejections(self):
        bad=[stream(usage=False),stream().replace(b'data: [DONE]\n\n',b''),
          event(chunk({'content':'x'}))+event(chunk(finish='stop',usage=USAGE,id='other')),
          event(chunk({'content':'x'}))+event(chunk(finish='stop',usage={**USAGE,'total_tokens':1})),
          stream()+event(chunk({'content':'extra'})),b'data: {"id":"a","id":"b"}\n\n']
        for raw in bad:
            with self.assertRaises(ValueError):c=sse.Collector();c.feed(raw);c.result()
        # Also accept an explicit final usage-only chunk when supplied by a compatible endpoint.
        c=sse.Collector();c.feed(event(chunk({'content':'ok'}))+event(chunk(finish='stop'))+event({'id':'local-response','model':'deepseek-v4-pro','choices':[],'usage':USAGE})+b'data: [DONE]\n\n');self.assertEqual(c.result()['usage'],USAGE)
    def test_final_revision_wire_and_closed_schema(self):
        import prepare_spreadsheet_w2_formula_sse as prep
        initial=prep.read(prep.OUT/'teacher_previews'/f'{FORMULA}.json')
        bad=v4.skeleton(FORMULA);del bad['contract']['network']
        try:v4.parse_delivery(json.dumps(bad),FORMULA)
        except v4.DeliveryError as e:feedback=v4.error_feedback(e)
        wire=prep.revision_wire(initial,json.dumps(bad),{'root_error':feedback,'execution':'NOT_EXECUTED'})
        payload=json.loads(wire['messages'][1]['content'])
        errors=payload['revision']['public_validation_feedback']['root_error']['errors']
        self.assertTrue(any(e['expected_path']=='/contract/network' and e['actual_path_found']=='/contract/resources/network' for e in errors))
        self.assertTrue(payload['zz_final_delivery_rule'].endswith(json.dumps(v4.skeleton(FORMULA),ensure_ascii=False,indent=2)))
        self.assertNotIn('prior_archived_candidate',payload)
        self.assertEqual(wire['stream_options'],{'include_usage':True});prep.check_boundary(wire)
    def test_runtime_routing_and_no_binding(self):
        import run_spreadsheet_w2_formula_sse as run
        from unittest.mock import patch
        with patch.object(run.teacher_sse_transport,'post_with_deadline',return_value='sse') as teacher, patch.object(run.deadline_transport,'post_with_deadline',return_value='old') as actor:
            self.assertEqual(run.routed_post({'stream':True},'local'),'sse')
            self.assertEqual(run.routed_post({'stream':False},'local'),'old')
            teacher.assert_called_once();actor.assert_called_once()
        class RT:teacher_records=[]
        with self.assertRaises(ValueError):run.teacher(RT(),'explicit_binding_layout_guard','forbidden',{})
        with patch.dict(run.env,{'verify':lambda: 'test','read':lambda p: {'sha256':'test'} if str(p).endswith('Freeze.json') else run.read(p)}):
            # Missing authorization fails before creating ledger, fetching keys,
            # starting a Worker or accessing Gate task bodies.
            with tempfile.TemporaryDirectory() as tmp:
                auth=pathlib.Path(tmp)/'Auth.json';auth.write_text('{}')
                with self.assertRaises(PermissionError):run.Runtime(auth)
    def test_public_projection_rounds_and_commands(self):
        import prepare_spreadsheet_w2_formula_sse as prep
        original=json.loads(prep.read(prep.prior.OUT/'teacher_previews'/f'{FORMULA}.json')['messages'][1]['content'])
        rows,audit=prep.compact_sources(original['source_materials'])
        self.assertEqual(len(rows),5)
        for old,new in zip(original['source_materials'],rows):
            self.assertEqual(old['task'],new['task']);self.assertEqual(old['public_workbook'],new['public_workbook'])
            self.assertEqual(len(old['responses']),len(new['responses']));self.assertEqual(len(old['tool_records']),len(new['tool_records']))
            resolved={}
            for ref,record in zip(old['tool_records'],new['tool_records']):
                obj=copy.deepcopy(record['observed'])
                if 'identical_observation_ref' in obj:obj=copy.deepcopy(resolved[obj['identical_observation_ref']])
                for key in ['command','stdout','stderr']:
                    if isinstance(obj.get(key),dict) and 'exact_text_ref' in obj[key]:
                        tid,field=obj[key]['exact_text_ref'].split('/');obj[key]=resolved[tid][field]
                resolved[record['id']]=obj;before=old['objects'][ref['object_sha256']]
                self.assertEqual(obj.get('command'),before.get('command'));self.assertEqual(obj.get('stderr'),before.get('stderr'))
                if obj.get('stdout')!=before.get('stdout'):
                    self.assertTrue(obj.get('stdout_projection_truncated'));self.assertIn(hashlib.sha256(before['stdout'].encode()).hexdigest(),obj['stdout'])
                self.assertEqual(obj.get('exit_code'),before.get('exit_code'))
    def transport(self,mode):
        with tempfile.TemporaryDirectory() as temp:
            root=pathlib.Path(temp);server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);server.daemon_threads=True
            server.mode=mode;server.posts=0;server.payloads=[];thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                b=UsageUpperBudget(root/'budget.jsonl',run_id='LOCAL_SSE_ONLY',protocol_hash='test',max_calls=1,max_tokens=400000,max_tools=0,
                    max_cost_microusd=1000000,token_rate_microusd_per_million=3960000,model_rates={'teacher':[1320000,3960000]},
                    tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=120000,wall_seconds=30)
                wire={'model':'LOCAL_ONLY','stream':True,'stream_options':{'include_usage':True},'messages':[{'role':'user','content':'x'*300000}],'max_tokens':32768}
                b.reserve_network(310000,32768,job_id='local',capability='teacher',request_id='one',request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=DEFAULT_POLICY)
                reserve=b.snapshot()['charged_or_reserved_cost_microusd'];start=time.monotonic()
                call=lambda:sse.post_with_deadline(wire,'LOCAL_DUMMY',budget=b,request_id='one',policy=DEFAULT_POLICY,folder=root/'http',
                    connection_factory=functools.partial(local_connection,server.server_port),limits=dict(total_seconds=1.5 if mode=='heartbeat' else 5,cleanup_seconds=1,progress_seconds=.2,max_response_bytes=4194304))
                if mode=='complete':
                    receipt,raw=call();b.reconcile_usage('one',json.loads(raw)['usage'],response_sha256=hashlib.sha256(raw).hexdigest())
                    self.assertLess(b.snapshot()['charged_or_reserved_cost_microusd'],reserve)
                    # Complete response saved before episode consumption: replay the same body, no HTTP.
                    self.assertEqual(sse.receipt_at(root/'http','one',fingerprint(wire))[1],raw)
                    with self.assertRaises(RuntimeError):call()
                else:
                    with self.assertRaises(SendUnknown):call()
                    self.assertEqual(b.request_state('one')['status'],'unknown');self.assertEqual(b.snapshot()['charged_or_reserved_cost_microusd'],reserve)
                    with self.assertRaises(RuntimeError):call()
                    self.assertIsNone(sse.receipt_at(root/'http','one',fingerprint(wire)))
                self.assertTrue(json.loads((root/'http/Executor_Cleanup.json').read_text())['stopped']);self.assertEqual(server.posts,1)
                self.assertEqual(server.payloads[0],wire);self.assertLess(time.monotonic()-start,7)
            finally:server.shutdown();server.server_close();thread.join(2)
    def test_actual_loopback_complete_and_replay(self):self.transport('complete')
    def test_actual_loopback_disconnect_no_resend(self):self.transport('disconnect')
    def test_actual_loopback_missing_usage(self):self.transport('missing_usage')
    def test_actual_loopback_heartbeat_total_deadline(self):self.transport('heartbeat')

if __name__=='__main__':
    if '--record' not in sys.argv:unittest.main()
    else:
        import io
        from spreadsheet_w2_fixtures import save
        from prepare_spreadsheet_w2_formula_sse import OUT
        output=io.StringIO();suite=unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
        result=unittest.TextTestRunner(stream=output,verbosity=2).run(suite)
        target=OUT/'zero_api';target.mkdir(exist_ok=True)
        (target/'Tests.log').write_text(output.getvalue())
        save(target/'Path_Mutation_Coverage.json',PATH_MUTATIONS)
        save(target/'Acceptance.json',dict(status='PASS' if result.wasSuccessful() else 'FAIL',tests=result.testsRun,
            failures=len(result.failures),errors=len(result.errors),path_mutations=len(PATH_MUTATIONS),
            real_model_requests=0,worker_calls=0,local_loopback_http_cases=4,
            no_provider_contact=True,coverage='Two package schemas, original failure feedback in final wire, exact-command projection, fresh SSE completion/disconnect/usage/heartbeat/replay and ledger reserve.',
            limits='Finite declared-path mutations; does not guarantee arbitrary model deliveries, algorithm correctness, provider uptime or lower latency.'))
        print(output.getvalue());sys.exit(0 if result.wasSuccessful() else 1)

