"""Read-only evidence extraction for the fixed-skill B/R panel.

This post-run helper never imports the runner, opens a budget, grades an answer,
calls a Worker, or sends a model request. It writes only two derived audit files.
All mathematical verdicts come from pre-existing score.json receipts.
"""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path
import sys

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO/'FlowEvo/src'))
from failure_evo.contracts import canonical, fingerprint
from failure_evo.run_health import trusted_usage

RUN = REPO/'runs/fixed_skill_value_20261127'
STATUSES = ('PASS', 'FAIL', 'UNVERIFIED', 'NOT_RUN', 'INFRASTRUCTURE_MISSING')
VERSION = 'fixed-skill-value-readonly-audit-v1'


def read(path):
    return json.loads(Path(path).read_text())


def journal(path, *, chain=False):
    path=Path(path)
    if not path.exists():
        return []
    raw=path.read_bytes()
    if raw and not raw.endswith(b'\n'):
        raise ValueError('PARTIAL_JOURNAL: '+str(path))
    result=[json.loads(line) for line in raw.splitlines() if line.strip()]
    if chain:
        previous='0'*64
        for event in result:
            digest=event['record_hash']
            content={k:v for k,v in event.items() if k!='record_hash'}
            if event['previous_hash']!=previous or fingerprint(content)!=digest:
                raise ValueError('BUDGET_HASH_CHAIN_FAILURE: '+str(path))
            previous=digest
    return result


def file_receipt(path):
    path=Path(path)
    return dict(path=str(path),sha256=hashlib.sha256(path.read_bytes()).hexdigest())


def ledger_state(events):
    """Mirror the append-only ledger's documented states without opening it."""
    states={}
    for event in events:
        p=event['payload'];kind=event['kind']
        if kind=='RESERVED':
            assert p['request_id'] not in states, 'DUPLICATE_LEDGER_ID'
            states[p['request_id']]=dict(p,status='reserved')
        elif kind=='SETTLED':states[p['request_id']].update(status='settled',settlement=p)
        elif kind=='UNKNOWN':states[p['request_id']]['status']='unknown'
        elif kind=='NETWORK_BOUND':states[p['request_id']]['network']=p
        elif kind=='CONNECT_ATTEMPT':states[p['request_id']]['connection_attempts']=p['attempt']
        elif kind=='NETWORK_SEND_STARTED':states[p['request_id']]['network_send_started']=True
        elif kind=='NOT_SENT':states[p['request_id']].update(status='not_sent',not_sent=p)
        elif kind=='NOT_SENT_REOPENED':states[p['request_id']]['status']='reserved'
    return states


def add_costs(records):
    return dict(requests_sent=sum(r['requests_sent'] for r in records),
        complete_responses=sum(r['complete_responses'] for r in records),
        responses_with_trusted_usage=sum(r['usage_known_responses'] for r in records),
        responses_without_trusted_usage=sum(r['usage_unknown_responses'] for r in records),
        known_input_tokens=sum(r['known_input_tokens'] for r in records),
        known_output_tokens=sum(r['known_output_tokens'] for r in records),
        worker_call_entries=sum(r['worker_call_entries'] for r in records),
        complete_worker_receipts=sum(r['complete_worker_receipts'] for r in records),
        worker_seconds=sum(r['worker_seconds'] for r in records),
        dispatch_seconds=sum(r['dispatch_seconds'] for r in records),
        known_usage_peak_price_estimate_usd=sum(r['known_usage_peak_price_estimate_usd'] for r in records),
        incomplete_cost_episodes=sum(not r['cost_record_complete'] for r in records),
        estimates_are_not_billing_receipts=True)


