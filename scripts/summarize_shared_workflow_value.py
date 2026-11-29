"""Read-only postrun extraction; development and evaluation never pooled.

Reads only existing locks, score receipts and journals. It cannot dispatch a
model, execute a Worker, grade an answer, or modify the experimental assets.
"""
import argparse
from collections import Counter
import datetime as dt
import hashlib
import json
from pathlib import Path

from summarize_fixed_skill_value import (
    REPO, STATUSES, read, journal, ledger_state, file_receipt, add_costs,
    canonical, fingerprint, trusted_usage,
)

RUN=REPO/'runs/shared_workflow_skill_value_20261129'
STAGES=('development','evaluation')
GROUPS=('B1','R1')
VERSION='shared-workflow-two-stage-readonly-audit-v1'
BODY_FIELDS={'version','problem','catalog','transcript','remaining_requests','reply_instruction','calls_allowed'}
RECORD_FIELDS={'version','raw_sha256','raw_utf8_bytes','action','answer','excerpt','excerpt_truncated','excerpt_source','call','feedback'}
FEEDBACK_FIELDS={'status','operation_id','source_sha256','value','error','quantity'}


def public_wire_fact(request_id,wire,*,item,problem,shared,catalog,actor_config,raw,locked_transcript):
    """Pure exact-wire checks, including current-episode-only public replay."""
    messages=wire['messages'];body=json.loads(messages[1]['content'])
    slot=int(request_id.rsplit('/s',1)[1]);remaining=4-slot
    transcript=body.get('transcript',[])
    own_history=[];projection_fields=[]
    for index,row in enumerate(transcript):
        prior=raw.get(item['episode_id']+f'/s{index}')
        content=prior['choices'][0]['message']['content'] if prior else None
        own_history.append(bool(content is not None and row.get('raw_sha256')==hashlib.sha256(content.encode('utf-8')).hexdigest()))
        feedback=row.get('feedback',{})
        allowed_feedback=(set(feedback)=={'omitted','sha256','serialized_utf8_bytes'}
            if feedback.get('omitted') is True else not(set(feedback)-FEEDBACK_FIELDS))
        projection_fields.append(set(row)==RECORD_FIELDS and allowed_feedback)
    return dict(request_id=request_id,
        exactly_two_original_role_messages=(len(messages)==2 and all(set(m)=={'role','content'} for m in messages)
            and messages[0]['role']=='system' and messages[1]['role']=='user'),
        original_seven_body_fields=set(body)==BODY_FIELDS==set(shared['body_fields']),
        public_problem_exact_utf8=body.get('problem','').encode('utf-8')==problem.encode('utf-8'),
        body_schema_version_matches=body.get('version')==shared['existing_schema_version'],
        catalog_matches=body.get('catalog')==catalog,
        system_matches=messages[0]==dict(role='system',content=shared['system']),
        system_sha256_matches=hashlib.sha256(messages[0]['content'].encode('utf-8')).hexdigest()==shared['system_sha256'],
        reply_instruction_matches=body.get('reply_instruction')==shared['reply_instructions'][str(remaining)],
        calls_allowed_matches=body.get('calls_allowed') is (remaining>=3),
        remaining_requests_matches=body.get('remaining_requests')==remaining,
        model_config_matches=all(wire.get(k)==v for k,v in actor_config.items()),
        original_wire_fields_only=set(wire)==set(actor_config)|{'messages'},
        original_output_limit=wire.get('max_tokens')==4096,
        request_id_in_this_episode=request_id in {item['episode_id']+f'/s{i}' for i in range(4)},
        transcript_length_matches_slot=len(transcript)==slot,
        first_request_starts_empty=(slot!=0 or transcript==[]),
        transcript_uses_own_prior_raw_responses=all(own_history),
        public_record_and_feedback_fields_only=all(projection_fields),
        transcript_matches_locked_public_prefix=(locked_transcript is None or transcript==locked_transcript[:slot]))


