"""Zero-provider tests using actual archive content and local transport doubles."""
import copy
import functools
import hashlib
import http.client
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
from failure_evo.workflow_delivery_v2 import *
from failure_evo.deadline_transport import post_with_deadline
from failure_evo.network_transport import DEFAULT_POLICY,SendUnknown,_connection
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.contracts import fingerprint
from prepare_spreadsheet_w2_recovery import OUT,OLD,revision_wire
from spreadsheet_w2_fixtures import read,save,FORMULA,BINDING
import run_spreadsheet_w2_recovery as runner


class FakeSocket:
    def settimeout(self,value):pass


class FakeResponse:
    status=200
    def __init__(self,mode):self.mode=mode;self.raw=b'{"usage":{"prompt_tokens":10,"completion_tokens":2}}';self.length=len(self.raw)
    def read1(self,n):
        if self.mode=='read_timeout':raise TimeoutError('injected read timeout')
        if self.mode=='keepalive':time.sleep(.04);self.length=None;return b'\n'
        b=self.raw[:n];self.raw=self.raw[n:];self.length=len(self.raw);return b
    def getheader(self,name):return None


class FakeConnection:
    def __init__(self,mode,log,policy,timeout):
        self.mode=mode;self.log=log;self.sock=FakeSocket();self.record('NEW_CONNECTION')
    def record(self,kind,**items):
        with open(self.log,'a') as f:f.write(canonical({'event':kind,'pid':os.getpid(),**items})+'\n')
    def connect(self):self.record('CONNECT')
    def request(self,method,path,body,headers):self.record('POST',wire_bytes=len(body),wire_sha256=hashlib.sha256(body).hexdigest())
    def getresponse(self):
        if self.mode=='disconnect':raise http.client.RemoteDisconnected('injected missing headers')
        return FakeResponse(self.mode)
    def close(self):self.record('CLOSE')


