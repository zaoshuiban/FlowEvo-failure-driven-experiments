"""Postrun-only identity, wire, outcome and cost extraction for absorption.

Delegates the existing read-only audit without modifying either closed panel.
No solver, Worker, scoring or learning request is made by this module.
"""
import datetime as dt
import json
from collections import Counter
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

import audit_zero_free_execution as shared
import absorption_transfer_run as driver
import absorption_transfer_runtime as runtime
import prepare_absorption_transfer as p
from failure_evo.contracts import canonical
from failure_evo.pilot_runtime import write_json

def build():
    ledger=p.origin.c.rows(p.LIVE/'budget.jsonl')
    not_sent={x['payload']['request_id']:x['payload'] for x in ledger if x['kind']=='NOT_SENT'}
    raw_rows=p.origin.c.rows
    def delivered_rows(path):
        # Preserve every original log. For actual-wire delivery statistics only,
        # exclude payloads proven never to have entered HTTP.
        rows=raw_rows(path)
        if Path(path).name=='requests.jsonl':
            return [x for x in rows if not (x['kind']=='NO_GOLD_REQUEST' and x['payload']['request_id'] in not_sent)]
        return rows
    binding=SimpleNamespace(verify=driver.verify,account=driver.account,
        folder=lambda item:p.LIVE/'episodes'/item['task_id']/item['group'])
    with patch.object(shared,'p',p),patch.object(shared,'driver',binding),patch.object(shared,'runtime',runtime),patch.object(p.origin.c,'rows',side_effect=delivered_rows):
        a=shared.build()
    reserves={x['payload']['request_id']:x['payload'] for x in ledger if x['kind']=='RESERVED'}
    settled={x['payload']['request_id']:x['payload'] for x in ledger if x['kind']=='SETTLED'}
    formatting=[]
    for e in a['records']:
        f=Path(e['folder']);logs=p.origin.c.rows(f/'requests.jsonl') if (f/'requests.jsonl').exists() else []
        prepared=[x['payload'] for x in logs if x['kind']=='NO_GOLD_REQUEST']
        reqs=[x for x in prepared if x['request_id'] not in not_sent]
        e['prepared_payload_count']=len(prepared)
        e['proven_not_sent_request_ids']=[q['request_id'] for q in prepared if q['request_id'] in not_sent]
        if e['status']=='NOT_STARTED' and e['proven_not_sent_request_ids']:
            e['status']='INFRASTRUCTURE_MISSING'
        raws={x['payload']['request_id']:x['payload']['response'] for x in logs if x['kind']=='RAW_RESPONSE'}
        if (f/'Locked.json').exists():
            lock=p.read(f/'Locked.json')
            for slot,q in enumerate(reqs):
                body=json.loads(q['wire']['messages'][1]['content'])
                logical=e['episode_id']+f'/s{slot}'
                aliases=[x['payload'] for x in logs if x['kind']=='PROVEN_NOT_SENT_CONTINUATION']
                assert q['request_id']==logical or any(x['logical_request_id']==logical and x['physical_request_id']==q['request_id'] and x['wire_sha256']==q['wire_sha256'] for x in aliases)
                assert body['transcript']==lock['public_transcript'][:slot]
                assert body['remaining_requests']==4-slot and body['calls_allowed']==(slot<2)
            e['episode_seconds']=lock['seconds']
            formatting.append(dict(task_id=e['task_id'],group=e['group'],
                invalid_intermediate_rounds=[i for i,t in enumerate(lock['public_transcript']) if t['action']=='unparseable'],
                finish_reasons=[raws[q['request_id']]['choices'][0]['finish_reason'] for q in reqs if q['request_id'] in raws],
                final_answer_contract=lock.get('delivery_status'),requests_ref=str(f/'requests.jsonl')))
        else:e['episode_seconds']=None
        e['ledger_reserved_or_charged_usd']=sum(
            settled[q['request_id']].get('cost_microusd',reserves[q['request_id']]['cost_upper_microusd'])
            if q['request_id'] in settled else reserves[q['request_id']]['cost_upper_microusd']
            for q in reqs if q['request_id'] in reserves)/1e6
    # Recompute status totals because a proven-unsent attempt is a missing
    # episode, not a mathematical FAIL or an untouched schedule unit.
    for g in ('B','D','R'):a['groups'][g]['outcomes']=dict(Counter(e['status'] for e in a['records'] if e['group']==g))
    a['strata']={kind:{g:dict(Counter(e['status'] for e in a['records'] if e['kind']==kind and e['group']==g))
        for g in ('B','D','R')} for kind in ('CONTROLLED_STRUCTURE','PARAMETER_VARIANT','CONTROLLED_BOUNDARY')}
    a['comparisons']={name:dict(Counter(x['outcome'] for x in a['pairs'] if x['comparison']==name)) for name in ('R-B','D-B','R-D')}
    a['comparison_bounds']={name:[sum(x['missing_bounds'][i] for x in a['pairs'] if x['comparison']==name) for i in (0,1)]
        for name in ('R-B','D-B','R-D')}
    for g,v in a['groups'].items():
        v['total_tokens']=v['input_tokens']+v['output_tokens']
        v['episode_seconds']=sum(e['episode_seconds'] or 0 for e in a['records'] if e['group']==g)
        v['ledger_reserved_or_charged_usd']=sum(e['ledger_reserved_or_charged_usd'] for e in a['records'] if e['group']==g)
        v['intermediate_format_errors']=sum(len(x['invalid_intermediate_rounds']) for x in formatting if x['group']==g)
    complete_comparison=all(x['complete_cost_pair'] for x in a['pairs'])
    deltas={name:{k:a['groups'][name[0]][k]-a['groups'][name[-1]][k] for k in
        ('requests','input_tokens','output_tokens','total_tokens','peak_uncached_usd','executed_calls','tool_wrapper_seconds','worker_inner_seconds','episode_seconds')}
        for name in a['comparisons']} if complete_comparison else {}
    prep=[dict(x['payload'],journal_ref=str(f)) for f in p.RUN.glob('preparation*/**/tools.jsonl')
          for x in p.origin.c.rows(f) if x['kind']=='FROZEN_CALL_FINISHED']
    assert len(prep)==p.read(p.RUN/'Acceptance.json')['real_worker_calls']==4
    scores=list((p.LIVE/'episodes').glob('*/*/score.json'))
    costs=dict(groups=a['groups'],differences=deltas,all_cost_pairs_complete=complete_comparison,
        formal_model_sends=len(a['network_sends']),formal_workers=a['budget']['tool_calls'],
        formal_host_scores=len(scores),preparation_model_sends=0,preparation_workers=len(prep),preparation_fixture_scores=3,
        preparation_tool_wrapper_seconds=sum(x['seconds'] for x in prep),preparation_worker_inner_seconds=sum(x['worker_seconds'] for x in prep),
        formal_start_utc=dt.datetime.fromtimestamp(ledger[0]['at'],dt.timezone.utc).isoformat(),
        last_ledger_event_utc=dt.datetime.fromtimestamp(ledger[-1]['at'],dt.timezone.utc).isoformat(),
        elapsed_to_last_ledger_event_seconds=ledger[-1]['at']-ledger[0]['at'],
        peak_uncached_usage_usd=sum(x['peak_uncached_usd'] for x in a['groups'].values()),
        ledger_reserved_or_charged_usd=a['budget']['charged_or_reserved_cost_microusd']/1e6,
        current_pending_or_unknown_ids=a['budget']['unknown_or_pending_requests'],
        proven_not_sent=not_sent,prepared_payloads=sum(e['prepared_payload_count'] for e in a['records']),
        cap_usd=6,provider_invoice=False,historical_ref=str(p.RUN/'Historical_Costs.json'),
        old_unknown_reserve_usd=.345811,old_unknown_reserve_not_transferred=True,
        price_basis='Frozen uncached peak .30/1.20 USD per million input/output tokens; estimate, not invoice. Per-wire ledger reservation remains conservative. Missing requests are not efficiency gains.')
    a.update(formatting=formatting,resource_costs=costs,
        all_planned_units_processed=len(scores)==30,all_episodes_complete=all(len(e['usage'])==4 and e['status'] in {'PASS','FAIL','UNVERIFIED'} for e in a['records']),
        missing=sum(e['status']=='INFRASTRUCTURE_MISSING' for e in a['records']),
        not_started=sum(e['status']=='NOT_STARTED' for e in a['records']),unverified=sum(e['status']=='UNVERIFIED' for e in a['records']),
        new_teacher_sends=0,new_skill_versions=0)
    write_json(p.RUN/'postrun/Execution_Audit.json',a)
    write_json(p.RUN/'postrun/Resource_Accounting.json',costs)
    return a

if __name__=='__main__':
    a=build();print(canonical(dict(groups=a['groups'],comparisons=a['comparisons'],budget=a['budget'])))