def pair_result(b,r):
    complete=b in ('PASS','FAIL') and r in ('PASS','FAIL')
    if not complete:outcome='UNVERIFIED_OR_MISSING'
    elif b==r=='PASS':outcome='BOTH_PASS'
    elif b==r=='FAIL':outcome='BOTH_FAIL'
    else:outcome='ONLY_R1' if r=='PASS' else 'ONLY_B1'
    def bounds(status):return (1,1) if status=='PASS' else (0,0) if status=='FAIL' else (0,1)
    bl,bu=bounds(b);rl,ru=bounds(r)
    return dict(outcome=outcome,net_success_difference=int(r=='PASS')-int(b=='PASS') if complete else None,
        possible_difference_range=[rl-bu,ru-bl])


def extract_episode(run,item,meta,freeze,catalog,baseline_ids,tool_names,public_problem):
    live=run/'real_01';budget=freeze['budget']
    root=live/item['stage']/'episodes'/item['task_id']/f'repeat_{item["repeat"]}'/item['group']
    request_events=journal(root/'requests.jsonl');tools=journal(root/'tools.jsonl')
    observed=journal(root/'invocation_stages.jsonl')
    refs=[file_receipt(root/n) for n in ('requests.jsonl','tools.jsonl','invocation_stages.jsonl','controller.jsonl','Locked.json','score.json') if (root/n).exists()]
    expected_ids={item['episode_id']+f'/s{i}' for i in range(4)}
    sends=[x['payload']['request_id'] for x in request_events if x['kind']=='SEND_STARTED']
    assert len(sends)==len(set(sends)) and set(sends)<=expected_ids, 'DUPLICATE_OR_UNPLANNED_SEND'
    request_rows=[x for x in request_events if x['kind']=='NO_GOLD_REQUEST']
    assert len({x['payload']['request_id'] for x in request_rows})==len(request_rows), 'DUPLICATE_REQUEST_WIRE'
    wires={x['payload']['request_id']:x['payload']['wire'] for x in request_rows}
    assert set(wires)<=expected_ids, 'UNPLANNED_REQUEST_WIRE'
    raw_rows=[x for x in request_events if x['kind']=='RAW_RESPONSE']
    assert len({x['payload']['request_id'] for x in raw_rows})==len(raw_rows), 'DUPLICATE_RAW_RESPONSE'
    raw={x['payload']['request_id']:x['payload']['response'] for x in raw_rows}
    assert set(raw)<=set(sends), 'RESPONSE_WITHOUT_SEND_MARKER'
    usage=[trusted_usage(x) for x in raw.values()];known=[x for x in usage if x]
    status='INFRASTRUCTURE_MISSING' if request_events else 'NOT_RUN'
    lock=read(root/'Locked.json') if (root/'Locked.json').exists() else None
    score=read(root/'score.json') if (root/'score.json').exists() else None
    if lock:
        assert fingerprint({k:v for k,v in lock.items() if k!='locked_sha256'})==lock['locked_sha256'], 'LOCK_HASH_DRIFT'
        assert lock['episode_id']==item['episode_id'] and lock['task_id']==item['task_id'], 'LOCK_IDENTITY_DRIFT'
        status='UNVERIFIED'
    if score:
        assert lock and score['locked_sha256']==lock['locked_sha256'], 'SCORE_WITHOUT_MATCHING_LOCK'
        assert all(score[k]==item[k] for k in ('stage','task_id','group','repeat')), 'SCORE_IDENTITY_DRIFT'
        status=score['math_verdict'];assert status in ('PASS','FAIL','UNVERIFIED')
    starts={e['payload']['call_id']:e['payload'] for e in tools if e['kind']=='FROZEN_CALL_STARTED'}
    entered=[e['payload'] for e in observed if e['kind']=='WORKER_CALL_ENTERED']
    returned=[e['payload'] for e in observed if e['kind']=='RAW_WORKER_RECEIPT']
    public=[e['payload'] for e in observed if e['kind']=='PUBLIC_RETURN_PREPARED']
    for events in (entered,returned):
        assert len({x['call_id'] for x in events})==len(events), 'DUPLICATE_WORKER_OBSERVATION'
        assert all(x['call_id'] in starts for x in events), 'WORKER_WITHOUT_FROZEN_IDENTITY'
    assert all(k in {item['episode_id']+'/tool0',item['episode_id']+'/tool1'} for k in starts), 'WORKER_OUTSIDE_EPISODE_WINDOW'
    assert all(v['run_id']==run.name and v['task_id']==item['task_id'] for v in starts.values()), 'WORKER_IDENTITY_DRIFT'
    calls=[]
    by_id={x['call_id']:x for x in public}
    for call_id in dict.fromkeys([*by_id,*starts]):
        identity=starts.get(call_id);feedback=by_id.get(call_id)
        op=identity['operation_id'] if identity else feedback['operation_id']
        receipt=next((x for x in returned if x['call_id']==call_id),None)
        subsequent=[]
        if feedback:
            for request_id,wire in wires.items():
                body=json.loads(wire['messages'][1]['content'])
                if any(t.get('feedback')==feedback['public_result'] for t in body.get('transcript',[])):
                    subsequent.append(dict(request_id=request_id,sent=request_id in sends))
        calls.append(dict(call_id=call_id,operation_id=op,helper_name=tool_names.get(op),
            origin='C5' if op in baseline_ids else 'INCREMENT' if op in tool_names else 'UNREGISTERED',
            arguments=identity['arguments'] if identity else None,
            guard_identity=identity,worker_entered=any(x['call_id']==call_id for x in entered),
            complete_raw_worker_receipt=bool(receipt),raw_receipt=receipt['receipt'] if receipt else None,
            public_feedback=feedback['public_result'] if feedback else None,
            followup_records=subsequent,returned_to_sent_followup=any(x['sent'] for x in subsequent),
            parameter_semantics='NOT_EVALUATED_BY_ACCOUNTING_AUDIT',
            return_correctness='NOT_EVALUATED_BY_ACCOUNTING_AUDIT',
            final_use='NOT_EVALUATED_BY_ACCOUNTING_AUDIT'))
    shared=read(run/'Shared_Workflow.json')
    wire_facts=[]
    for request_id in sends:
        wire_facts.append(public_wire_fact(request_id,wires[request_id],item=item,problem=public_problem,
            shared=shared,catalog=catalog,actor_config=freeze['actor'],raw=raw,
            locked_transcript=lock.get('public_transcript') if lock else None))
    task_starts=[e['payload'] for e in journal(root/'controller.jsonl') if e['kind']=='MATH_TASK_STARTED']
    if lock:
        assert len(task_starts)==1 and task_starts[0]['episode_id']==item['episode_id']
        assert task_starts[0]['task_id']==item['task_id'] and task_starts[0]['sequence']==item['sequence']
        assert task_starts[0]['problem_sha256']==fingerprint(public_problem)
    ti=sum(x['input_tokens'] for x in known);to=sum(x['output_tokens'] for x in known)
    record=dict(item,status=status,answer=lock['final_answer'] if lock else None,
        mechanism=meta['mechanism'],role=meta['stratum'],task_type=meta['task_type'],
        family_id=meta['family_id'],structure_id=meta.get('structure_id'),natural=meta['natural'],
        requests_prepared=len(wires),requests_sent=len(sends),complete_responses=len(raw),
        usage_known_responses=len(known),usage_unknown_responses=len(raw)-len(known),
        known_input_tokens=ti,known_output_tokens=to,
        worker_call_entries=len(entered),complete_worker_receipts=len(returned),
        increment_worker_receipts=sum(starts[x['call_id']]['operation_id'] not in baseline_ids for x in returned),
        worker_seconds=sum(e['payload'].get('worker_seconds',0) for e in tools if e['kind']=='FROZEN_CALL_FINISHED'),
        dispatch_seconds=sum(e['payload'].get('seconds',0) for e in tools if e['kind']=='FROZEN_CALL_FINISHED'),
        known_usage_peak_price_estimate_usd=(ti*budget['peak_input_usd_per_million']+to*budget['peak_output_usd_per_million'])/1e6,
        cost_record_complete=bool(lock and len(sends)==len(raw)==len(known)==4),calls=calls,
        actual_wire_checks=wire_facts,
        initial_controller_identity_count=len(task_starts),
        own_stage_episode_directory=str(root),
        full_four_response_schedule_observed=len(sends)==len(raw)==4,
        all_sent_wires_match=bool(sends) and all(all(v for k,v in fact.items() if k!='request_id') for fact in wire_facts),
        episode_root=str(root),locked_sha256=lock['locked_sha256'] if lock else None,
        score_ref=str(root/'score.json') if score else None,
        paired_locks=score.get('paired_locks') if score else None,
        finish_reasons=dict(Counter(x['choices'][0].get('finish_reason') for x in raw.values())))
    return record,sends,refs