class RecoveryTests(unittest.TestCase):
    def content(self,n):return read(OLD/'live/teacher'/FORMULA/f'learn_{n}/response.json')['choices'][0]['message']['content']
    def test_actual_archive_field_feedback_and_final_wire(self):
        for n,missing,extras in [(0,['code','diagnostic_guard','source_examples'],['l3_module','limitations']),
                                 (2,[],['l3_module','limitations'])]:
            with self.assertRaises(DeliveryError) as cm:parse_delivery(self.content(n),FORMULA)
            error=error_feedback(cm.exception)
            self.assertEqual(error['missing_keys'],missing);self.assertEqual(error['unexpected_extra_keys'],extras)
            self.assertEqual(error['required_keys'],sorted(FIELDS))
            initial=read(OUT/'teacher_previews'/f'{BINDING}.json')
            wire=revision_wire(initial,self.content(n),{'root_error':error,'execution':'NOT_EXECUTED'})
            payload=json.loads(wire['messages'][1]['content'])
            self.assertEqual(payload['revision']['public_validation_feedback']['root_error'],error)
            self.assertEqual(payload['revision']['previous_formal_content'],self.content(n))
    def test_projection_preserves_all_lexemes_and_source(self):
        raw=self.content(2);projected,audit=project_archive(raw)
        self.assertTrue(audit['all_retained_value_lexemes_byte_identical'])
        a,b=strict_object(raw),strict_object(projected)
        self.assertEqual(a['code'].encode(),b['code'].encode());self.assertEqual(a['contract'],b['contract'])
        self.assertEqual(set(b),FIELDS)
        with self.assertRaisesRegex(DeliveryError,'DECLARED_OPERATIONS'):parse_delivery(projected,FORMULA)
        self.assertEqual(diagnostic_parse(projected,FORMULA),b)
        with self.assertRaises(DeliveryError):diagnostic_parse(projected,BINDING)
    def test_no_repair_of_ambiguous_or_incomplete_content(self):
        raw=self.content(2)
        cases=[raw[:-3],'{"x":1,"x":2}',json.dumps({'delivery_schema':json.loads(raw)}),
               json.dumps({'reasoning_content':raw}),raw+'{}']
        bad=json.loads(raw);bad['l3_module']+='\n';cases.append(json.dumps(bad))
        for text in cases:
            with self.assertRaises((DeliveryError,ValueError)):project_archive(text)
        with self.assertRaises(DeliveryError) as cm:parse_delivery('{"code":',FORMULA)
        self.assertEqual(cm.exception.details['field_checks'],'NOT_EVALUATED')
        self.assertNotIn('missing_keys',cm.exception.details)
    def test_closed_schema_and_scope_are_in_actual_initial_wires(self):
        for sid in (FORMULA,BINDING):
            wire=read(OUT/'teacher_previews'/f'{sid}.json');payload=json.loads(wire['messages'][1]['content'])
            self.assertEqual(set(payload['delivery_schema']),FIELDS)
            self.assertEqual(payload['delivery_schema']['contract']['operations'],OPERATIONS[sid])
            self.assertIn('l2_workflow IS REQUIRED',payload['zz_final_delivery_rule'])
            self.assertIn('Do NOT output l3_module, limitations',wire['messages'][0]['content'])
            self.assertEqual(wire['max_tokens'],32768);self.assertNotIn('temperature',wire)
            self.assertNotIn('reasoning_content',payload)
    def test_scoped_reuse_does_not_mutate_original_engine(self):
        env=runner.engine()
        self.assertEqual(env['OUT'],OUT);self.assertEqual(runner.base.OUT,OLD)
        self.assertIsNot(env['gate'],runner.base.gate)
        self.assertIs(env['gate'].__code__,runner.base.gate.__code__)
        self.assertIs(env['gate'].__globals__['gate'],env['gate'])
        self.assertIs(env['compile_probe'].__code__,runner.base.compile_probe.__code__)
    def test_structural_failure_never_dispatches_candidate(self):
        with tempfile.TemporaryDirectory() as tmp:
            class RT:
                def local(self,*args):raise AssertionError('must not dispatch')
            for n in (0,2):
                raw={'choices':[{'finish_reason':'stop','message':{'content':self.content(n)}}]}
                result,_=runner.validate(RT(),raw,FORMULA,Path(tmp)/str(n))
                self.assertEqual(result['execution'],'NOT_EXECUTED')
                self.assertIn('unexpected_extra_keys',result['root_error'])
    def test_old_authorization_cannot_start_new_run(self):
        old_auth=read(OLD/'User_Authorization.json')
        protocol=read(OUT/'Protocol.json')
        def reader(path):
            if str(path)=='test_authorization':return old_auth
            if Path(path).name=='Protocol.json':return protocol
            if Path(path).name=='Freeze.json':return {'sha256':'NEW_TEST_SHA'}
            raise AssertionError('unexpected read before authorization')
        with patch.object(runner,'verify',return_value='NEW_TEST_SHA'),patch.object(runner,'read',side_effect=reader):
            with self.assertRaisesRegex(PermissionError,'AUTHORIZATION_MISMATCH_run_id'):
                runner.Runtime('test_authorization')
        self.assertFalse((OUT/'live').exists())
    def test_per_skill_and_total_send_caps_precede_dispatch(self):
        class RT:pass
        rt=RT();rt.teacher_records=[{'skill':FORMULA},{'skill':FORMULA}]
        with self.assertRaisesRegex(runner.BudgetExhausted,'TEACHER_SKILL_LIMIT'):
            runner.teacher(rt,FORMULA,'forbidden',{})
        rt.teacher_records=[{'skill':FORMULA}]*2+[{'skill':BINDING}]*2
        with self.assertRaisesRegex(runner.BudgetExhausted,'TEACHER_TOTAL'):
            runner.teacher(rt,BINDING,'forbidden',{})
    def test_fresh_https_constructor_no_pool_or_implicit_reconnect(self):
        a=_connection(DEFAULT_POLICY,1);b=_connection(DEFAULT_POLICY,1)
        try:
            self.assertIsNot(a,b);self.assertEqual(a.auto_open,0);self.assertEqual(b.auto_open,0)
            self.assertEqual(a.host,'api.deepseek.com');self.assertIsNone(a.sock)
        finally:a.close();b.close()
    def transport(self,mode,number=1):
        root=OUT/'zero_api/local_transport'/f'{self._testMethodName}_{time.time_ns()}';root.mkdir(parents=True)
        b=UsageUpperBudget(root/'budget.jsonl',run_id='local-no-provider',protocol_hash='TEST_ONLY',
            max_calls=4,max_tokens=2000000,max_tools=0,max_cost_microusd=4000000,
            token_rate_microusd_per_million=3960000,model_rates={'teacher':[1320000,3960000]},
            tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=120000,wall_seconds=30)
        wire={'model':'LOCAL_TEST_ONLY','messages':[{'role':'user','content':'x'*340000}],'max_tokens':32768}
        log=root/'connections.jsonl';events=[]
        for i in range(number):
            rid=f'local/{i}';b.reserve_network(400000,32768,job_id='test',capability='teacher',request_id=rid,
                request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=DEFAULT_POLICY)
            before=b.snapshot()['charged_or_reserved_cost_microusd']
            call=lambda:post_with_deadline(wire,'LOCAL_TEST_KEY',budget=b,request_id=rid,policy=DEFAULT_POLICY,
                folder=root/str(i),connection_factory=functools.partial(FakeConnection,mode,str(log)),
                limits={'total_seconds':1.5 if mode=='keepalive' else 5,'cleanup_seconds':1,'progress_seconds':.2,'max_response_bytes':4*1024*1024},
                emit=lambda k,p:events.append({'kind':k,**p}))
            if mode=='complete':call()
            else:
                with self.assertRaises(SendUnknown):call()
                self.assertEqual(b.request_state(rid)['status'],'unknown')
                self.assertEqual(b.snapshot()['charged_or_reserved_cost_microusd'],before)
                with self.assertRaises(RuntimeError):call()
            self.assertTrue(read(root/str(i)/'Executor_Cleanup.json')['stopped'])
        rows=[json.loads(x) for x in log.read_text().splitlines()]
        self.assertEqual(sum(r['event']=='POST' for r in rows),number)
        self.assertEqual(sum(r['event']=='NEW_CONNECTION' for r in rows),number)
        self.assertTrue(all(r['wire_bytes']>340000 for r in rows if r['event']=='POST'))
        return rows
    def test_two_large_payloads_use_fresh_executors(self):
        rows=self.transport('complete',2)
        self.assertEqual(len({r['pid'] for r in rows if r['event']=='POST'}),2)
    def test_remote_disconnect_is_unknown_once_with_full_reserve(self):self.transport('disconnect')
    def test_read_failure_is_unknown_once(self):self.transport('read_timeout')
    def test_continuous_partial_body_cannot_extend_total_deadline(self):self.transport('keepalive')


if __name__=='__main__':
    result=unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromTestCase(RecoveryTests))
    save(OUT/'zero_api/Acceptance.json',{'status':'PASS' if result.wasSuccessful() else 'FAIL',
        'tests_run':result.testsRun,'failures':[str(t) for t,_ in result.failures],
        'errors':[str(t) for t,_ in result.errors],'real_model_requests':0,'worker_calls':0,
        'transport':'Local connection doubles + actual new-process deadline path; no provider request or live TLS test.'})
    sys.exit(0 if result.wasSuccessful() else 1)
