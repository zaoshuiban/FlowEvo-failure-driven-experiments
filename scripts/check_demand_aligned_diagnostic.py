"""Small zero-model historical-regression and genuine Worker connection check."""
import copy
import json
import time
from pathlib import Path

import prepare_demand_aligned_diagnostic as p
import demand_aligned_observation as obs
import prepare_training_demand_transfer as prior
import training_demand_runtime as previous_runtime
import frozen_754_runtime as fixtures
from failure_evo import math_bounded_protocol as bp
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.persistent_budget import PersistentBudget
from code_math.no_gold import PublicMathTask, NoGoldMathController
from run_natural_failure_acquisition import copy_library
from request_time_guard import RunClock


def rows(path):
    return [json.loads(x) for x in Path(path).read_text().splitlines() if x.strip()] if Path(path).exists() else []


def old_bad():
    f=p.PRIOR/'real_01/episodes/math-train-counting_and_probability-387/R/Locked.json'
    return p.read(f)['responses'][1]['text']


def offline_regression():
    target=p.RUN/'preparation/Offline_Regression.json'
    if target.exists():return p.read(target)
    p.verify();old=p.read(p.PRIOR/'postrun/Execution_Audit.json');checks=[]
    base=obs.clarify_common_cards(prior.base())
    catalog=prior.catalog(base+prior.read(prior.RUN/'Increment/Cards.json')[:2])
    with obs.scope():
        for item in old['format_errors']:
            folder=p.PRIOR/'real_01/episodes'/item['task_id']/item['group']
            lock=p.read(folder/'Locked.json');slot=item['slot'];text=lock['responses'][slot]['text']
            sent=[e['payload']['wire'] for e in rows(folder/'requests.jsonl') if e['kind']=='NO_GOLD_REQUEST'][slot]
            old_catalog=json.loads(sent['messages'][1]['content'])['catalog']
            stage=obs.call_stages(text,remaining=4-slot,catalog=old_catalog,tool_events=[],observations=[],
                call_id='never-execute-historical-fragment',baseline_ids=[c['primitive_id'] for c in base],
                delivered_catalog=old_catalog)
            assert stage['parser_error'] and not stage['legal_call_message'] and not stage['worker_call_entered']
            assert lock['model_calls']==4 and len(lock['responses'])==4
            assert lock['public_transcript'][slot]['feedback']['status']=='FORMAT_ERROR'
            checks.append(dict(item,raw_ref=str(folder/'Locked.json'),raw_sha256=fingerprint(text),
                stages=stage,original_round_consumed=True,original_no_extra_retry=True))
        assert len(checks)==13 and sum(x['finish_reason']=='length' for x in checks)==5
        h=[x for x in checks if x['task_id']=='math-train-counting_and_probability-387' and x['group']=='R' and x['slot']==1][0]
        assert h['stages']['call_intent']['recognizable_call_intent']
        # Output claims without an actual receipt are never evidence of execution.
        fiction=obs.call_stages(canonical(dict(action='work',explanation='The tool returned 99.')),
            remaining=4,catalog=catalog,tool_events=[],observations=[],call_id='fiction')
        assert not fiction['worker_call_entered'] and not fiction['complete_raw_worker_receipt']
        assert fiction['return_mathematically_correct']=='NOT_EVALUATED'
        # Every quantity label is derived only from a complete frozen contract.
        for card in base+prior.read(prior.RUN/'Increment/Cards.json')[:2]:
            feedback=dict(status='OK',operation_id=card['primitive_id'],source_sha256=card['source_sha256'],
                          value=2,quantity=obs.return_meaning(card))
            record=bp.public_record(canonical(dict(action='call',operation_id=card['primitive_id'],arguments={})),feedback)
            assert record['feedback']==feedback
            assert bp.embedded_bytes(record)<=bp.RECORD_WIRE_BYTES==4096
        # Oversized values remain explicitly omitted in public replay; raw retained.
        huge=dict(status='OK',operation_id=base[0]['primitive_id'],value='9'*8000,
                  quantity=obs.return_meaning(base[0]))
        projection=bp.public_record('bad json',huge)
        assert projection['feedback']['omitted'] and projection['feedback']['sha256']==fingerprint(huge)
        try:bp.public_record('bad json',dict(status='OK',gold_answer='secret'))
        except ValueError:pass
        else:raise AssertionError('PRIVATE_FEEDBACK_NOT_REJECTED')
    assert 'quantity' not in bp.PUBLIC_FEEDBACK_KEYS and bp.FEEDBACK_WIRE_BYTES==1024
    result=dict(passed=True,historical_invalid_responses=13,truncated_responses=5,
        malformed_hamilton_intent_recorded=True,recovered_call_objects_executed=0,
        private_fields_rejected=True,raw_claims_not_execution=True,original_defaults_restored=True,
        unchanged_record_and_input_caps=True,feedback_limit_within_same_record=1536,
        cases=checks,real_model_calls=0,worker_calls=0)
    immutable(target,result);return result


