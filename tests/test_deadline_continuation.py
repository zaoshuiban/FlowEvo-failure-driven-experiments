"""Local process/socket substitutes only: no provider, model or skill Worker."""
import functools
import json
from pathlib import Path
import sys
import time
import unittest

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo.contracts import fingerprint, canonical
from failure_evo.deadline_transport import post_with_deadline, receipt_at, durable_json
from failure_evo.deadline_solver import DeadlineSolver
from failure_evo.network_transport import DEFAULT_POLICY, SendUnknown
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.evidence import EvidenceStore
from code_math.no_gold import PublicMathTask, solver_messages
import continue_frozen_package_transfer as c
from report_frozen_package_continuation import summarize


class Socket:
    def settimeout(self, value):self.timeout=value


class Body:
    status=200
    def __init__(self, scenario, payload):
        self.scenario=scenario;self.payload=payload;self.length=None if scenario=='keepalive' else len(payload)
    def read1(self, count):
        if self.scenario=='keepalive':time.sleep(.025);return b'\n'
        if self.scenario=='truncated':self.length=20;return b''
        chunk=self.payload[:count];self.payload=self.payload[count:];self.length=len(self.payload)
        return chunk
    def getheader(self,name):return None


class Connection:
    def __init__(self, scenario, log, payload, policy, timeout):
        self.scenario=scenario;self.log=log;self.payload=payload;self.sock=Socket()
    def connect(self):pass
    def request(self, method, path, body, headers):
        # Do not retain headers/key, even in this local fake.
        with Path(self.log).open('a') as f:f.write(canonical(dict(method=method,path=path,wire_sha256=fingerprint(json.loads(body))))+'\n')
    def getresponse(self):
        if self.scenario=='disconnect':raise ConnectionResetError('local injected disconnect')
        return Body(self.scenario,self.payload)
    def close(self):pass


def response(usage=True):
    x=dict(id='local-response',model='deepseek-flash',choices=[dict(message=dict(content='{"action":"answer","answer":"3","explanation":"fixture"}'),finish_reason='stop')])
    if usage:x['usage']=dict(prompt_tokens=10,completion_tokens=8,total_tokens=18)
    return canonical(x).encode()


