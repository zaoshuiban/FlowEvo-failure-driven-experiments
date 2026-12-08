"""Finite local transport/controller faults; zero provider/model/Worker calls."""
import json
from pathlib import Path
import tempfile
from unittest.mock import patch

import continue_siliconflow_qwen35_probe as c
import test_siliconflow_qwen35_probe as fixtures


def budget_at(root,ids):
    return c.ContinuationBudget(root/'budget.jsonl',run_id='engineering:auto-continue',protocol_hash='LOCAL_ONLY',
        max_calls=8,max_tokens=8*36864,max_tools=0,max_cost_microusd=1196350,
        token_rate_microusd_per_million=1000000,model_rates={'siliconflow-actor':[125000,1000000]},
        tool_cost_upper_microusd=0,max_tool_milliseconds=0,tool_milliseconds_upper=15000,wall_seconds=3600,
        seal_dir=root/'quarantined_requests',request_folders=ids)


def solver_at(folder,budget,ids,factory=fixtures.FakeConnection,fault=lambda *args:None):
    return c.old.SiliconFlowSolver(folder,budget,clock=c.RunClock(budget,c.old.DEADLINE),
        network_policy=c.old.NETWORK_POLICY,authorization=None,allowed_request_ids=set(ids),
        message_validator=lambda *args:None,connection_factory=factory,
        test_key='LOCAL_FAKE_NO_CREDENTIAL',fault=fault)