def stage_result(stage,manifest,records):
    records=[r for r in records if r['stage']==stage]
    pairs=[]
    for task_id,meta in manifest.items():
        rs={r['group']:r for r in records if r['task_id']==task_id}
        assert set(rs)==set(GROUPS)
        for r in rs.values():
            if r['paired_locks'] is not None:
                assert r['paired_locks']=={g:v['locked_sha256'] for g,v in rs.items()}, 'PAIR_SCORE_LOCK_DRIFT'
        pairs.append(dict(stage=stage,task_id=task_id,mechanism=meta['mechanism'],role=meta['stratum'],
            task_type=meta['task_type'],family_id=meta['family_id'],structure_id=meta.get('structure_id'),
            B1=rs['B1']['status'],R1=rs['R1']['status'],**pair_result(rs['B1']['status'],rs['R1']['status']),
            R1_increment_worker_receipts=rs['R1']['increment_worker_receipts'],
            complete_cost_pair=all(rs[g]['cost_record_complete'] for g in GROUPS)))
    def subset(selected):
        ids={x['task_id'] for x in selected};episodes=[r for r in records if r['task_id'] in ids]
        counts=Counter(x['outcome'] for x in selected)
        return dict(task_count=len(ids),family_count=len({x['family_id'] for x in selected}),
            episode_count=len(episodes),task_ids=[x['task_id'] for x in selected],
            groups={g:{s:sum(r['group']==g and r['status']==s for r in episodes) for s in STATUSES} for g in GROUPS},
            pair_outcomes={s:counts[s] for s in ('BOTH_PASS','BOTH_FAIL','ONLY_R1','ONLY_B1','UNVERIFIED_OR_MISSING')},
            newly_successful=counts['ONLY_R1'],lost_success=counts['ONLY_B1'],
            complete_pair_net_success=counts['ONLY_R1']-counts['ONLY_B1'],
            full_panel_net_possible_range=[sum(x['possible_difference_range'][i] for x in selected) for i in (0,1)],
            costs={g:add_costs([r for r in episodes if r['group']==g]) for g in GROUPS})
    facets={field:{value:subset([x for x in pairs if x[field]==value]) for value in sorted({x[field] for x in pairs})}
        for field in ('mechanism','role','task_type','family_id')}
    return dict(stage=stage,role='EXPOSED_DEVELOPMENT_DIAGNOSTIC' if stage=='development' else 'NEW_CONTROLLED_EVALUATION',
        planned_tasks=len(manifest),planned_episodes=len(records),family_count=len({x['family_id'] for x in pairs}),
        natural_task_count=sum(m['natural'] for m in manifest.values()),natural_transfer='NOT_ESTIMABLE',
        all_frozen_units_retained=True,overall=subset(pairs),strata=facets,
        mechanism_by_role={f'{m}:{r}':subset([x for x in pairs if x['mechanism']==m and x['role']==r])
            for m in sorted({x['mechanism'] for x in pairs}) for r in sorted({x['role'] for x in pairs})},
        pairs=pairs,episodes=records,
        no_bootstrap_or_independence_claim=True,call_success_not_task_success=True)


