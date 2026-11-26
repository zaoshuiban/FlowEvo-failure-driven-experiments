"""Real loopback HTTP fault injection, no provider calls or skill Workers."""
import functools
import http.client
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
import sys
import threading
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo.contracts import canonical, fingerprint
from failure_evo.deadline_transport import post_with_deadline, receipt_at
from failure_evo.teacher_deadline_read import post_teacher_with_deadline
from failure_evo.network_transport import DEFAULT_POLICY, SendUnknown
from failure_evo.persistent_budget import PersistentBudget

RUN=ROOT/'runs/board_counting_continuation_20261126'
BODY=dict(model='deepseek-v4-pro',messages=[dict(role='user',content='LOCAL_FIXTURE')],
          stream=False,thinking={'type':'enabled'},reasoning_effort='high',max_tokens=32768)
RAW=b'\n\n'+canonical(dict(id='LOCAL_ONLY',model='deepseek-v4-pro',choices=[dict(
    message=dict(content='{}'),finish_reason='stop')],usage=dict(prompt_tokens=1,completion_tokens=2,total_tokens=3))).encode()


def local_connection(port, policy, timeout):
    c=http.client.HTTPConnection('127.0.0.1',port,timeout=timeout);c.auto_open=0;return c


class Handler(BaseHTTPRequestHandler):
    protocol_version='HTTP/1.1'
    def log_message(self,*args):pass
    def do_POST(self):
        self.rfile.read(int(self.headers['Content-Length']))
        self.server.posts.append(self.path)
        scenario=self.server.scenario
        try:
            if scenario=='slow_headers':time.sleep(1.35)
            if scenario=='disconnect':self.connection.close();self.close_connection=True;return
            self.send_response(200)
            self.send_header('Content-Length',str(len(RAW)+100 if scenario in ('keepalive','truncated','hang') else len(RAW)))
            self.send_header('X-Request-ID','local-fixture-id');self.end_headers()
            if scenario in ('slow_body','keepalive','truncated','hang'):
                self.wfile.write(RAW[:2]);self.wfile.flush()
            if scenario=='slow_body':time.sleep(1.35);self.wfile.write(RAW[2:]);self.wfile.flush()
            elif scenario=='keepalive':
                for _ in range(40):self.wfile.write(b'\n');self.wfile.flush();time.sleep(.10)
            elif scenario=='hang':time.sleep(3)
            elif scenario=='truncated':self.close_connection=True
            else:self.wfile.write(RAW);self.wfile.flush()
        except (BrokenPipeError,ConnectionResetError,OSError):pass


