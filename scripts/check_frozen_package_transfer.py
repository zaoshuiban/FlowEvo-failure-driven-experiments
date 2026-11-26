"""Old-fixture wiring only. Synthetic responses, real existing isolated Worker."""
import json
from pathlib import Path
import prepare_frozen_package_transfer as p
from code_math.no_gold import PublicMathTask, NoGoldMathController
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_actor_tools import FrozenOperationRuntime
from failure_evo.math_bounded_protocol import VERSION, capacity_check, public_record, embedded_bytes, RECORD_WIRE_BYTES
from failure_evo.math_scalar_protocol import grade_locked
from failure_evo.math_stream import DurableSolver
from failure_evo.persistent_budget import PersistentBudget
from run_natural_failure_acquisition import copy_library, rows

def check():
    p.verify_initial()
    dest=p.RUN/'Acceptance.json'
    if dest.exists():return p.read(dest)
    root=p.RUN/'preparation'
    # Engineering request usage is synthetic and never entered in the paid ledger.
    budget=PersistentBudget(root/'budget.jsonl',run_id='engineering:'+p.RUN.name,
        protocol_hash=fingerprint(p.read(p.RUN/'Package_Freeze.json')),
        max_calls=16,max_tokens=16*36864,max_tools=8,max_cost_microusd=1000000,
        token_rate_microusd_per_million=1200000,tool_cost_upper_microusd=0,
        max_tool_milliseconds=8*15000,tool_milliseconds_upper=15000,wall_seconds=3600)
    cards=p.enhanced();byentry={c['helper_name']:c['primitive_id'] for c in cards}
    source709=p.read(p.ACQ/'sources/job_1.json')['public_source']
    source457=p.read(p.ACQ/'sources/job_2.json')['public_source']
    tests=[
        ('old-common-fixture','B','Engineering interface fixture only: return the requested count, 2.',
            [('_count_distinct_values',dict(nums=[1,2,3],ops=['+','*']))],'2'),
        ('old-common-fixture','R','Engineering interface fixture only: return the requested count, 2.',
            [('count_hamiltonian_paths',dict(n=2,adj=[[False,True],[True,False]]))],'2'),
        ('omni-row-709','R',source709['problem'],
            [('factorize',dict(n=10**32,bound=200183)),
             ('factorize',dict(n=64312311692944269609355712372657,bound=200183))],'1200974'),
        ('omni-row-457','R',source457['problem'],
            [('count_perfect_matchings_2xn',dict(n=8))],'1156')]
    evidence=[]
    for tid,group,problem,calls,answer in tests:
        folder=root/tid/group;selected=p.base() if group=='B' else cards
        local=copy_library(selected,folder)
        perm=p.prior.permission(local,[tid],2,'development_diagnostic',p.RUN.name)
        immutable(folder/'Permission.json',perm)
        runtime=FrozenOperationRuntime(local,permission=perm,run_id=p.RUN.name,task_id=tid,
            backend=p.prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
        observed=[]
        def sender(wire):
            body=json.loads(wire['messages'][1]['content']);observed.append(body)
            assert body['catalog']==p.prior.catalog(selected)
            slot=4-body['remaining_requests']
            if slot<len(calls):
                entry,args=calls[slot]
                action=dict(action='call',operation_id=byentry[entry],arguments=args)
            else:action=dict(action='answer',explanation='Fixed old engineering fixture; check returned intermediate and requested scalar.',answer=answer)
            return dict(model='deepseek-flash',choices=[dict(message=dict(content=canonical(action)),finish_reason='stop')],
                usage=dict(prompt_tokens=100,completion_tokens=20,total_tokens=120))
        client=DurableSolver(folder,budget,engineering=True,sender=sender,mode=VERSION)
        ctl=NoGoldMathController(client,folder/'controller.jsonl',policy=p.POLICY,tools=runtime)
        task=PublicMathTask(tid,problem)
        lock=ctl.solve(task,episode_id='engineering/'+tid+'/'+group,sequence=len(evidence),resume=True)
        immutable(folder/'Locked.json',lock)
        observed=[json.loads(r['payload']['wire']['messages'][1]['content'])
            for r in rows(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
        assert len(observed)==4 and grade_locked(lock,answer)=='PASS'
        assert all(len(x['catalog'])==len(selected) for x in observed)
        assert [x['calls_allowed'] for x in observed]==[True,True,False,False]
        records=rows(folder/'tools.jsonl')
        finished=[r['payload'] for r in records if r['kind']=='FROZEN_CALL_FINISHED']
        assert len(finished)==1 and finished[0]['worker_status']=='OK'
        feedback=finished[0]['public_result']
        assert any(any(t['feedback']==feedback for t in x['transcript']) for x in observed[1:])
        if tid=='omni-row-709':
            rejected=observed[1]['transcript'][0]['feedback']
            assert rejected['status']=='DENIED' and 'value' not in rejected
            assert finished[0]['public_result']['value']==[[200131,1],[200153,1],[200159,1],[200171,1],[200177,1],[200183,1]]
        evidence.append(dict(task_id=tid,group=group,requests=4,worker_calls=len(finished),
            full_catalog_delivered=True,return_in_followup=True,scorer_verdict='PASS',
            scope_guard_rejected=tid=='omni-row-709',capacity=capacity_check(task,p.prior.catalog(selected)),
            request_ref=str(folder/'requests.jsonl'),tool_ref=str(folder/'tools.jsonl')))
    assert budget.tool_calls==4
    record=public_record('X'*32768,dict(status='OK',value='Y'*8192))
    assert embedded_bytes(record)<=RECORD_WIRE_BYTES
    result=dict(passed=True,real_model_requests=0,mock_actor_requests=16,real_worker_calls=budget.tool_calls,
        preparation_worker_cap=8,host_fixture_scalar_checks=4,checks=evidence,
        maximal_raw_response_record_bounded=True,algorithm_changes=0,contract_changes=0,
        old_evidence_reused=['source/parameter/compiled validations from Qualified_Draft_Manifest',
            'Hamilton normalization and completed singleton diagnostic'],
        future_evaluation_tasks_used_in_fixture=False,worker_budget=budget.snapshot())
    immutable(dest,result)
    print(canonical(result))
    return result

if __name__=='__main__':check()