def summarize(run=RUN,*,allow_incomplete=False):
    run=Path(run);live=run/'real_01'
    if not (live/'Completion.json').exists() and not allow_incomplete:
        raise RuntimeError('FORMAL_RUN_NOT_COMPLETE: no postrun output; wait or explicitly request an incomplete audit')
    freeze=read(run/'Freeze.json');budget=freeze['budget']
    assert fingerprint(freeze)==read(run/'Freeze_Receipt.json')['protocol_sha256']
    assert budget['actor_requests']==288 and budget['formal_worker_cap']==144 and budget['max_cost_microusd']==14000000
    manifests={s:{x['task_id']:x for x in read(run/s/'Task_Manifest.json')} for s in STAGES}
    public_tasks={s:{x['task_id']:x['problem'] for x in read(run/s/'Public_Tasks.json')} for s in STAGES}
    schedule=read(run/'Schedule.json')
    assert len(schedule)==budget['episodes']==72 and len({x['episode_id'] for x in schedule})==72
    for stage in STAGES:
        cap=budget['stage_budgets'][stage]
        assert len(manifests[stage])==cap['tasks']
        assert sum(x['stage']==stage for x in schedule)==cap['episodes']
        assert set(public_tasks[stage])==set(manifests[stage])
    for item in schedule:
        assert item['episode_id']==f'{run.name}/{item["stage"]}/{item["task_id"]}/r0/{item["group"]}' and item['repeat']==0
    allowed={x['episode_id']+f'/s{i}' for x in schedule for i in range(4)}
    assert len(allowed)==288
    baseline=read(run/'Baseline/Cards.json');increment=read(run/'Increment/Cards.json')
    cards={'B1':baseline,'R1':baseline+increment}
    baseline_ids={c['primitive_id'] for c in baseline};tool_names={c['primitive_id']:c['helper_name'] for c in cards['R1']}
    catalogs={g:sorted([dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
        contract_sha256=fingerprint(c['operation_contracts'][c['helper_name']]),contract=c['operation_contracts'][c['helper_name']])
        for c in values],key=lambda x:x['operation_id']) for g,values in cards.items()}
    evidence=[file_receipt(run/n) for n in ('Freeze.json','Freeze_Receipt.json','Schedule.json','Shared_Workflow.json')]
    evidence += [file_receipt(run/s/'Task_Manifest.json') for s in STAGES]
    evidence += [file_receipt(run/s/'Public_Tasks.json') for s in STAGES]
    ledger=journal(live/'budget.jsonl',chain=True);states=ledger_state(ledger)
    if ledger:
        config=ledger[0]['payload']['config']
        assert ledger[0]['kind']=='RUN_OPENED' and config['run_id']==run.name and config['protocol_hash']==fingerprint(freeze)
        assert config['max_calls']==288 and config['max_tools']==144 and config['max_cost_microusd']==14000000
        evidence.append(file_receipt(live/'budget.jsonl'))
    records=[];sends=[];warnings=[]
    for item in schedule:
        record,ids,refs=extract_episode(run,item,manifests[item['stage']][item['task_id']],freeze,catalogs[item['group']],baseline_ids,tool_names,public_tasks[item['stage']][item['task_id']])
        records.append(record);sends.extend(ids);evidence.extend(refs)
        if record['requests_sent'] and not record['all_sent_wires_match']:
            warnings.append(dict(kind='ACTUAL_WIRE_IDENTITY_MISMATCH',episode_id=item['episode_id']))
    assert len(sends)==len(set(sends)) and set(sends)<=allowed
    ledger_sends={k for k,v in states.items() if v.get('network_send_started')}
    assert ledger_sends<=allowed
    if ledger_sends!=set(sends):warnings.append(dict(kind='SEND_LEDGER_EVENT_DISAGREEMENT',ledger_only=sorted(ledger_sends-set(sends)),events_only=sorted(set(sends)-ledger_sends)))
    active=[v for v in states.values() if v['status']!='not_sent']
    unknown=[v for v in active if v['status'] not in ('settled','not_sent')]
    models=[v for v in active if v['kind']=='model'];tools=[v for v in active if v['kind']=='tool']
    def amount(v):return v.get('settlement',{}).get('cost_microusd',v['cost_upper_microusd'])
    money=sum(amount(v) for v in active)
    assert len(models)<=288 and len(tools)<=144 and money<=14000000
    stage_accounting={}
    for stage in STAGES:
        prefix=f'{run.name}/{stage}/';stage_states=[v for v in active if v['request_id'].startswith(prefix)]
        limits=budget['stage_budgets'][stage]
        model_count=sum(v['kind']=='model' for v in stage_states);tool_count=sum(v['kind']=='tool' for v in stage_states)
        assert model_count<=limits['actor_requests'] and tool_count<=limits['formal_worker_cap'], 'STAGE_BUDGET_EXCEEDED'
        groups={}
        for group in GROUPS:
            rs=[r for r in records if r['stage']==stage and r['group']==group]
            prefixes=tuple(x['episode_id']+'/' for x in schedule if x['stage']==stage and x['group']==group)
            own=[v for v in stage_states if v['request_id'].startswith(prefixes)]
            groups[group]=dict(add_costs(rs),ledger_charged_or_reserved_microusd=sum(amount(v) for v in own),
                unknown_or_pending_reserve_microusd=sum(v['cost_upper_microusd'] for v in own if v in unknown))
        stage_accounting[stage]=dict(limits=limits,ledger_model_reservations=model_count,ledger_worker_reservations=tool_count,
            limits_not_transferred=True,groups=groups,
            R1_minus_B1={k:groups['R1'][k]-groups['B1'][k] for k in ('requests_sent','known_input_tokens','known_output_tokens','worker_call_entries','worker_seconds','dispatch_seconds','known_usage_peak_price_estimate_usd')})
    assert sum(x['ledger_model_reservations'] for x in stage_accounting.values())==len(models)
    assert sum(x['ledger_worker_reservations'] for x in stage_accounting.values())==len(tools)
    accounting=dict(version=VERSION,run_id=run.name,protocol_sha256=fingerprint(freeze),
        extraction_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        planned_actor_cap=288,planned_formal_worker_cap=144,actor_sends=len(sends),teacher_sends=0,other_model_sends=0,
        request_ids=sends,all_sent_ids_in_frozen_schedule=True,ledger_hash_chain_verified=bool(ledger),
        stages=stage_accounting,no_pooled_accuracy_result=True,
        known_not_sent_requests=[k for k,v in states.items() if v['status']=='not_sent'],
        unknown_or_pending_requests=[dict(request_id=v['request_id'],kind=v['kind'],status=v['status'],
            network_send_started=v.get('network_send_started',False),reserved_cost_microusd=v['cost_upper_microusd']) for v in unknown],
        unknown_or_pending_reserve_microusd=sum(v['cost_upper_microusd'] for v in unknown),
        charged_or_reserved_total_microusd=money,
        model_charge_receipt_count=sum('cost_microusd' in v.get('settlement',{}) for v in models),
        actual_model_billed_cost_microusd=(sum(v['settlement']['cost_microusd'] for v in models)
            if models and all('cost_microusd' in v.get('settlement',{}) for v in models) else None),
        model_actual_charge_status='NOT_OBSERVED_UNLESS_EXPLICIT_MONEY_SETTLEMENT_PRESENT',
        model_money_unsettled_reserve_microusd=sum(v['cost_upper_microusd'] for v in models if 'cost_microusd' not in v.get('settlement',{})),
        request_accounting=[dict(request_id=v['request_id'],status=v['status'],reserved_cost_upper_microusd=v['cost_upper_microusd'],
            settled_tokens=v.get('settlement',{}).get('tokens'),settled_money_microusd=v.get('settlement',{}).get('cost_microusd'),
            ledger_retained_cost_microusd=amount(v)) for v in models],
        known_usage_is_price_estimate_not_billing=True,unknown_reserves_not_released=True,
        missing_requests_not_efficiency_savings=True,
        completion=read(live/'Completion.json') if (live/'Completion.json').exists() else None,
        development_protocol_gate=read(live/'Development_Protocol_Gate.json') if (live/'Development_Protocol_Gate.json').exists() else None,
        preparation=read(run/'Acceptance.json'),warnings=warnings,evidence=evidence,
        read_only_inputs=True,new_model_requests=0,new_workers=0,new_scores=0)
    results={stage:stage_result(stage,manifests[stage],records) for stage in STAGES}
    result=dict(version=VERSION,run_id=run.name,protocol_sha256=fingerprint(freeze),
        stages=results,development_and_evaluation_results_not_pooled=True,
        old_cross_run_comparison='Descriptive only; not a randomized causal test of the workflow.',
        effect_scope='Whole fixed learned package under shared workflow; controlled structural transfer, not natural originals or code-only causality.',
        semantic_review='Worker success and return delivery are separate from task applicability, correct postprocessing and full-task benefit.',
        all_frozen_units_retained=True,new_scoring=False,
        catalog_order_rule='Frozen CatalogResourcePolicy sorted by operation_id')
    wire_checks=[x for record in records for x in record['actual_wire_checks']]
    assert len({str(Path(r['episode_root']).resolve()) for r in records})==len(records), 'EPISODE_DIRECTORY_ALIAS'
    wire_audit=dict(version=VERSION,run_id=run.name,protocol_sha256=fingerprint(freeze),
        planned_episodes=72,planned_requests=288,actual_sent_wires_checked=len(wire_checks),
        all_sent_wires_passed=all(all(v for k,v in fact.items() if k!='request_id') for fact in wire_checks),
        all_planned_episodes_have_four_responses=all(r['full_four_response_schedule_observed'] for r in records),
        common_frozen_system_sha256=read(run/'Shared_Workflow.json')['system_sha256'],
        stages={s:dict(episodes=sum(r['stage']==s for r in records),
            requests_checked=sum(len(r['actual_wire_checks']) for r in records if r['stage']==s),
            expected_requests=budget['stage_budgets'][s]['actor_requests']) for s in STAGES},
        actual_wire_checks=wire_checks,unique_episode_ids=True,
        separate_stage_task_group_directories=True,
        old_schema_fields_preserved=all(f['original_seven_body_fields'] and f['exactly_two_original_role_messages'] for f in wire_checks),
        own_prior_response_hashes_and_locked_public_prefixes_checked=True,
        no_new_execution_or_scoring=True,
        limitations='Field and provenance checks establish the frozen public projection and own-episode replay; they do not establish reasoning or mathematical correctness.')
    target=run/'postrun';target.mkdir(parents=True,exist_ok=True)
    for name,content in (('Accounting_Audit.json',accounting),('Strata_Result.json',result),
                         ('Development_Result.json',results['development']),('Evaluation_Result.json',results['evaluation']),
                         ('Actual_Wire_Public_Projection_Audit.json',wire_audit)):
        (target/name).write_text(json.dumps(content,ensure_ascii=False,indent=2)+'\n')
    return dict(accounting=str(target/'Accounting_Audit.json'),strata=str(target/'Strata_Result.json'),
        development=str(target/'Development_Result.json'),evaluation=str(target/'Evaluation_Result.json'),
        actual_wire_audit=str(target/'Actual_Wire_Public_Projection_Audit.json'),
        observed_planned_episodes=len(records),warnings=warnings,new_requests=0,new_workers=0,new_scores=0)


