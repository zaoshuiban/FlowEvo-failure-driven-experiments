"""Narrow, zero-network acceptance for the new fixed provider and probe wiring."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import siliconflow_qwen35_probe_provider as provider
from failure_evo.contracts import canonical, fingerprint
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.math_acquisition import immutable
from failure_evo.workflow_protocol_v2 import Limits, PreflightRejected
from request_time_guard import RunClock, NotSentTimeBudget


class FakeSocket:
    def settimeout(self, value):
        pass


class FakeResponse:
    status = 200
    def __init__(self, raw):
        self.raw = raw
        self.length = len(raw)
    def read1(self, size):
        out, self.raw = self.raw[:size], self.raw[size:]
        self.length = len(self.raw)
        return out
    def getheader(self, name):
        return None


class FakeConnection:
    def __init__(self, *args):
        self.sock = FakeSocket()
    def connect(self):
        pass
    def close(self):
        pass
    def request(self, method, path, body, headers):
        wire = json.loads(body)
        assert wire['model'] == provider.MODEL and wire['enable_thinking'] is False
        assert 'thinking' not in wire and 'tools' not in wire and 'response_format' not in wire
        assert method == 'POST' and path == '/chat/completions'
        raw = dict(model=provider.MODEL, provider='SiliconFlow', id='LOCAL_FORMAT_RESPONSE',
                   choices=[dict(message=dict(content='{"action":"answer","answer":"68"}'),
                                 finish_reason='stop')],
                   usage=dict(prompt_tokens=100, completion_tokens=12, total_tokens=112,
                              completion_tokens_details=None))
        self.response = FakeResponse(canonical(raw).encode())
    def getresponse(self):
        return self.response


class DisconnectConnection(FakeConnection):
    def getresponse(self):
        raise ConnectionResetError('LOCAL_FAULT_AFTER_SEND')


class ThinkingConnection(FakeConnection):
    def request(self, method, path, body, headers):
        super().request(method,path,body,headers)
        raw=json.loads(self.response.raw)
        raw['choices'][0]['message']['reasoning_content']='Unexpected hidden thought output'
        self.response=FakeResponse(canonical(raw).encode())


class MathConnection(FakeConnection):
    def request(self, method, path, body, headers):
        super().request(method,path,body,headers)
        public=json.loads(json.loads(body)['messages'][1]['content'])
        remaining=public['remaining_requests']
        actions={4:dict(action='call',operation_id='unregistered_local_fixture',arguments={}),
                 3:dict(action='work',explanation='Local fixture own reasoning'),
                 2:dict(action='answer',answer='5'),
                 1:dict(action='answer',answer='68')}
        raw=json.loads(self.response.raw)
        raw['choices'][0]['message']['content']=canonical(actions[remaining])
        self.response=FakeResponse(canonical(raw).encode())


def new_budget(path, run_id='engineering:lightweight-provider-acceptance'):
    return PersistentBudget(path / 'budget.jsonl', run_id=run_id,
        protocol_hash='LOCAL_ZERO_NETWORK_FIXTURE', max_calls=8, max_tokens=8*36864,
        max_tools=0, max_cost_microusd=1500000,
        token_rate_microusd_per_million=1000000, tool_cost_upper_microusd=0,
        max_tool_milliseconds=0, tool_milliseconds_upper=15000, wall_seconds=7200,
        model_rates={'siliconflow-actor':(125000, 1000000)})


def make_solver(path, budget, *, factory=FakeConnection, fault=lambda *args: None):
    import run_siliconflow_qwen35_probe as runner
    return provider.SiliconFlowSolver(path, budget,
        clock=RunClock(budget, runner.DEADLINE), network_policy=provider.NETWORK_POLICY,
        authorization=None, allowed_request_ids={'engineering/test/s0'},
        message_validator=lambda *args: None, connection_factory=factory,
        test_key='LOCAL_FAKE_NOT_A_CREDENTIAL', fault=fault)


def acceptance():
    import run_siliconflow_qwen35_probe as runner
    target = runner.RUN / 'Acceptance.json'
    if target.exists():
        existing = runner.read(target)
        for name, digest in existing['sources'].items():
            if runner.sha(runner.REPO / name) != digest:
                raise ValueError('ACCEPTANCE_SOURCE_CHANGED:' + name)
        return existing
    checks = []
    messages = [dict(role='system', content='Local protocol fixture'),
                dict(role='user', content='Return the fixed local fixture answer')]
    prepared = provider.prepare_siliconflow(messages)
    assert prepared.body == dict(provider.ACTOR, messages=messages)
    assert not set(prepared.body) & {'thinking','reasoning_effort','response_format','tools','tool_choice'}
    try:
        provider.prepare_siliconflow([dict(role='user',content='x'*40000)])
        raise AssertionError('oversize wire accepted')
    except PreflightRejected:
        pass
    checks.append('fixed_model_route_no_fallback_and_actual_wire_input_cap')
    connection = provider.siliconflow_connection(provider.NETWORK_POLICY, 15)
    assert connection.host == 'api.siliconflow.cn' and connection.port == 443 and connection.auto_open == 0
    with patch('http.client.HTTPSConnection.request') as request:
        connection.request('POST','/chat/completions',body=b'{}',headers={})
        assert request.call_args.args[:2] == ('POST','/v1/chat/completions')
    try:
        connection.request('GET','https://elsewhere.invalid')
        raise AssertionError('foreign destination allowed')
    except PermissionError:
        pass
    connection.close()
    checks.append('fixed_tls_host_and_post_path_no_redirect_or_auto_reconnect')
    with tempfile.TemporaryDirectory(prefix='lightweight-probe-offline-') as tmp:
        root = Path(tmp)
        paid = new_budget(root/'paid',run_id='unapproved-paid-run')
        try:
            provider.SiliconFlowSolver(root/'paid',paid,
                clock=RunClock(paid,runner.DEADLINE),network_policy=provider.NETWORK_POLICY,
                authorization=None,allowed_request_ids={'engineering/test/s0'},
                message_validator=lambda *args: None,connection_factory=FakeConnection,
                test_key='LOCAL_FAKE')
            raise AssertionError('paid test override accepted')
        except PermissionError:
            pass
        try:
            runner.check_authorization({},None)
            raise AssertionError('missing new user authorization accepted')
        except PermissionError:
            pass
        checks.append('paid_test_transport_and_missing_new_authorization_rejected')
        budget = new_budget(root/'normal')
        solver = make_solver(root/'normal',budget)
        result = solver.generate_no_gold(messages=messages,policy=runner.POLICY,
                                         request_id='engineering/test/s0')
        before = budget.snapshot()
        again = solver.generate_no_gold(messages=messages,policy=runner.POLICY,
                                        request_id='engineering/test/s0')
        assert result == again and budget.snapshot() == before
        assert result['provider_identity_status'] == 'FIXED_TLS_ENDPOINT_AND_EXACT_RESPONSE_MODEL'
        assert result['provider_reasoning_tokens'] is None
        assert result['reasoning_tokens_accounting']=='NOT_REPORTED_ZERO_COMPATIBILITY_COUNTER_NOT_OBSERVED'
        assert len([x for x in solver.events.records() if x['kind']=='SEND_STARTED']) == 1
        checks.append('raw_response_persisted_single_send_replay_null_optional_usage_safe')
        crash_budget = new_budget(root/'crash')
        def crash(*args):
            raise RuntimeError('LOCAL_AFTER_DURABLE_RESPONSE_EXIT')
        crashed = make_solver(root/'crash',crash_budget,fault=crash)
        try:
            crashed.generate_no_gold(messages=messages,policy=runner.POLICY,
                                      request_id='engineering/test/s0')
            raise AssertionError('fault did not fire')
        except RuntimeError as exc:
            assert str(exc) == 'LOCAL_AFTER_DURABLE_RESPONSE_EXIT'
        runner.check_health(crash_budget,RunClock(crash_budget,runner.DEADLINE),
                            {'engineering/test/s0':root/'crash'})
        replayed = make_solver(root/'crash',crash_budget)
        replayed.generate_no_gold(messages=messages,policy=runner.POLICY,
                                  request_id='engineering/test/s0')
        assert len([x for x in replayed.events.records() if x['kind']=='SEND_STARTED']) == 1
        checks.append('complete_response_before_controller_exit_replays_without_new_send')
        bad_budget = new_budget(root/'disconnect')
        bad = make_solver(root/'disconnect',bad_budget,factory=DisconnectConnection)
        try:
            bad.generate_no_gold(messages=messages,policy=runner.POLICY,
                                 request_id='engineering/test/s0')
            raise AssertionError('disconnect accepted')
        except Exception as exc:
            assert not isinstance(exc,AssertionError)
        state = bad_budget.request_state('engineering/test/s0')
        assert state['status'] == 'unknown' and state['network_send_started']
        reserve = state['cost_upper_microusd']
        try:
            bad.generate_no_gold(messages=messages,policy=runner.POLICY,
                                 request_id='engineering/test/s0')
            raise AssertionError('unknown request resent')
        except RuntimeError:
            pass
        assert len([x for x in bad.events.records() if x['kind']=='SEND_STARTED']) == 1
        assert bad_budget.request_state('engineering/test/s0')['cost_upper_microusd'] == reserve
        checks.append('send_disconnect_unknown_no_resend_and_full_reservation_retained')
        costly_budget=new_budget(root/'overcost')
        costly=make_solver(root/'overcost',costly_budget,factory=ThinkingConnection)
        try:
            costly.generate_no_gold(messages=messages,policy=runner.POLICY,
                                    request_id='engineering/test/s0')
            raise AssertionError('thinking-mode response accepted')
        except RuntimeError as exc:
            assert 'NONTHINKING_RESPONSE_CONFLICT' in str(exc)
        assert costly_budget.request_state('engineering/test/s0')['status']=='unknown'
        assert len([x for x in costly.events.records() if x['kind']=='SEND_STARTED'])==1
        checks.append('nonthinking_response_conflict_stops_without_resend')
        short_budget = new_budget(root/'short')
        short = make_solver(root/'short',short_budget)
        short.clock.remaining = lambda: 639
        try:
            short.generate_no_gold(messages=messages,policy=runner.POLICY,
                                   request_id='engineering/test/s0')
            raise AssertionError('insufficient full time allowed')
        except NotSentTimeBudget:
            pass
        assert short_budget.request_state('engineering/test/s0') is None
        checks.append('640_second_presend_allowance_without_reservation_or_network')
    with tempfile.TemporaryDirectory(prefix='lightweight-controller-offline-') as tmp:
        root=Path(tmp);budget=new_budget(root)
        old=runner.REPO/'runs/board_counting_failure_transfer_20261126/Train_Public_Tasks.json'
        task=runner.PublicMathTask.parse(next(x for x in runner.read(old) if x['task_id']=='omni-row-453'))
        identity=runner.actor_manifest();eid='engineering/math/old453'
        def validate(messages,policy,request_id):
            runner.check_messages(messages,identity,problem=task.problem,request_id=request_id,episode_id=eid)
        solver=provider.SiliconFlowSolver(root,budget,clock=RunClock(budget,runner.DEADLINE),
            network_policy=provider.NETWORK_POLICY,authorization=None,
            allowed_request_ids={eid+f'/s{i}' for i in range(4)},message_validator=validate,
            connection_factory=MathConnection,test_key='LOCAL_FAKE_NOT_A_CREDENTIAL')
        with runner.scope():
            capacity=runner.bp.capacity_check(task,[])
            controller=runner.NoGoldMathController(solver,root/'controller.jsonl',policy=runner.POLICY,tools=None,library=None)
            locked=controller.solve(task,episode_id=eid,sequence=0,resume=True)
            before=budget.snapshot()
            assert controller.solve(task,episode_id=eid,sequence=0,resume=True)==locked
            assert budget.snapshot()==before
        assert locked['draft_answer']=='5' and locked['final_answer']=='68'
        assert locked['model_calls']==4 and locked['operator_events']==[] and locked['tool_seconds']==0
        wires=[x['payload']['wire'] for x in solver.events.records() if x['kind']=='NO_GOLD_REQUEST']
        bodies=[json.loads(x['messages'][1]['content']) for x in wires]
        assert all(x['catalog']==[] for x in bodies)
        assert bodies[1]['transcript'][0]['feedback']=={'status':'DENIED','error':'NO_OPERATIONS_AVAILABLE'}
        assert runner.grade_locked(locked,'68')=='PASS'
        checks.append('same_four_slot_controller_empty_catalog_call_denial_final_only_lock_replay')
    with tempfile.TemporaryDirectory(prefix='lightweight-format-offline-') as tmp:
        for fixture in runner.format_fixtures():
            correct=dict(action='call',operation_id=fixture['call_spec']['operation_id'],arguments=fixture['expected_call_arguments'])
            class StubSolver:
                def __init__(self,text):self.text=text;self.calls=[]
                def generate_no_gold(self,*,messages,policy,request_id):
                    self.calls.append((messages,request_id))
                    text=self.text if len(self.calls)==1 else canonical(dict(action='answer',answer=fixture['expected_answer']))
                    return dict(text=text,usage=dict(prompt_tokens=1,completion_tokens=1,total_tokens=2))
            for valid in (True,False):
                solver=StubSolver(canonical(correct) if valid else 'not a JSON action')
                folder=Path(tmp)/fixture['id']/str(valid)
                result=runner.run_format_fixture(fixture,solver,folder,episode_id=f'engineering/format/{fixture["id"]}/{valid}',identity=runner.actor_manifest())
                assert len(solver.calls)==2 and result['passed']==valid
                assert result['call_correct']==valid and result['answer_correct']==valid
                second=json.loads(solver.calls[1][0][1]['content'])
                assert 'expected_answer' not in second and 'expected_call_arguments' not in second
                if not valid:
                    assert result['public_feedback']['status']=='FORMAT_ERROR'
                    assert 'value' not in result['public_feedback']
        checks.append('format_stubs_follow_actual_calls_only_invalid_call_cannot_gain_return_credit')
    result = dict(passed=True, checks=checks, real_network_requests=0,
        real_model_requests=0, real_worker_calls=0, local_fake_http_responses=7,
        local_fake_send_disconnect=1,
        sources={name:runner.sha(runner.REPO/name) for name in (
            'scripts/siliconflow_qwen35_probe_provider.py','scripts/run_siliconflow_qwen35_probe.py',
            'scripts/test_siliconflow_qwen35_probe.py')})
    immutable(target,result)
    return result


if __name__ == '__main__':
    print(json.dumps(acceptance(),ensure_ascii=False,indent=2))