class Tests(unittest.TestCase):
    def setUp(self):
        self.root=RUN/'offline_fixtures'/str(time.time_ns())/self._testMethodName
        self.root.mkdir(parents=True)
        self.server=ThreadingHTTPServer(('127.0.0.1',0),Handler)
        self.server.daemon_threads=True;self.server.posts=[];self.server.scenario='complete'
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True);self.thread.start()
        self.policy=dict(DEFAULT_POLICY,response_timeout_seconds=1,max_connect_attempts=1,backoff_seconds=[])
        self.b=PersistentBudget(self.root/'budget.jsonl',run_id='LOCAL_ONLY',protocol_hash='fixture',
            max_calls=3,max_tokens=200000,max_tools=0,max_cost_microusd=1000000,
            token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
            max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=60)
        self.events=[]
    def tearDown(self):self.server.shutdown();self.server.server_close();self.thread.join(1)
    def send(self,scenario,*,new=True,rid='fixture/s0',total=4,emit=None):
        self.server.scenario=scenario
        self.b.reserve_network(2000,32768,job_id='fixture',capability='teacher',request_id=rid,
            request_hash=fingerprint(BODY),policy=self.policy,wire_hash=fingerprint(BODY))
        sender=post_teacher_with_deadline if new else post_with_deadline
        return sender(BODY,'LOCAL_KEY',budget=self.b,request_id=rid,policy=self.policy,folder=self.root/rid,
            limits=dict(total_seconds=total,cleanup_seconds=.8,progress_seconds=.1,max_response_bytes=4096),
            connection_factory=functools.partial(local_connection,self.server.server_port),
            emit=emit or (lambda k,p:self.events.append((k,p))))
    def assert_clean_unknown(self,rid='fixture/s0'):
        c=json.loads((self.root/rid/'Executor_Cleanup.json').read_text())
        self.assertTrue(c['stopped']);self.assertLess(c['cleanup_seconds'],.8)
        self.assertEqual(self.b.request_state(rid)['status'],'unknown')
        self.assertFalse((self.root/rid/'Response_Complete.json').exists())
    def test_old_idle_limit_reproduced_new_body_wait_succeeds(self):
        with self.assertRaises(SendUnknown):self.send('slow_body',new=False,rid='old/s0')
        self.assert_clean_unknown('old/s0')
        receipt,raw=self.send('slow_body',rid='new/s0')
        self.assertEqual(raw,RAW);self.assertTrue(receipt['body_complete']);self.assertEqual(len(self.server.posts),2)
    def test_slow_headers_within_same_total(self):
        receipt,raw=self.send('slow_headers');self.assertEqual(raw,RAW);self.assertTrue(receipt['body_complete'])
        self.assertEqual(len(self.server.posts),1)
    def test_keepalive_does_not_reset_total(self):
        started=time.monotonic()
        with self.assertRaises(SendUnknown):self.send('keepalive',total=1.2)
        self.assertLess(time.monotonic()-started,2.4);self.assert_clean_unknown();self.assertEqual(len(self.server.posts),1)
        self.assertGreater((self.root/'fixture/s0/response.partial.bin').stat().st_size,2)
    def test_disconnect_has_one_post(self):
        with self.assertRaises(SendUnknown):self.send('disconnect')
        self.assert_clean_unknown();self.assertEqual(len(self.server.posts),1)
    def test_incomplete_content_length_not_a_response(self):
        with self.assertRaises(SendUnknown):self.send('truncated')
        self.assert_clean_unknown();self.assertEqual(len(self.server.posts),1)
    def test_cancel_cleans_process_and_keeps_reserve(self):
        def cancel(kind,payload):
            if kind=='READING_BODY':raise KeyboardInterrupt('LOCAL_CANCEL')
        with self.assertRaises(KeyboardInterrupt):self.send('hang',emit=cancel)
        self.assert_clean_unknown();self.assertEqual(len(self.server.posts),1)
        self.assertGreater(self.b.snapshot()['charged_or_reserved_cost_microusd'],0)
    def test_full_durable_response_survives_no_resend(self):
        self.send('complete')
        one=receipt_at(self.root/'fixture/s0','fixture/s0',fingerprint(BODY))
        two=receipt_at(self.root/'fixture/s0','fixture/s0',fingerprint(BODY))
        self.assertEqual(one,two);self.assertEqual(one[1],RAW);self.assertEqual(len(self.server.posts),1)
        with self.assertRaisesRegex(RuntimeError,'replayed'):
            post_teacher_with_deadline(BODY,'LOCAL_KEY',budget=self.b,request_id='fixture/s0',policy=self.policy,
                folder=self.root/'fixture/s0',limits=dict(total_seconds=4,cleanup_seconds=.8,progress_seconds=.1,max_response_bytes=4096))


if __name__=='__main__':
    started=time.monotonic();suite=unittest.defaultTestLoader.loadTestsFromTestCase(Tests)
    result=unittest.TextTestRunner(verbosity=2).run(suite)
    from failure_evo.pilot_runtime import write_json
    write_json(RUN/'Transport_Acceptance.json',dict(passed=result.wasSuccessful(),tests=result.testsRun,
        errors=[str(t) for t,_ in result.errors],failures=[str(t) for t,_ in result.failures],
        elapsed_seconds=time.monotonic()-started,real_model_requests=0,worker_calls=0,
        real_loopback_http=True,server='127.0.0.1 only',old_wire_not_modified=True))
    sys.exit(0 if result.wasSuccessful() else 1)