class FixtureConnection(fixtures.FixtureConnection):
    def request(self,method,path,body,headers):
        wire=json.loads(body);public=json.loads(wire['messages'][1]['content'])
        slot=4-public['remaining_requests'];catalog=public['catalog']
        h=next(c['operation_id'] for c in catalog if 'count_hamiltonian_paths' in c['operation_id'])
        mod=next((c['operation_id'] for c in catalog if 'mod_rem_expectation' in c['operation_id']),None)
        if slot==0:
            if mod:answer=dict(action='call',operation_id=mod,arguments=dict(weights=[1,2],upper=3,modulus=4))
            else:answer=dict(action='call',operation_id=h,arguments=dict(n=3,adj=[[False,True,False],[False,False,True],[False,False,False]]))
        elif slot==1:
            if mod:answer=dict(action='call',operation_id=h,arguments=dict(n=3,adj=[[False,True,False],[True,False,True],[False,True,False]]))
            else:answer=None
        else:answer=dict(action='answer',answer='63/2')
        raw=dict(model='deepseek-flash',id='LOCAL_OFFLINE_REPLAY',
            choices=[dict(message=dict(content=canonical(answer) if answer is not None else old_bad()),finish_reason='stop')],
            usage=dict(prompt_tokens=100,completion_tokens=40,total_tokens=140))
        self.response=fixtures.FixtureResponse(canonical(raw).encode())


