"""Zero-provider HTTP stress and failure tests for versioned SSE dual limits.

No credential lookup, Docker, candidate execution, paid-run resume, or model API.
Use --record to keep local receipts under the independent diagnostic directory.
"""
import argparse,functools,hashlib,http.client,http.server,io,json,pathlib,sys,tempfile,threading,time,unittest
ROOT=pathlib.Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo import teacher_sse_transport_v2 as sse
from failure_evo.contracts import fingerprint
from failure_evo.network_transport import DEFAULT_POLICY,SendUnknown
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget

RECORD=None
RESULTS=[]
MIB=1024*1024

def chunk(delta=None,finish=None,usage=None):
    return {'id':'localhost-33000-frame-test','object':'chat.completion.chunk','created':1796307880,
        'model':'LOCAL_TEST_ONLY','system_fingerprint':'localhost-fixed-fixture-v2',
        'choices':[{'index':0,'delta':delta or {},'finish_reason':finish}], 'usage':usage}

def event(value,pad=0):
    data=b'data: '+json.dumps(value,ensure_ascii=False,separators=(',',':')).encode()
    if pad:
        assert len(data)+2<=pad
        data+=b' '*(pad-len(data)-2)
    return data+b'\n\n'

USAGE={'prompt_tokens':10,'completion_tokens':33000,'total_tokens':33010}
END=event(chunk(finish='stop',usage=USAGE))+b'data: [DONE]\n\n'

def local_connection(port,policy,timeout):
    conn=http.client.HTTPConnection('127.0.0.1',port,timeout=timeout)
    conn.auto_open=0
    return conn

class Handler(http.server.BaseHTTPRequestHandler):
    def log_message(self,*args):pass
    def do_POST(self):
        server=self.server;server.posts+=1
        server.payloads.append(json.loads(self.rfile.read(int(self.headers['Content-Length']))))
        self.send_response(200);self.send_header('Content-Type','text/event-stream');self.end_headers()
        sha=hashlib.sha256();count=0
        def send(data):
            nonlocal count
            sha.update(data);count+=len(data);self.wfile.write(data);self.wfile.flush()
        try:
            if server.mode=='full':
                reasoning=event(chunk({'reasoning_content':'r'}),360)
                content=event(chunk({'content':'c'}),360)
                # 33,000 actual SSE data frames; HTTP writes may batch frames,
                # just as TCP has no relationship to SSE frame boundaries.
                for value,n in [(reasoning,32000),(content,1000)]:
                    for start in range(0,n,64):send(value*min(64,n-start))
                send(END)
            elif server.mode=='decoded':
                send(event(chunk({'reasoning_content':'中'*10})))
                send(event(chunk({'content':'文'*12})))
                send(END)
            elif server.mode=='raw':send(b': '+b'x'*6000+b'\n\n'+END)
            elif server.mode=='missing_usage':send(event(chunk({'content':'x'}))+event(chunk(finish='stop'))+b'data: [DONE]\n\n')
            elif server.mode=='disconnect':send(event(chunk({'reasoning_content':'partial'})))
            elif server.mode=='heartbeat':
                for _ in range(60):send(b': keepalive\n\n');time.sleep(.08)
        except (BrokenPipeError,ConnectionResetError):pass
        finally:server.sent_sha256=sha.hexdigest();server.sent_bytes=count;server.finished.set()