class TestContinuation(unittest.TestCase):
    def setUp(self):
        self.folder=c.RUN/'offline_fixtures'/str(time.time_ns())/self._testMethodName
        self.folder.mkdir(parents=True)
        self.b=PersistentBudget(self.folder/'budget.jsonl',run_id='engineering:continuation',
            protocol_hash='fixture',max_calls=4,max_tokens=200000,max_tools=0,max_cost_microusd=200000,
            token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
            max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=60)
        self.limits=dict(total_seconds=1.0,cleanup_seconds=.8,progress_seconds=.2,max_response_bytes=4*1024*1024)
        self.events=EvidenceStore(self.folder/'events.jsonl');self.log=self.folder/'posts.jsonl'
    def factory(self,scenario='complete',payload=None):
        return functools.partial(Connection,scenario,str(self.log),payload or response())
    def send(self,scenario):
        body=dict(model='deepseek-flash',messages=[],max_tokens=10,stream=False)
        self.b.reserve_network(100,10,job_id='fixture',capability='fixture',request_id='fixture/s0',
            request_hash=fingerprint(body),policy=DEFAULT_POLICY,wire_hash=fingerprint(body))
        return post_with_deadline(body,'local-test-key',budget=self.b,request_id='fixture/s0',
            policy=DEFAULT_POLICY,folder=self.folder/'http',limits=self.limits,
            connection_factory=self.factory(scenario),
            emit=lambda k,p:self.events.append(k,p,time.time()))
    def test_keepalive_has_total_deadline_and_bounded_cleanup(self):
        start=time.monotonic()
        with self.assertRaises(SendUnknown):self.send('keepalive')
        self.assertLess(time.monotonic()-start,2.5)
        self.assertEqual(len(self.log.read_text().splitlines()),1)
        self.assertTrue((self.folder/'http/response.partial.bin').stat().st_size>0)
        self.assertFalse((self.folder/'http/Response_Complete.json').exists())
        cleanup=json.loads((self.folder/'http/Executor_Cleanup.json').read_text())
        self.assertTrue(cleanup['stopped']);self.assertLess(cleanup['cleanup_seconds'],.8)
        self.assertEqual(self.b.request_state('fixture/s0')['status'],'unknown')
    def test_disconnect_does_not_resend(self):
        with self.assertRaises(SendUnknown):self.send('disconnect')
        self.assertEqual(len(self.log.read_text().splitlines()),1)
        self.assertEqual(sum(r['kind']=='SEND_UNKNOWN' for r in self.events.records()),1)
        self.assertEqual(self.b.snapshot()['calls'],1)
    def test_truncated_content_length_is_not_complete(self):
        with self.assertRaises(SendUnknown):self.send('truncated')
        self.assertFalse((self.folder/'http/Response_Complete.json').exists())
    def client(self,usage=True,fault=lambda *a:None):
        return DeadlineSolver(self.folder/'episode',self.b,network_policy=DEFAULT_POLICY,
            limits=dict(self.limits,total_seconds=3),connection_factory=self.factory(payload=response(usage)),
            test_key='local-test-key',fault=fault)
    def kwargs(self):
        task=PublicMathTask(task_id='fixture',problem='Compute 1+2.')
        return dict(messages=solver_messages(task,profile=c.p.POLICY.mode,catalog=[],transcript=[],remaining_requests=4),
                    policy=c.p.POLICY,request_id='fixture/r0/B/s0')
    def test_crash_after_full_save_replays_once_without_new_send(self):
        def crash(*args):raise RuntimeError('injected after raw fsync')
        with self.assertRaisesRegex(RuntimeError,'injected'):self.client(fault=crash).generate_no_gold(**self.kwargs())
        client=self.client();first=client.generate_no_gold(**self.kwargs())
        second=client.generate_no_gold(**self.kwargs())
        self.assertEqual(first,second);self.assertEqual(len(self.log.read_text().splitlines()),1)
        self.assertEqual(len(client.cache.records()),1)
        self.assertEqual(self.b.snapshot()['calls'],1)
    def test_complete_response_unknown_usage_retains_reserve(self):
        result=self.client(usage=False).generate_no_gold(**self.kwargs())
        self.assertIsNone(result['provider_usage'])
        self.assertEqual(result['usage_accounting'],'RESERVATION_UPPER_BOUND_NOT_PROVIDER_USAGE')
        self.assertEqual(self.b.request_state('fixture/r0/B/s0')['status'],'unknown')
        self.assertGreater(self.b.snapshot()['charged_or_reserved_cost_microusd'],0)
        self.assertEqual(len(self.log.read_text().splitlines()),1)
    def test_old_schedule_and_pause_conditions(self):
        mapped=c.ordered_mapping(c.p.read(c.p.RUN/'postrun/Actual_Run_States.json'),c.p.read(c.p.RUN/'Schedule.json'))
        self.assertEqual(len(mapped),148)
        self.assertEqual(sum(x['action']=='RUN_ORIGINAL_EPISODE' for x in mapped),145)
        allowed=[x['original_episode_id']+'/s'+str(s) for x in mapped if x['action']=='RUN_ORIGINAL_EPISODE' for s in range(4)]
        self.assertEqual(len(allowed),580);self.assertNotIn(c.UNKNOWN,allowed)
        self.assertEqual(sum(x['action']=='REUSE_ORIGINAL_LOCK_AND_SCORE' for x in mapped),2)
        self.assertIn(c.p.RUN.name+'/omni-row-2652/r0/B/s0',allowed)
        self.assertIsNone(c.pause_reason(['SEND_UNKNOWN','RESPONSE_COMPLETE']))
        self.assertEqual(c.pause_reason(['SEND_UNKNOWN','RESPONSE_COMPLETE','SEND_UNKNOWN']),'FROZEN_NETWORK_PAUSE_THRESHOLD')
    def test_archived_wire_is_unchanged(self):
        from failure_evo.workflow_protocol_v2 import prepare,Limits
        from failure_evo.math_transport import validate_solver_messages
        checked=0
        for path in c.p.LIVE.glob('episodes/*/repeat_*/*/requests.jsonl'):
            for row in EvidenceStore(path).records():
                if row['kind']!='NO_GOLD_REQUEST':continue
                payload=row['payload'];wire=payload['wire']
                validate_solver_messages(wire['messages'],c.p.POLICY)
                rebuilt=prepare(wire['messages'],limits=Limits(input_token_upper=c.p.POLICY.input_upper,
                    output_tokens=c.p.POLICY.output_tokens),temperature=c.p.POLICY.temperature)
                self.assertEqual(rebuilt.body,wire)
                self.assertEqual(rebuilt.sha256,payload['wire_sha256']);checked+=1
        self.assertEqual(checked,9)
    def test_missing_math_fail_and_unstarted_are_distinct(self):
        pairs=[dict(task_id='a',family_id='a',B='PASS',R='PASS'),
               dict(task_id='b',family_id='b',B='FAIL',R='INFRASTRUCTURE_MISSING'),
               dict(task_id='c',family_id='c',B='NOT_STARTED',R='NOT_STARTED')]
        s=summarize(pairs)
        self.assertEqual(s['verdict_counts']['B']['FAIL'],1)
        self.assertEqual(s['verdict_counts']['B']['NOT_STARTED'],1)
        self.assertEqual(s['verdict_counts']['R']['INFRASTRUCTURE_MISSING'],1)
        self.assertEqual(s['missing_outcome_difference_bounds'],[-1/3,2/3])
        self.assertIsNone(s['family_bootstrap_95_with_missing_bounds'])


if __name__=='__main__':
    suite=unittest.defaultTestLoader.loadTestsFromTestCase(TestContinuation)
    start=time.monotonic();result=unittest.TextTestRunner(verbosity=2).run(suite)
    record=dict(passed=result.wasSuccessful(),tests_run=result.testsRun,
        failures=[str(t) for t,_ in result.failures],errors=[str(t) for t,_ in result.errors],
        elapsed_seconds=time.monotonic()-start,real_model_requests=0,worker_calls=0,
        test_source_sha256=c.p.sha(__file__),fixtures_root=str(c.RUN/'offline_fixtures'),
        transport_source_sha256=c.p.sha(ROOT/'FlowEvo/src/failure_evo/deadline_transport.py'),
        solver_source_sha256=c.p.sha(ROOT/'FlowEvo/src/failure_evo/deadline_solver.py'))
    from failure_evo.pilot_runtime import write_json
    write_json(c.RUN/'Offline_Acceptance.json',record)
    sys.exit(0 if result.wasSuccessful() else 1)