def acceptance():
    target=c.RUN/'Acceptance.json'
    if target.exists():
        old=c.read(target)
        assert all(c.sha(c.old.REPO/n)==h for n,h in old['sources'].items())
        return old
    checks=[]
    schedule,_=c.remaining_schedule()
    assert len(schedule)==26 and [x['sequence'] for x in schedule]==list(range(14,40))
    assert all(not c.old.episode_folder(x).exists() for x in schedule)
    checks.append('only_original_unstarted_positions15_to40_no_parent_replay_or_future')
    messages=[dict(role='system',content='Local fake'),dict(role='user',content='Fixture')]
    with tempfile.TemporaryDirectory(prefix='qwen35-auto-continue-') as temp:
        root=Path(temp);first='engineering/missing/s0';second='engineering/next/s0'
        ids={first:root/'missing',second:root/'next'};b=budget_at(root,ids)
        broken=solver_at(ids[first],b,{first},fixtures.DisconnectConnection)
        try:broken.generate_no_gold(messages=messages,policy=c.old.POLICY,request_id=first)
        except c.SendUnknown:pass
        else:raise AssertionError('missing response was accepted')
        before=b.snapshot();assert b.blocking_requests()==[first]
        state=b.request_state(first);proof=c.seal_unknown(b,first)
        assert b.blocking_requests()==[] and b.request_state(first)==state and b.snapshot()==before
        checks.append('transport_failure_quarantined_without_ledger_settlement_or_reservation_release')
        next_solver=solver_at(ids[second],b,{second})
        next_solver.generate_no_gold(messages=messages,policy=c.old.POLICY,request_id=second)
        assert b.snapshot()['calls']==2 and b.request_state(first)==state
        assert b.snapshot()['charged_or_reserved_cost_microusd']>=state['cost_upper_microusd']
        try:broken.generate_no_gold(messages=messages,policy=c.old.POLICY,request_id=first)
        except RuntimeError:pass
        else:raise AssertionError('quarantined request resent')
        assert len([x for x in broken.events.records() if x['kind']=='SEND_STARTED'])==1
        checks.append('next_original_id_can_send_but_sealed_id_never_resends')
        forged=dict(proof,cost_upper_microusd=0)
        try:c.validate_seal(b,first,forged)
        except ValueError:pass
        else:raise AssertionError('forged proof accepted')
        cleanup=ids[first]/'http'/c.fingerprint(first)/'Executor_Cleanup.json'
        raw=cleanup.read_bytes();bad=c.read(cleanup);bad['stopped']=False;cleanup.write_text(json.dumps(bad))
        try:b.blocking_requests()
        except ValueError:pass
        else:raise AssertionError('unclean executor bypassed')
        cleanup.write_bytes(raw)
        checks.append('forged_seal_and_unclean_executor_are_global_errors')
    with tempfile.TemporaryDirectory(prefix='qwen35-durable-replay-') as temp:
        root=Path(temp);rid='engineering/replay/s0';ids={rid:root/'episode'};b=budget_at(root,ids)
        def crash(*args):raise RuntimeError('AFTER_BODY_DURABLE')
        client=solver_at(ids[rid],b,{rid},fault=crash)
        try:client.generate_no_gold(messages=messages,policy=c.old.POLICY,request_id=rid)
        except RuntimeError as exc:assert str(exc)=='AFTER_BODY_DURABLE'
        else:raise AssertionError('fault missing')
        c.old.check_health(b,c.RunClock(b,c.old.DEADLINE),ids)
        try:c.seal_unknown(b,rid)
        except ValueError:pass
        else:raise AssertionError('complete body quarantined')
        client=solver_at(ids[rid],b,{rid})
        client.generate_no_gold(messages=messages,policy=c.old.POLICY,request_id=rid)
        assert len([x for x in client.events.records() if x['kind']=='SEND_STARTED'])==1
        checks.append('durable_response_replayed_once_no_new_POST_no_quarantine')
    with tempfile.TemporaryDirectory(prefix='qwen35-main-loop-') as temp:
        root=Path(temp);live=root/'real_01'
        schedule=[dict(sequence=14+i,task_id=f'fixture{i}',episode_id=f'engineering/fixture{i}') for i in range(2)]
        tasks={x['task_id']:c.old.PublicMathTask(x['task_id'],'Local old development fixture') for x in schedule}
        ids=c.folders_for(schedule,live);b=budget_at(live,ids)
        c.immutable(root/'Budget_Baseline.json',dict(absolute_deadline_utc=c.old.DEADLINE,parent_cost_reserved_microusd=303650))
        original_solver=c.old.SiliconFlowSolver
        original_folders=c.folders_for
        def factory(folder,budget,**kwargs):
            transport=fixtures.DisconnectConnection if Path(folder).name=='fixture0' else fixtures.MathConnection
            return original_solver(folder,budget,**kwargs,connection_factory=transport,test_key='LOCAL_FAKE_NO_CREDENTIAL')
        with patch.object(c,'RUN',root),patch.object(c,'LIVE',live),patch.object(c,'verify',return_value={}),\
             patch.object(c,'remaining_schedule',return_value=(schedule,tasks)),patch.object(c,'account',return_value=b),\
             patch.object(c,'folders_for',side_effect=lambda s:original_folders(s,live)),\
             patch.object(c.old,'SiliconFlowSolver',side_effect=factory),patch.object(c,'score',side_effect=lambda item:None):
            result=c.run()
        assert result['completed_new']==1 and result['infrastructure_missing_joint']==2
        assert (live/'episodes/fixture0/Sealed_Episode.json').exists()
        assert (live/'episodes/fixture1/Locked.json').exists()
        assert b.snapshot()['calls']==5 and len(b.snapshot()['unknown_or_pending_requests'])==1
        checks.append('actual_controller_loop_continues_next_episode_after_single_transport_failure')
    assert c.pause_reason(1,0) is None and c.pause_reason(2,1) is None
    assert c.pause_reason(3,1)=='CUMULATIVE_SEND_UNKNOWN_LIMIT'
    assert c.pause_reason(2,2)=='CONSECUTIVE_TRANSPORT_EPISODE_FAILURE_LIMIT'
    checks.append('fixed_two_consecutive_or_three_total_pause_limits')
    result=dict(passed=True,checks=checks,real_model_requests=0,real_network_requests=0,worker_calls=0,
        scope='Local fake transport and unchanged real controller only; no benchmark answers generated.',
        sources={n:c.sha(c.old.REPO/n) for n in ('scripts/continue_siliconflow_qwen35_probe.py','scripts/test_siliconflow_qwen35_continuation.py')})
    c.immutable(target,result);return result


if __name__=='__main__':print(json.dumps(acceptance(),ensure_ascii=False,indent=2))