class Checks(unittest.TestCase):
    def test_independent_defaults_and_no_ambiguous_legacy_alias(self):
        self.assertEqual(sse.LIMITS['raw_sse_bytes_limit'],32*MIB)
        self.assertEqual(sse.LIMITS['decoded_text_bytes_limit'],4*MIB)
        self.assertEqual(sse.validated_limits({'raw_sse_bytes_limit':64*MIB})['decoded_text_bytes_limit'],4*MIB)
        self.assertEqual(sse.validated_limits({'decoded_text_bytes_limit':12})['raw_sse_bytes_limit'],32*MIB)
        for bad in [{'max_response_bytes':4*MIB},{'decoded_text_bytes_limit':True},{'raw_sse_bytes_limit':0},
                    {'decoded_text_bytes_limit':4*MIB+1},{'unknown':3},{'total_seconds':601},{'cleanup_seconds':11}]:
            with self.assertRaises(ValueError):sse.validated_limits(bad)
    def test_decoded_actual_4mib_boundary_combines_fields(self):
        c=sse.Collector();c.feed(event(chunk({'reasoning_content':'r'*(4*MIB-3)})))
        c.feed(event(chunk({'content':'中'})))
        self.assertEqual(c.decoded_text_bytes,4*MIB)
        self.assertEqual(c.field_bytes,{'content':3,'reasoning_content':4*MIB-3})
        self.assertGreater(c.raw_sse_bytes,4*MIB)
        with self.assertRaises(sse.StreamLimitError) as caught:c.feed(event(chunk({'content':'x'})))
        self.assertEqual(caught.exception.code,'DECODED_TEXT_BYTE_LIMIT')
        self.assertEqual(caught.exception.observed,4*MIB+1)
        self.assertEqual(c.decoded_text_bytes,4*MIB)
    def test_raw_exact_boundary_has_no_decoded_text(self):
        c=sse.Collector(raw_sse_bytes_limit=128)
        c.feed(b':'+b'x'*125+b'\n\n')
        self.assertEqual(c.raw_sse_bytes,128);self.assertEqual(c.decoded_text_bytes,0)
        with self.assertRaises(sse.StreamLimitError) as caught:c.feed(b' ')
        self.assertEqual(caught.exception.code,'RAW_SSE_BYTE_LIMIT')
    def test_unicode_escape_and_split_are_counted_after_decode(self):
        c=sse.Collector(decoded_text_bytes_limit=7)
        # JSON escape is six ASCII bytes, but one decoded Chinese character is
        # three UTF-8 bytes. Split inside the next four-byte UTF-8 character.
        first=event(chunk({'reasoning_content':'中'})).replace('中'.encode(),b'\\u4e2d')
        second=event(chunk({'content':'🙂'}))
        for b in first+second:c.feed(bytes([b]))
        self.assertEqual(c.decoded_text_bytes,7)
        with self.assertRaises(sse.StreamLimitError):c.feed(event(chunk({'reasoning_content':'a'})))
    def test_completion_and_identity_rules_preserved(self):
        examples=[event(chunk({'content':'x'})),event(chunk({'content':'x'}))+b'data: [DONE]\n\n',
                  event(chunk(finish='stop',usage=USAGE)),END+event(chunk({'content':'bad'}))]
        for raw in examples:
            with self.assertRaises(ValueError):c=sse.Collector();c.feed(raw);c.result()
        c=sse.Collector();c.feed(event(chunk({'content':'incomplete code'}))+event(chunk(finish='length',usage=USAGE))+b'data: [DONE]\n\n')
        self.assertEqual(c.result()['choices'][0]['finish_reason'],'length')
        # Separate usage-only chunk remains supported.
        usage_only=chunk(usage=USAGE);usage_only['choices']=[]
        c=sse.Collector();c.feed(event(chunk({'content':'ok'}))+event(chunk(finish='stop'))+event(usage_only)+b'data: [DONE]\n\n')
        self.assertEqual(c.result()['usage'],USAGE)

    def http_case(self,mode):
        temporary=tempfile.TemporaryDirectory() if RECORD is None else None
        root=pathlib.Path(temporary.name) if temporary else RECORD/'localhost'/mode
        root.mkdir(parents=True,exist_ok=True)
        server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);server.daemon_threads=True
        server.mode=mode;server.posts=0;server.payloads=[];server.finished=threading.Event()
        server.sent_bytes=0;server.sent_sha256=None
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        started=time.monotonic()
        try:
            budget=UsageUpperBudget(root/'budget.jsonl',run_id='LOCAL_SSE_V2_'+mode,protocol_hash='LOCAL_ONLY',
                max_calls=1,max_tokens=50000,max_tools=0,max_cost_microusd=1000000,token_rate_microusd_per_million=3960000,
                model_rates={'teacher':[1320000,3960000]},tool_cost_upper_microusd=0,
                max_tool_milliseconds=0,tool_milliseconds_upper=120000,wall_seconds=120)
            # Synthetic transport stress, not a change to the paid 32768 cap:
            # the localhost fixture declares33000 synthetic one-character outputs.
            wire={'model':'LOCAL_TEST_ONLY','messages':[{'role':'user','content':'localhost SSE capacity fixture'}],
                  'stream':True,'stream_options':{'include_usage':True},'max_tokens':33000}
            budget.reserve_network(1024,33000,job_id='local',capability='teacher',request_id='one',
                request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=DEFAULT_POLICY)
            reserve=budget.snapshot()['charged_or_reserved_cost_microusd']
            limits={'total_seconds':1.5 if mode=='heartbeat' else 60,'cleanup_seconds':1,'progress_seconds':.2}
            if mode=='decoded':limits['decoded_text_bytes_limit']=64
            if mode=='raw':limits['raw_sse_bytes_limit']=1024
            events=[]
            call=lambda:sse.post_with_deadline(wire,'LOCAL_ONLY_NO_PROVIDER_CREDENTIAL',budget=budget,request_id='one',policy=DEFAULT_POLICY,
                folder=root/'http',connection_factory=functools.partial(local_connection,server.server_port),limits=limits,
                emit=lambda kind,payload:events.append({'kind':kind,**payload}))
            if mode=='full':
                receipt,body=call();result=json.loads(body);message=result['choices'][0]['message']
                self.assertEqual(message['content'],'c'*1000);self.assertEqual(message['reasoning_content'],'r'*32000)
                self.assertEqual(result['usage'],USAGE);self.assertEqual(result['choices'][0]['finish_reason'],'stop')
                self.assertEqual(receipt['sse_events'],33001);self.assertEqual(receipt['decoded_text_bytes'],33000)
                self.assertEqual(receipt['decoded_field_bytes'],{'content':1000,'reasoning_content':32000})
                self.assertGreater(receipt['sse_bytes'],10*MIB);self.assertLess(receipt['sse_bytes'],12*MIB)
                self.assertTrue(receipt['done_received'] and receipt['usage_received'] and receipt['delivery_complete'])
                self.assertEqual(receipt['raw_sse_bytes_limit'],32*MIB);self.assertEqual(receipt['decoded_text_bytes_limit'],4*MIB)
                server.finished.wait(2);self.assertEqual(receipt['sse_sha256'],server.sent_sha256)
                budget.reconcile_usage('one',result['usage'],response_sha256=hashlib.sha256(body).hexdigest())
                self.assertLess(budget.snapshot()['charged_or_reserved_cost_microusd'],reserve)
                self.assertEqual(sse.receipt_at(root/'http','one',fingerprint(wire))[1],body)
                with self.assertRaises(RuntimeError):call()
                outcome={'raw_sse_bytes':receipt['sse_bytes'],'decoded_text_bytes':33000,'data_frames':33000,
                    'terminal_json_frames':1,'done_frames':1,'formal_content_exact':True,'reasoning_exact':True,
                    'usage_exact':True,'replay_exact':True,'receipt':str((root/'http/Response_Complete.json').relative_to(RECORD)) if RECORD else None}
            else:
                with self.assertRaises(SendUnknown):call()
                self.assertEqual(budget.request_state('one')['status'],'unknown')
                self.assertEqual(budget.snapshot()['charged_or_reserved_cost_microusd'],reserve)
                self.assertFalse((root/'http/Response_Complete.json').exists())
                self.assertIsNone(sse.receipt_at(root/'http','one',fingerprint(wire)))
                with self.assertRaises(RuntimeError):call()
                error=json.loads((root/'http/SSE_Error.json').read_text()) if (root/'http/SSE_Error.json').exists() else {}
                if mode=='raw':self.assertEqual(error['error_code'],'RAW_SSE_BYTE_LIMIT');self.assertEqual(error['decoded_text_bytes_accepted'],0)
                if mode=='decoded':
                    self.assertEqual(error['error_code'],'DECODED_TEXT_BYTE_LIMIT');self.assertEqual(error['attempted_bytes'],66)
                    self.assertLess(error['raw_sse_bytes_observed'],32*MIB)
                outcome={'error':error,'reserve_retained':True,'no_complete_marker':True}
            cleanup=json.loads((root/'http/Executor_Cleanup.json').read_text());self.assertTrue(cleanup['stopped'])
            self.assertEqual(server.posts,1);self.assertEqual(server.payloads,[wire])
            self.assertLess(time.monotonic()-started,65 if mode=='full' else 8)
            record={'case':mode,'passed':True,'single_post':True,'elapsed_seconds':time.monotonic()-started,
                    'cleanup':cleanup,'provider_calls':0,**outcome}
            RESULTS.append(record)
            if RECORD:
                (root/'Test_Result.json').write_text(json.dumps(record,ensure_ascii=False,indent=2)+'\n')
                (root/'Transport_Events.json').write_text(json.dumps(events,ensure_ascii=False,indent=2)+'\n')
        finally:
            server.shutdown();server.server_close();thread.join(2)
            if temporary:temporary.cleanup()
    def test_localhost_33000_frames_complete(self):self.http_case('full')
    def test_localhost_decoded_overflow_is_independent(self):self.http_case('decoded')
    def test_localhost_raw_overflow_without_text(self):self.http_case('raw')
    def test_localhost_missing_usage_retains_reserve(self):self.http_case('missing_usage')
    def test_localhost_disconnect_no_retry(self):self.http_case('disconnect')
    def test_localhost_heartbeat_does_not_extend_deadline(self):self.http_case('heartbeat')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--record',type=pathlib.Path);args=parser.parse_args()
    if args.record:
        RECORD=args.record.resolve();RECORD.mkdir(parents=True,exist_ok=False)
    output=io.StringIO();suite=unittest.defaultTestLoader.loadTestsFromTestCase(Checks)
    result=unittest.TextTestRunner(stream=output,verbosity=2).run(suite)
    print(output.getvalue())
    if RECORD:
        (RECORD/'Tests.log').write_text(output.getvalue())
        acceptance={'status':'PASS' if result.wasSuccessful() else 'FAIL','tests':result.testsRun,
            'failures':len(result.failures),'errors':len(result.errors),'version':sse.VERSION,'limits':sse.LIMITS,
            'real_model_requests':0,'worker_calls':0,'localhost_only':True,'http_results':RESULTS,
            'test_file_sha256':hashlib.sha256(pathlib.Path(__file__).read_bytes()).hexdigest(),
            'transport_sha256':hashlib.sha256(pathlib.Path(sse.__file__).read_bytes()).hexdigest(),
            'interpretation':'33000 synthetic one-character frames stress transport overhead; not provider output/token measurement or a paid generation-budget change.'}
        (RECORD/'Acceptance.json').write_text(json.dumps(acceptance,ensure_ascii=False,indent=2)+'\n')
    sys.exit(0 if result.wasSuccessful() else 1)