def summarize(run=RUN):
    run=Path(run);live=run/'real_01'
    freeze=read(run/'Freeze.json');budget=freeze['budget']
    receipt=read(run/'Freeze_Receipt.json')
    assert fingerprint(freeze)==receipt['protocol_sha256'], 'PROTOCOL_HASH_MISMATCH'
    manifest={x['task_id']:x for x in read(run/'Task_Manifest.json')}
    schedule=read(run/'Schedule.json')
    assert len(schedule)==budget['episodes'] and len(manifest)==budget['tasks']
    assert len({x['episode_id'] for x in schedule})==len(schedule)
    allowed={x['episode_id']+f'/s{i}' for x in schedule for i in range(4)}
    assert len(allowed)==budget['actor_requests']==96
    base=read(run/'Baseline/Cards.json');increment=read(run/'Increment/Cards.json')
    cards={'B':base,'R':base+increment}
    baseline_ids={c['primitive_id'] for c in base}
    tool_names={c['primitive_id']:c['helper_name'] for c in base+increment}
    expected_catalog={g:[dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
        contract_sha256=fingerprint(c['operation_contracts'][c['helper_name']]),
        contract=c['operation_contracts'][c['helper_name']]) for c in cs] for g,cs in cards.items()}
    # The frozen resource policy sorts the catalog; card storage order is not wire order.
    expected_catalog={g:sorted(entries,key=lambda row:row['operation_id']) for g,entries in expected_catalog.items()}
    evidence=[file_receipt(run/x) for x in ('Freeze.json','Freeze_Receipt.json','Task_Manifest.json','Schedule.json')]
    ledger=journal(live/'budget.jsonl',chain=True)
    states=ledger_state(ledger)
    if ledger:
        assert ledger[0]['kind']=='RUN_OPENED'
        config=ledger[0]['payload']['config']
        assert config['run_id']==run.name and config['protocol_hash']==fingerprint(freeze)
        assert config['max_calls']==96 and config['max_tools']==48 and config['max_cost_microusd']==5000000
        evidence.append(file_receipt(live/'budget.jsonl'))
    records=[];all_sends=[];all_raw={};warnings=[]
    for item in schedule:
        task_id=item['task_id'];meta=manifest[task_id]
        root=live/'episodes'/task_id/f'repeat_{item["repeat"]}'/item['group']
        requests=journal(root/'requests.jsonl');tools=journal(root/'tools.jsonl')
        observed=journal(root/'invocation_stages.jsonl')
        for name in ('requests.jsonl','tools.jsonl','invocation_stages.jsonl','Locked.json','score.json'):
            if (root/name).exists():evidence.append(file_receipt(root/name))
        sends=[x['payload']['request_id'] for x in requests if x['kind']=='SEND_STARTED']
        assert len(sends)==len(set(sends)), 'DUPLICATE_SEND_IN_EPISODE'
        assert set(sends)<=allowed, 'UNPLANNED_SEND'
        all_sends.extend(sends)
        bodies={x['payload']['request_id']:x['payload']['wire'] for x in requests if x['kind']=='NO_GOLD_REQUEST'}
        raw_events=[x for x in requests if x['kind']=='RAW_RESPONSE']
        assert len({x['payload']['request_id'] for x in raw_events})==len(raw_events), 'DUPLICATE_RAW_RESPONSE'
        raw={x['payload']['request_id']:x['payload']['response'] for x in raw_events}
        assert set(raw)<=set(sends), 'RESPONSE_WITHOUT_SEND_MARKER'
        all_raw.update(raw)
        usages=[trusted_usage(x) for x in raw.values()]
        known=[x for x in usages if x]
        status='INFRASTRUCTURE_MISSING' if requests else 'NOT_RUN'
        answer=None;lock=None;score=None
        if (root/'Locked.json').exists():
            lock=read(root/'Locked.json')
            assert fingerprint({k:v for k,v in lock.items() if k!='locked_sha256'})==lock['locked_sha256'], 'LOCK_IDENTITY_DRIFT'
            assert lock['episode_id']==item['episode_id'], 'LOCK_EPISODE_MISMATCH'
            status='UNVERIFIED';answer=lock['final_answer']
        if (root/'score.json').exists():
            assert lock is not None, 'SCORE_WITHOUT_LOCK'
            score=read(root/'score.json')
            assert score['locked_sha256']==lock['locked_sha256'], 'SCORE_LOCK_MISMATCH'
            assert score['task_id']==task_id and score['group']==item['group'] and score['repeat']==item['repeat']
            status=score['math_verdict']
            assert status in ('PASS','FAIL','UNVERIFIED'), 'UNRECOGNIZED_EXISTING_VERDICT'
        starts={x['payload']['call_id']:x['payload'] for x in tools if x['kind']=='FROZEN_CALL_STARTED'}
        entered=[x['payload'] for x in observed if x['kind']=='WORKER_CALL_ENTERED']
        returned=[x['payload'] for x in observed if x['kind']=='RAW_WORKER_RECEIPT']
        publics=[x['payload'] for x in observed if x['kind']=='PUBLIC_RETURN_PREPARED']
        for stream in (entered,returned):
            assert len({x['call_id'] for x in stream})==len(stream), 'DUPLICATE_WORKER_OBSERVATION'
            assert all(x['call_id'] in starts for x in stream), 'WORKER_WITHOUT_IDENTITY'
        call_records=[]
        for public in publics:
            call_id=public['call_id'];op=public['operation_id']
            identity=starts.get(call_id)
            raw_receipt=next((x for x in returned if x['call_id']==call_id),None)
            followups=[]
            for request_id,wire in bodies.items():
                body=json.loads(wire['messages'][1]['content'])
                if any(t.get('feedback')==public['public_result'] for t in body.get('transcript',[])):
                    followups.append(dict(request_id=request_id,sent=request_id in sends))
            call_records.append(dict(call_id=call_id,operation_id=op,
                helper_name=tool_names.get(op),origin='C5' if op in baseline_ids else 'INCREMENT' if op in tool_names else 'UNREGISTERED',
                arguments=identity.get('arguments') if identity else None,
                guarded_identity_recorded=bool(identity),worker_entered=any(x['call_id']==call_id for x in entered),
                complete_raw_worker_receipt=bool(raw_receipt),
                raw_receipt=raw_receipt['receipt'] if raw_receipt else None,
                public_feedback=public['public_result'],followup_records=followups,
                returned_to_sent_followup=any(x['sent'] for x in followups),
                parameter_semantics='NOT_EVALUATED_BY_ACCOUNTING_AUDIT',
                numerical_correctness='NOT_EVALUATED_BY_ACCOUNTING_AUDIT',
                final_use='NOT_EVALUATED_BY_ACCOUNTING_AUDIT'))
        for start in starts.values():
            if not any(x['call_id']==start['call_id'] for x in publics):
                call_records.append(dict(call_id=start['call_id'],operation_id=start['operation_id'],
                    helper_name=tool_names.get(start['operation_id']),arguments=start['arguments'],
                    origin='C5' if start['operation_id'] in baseline_ids else 'INCREMENT',
                    guarded_identity_recorded=True,worker_entered=any(x['call_id']==start['call_id'] for x in entered),
                    complete_raw_worker_receipt=any(x['call_id']==start['call_id'] for x in returned),
                    public_feedback=None,returned_to_sent_followup=False,final_use='INTERRUPTED_NOT_INFERRED'))
        ti=sum(x['input_tokens'] for x in known);to=sum(x['output_tokens'] for x in known)
        complete_cost=bool(lock and len(sends)==4 and len(raw)==4 and len(known)==4)
        record=dict(item,status=status,answer=answer,mechanism=meta['mechanism'],role=meta['stratum'],
            task_type=meta['task_type'],family_id=meta['family_id'],natural=meta['natural'],
            requests_prepared=len(bodies),requests_sent=len(sends),complete_responses=len(raw),
            usage_known_responses=len(known),usage_unknown_responses=len(raw)-len(known),
            known_input_tokens=ti,known_output_tokens=to,
            worker_call_entries=len(entered),complete_worker_receipts=len(returned),
            increment_worker_receipts=sum(starts[x['call_id']]['operation_id'] not in baseline_ids for x in returned),
            worker_seconds=sum(x['payload'].get('worker_seconds',0) for x in tools if x['kind']=='FROZEN_CALL_FINISHED'),
            dispatch_seconds=sum(x['payload'].get('seconds',0) for x in tools if x['kind']=='FROZEN_CALL_FINISHED'),
            known_usage_peak_price_estimate_usd=(ti*budget['peak_input_usd_per_million']+to*budget['peak_output_usd_per_million'])/1e6,
            cost_record_complete=complete_cost,calls=call_records,
            catalog_in_all_sent_wires_matches=bool(sends) and all(json.loads(bodies[k]['messages'][1]['content'])['catalog']==expected_catalog[item['group']] for k in sends),
            episode_root=str(root),locked_sha256=lock['locked_sha256'] if lock else None,
            score_ref=str(root/'score.json') if score else None)
        records.append(record)
    assert len(all_sends)==len(set(all_sends)), 'DUPLICATE_SEND_ACROSS_EPISODES'
    ledger_sends={k for k,v in states.items() if v.get('network_send_started')}
    if ledger_sends!=set(all_sends):warnings.append(dict(kind='SEND_EVENT_LEDGER_DISAGREEMENT',ledger_only=sorted(ledger_sends-set(all_sends)),episode_only=sorted(set(all_sends)-ledger_sends)))
    assert ledger_sends<=allowed and len(all_sends)<=96
    active=[v for v in states.values() if v['status']!='not_sent']
    unknown=[v for v in active if v['status'] not in ('settled','not_sent')]
    def reserved_cost(v):return v.get('settlement',{}).get('cost_microusd',v['cost_upper_microusd'])
    total_cost=sum(reserved_cost(v) for v in active)
    model_states=[v for v in active if v['kind']=='model']
    tool_states=[v for v in active if v['kind']=='tool']
    assert len(model_states)<=96 and len(tool_states)<=48 and total_cost<=5000000
    groups={g:add_costs([r for r in records if r['group']==g]) for g in ('B','R')}
    for group in ('B','R'):
        prefixes=tuple(x['episode_id']+'/' for x in schedule if x['group']==group)
        group_states=[v for v in active if v['request_id'].startswith(prefixes)]
        groups[group]['ledger_charged_or_reserved_microusd']=sum(reserved_cost(v) for v in group_states)
        groups[group]['unknown_or_pending_reserve_microusd']=sum(v['cost_upper_microusd'] for v in group_states if v['status'] not in ('settled','not_sent'))
    accounting=dict(version=VERSION,run_id=run.name,extraction_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        protocol_sha256=fingerprint(freeze),planned_actor_cap=96,planned_formal_worker_cap=48,
        actor_sends=len(all_sends),teacher_sends=0,other_model_sends=0,
        request_ids=all_sends,all_sent_ids_in_frozen_schedule=True,
        ledger_hash_chain_verified=True,ledger_reserved_active_model_requests=len(model_states),
        ledger_reserved_active_worker_calls=len(tool_states),known_not_sent_requests=[k for k,v in states.items() if v['status']=='not_sent'],
        unknown_or_pending_requests=[dict(request_id=v['request_id'],kind=v['kind'],status=v['status'],
            network_send_started=v.get('network_send_started',False),reserved_cost_microusd=v['cost_upper_microusd']) for v in unknown],
        unknown_or_pending_reserve_microusd=sum(v['cost_upper_microusd'] for v in unknown),
        charged_or_reserved_total_microusd=total_cost,
        actual_money_receipt_microusd=sum(v.get('settlement',{}).get('cost_microusd',0) for v in active),
        model_charge_receipt_count=sum('cost_microusd' in v.get('settlement',{}) for v in model_states),
        actual_model_billed_cost_microusd=(sum(v['settlement']['cost_microusd'] for v in model_states)
            if model_states and all('cost_microusd' in v.get('settlement',{}) for v in model_states) else None),
        model_actual_charge_status='NOT_OBSERVED_UNLESS_EXPLICIT_MONEY_SETTLEMENT_PRESENT',
        model_money_unsettled_reserve_microusd=sum(v['cost_upper_microusd'] for v in model_states if 'cost_microusd' not in v.get('settlement',{})),
        request_accounting=[dict(request_id=v['request_id'],status=v['status'],
            reserved_cost_upper_microusd=v['cost_upper_microusd'],
            settled_tokens=v.get('settlement',{}).get('tokens'),
            settled_money_microusd=v.get('settlement',{}).get('cost_microusd'),
            ledger_retained_cost_microusd=reserved_cost(v)) for v in model_states],
        known_usage_is_estimate_not_total_spend=True,unknown_reserve_not_released=True,
        groups=groups,R_minus_B={k:groups['R'][k]-groups['B'][k] for k in ('requests_sent','known_input_tokens','known_output_tokens','worker_call_entries','worker_seconds','dispatch_seconds','known_usage_peak_price_estimate_usd')},
        cost_comparison_excludes_incomplete_episodes=False,missing_requests_not_efficiency_savings=True,
        completion=read(live/'Completion.json') if (live/'Completion.json').exists() else None,
        preparation=read(run/'Acceptance.json'),warnings=warnings,
        evidence=evidence,read_only_inputs=True,new_model_requests=0,new_workers=0,new_scores=0)
    pairs=[]
    for task_id,meta in manifest.items():
        rs={r['group']:r for r in records if r['task_id']==task_id}
        assert set(rs)=={'B','R'}
        b,r=rs['B']['status'],rs['R']['status']
        complete=b in ('PASS','FAIL') and r in ('PASS','FAIL')
        outcome=('BOTH_PASS' if b==r=='PASS' else 'BOTH_FAIL' if b==r=='FAIL' else 'ONLY_R' if r=='PASS' else 'ONLY_B') if complete else 'UNVERIFIED_OR_MISSING'
        def bounds(status):return (1,1) if status=='PASS' else (0,0) if status=='FAIL' else (0,1)
        bl,bu=bounds(b);rl,ru=bounds(r)
        pairs.append(dict(task_id=task_id,mechanism=meta['mechanism'],role=meta['stratum'],
            task_type=meta['task_type'],family_id=meta['family_id'],B=b,R=r,outcome=outcome,
            net_success_difference=(int(r=='PASS')-int(b=='PASS')) if complete else None,
            possible_difference_range=[rl-bu,ru-bl],
            R_increment_worker_receipts=rs['R']['increment_worker_receipts'],
            complete_cost_pair=rs['B']['cost_record_complete'] and rs['R']['cost_record_complete']))
    def summarize_subset(selected):
        ids={x['task_id'] for x in selected};subset=[r for r in records if r['task_id'] in ids]
        counts=Counter(x['outcome'] for x in selected)
        return dict(task_count=len(ids),family_count=len({x['family_id'] for x in selected}),
            episode_count=len(subset),task_ids=[x['task_id'] for x in selected],
            groups={g:{s:sum(r['group']==g and r['status']==s for r in subset) for s in STATUSES} for g in ('B','R')},
            pair_outcomes={s:counts[s] for s in ('BOTH_PASS','BOTH_FAIL','ONLY_R','ONLY_B','UNVERIFIED_OR_MISSING')},
            newly_successful=counts['ONLY_R'],lost_success=counts['ONLY_B'],
            complete_pair_net_success=counts['ONLY_R']-counts['ONLY_B'],
            full_panel_net_possible_range=[sum(x['possible_difference_range'][i] for x in selected) for i in (0,1)],
            costs={g:add_costs([r for r in subset if r['group']==g]) for g in ('B','R')})
    facets={field:{value:summarize_subset([x for x in pairs if x[field]==value]) for value in sorted({x[field] for x in pairs})}
            for field in ('mechanism','role','task_type','family_id')}
    result=dict(version=VERSION,run_id=run.name,protocol_sha256=fingerprint(freeze),
        catalog_order_rule='Frozen CatalogResourcePolicy order by operation_id',
        task_count=len(manifest),family_count=len({m['family_id'] for m in manifest.values()}),
        mechanism_count=len({m['mechanism'] for m in manifest.values()}),planned_episode_count=len(schedule),
        natural_task_count=sum(m['natural'] for m in manifest.values()),natural_transfer='NOT_ESTIMABLE',
        all_frozen_units_retained=True,overall=summarize_subset(pairs),strata=facets,
        mechanism_by_role={f'{mechanism}:{role}':summarize_subset([x for x in pairs if x['mechanism']==mechanism and x['role']==role])
            for mechanism in sorted({x['mechanism'] for x in pairs}) for role in sorted({x['role'] for x in pairs})},
        pairs=pairs,episodes=records,
        effect_scope='Fixed learned-package conditional value on host-constructed tasks; not prospective learning, natural distribution or code-only causality.',
        uncertainty='Small designed panel with ten declared families. No independence or precision gain from repeated family structures, groups or calls; no bootstrap precision claim.',
        semantic_review='Call execution and OK are not mathematical correctness or task rescue. Separate host review of assumptions, parameter meanings, returns and postprocessing remains required.',
        no_new_scoring=True,no_missing_units_removed=True)
    target=run/'postrun';target.mkdir(parents=True,exist_ok=True)
    for name,content in (('Accounting_Audit.json',accounting),('Strata_Result.json',result)):
        (target/name).write_text(json.dumps(content,ensure_ascii=False,indent=2)+'\n')
    return dict(accounting=str(target/'Accounting_Audit.json'),strata=str(target/'Strata_Result.json'),
        observed_episodes=len(records),warnings=warnings,new_requests=0,new_workers=0,new_scores=0)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path,default=RUN)
    print(canonical(summarize(parser.parse_args().run)))
