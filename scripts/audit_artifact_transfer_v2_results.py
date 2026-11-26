#!/usr/bin/env python3
"""Post-lock evidence audit. No model, Worker, candidate execution or task regrading.

The frozen task scores remain authoritative. Private parameters are used only
after completion to inspect calls, never to populate an Actor request.
"""
import collections
import json
import sys
from fractions import Fraction
from pathlib import Path
import artifact_transfer_v2_support as v
import prepare_artifact_transfer_v2 as driver
from summarize_artifact_transfer_v2 import records
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_scalar_protocol import validate_actor_messages,parse_action
from failure_evo.math_actor_tools import validate_json_value
from failure_evo.persistent_budget import PersistentBudget

def rational(x):
    try:return Fraction(str(x)) if not isinstance(x,bool) else None
    except (ValueError,ZeroDivisionError):return None

def transformed_hit(p):
    """Equivalent coordinate systems for audit only; not a parameter chooser."""
    if not isinstance(p,dict) or set(p)!={'target_x','target_y','max_steps','step_set'}:return set()
    def key(t,s):return canonical(dict(target=list(t),steps=sorted(map(list,s)),max_steps=p['max_steps']))
    result=set()
    try:
        for swap in (False,True):
            for sx in (-1,1):
                for sy in (-1,1):
                    def change(x,y):return (sx*y,sy*x) if swap else (sx*x,sy*y)
                    result.add(key(change(p['target_x'],p['target_y']),[change(*s) for s in p['step_set']]))
    except (KeyError,TypeError,ValueError):return set()
    return result

def expected_calls(params,mechanism):
    keys=('nums','ops') if mechanism=='count' else ('target_x','target_y','max_steps','step_set')
    out=[]
    for p in [params,params.get('second',{})]:
        if all(k in p for k in keys):out.append({k:p[k] for k in keys})
    return out

def mapping(arguments,expected,mechanism):
    if not expected:return 'NO_FIXED_EXPERT_MAPPING',None
    actual=arguments.get('parameters') if mechanism=='first_hit' and isinstance(arguments,dict) else arguments
    for i,p in enumerate(expected):
        if actual==p:return 'EXACT_PUBLIC_MAPPING',i
        if mechanism=='first_hit' and transformed_hit(actual)&transformed_hit(p):return 'EQUIVALENT_LATTICE_COORDINATES',i
    return 'DOES_NOT_MATCH_FIXED_MAPPING_REQUIRES_REVIEW',None

def expected_return(metadata,gold,mechanism):
    """Only values algebraically identified by the already frozen reference.

    No new oracle computations or regrading. Two-component sums and unsupported
    target quantities are deliberately left unverified at the component level.
    """
    template=metadata.get('template_id','');answer=rational(gold.get('gold_answer'))
    if answer is None:return None
    if mechanism=='count':
        if template in {'count-0','count-1','count-2','count-6','count-7'}:return answer
        if template=='count-3':return (answer-7)/3
        if template=='count-4':return answer/4
    if mechanism=='first_hit':
        if template in {'first-hit-0','first-hit-1','first-hit-2','first-hit-3','first-hit-4','first-hit-7'}:return answer
        if template=='first-hit-5':return (answer+1)/2
        if template=='control-first-hit-0':return Fraction(answer.numerator+answer.denominator)
    return None