def connection_check(after_socket_permission=False):
    target=p.RUN/'preparation/Connection_Check.json'
    if target.exists():return p.read(target)
    offline_regression();root=p.RUN/'preparation'
    if after_socket_permission:
        failed=rows(root/'B/invocation_stages.jsonl')
        assert len([r for r in failed if r['kind']=='INVOCATION_INTERRUPTED'])==1
        assert not any(r['kind'] in {'WORKER_CALL_ENTERED','RAW_WORKER_RECEIPT'} for r in failed)
        immutable(root/'Socket_Permission_Interruption.json',dict(
            status='LOCAL_DOCKER_INFO_REJECTED_BEFORE_WORKER_START',
            evidence_ref=str(root/'B/invocation_stages.jsonl'),
            original_receipts_preserved=True,original_worker_reservation_retained=True,
            original_synthetic_request=1,original_real_model_requests=0,original_worker_calls=0,
            new_fixture_namespace='connection_after_socket_permission',
            total_preparation_attempt_cap=12,no_paid_retry_or_unknown_model_send=True))
        root=root/'connection_after_socket_permission'
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,
        protocol_hash=obs.VERSION,max_calls=8,max_tokens=8*36864,max_tools=11 if after_socket_permission else 12,
        max_cost_microusd=1000000,token_rate_microusd_per_million=1200000,
        tool_cost_upper_microusd=0,max_tool_milliseconds=180000,tool_milliseconds_upper=15000,wall_seconds=3600)
    clock=RunClock(budget,'2026-11-30T15:59:59+00:00')
    base=obs.clarify_common_cards(prior.base());increment=[m['card'] for m in p.read(p.RUN/'Prospective_Artifacts.json')]
    immutable(root/'C5_Clarified_Cards.json',base)
    old_h=next(c for c in prior.base() if c['helper_name']=='count_hamiltonian_paths')
    new_h=next(c for c in base if c['helper_name']=='count_hamiltonian_paths')
    assert old_h['source_sha256']==new_h['source_sha256']
    assert old_h['operation_contracts'][old_h['helper_name']]['input_schema']==new_h['operation_contracts'][new_h['helper_name']]['input_schema']
    immutable(root/'Hamilton_Clarification.json',dict(source_sha256=new_h['source_sha256'],
        original_contract=old_h['operation_contracts'][old_h['helper_name']],
        clarified_contract=new_h['operation_contracts'][new_h['helper_name']],
        schema_signature_module_worker_limits_unchanged=True,global_permission_extended=False,
        textual_basis='Original parameters explicitly described directed extension; source uses adj[v][u] without symmetry test. Both groups receive identical clarification.'))
    source=prior.read(prior.RUN/'sources/modular_sum.json')['public_source']
    task=PublicMathTask('old-interface-fixture-1176',source['problem'])
    results=[];systems=[]
    for group in ('B','R'):
        folder=root/group;cards=copy_library(base+(increment if group=='R' else []),folder)
        grant=prior.p.prior.permission(cards,[task.task_id],2,'development_diagnostic',p.RUN.name)
        immutable(folder/'Permission.json',grant)
        runtime=obs.ObservedRuntime(cards,permission=grant,run_id=p.RUN.name,task_id=task.task_id,
            backend=prior.p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget,
            observation_journal=folder/'invocation_stages.jsonl')
        solver=previous_runtime.Solver(folder,budget,clock=clock,expected_catalog=prior.catalog(cards),
            network_policy=p.read(p.PRIOR/'Freeze.json')['network_policy'],
            connection_factory=FixtureConnection,test_key='LOCAL_FAKE_NO_SECRET')
        with obs.scope():
            locked=NoGoldMathController(solver,folder/'controller.jsonl',policy=prior.POLICY,tools=runtime).solve(
                task,episode_id='engineering/'+group,sequence=len(results),resume=True)
            immutable(folder/'Locked.json',locked)
            wires=[e['payload']['wire'] for e in rows(folder/'requests.jsonl') if e['kind']=='NO_GOLD_REQUEST']
            bodies=[json.loads(w['messages'][1]['content']) for w in wires]
            assert len(wires)==4 and [b['calls_allowed'] for b in bodies]==[True,True,False,False]
            assert all(b['catalog']==prior.catalog(cards) for b in bodies)
            assert locked['final_answer']=='63/2'
            first=bodies[1]['transcript'][0]['feedback']
            assert first['value']==('14/9' if group=='R' else 1)
            assert first['quantity']==obs.return_meaning(next(c for c in cards if c['primitive_id']==first['operation_id']))
            systems.append(wires[0]['messages'][0]['content'])
            cap=bp.capacity_check(task,prior.catalog(cards))
            # Replay the same durable call identity: no second backend execution.
            action=bp.parse_action(locked['responses'][0]['text'],remaining_requests=4)
            before=budget.tool_calls
            assert runtime.invoke(action,call_id='engineering/'+group+'/tool0')==first
            assert budget.tool_calls==before
            stages=[obs.call_stages(locked['responses'][i]['text'],remaining=4-i,
                    catalog=prior.catalog(cards),tool_events=rows(folder/'tools.jsonl'),
                    observations=rows(folder/'invocation_stages.jsonl'),call_id=f'engineering/{group}/tool{i}',
                    followup_feedback=bodies[i+1]['transcript'][i]['feedback'] if i<3 else None,
                    baseline_ids=[c['primitive_id'] for c in base],delivered_catalog=bodies[i]['catalog']) for i in range(4)]
            assert stages[0]['result_delivered_to_actor']
            if group=='B':
                assert stages[1]['call_intent']['recognizable_call_intent'] and not stages[1]['worker_call_entered']
                assert stages[1]['parser_error'] and not stages[1]['legal_call_message']
            else:assert stages[1]['returned_value']==2 and stages[1]['result_delivered_to_actor']
            # Concrete numeric guards and cross-group registration stay closed.
            invalid=dict(action='call',operation_id=new_h['primitive_id'],arguments={'n':1,'adj':[[False]]})
            denied=runtime.invoke(invalid,call_id='engineering/'+group+'/invalid-range')
            assert denied['status']=='DENIED' and budget.tool_calls==before
            if group=='B':
                denied_increment=runtime.invoke(dict(action='call',operation_id=increment[0]['primitive_id'],
                    arguments=dict(weights=[1,2],upper=3,modulus=4)),call_id='engineering/B/not-registered')
                assert denied_increment['error']=='UNKNOWN_OPERATION' and budget.tool_calls==before
        immutable(folder/'Call_Stages.json',stages)
        results.append(dict(group=group,requests=4,synthetic_only=True,capacity=cap,
            stages_ref=str(folder/'Call_Stages.json'),raw_receipts_ref=str(folder/'invocation_stages.jsonl'),
            guard_rejected=True,replay_did_not_execute_again=True,
            reference='Old modular case dependent_carries=14/9; directed3-chain has one permutation, symmetric3-chain has two, independently enumerate3!; fake final63/2 is not Actor correctness evidence.'))
    assert systems[0]==systems[1] and systems[0].endswith(previous_runtime.REMINDER)
    assert budget.tool_calls==3 and budget.calls==8
    immutable(target,dict(passed=True,checks=results,real_model_calls=0,synthetic_responses=8,
        real_worker_calls=3,worker_cap=12,prelaunch_failed_attempts=1 if after_socket_permission else 0,
        preparation_reserved_attempts=4 if after_socket_permission else 3,
        scorer_calls=0,private_task_labels_in_request=False,
        no_new_task_or_scoring_material_used=True,shared_system_sha256=fingerprint(systems[0]),
        transport_and_controller_unchanged=True,baseline_algorithm_and_input_schema_unchanged=True,
        hypothetical_B_R_fixture_only_not_a_diagnostic_outcome=True))
    return p.read(target)


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser();parser.add_argument('phase',choices=['offline','connection'])
    parser.add_argument('--after-socket-permission',action='store_true')
    args=parser.parse_args()
    result=offline_regression() if args.phase=='offline' else connection_check(args.after_socket_permission)
    print(canonical({k:v for k,v in result.items() if k not in {'cases','checks'}}))
