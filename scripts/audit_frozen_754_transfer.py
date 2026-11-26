"""Postrun evidence audit only: no model, Worker, scorer or candidate invocation."""
from collections import Counter
import json
from pathlib import Path

import prepare_frozen_754_transfer as p
from frozen_754_runtime import project, validate_projection
from run_frozen_754_transfer import folder_for
from code_math.no_gold import PublicMathTask
from failure_evo.contracts import fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.math_acquisition import require_lock
from failure_evo.math_bounded_protocol import actor_messages, public_record, parse_action
from failure_evo.workflow_protocol_v2 import Limits, prepare


def rows(path):
    return EvidenceStore(path).records() if path.exists() else []


def audit():
    plan = p.verify()
    completion = p.read(p.LIVE / 'Completion.json')
    assert completion['status'] == 'EXECUTION_COMPLETE_HOST_USE_REVIEW_PENDING'
    schedule = p.read(p.RUN / 'Schedule.json')
    tasks = {x['task_id']: PublicMathTask.parse(x) for x in p.read(p.RUN / 'Panel_Public_Tasks.json')}
    ledger = rows(p.LIVE / 'budget.jsonl')
    expected_ids = [x['episode_id'] + f'/s{s}' for x in schedule for s in range(4)]
    sends = [x for x in ledger if x['kind'] == 'NETWORK_SEND_STARTED']
    assert [x['payload']['request_id'] for x in sends] == expected_ids
    assert len(expected_ids) == len(set(expected_ids)) == 192
    reserves = {x['payload']['request_id']: x for x in ledger if x['kind'] == 'RESERVED' and x['payload']['kind'] == 'model'}
    settles = {x['payload']['request_id']: x for x in ledger if x['kind'] == 'SETTLED' and x['payload']['request_id'] in reserves}
    assert set(reserves) == set(settles) == set(expected_ids)
    assert not completion['budget']['unknown_or_pending_requests']
    costs = {g: Counter() for g in ('B', 'D', 'R')}
    seen_responses = set()
    request_audit, episodes, all_calls = [], [], []
    for item in schedule:
        folder = folder_for(item)
        group = item['group']
        events = rows(folder / 'requests.jsonl')
        requests = [x for x in events if x['kind'] == 'NO_GOLD_REQUEST']
        responses = [x for x in events if x['kind'] == 'RAW_RESPONSE']
        cache = rows(folder / 'response_cache.jsonl')
        lock = p.read(folder / 'Locked.json')
        score = p.read(folder / 'score.json')
        require_lock(lock, folder / 'controller.jsonl')
        assert len(requests) == len(responses) == len(cache) == len(lock['responses']) == 4
        assert lock['episode_id'] == item['episode_id'] and lock['only_final_slot_locked']
        assert score['locked_sha256'] == lock['locked_sha256']
        assert score['private_feedback_to_actor'] is False
        triplet = [x for x in schedule if x['task_id'] == item['task_id'] and x['repeat'] == item['repeat']]
        assert score['triplet_locks'] == {x['group']: p.read(folder_for(x) / 'Locked.json')['locked_sha256'] for x in triplet}
        library = p.read(folder / 'Library_Identity.json')
        assert library['independent_episode_copy'] is True
        assert library['catalog'] == p.catalog(group)
        for entry in library['catalog']:
            source = folder / 'library' / (entry['source_sha256'] + '.py')
            assert p.sha(source) == entry['source_sha256']
        actions = []
        raw_ids = []
        for slot, (q_event, r_event, c_event) in enumerate(zip(requests, responses, cache)):
            q, r, cached = q_event['payload'], r_event['payload'], c_event['payload']
            rid = item['episode_id'] + f'/s{slot}'
            assert q['request_id'] == r['request_id'] == cached['request_id'] == rid
            validate_projection(q['wire']['messages'], p.POLICY, group)
            expected_messages = project(actor_messages(tasks[item['task_id']], p.catalog(group),
                lock['public_transcript'][:slot], remaining_requests=4-slot), group)
            expected = prepare(expected_messages, limits=Limits(input_token_upper=p.POLICY.input_upper,
                output_tokens=p.POLICY.output_tokens), temperature=p.POLICY.temperature)
            assert expected.body == q['wire'] and expected.sha256 == q['wire_sha256']
            assert q['preflight']['conservative_input_token_upper'] <= 32768
            assert q['gold_exposed'] is False and r['gold_exposed'] is False
            http = folder / 'http' / fingerprint(rid)
            identity = p.read(http / 'Request_Identity.json')
            complete = p.read(http / 'Response_Complete.json')
            consumed = p.read(http / 'Response_Consumption.json')
            cleanup = p.read(http / 'Executor_Cleanup.json')
            raw = (http / 'response.complete.bin').read_bytes()
            for evidence in (identity, complete, consumed):
                assert evidence['request_id'] == rid and evidence['wire_sha256'] == expected.sha256
            assert complete['identity_sha256'] == fingerprint(identity)
            assert complete['body_complete'] and complete['http_status'] == 200
            assert complete['body_sha256'] == p.sha(http / 'response.complete.bin')
            assert complete['body_bytes'] == len(raw) and json.loads(raw) == r['response']
            assert cleanup['stopped'] and cleanup['cleanup_seconds'] <= 10
            assert cleanup['terminal_reason'] == 'BODY_DURABLE'
            assert consumed['cache_response_sha256'] == fingerprint(cached['response'])
            assert cached['response'] == lock['responses'][slot]
            response = r['response']
            assert response['id'] not in seen_responses
            seen_responses.add(response['id'])
            assert response['model'] == 'deepseek-flash'
            assert cached['response']['text'] == response['choices'][0]['message']['content']
            feedback = None
            if slot < len(lock['public_transcript']):
                feedback = lock['public_transcript'][slot]['feedback']
                record = public_record(cached['response']['text'], feedback)
                assert record == lock['public_transcript'][slot]
            else:
                assert slot == 3 and lock['delivery_status'] == 'VALID_FINAL'
            assert reserves[rid]['at'] <= next(x['at'] for x in sends if x['payload']['request_id'] == rid)
            assert reserves[rid]['payload']['request_hash'] == expected.sha256
            assert settles[rid]['at'] >= r_event['at']
            usage = response['usage']
            assert usage['prompt_tokens'] + usage['completion_tokens'] == usage['total_tokens']
            assert usage['prompt_cache_hit_tokens'] + usage['prompt_cache_miss_tokens'] == usage['prompt_tokens']
            assert settles[rid]['payload']['tokens'] == usage['total_tokens']
            try:
                action = parse_action(cached['response']['text'], remaining_requests=4-slot)
                parse_status = 'PARSED'
            except (ValueError, KeyError, TypeError) as exc:
                action = {'status': 'PARSE_REJECTED', 'error_type': type(exc).__name__, 'error': str(exc)}
                parse_status = 'PARSE_REJECTED'
            actions.append(dict(slot=slot, request_id=rid, action=action,
                finish_reason=response['choices'][0]['finish_reason'], feedback=feedback))
            raw_ids.append(response['id'])
            costs[group].update(requests=1, input_tokens=usage['prompt_tokens'],
                output_tokens=usage['completion_tokens'], cache_hit_tokens=usage['prompt_cache_hit_tokens'],
                cache_miss_tokens=usage['prompt_cache_miss_tokens'],
                ledger_reserved_cost_microusd=reserves[rid]['payload']['cost_upper_microusd'])
            request_audit.append(dict(request_id=rid, wire_sha256=expected.sha256,
                raw_response_sha256=complete['body_sha256'], provider_response_id=response['id'],
                system_fingerprint=response.get('system_fingerprint'), raw_response_ref=str(http / 'response.complete.bin'),
                request_journal_ref=str(folder / 'requests.jsonl'), raw_jsonl_line=events.index(r_event)+1,
                response_body_complete=True, serialized_request_matches_frozen_recipe=True,
                public_projection_allowlist_verified=True, executor_stopped=True, usage_observed=True,
                parse_status=parse_status, finish_reason=response['choices'][0]['finish_reason'],
                elapsed_seconds=cleanup['elapsed_seconds'], cleanup_seconds=cleanup['cleanup_seconds']))
        tool_events = rows(folder / 'tools.jsonl')
        starts = [x for x in tool_events if x['kind'] == 'FROZEN_CALL_STARTED']
        ends = [x for x in tool_events if x['kind'] == 'FROZEN_CALL_FINISHED']
        assert len(starts) == len(ends)
        used = []
        for start, end in zip(starts, ends):
            begin, finish = start['payload'], end['payload']
            assert begin['call_id'] == finish['call_id']
            entry = next(x for x in library['catalog'] if x['operation_id'] == begin['operation_id'])
            assert begin['source_sha256'] == entry['source_sha256']
            assert begin['contract_sha256'] == entry['contract_sha256']
            assert begin['permission_sha256'] == fingerprint(p.read(p.RUN / 'permissions' / (group + '.json')))
            assert p.sha(Path(begin['worker_manifest']['worker_script'])) == begin['worker_manifest']['worker_sha256']
            delivered = [q['payload']['request_id'] for q in requests if any(
                t['feedback'] == finish['public_result'] for t in json.loads(q['payload']['wire']['messages'][1]['content'])['transcript'])]
            assert delivered
            call = {**item, **begin, **finish, 'delivered_to_requests': delivered,
                'evidence_ref': str(folder / 'tools.jsonl'), 'interpretation_status': 'PENDING_HOST_REVIEW'}
            used.append(call)
            all_calls.append(call)
            costs[group].update(worker_calls=1, worker_seconds=finish['worker_seconds'], tool_wall_seconds=finish['seconds'])
        episodes.append(dict(item, verdict=score['math_verdict'], final_answer=lock['final_answer'],
            explanation=lock['explanation'], actions=actions, calls=used,
            lock_ref=str(folder / 'Locked.json'), score_ref=str(folder / 'score.json'),
            final_delivery_status=lock['delivery_status'], raw_provider_ids=raw_ids))
    price = p.read(p.RUN / 'Price_Precheck.json')
    for cost in costs.values():
        cost['peak_uncached_usage_estimate_usd'] = (cost['input_tokens'] * price['input_peak_cache_miss'] + cost['output_tokens'] * price['output_peak']) / 1e6
        cost['peak_cache_classified_usage_estimate_usd'] = (cost['cache_hit_tokens'] * price['input_peak_cache_hit'] + cost['cache_miss_tokens'] * price['input_peak_cache_miss'] + cost['output_tokens'] * price['output_peak']) / 1e6
    assert len(all_calls) == completion['budget']['tool_calls']
    assert sum(c['ledger_reserved_cost_microusd'] for c in costs.values()) == completion['budget']['charged_or_reserved_cost_microusd']
    assert completion['budget']['charged_or_reserved_cost_microusd'] <= 9000000
    assert len(episodes) == 48 and len(request_audit) == 192
    p.verify()
    result = dict(run_id=p.RUN.name, protocol_sha256=fingerprint(plan), status='MECHANICAL_EVIDENCE_AUDIT_PASS',
        audit_script_sha256=p.sha(Path(__file__)), additional_model_calls=0, additional_worker_calls=0,
        additional_score_jobs=0, original_scores_unchanged=True, all_planned_episodes=48,
        actual_actor_requests=192, duplicate_sends=0, send_unknown=0,
        all_actual_wires_match_frozen_recipe=True, all_durable_bodies_and_usage_verified=True,
        all_source_copies_and_journal_chains_verified=True, private_feedback_to_actor=False,
        teacher_requests=0, offline_1216_feedback_not_sent=True,
        observed_system_fingerprints=dict(Counter(x['system_fingerprint'] for x in request_audit)),
        costs={g:dict(c) for g,c in costs.items()},
        cost_differences={a+'-'+b:{k:costs[a][k]-costs[b][k] for k in costs[a].keys()|costs[b].keys()}
                          for a,b in [('R','B'),('D','B'),('R','D')]},
        actual_supplier_invoice_usd=None, cost_estimates_use_frozen_price_ref=str(p.RUN/'Price_Precheck.json'),
        requests=request_audit, episodes=episodes, calls=all_calls,
        semantic_use_review_is_separate=True)
    destination=p.RUN/'postrun'/'Actual_Evidence_Audit.json'
    destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    return {'status':result['status'],'episodes':len(episodes),'requests':len(request_audit),'worker_calls':len(all_calls),'path':str(destination)}


if __name__ == '__main__':
    print(json.dumps(audit(),ensure_ascii=False))