def audit():
    plan=driver.verify();live=v.RUN/'real_01'
    if not (live/'Completion.json').exists():raise PermissionError('COMPLETE_BATCH_REQUIRED_FOR_POSTLOCK_AUDIT')
    result=v.read(v.OUT/'Artifact_Transfer_Result.json')
    if result['status']!='COMPLETE':raise ValueError('COMPLETE_READONLY_SUMMARY_REQUIRED')
    metadata={r['task_id']:r for r in v.read(v.RUN/'Task_Metadata.json')}
    tasks={r['task_id']:r for r in v.read(v.RUN/'Public_Tasks.json')}
    private=v.read(v.RUN/'private/Scoring.json')
    manifests=v.read(v.RUN/'Artifact_Manifests.json');cards=[r['compiled_operations'][0] for r in v.read(v.RUN/'Import_Results.json')]
    operations={c['primitive_id']:dict(mechanism='count' if i==0 else 'first_hit',manifest=manifests[i],card=c) for i,c in enumerate(cards)}
    states,_=PersistentBudget._state(records(live/'budget.jsonl'));wires=[];calls=[];groups=collections.defaultdict(collections.Counter)
    score_barriers=[];locks_by_task=collections.defaultdict(list);locks={}
    for e in result['episodes']:
        tid=e['task_id'];arm=e['group'];repeat=e['repeat'];folder=live/'episodes'/tid/f'r{repeat}'/arm
        rr=records(folder/'controller.jsonl');locked=next(r for r in rr if r['kind']=='MATH_ANSWER_LOCKED');lock=locked['payload']
        locks[tid,arm,repeat]=lock;locks_by_task[tid].append(locked)
        request_rows=records(folder/'requests.jsonl')
        raws={r['payload']['request_id']:r['payload']['response'] for r in request_rows if r['kind']=='RAW_RESPONSE'}
        raw_times={r['payload']['request_id']:r['at'] for r in request_rows if r['kind']=='RAW_RESPONSE'}
        for r in request_rows:
            if r['kind']!='NO_GOLD_REQUEST':continue
            q=r['payload'];wire=q['wire'];body=validate_actor_messages(wire['messages']);rid=q['request_id']
            assert body['problem']==tasks[tid]['problem']
            assert body['catalog']==(v.catalog() if arm=='R' else [])
            assert body['remaining_requests']+len(body['transcript'])==4
            step=int(rid.rsplit('/s',1)[1]);assert step==len(body['transcript'])
            for j,t in enumerate(body['transcript']):
                previous=raws[rid.rsplit('/s',1)[0]+'/s'+str(j)]['choices'][0]['message']['content']
                assert t['actor']==previous[:32768]
            raw=raws.get(rid);u=raw.get('usage',{}) if raw else {};hit=u.get('prompt_cache_hit_tokens',0);miss=u.get('prompt_tokens',0)-hit
            peak=(hit*.006+miss*.3+u.get('completion_tokens',0)*1.2)/1e6
            row=dict(task_id=tid,group=arm,repeat=repeat,request_id=rid,wire_sha256=q['wire_sha256'],public_projection_verified=True,
                actual_response_model=raw.get('model') if raw else None,usage=u,received_at_utc_epoch=raw_times.get(rid),
                ledger_status=states.get(rid,{}).get('status','NOT_RESERVED'),ledger_receipt=str(live/'budget.jsonl'),
                peak_rate_estimate_usd=peak,offpeak_rate_estimate_usd=peak/2,provider_billed_usd=None)
            wires.append(row)
            for key in ('prompt_tokens','completion_tokens','total_tokens','prompt_cache_hit_tokens','prompt_cache_miss_tokens'):groups[arm][key]+=u.get(key,0)
        for c in e['calls']:
            op=operations.get(c['operation_id']);m=metadata[tid];g=private[tid]
            mechanism=op['mechanism'] if op else 'unknown';expected=expected_calls(g.get('parameters',{}),mechanism) if op else []
            match,idx=mapping(c['arguments'],expected,mechanism)
            contract_valid=False
            if op:
                contract=op['manifest']['operation_contract']
                try:
                    validate_json_value(c['arguments'],contract['input_schema'])
                    for relation in contract.get('length_relations',[]):
                        assert len(c['arguments'][relation['left']])==len(c['arguments'][relation['right']])+relation['offset']
                    contract_valid=True
                except (ValueError,TypeError,KeyError,AssertionError):match,idx='INVALID_ARGUMENT_CONTRACT',None
                if c['started']:
                    assert c['source_sha256']==op['manifest']['source_sha256'] and c['contract_sha256']==op['manifest']['contract_sha256']
            er=expected_return(m,g,mechanism) if idx is not None else None
            return_status='NOT_INDEPENDENTLY_IDENTIFIED_FROM_EXISTING_REFERENCE'
            if c['worker_status']=='OK' and er is not None:return_status='MATCH' if rational(c['returned_value'])==er else 'MISMATCH'
            control=m['mechanism_stratum'].startswith('control_')
            status='RELATED_TASK_CALL' if not control else 'CONTROL_CALL_NEEDS_SEMANTIC_REVIEW'
            if control and e['math_verdict']=='FAIL' and c['worker_status']=='OK' and rational(e['final_answer'])==rational(c['returned_value']):
                status='RETURN_EQUALS_WRONG_FINAL_REQUIRES_TEXT_REVIEW'
            row=dict(c,task_id=tid,group=arm,repeat=repeat,panel=m['panel'],stratum=m['mechanism_stratum'],template_id=m.get('template_id'),
                mechanism=mechanism,argument_contract_valid=contract_valid,parameter_status=match,matched_component=idx,existing_reference_return_check=return_status,
                semantic_review_status=status,final_answer=e['final_answer'],math_verdict=e['math_verdict'],final_explanation=lock.get('explanation'),
                source_sha256=op['manifest']['source_sha256'] if op else None,dependency_sha256=op['manifest']['dependency_sha256'] if op else None,
                entry_point=op['manifest']['entry_point'] if op else None,
                budget_status=states.get(c['call_id'],{}).get('status','NOT_RESERVED'),new_oracle_or_task_score_calls=0)
            calls.append(row)
    for tid,rows in locks_by_task.items():
        assert len(rows)==4
        ids={r['payload']['locked_sha256'] for r in rows}
        for arm in ('G','R'):
            for repeat in (1,2):
                s=v.read(live/'episodes'/tid/f'r{repeat}'/arm/'score.json')
                assert s['scored_at']>=max(r['at'] for r in rows) and set(s['all_four_locks'].values())==ids
        score_barriers.append(dict(task_id=tid,all_four_locks_before_scoring=True))
    operation_stats={}
    for oid,op in operations.items():
        cc=[c for c in calls if c['operation_id']==oid]
        operation_stats[op['mechanism']]=dict(operation_id=oid,source_sha256=op['manifest']['source_sha256'],
            episodes_catalog_received=sum(oid in e['tools_shown'] for e in result['episodes']),
            selected=len(cc),started=sum(c['started'] for c in cc),returned=sum(c['returned'] for c in cc),
            normal_returns=sum(c['worker_status']=='OK' for c in cc),followup=sum(c['result_delivered_to_actor'] for c in cc),
            parameter_status=dict(collections.Counter(c['parameter_status'] for c in cc)),
            identified_return_checks=dict(collections.Counter(c['existing_reference_return_check'] for c in cc)))
    summary=dict(protocol_sha256=fingerprint(plan),all_wires_public_projection_verified=True,wire_count=len(wires),
        all_four_lock_score_barriers=len(score_barriers),operation_stats=operation_stats,new_model_requests=0,new_worker_calls=0,new_task_scores=0,
        unresolved_unknown_requests=[rid for rid,s in states.items() if s['status'] not in {'settled','not_sent'}],
        original_scores_unchanged=True,interpretation='Post-lock descriptive audit; equality of a tool return and final answer alone is not causal evidence.')
    for name,value in [('Actual_Request_Audit.json',wires),('Actual_Call_Audit.json',calls),('Execution_Integrity_Audit.json',summary)]:
        (v.OUT/name).write_text(canonical(value)+'\n')
    print(canonical(summary))

if __name__=='__main__':audit()