def self_check():
    assert pair_result('FAIL','PASS')['outcome']=='ONLY_R1'
    assert pair_result('PASS','FAIL')['outcome']=='ONLY_B1'
    assert pair_result('PASS','PASS')['possible_difference_range']==[0,0]
    assert pair_result('FAIL','FAIL')['possible_difference_range']==[0,0]
    assert pair_result('PASS','INFRASTRUCTURE_MISSING')['possible_difference_range']==[-1,0]
    assert pair_result('UNVERIFIED','PASS')['possible_difference_range']==[0,1]
    assert pair_result('NOT_RUN','NOT_RUN')['possible_difference_range']==[-1,1]
    assert pair_result('UNVERIFIED','FAIL')['net_success_difference'] is None
    actor=dict(model='mock',max_tokens=4096,thinking={'type':'disabled'},reasoning_effort='none',temperature=0,stream=False)
    shared=dict(system='common',system_sha256=hashlib.sha256(b'common').hexdigest(),body_fields=sorted(BODY_FIELDS),
        existing_schema_version='fixture',reply_instructions={str(k):'reply'+str(k) for k in (4,3,2,1)})
    item=dict(episode_id='fixture/development/task/r0/B1')
    body=dict(version='fixture',problem='public fixture',catalog=[],transcript=[],remaining_requests=4,reply_instruction='reply4',calls_allowed=True)
    wire=dict(actor,messages=[dict(role='system',content='common'),dict(role='user',content=canonical(body))])
    kwargs=dict(item=item,problem='public fixture',shared=shared,catalog=[],actor_config=actor,raw={},locked_transcript=[])
    facts=public_wire_fact(item['episode_id']+'/s0',wire,**kwargs)
    assert all(v for k,v in facts.items() if k!='request_id')
    altered=dict(wire,messages=[wire['messages'][0],dict(role='user',content=canonical(dict(body,problem='other task')))])
    assert not public_wire_fact(item['episode_id']+'/s0',altered,**kwargs)['public_problem_exact_utf8']
    altered=dict(wire,messages=[wire['messages'][0],dict(role='user',content=canonical(dict(body,gold_answer='secret')))])
    assert not public_wire_fact(item['episode_id']+'/s0',altered,**kwargs)['original_seven_body_fields']
    assert not public_wire_fact('fixture/evaluation/other/r0/B1/s0',wire,**kwargs)['request_id_in_this_episode']
    record=dict(version='public',raw_sha256=hashlib.sha256(b'foreign episode').hexdigest(),raw_utf8_bytes=15,
        action='work',answer=None,excerpt='',excerpt_truncated=False,excerpt_source='explanation',call=None,feedback={'status':'OK'})
    next_body=dict(body,remaining_requests=3,reply_instruction='reply3',transcript=[record])
    next_wire=dict(wire,messages=[wire['messages'][0],dict(role='user',content=canonical(next_body))])
    own_raw={item['episode_id']+'/s0':dict(choices=[dict(message=dict(content='own previous response'))])}
    bad=public_wire_fact(item['episode_id']+'/s1',next_wire,**dict(kwargs,raw=own_raw,locked_transcript=None))
    assert not bad['transcript_uses_own_prior_raw_responses']
    return dict(passed=True,checks=13,no_live_run_read=True,no_outputs_written=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--run',type=Path,default=RUN)
    parser.add_argument('--allow-incomplete',action='store_true')
    parser.add_argument('--self-check',action='store_true')
    args=parser.parse_args()
    print(canonical(self_check() if args.self_check else summarize(args.run,allow_incomplete=args.allow_incomplete)))
