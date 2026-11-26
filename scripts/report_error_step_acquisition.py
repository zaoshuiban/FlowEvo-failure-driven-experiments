"""Read-only postrun audit; never sends requests, executes candidates, or rescores."""
import hashlib
import json
from collections import Counter
from pathlib import Path

import prepare_error_step_acquisition as p
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable, require_lock
from failure_evo.math_bounded_protocol import SYSTEM, INSTRUCTIONS, parse_action


def usage(raw, rates):
    u = raw['usage']
    assert all(type(u[k]) is int for k in ('prompt_tokens', 'completion_tokens'))
    return dict(input_tokens=u['prompt_tokens'], output_tokens=u['completion_tokens'],
        total_tokens=u['prompt_tokens'] + u['completion_tokens'],
        cache_hit_tokens=u.get('prompt_cache_hit_tokens', 0),
        cache_miss_tokens=u.get('prompt_cache_miss_tokens', u['prompt_tokens']),
        peak_uncached_usage_estimate_usd=(u['prompt_tokens'] * rates[0] + u['completion_tokens'] * rates[1]) / 1e6)


def http_check(folder, request_id, wire, response, consumed=False):
    d = folder / 'http' / fingerprint(request_id)
    identity = p.read(d / 'Request_Identity.json')
    complete = p.read(d / 'Response_Complete.json')
    raw = (d / 'response.complete.bin').read_bytes()
    assert identity['request_id'] == complete['request_id'] == request_id
    assert identity['wire_sha256'] == complete['wire_sha256'] == fingerprint(wire)
    assert complete['body_complete'] and complete['http_status'] == 200
    assert hashlib.sha256(raw).hexdigest() == complete['body_sha256']
    assert len(raw) == complete['body_bytes'] and json.loads(raw) == response
    cleanup = p.read(d / 'Executor_Cleanup.json')
    assert cleanup['stopped'] and cleanup['terminal_reason'] == 'BODY_DURABLE'
    if consumed:
        assert p.read(d / 'Response_Consumption.json')['request_id'] == request_id
    return dict(request_id=request_id, wire_sha256=fingerprint(wire),
        raw_body_sha256=complete['body_sha256'], raw_body_ref=str(d / 'response.complete.bin'),
        complete_receipt=str(d / 'Response_Complete.json'), cleanup_receipt=str(d / 'Executor_Cleanup.json'))


def build():
    plan = p.verify()
    completion = p.read(p.LIVE / 'Completion.json')
    handoff = p.read(p.RUN / 'Actor_Handoff.json')
    assert fingerprint(handoff) == p.read(p.RUN / 'Actor_Handoff_Freeze.json')['sha256']
    post = p.RUN / 'postrun'
    teachers, attempts, wire_audit, feedback_audit = [], [], [], []
    ledger = p.c.rows(p.LIVE / 'budget.jsonl')
    reserves = {r['payload']['request_id']: r['payload'] for r in ledger if r['kind'] == 'RESERVED'}
    settles = {r['payload']['request_id']: r['payload'] for r in ledger if r['kind'] == 'SETTLED'}
    assert len(reserves) == sum(r['kind'] == 'RESERVED' for r in ledger)
    assert set(reserves) == set(settles)
    actual_sends = [r['payload']['request_id'] for r in ledger if r['kind'] == 'NETWORK_SEND_STARTED']
    assert len(actual_sends) == len(set(actual_sends))
    costs = {k: Counter() for k in ('teacher', 'B', 'R')}
    for job in p.SOURCES:
        for folder in sorted((p.LIVE / 'jobs' / job).glob('attempt_*')):
            checked = p.read(folder / 'Checks.json')
            raw = p.read(folder / 'Full_Provider_Response.json')
            attempt = int(folder.name.split('_')[-1])
            channel = p.LIVE / 'channel/requests/acquire' / job / 'teacher' / str(attempt + 1)
            wire = p.read(channel / 'request.json')
            assert wire == p.read(folder / 'Teacher_Wire_Preview.json')
            assert raw == p.read(channel / 'response.json') and raw['model'] == 'deepseek-v4-pro'
            request_id = f'acquire/{job}/teacher/{attempt + 1}'
            wire_audit.append(http_check(p.LIVE / 'channel', request_id, wire, raw))
            u = usage(raw, (1.32, 3.96))
            costs['teacher'].update(u)
            costs['teacher']['requests'] += 1
            costs['teacher']['ledger_cost_microusd'] += settles[request_id]['cost_microusd']
            teachers.append(dict(job_id=job, attempt=attempt, request_id=request_id,
                response_id=raw['id'], model=raw['model'], system_fingerprint=raw.get('system_fingerprint'),
                provider_content_sha256=checked['parse'].get('content_sha256'),
                usage=u, actual_wire_ref=str(channel / 'request.json'), raw_response_ref=str(folder / 'Full_Provider_Response.json')))
            v = p.read(folder / 'Validation.json')
            cover = p.read(folder / 'Error_Coverage_Validation.json')
            c = checked['candidate']
            attempts.append(dict(job_id=job, attempt=attempt, candidate_entry=c['entry_point'],
                code_sha256=hashlib.sha256(c['code'].encode()).hexdigest(),
                adapter_sha256=hashlib.sha256(c['source_adapter_code'].encode()).hexdigest(),
                operations_sha256=fingerprint(c['operations']), source_arguments=c['source_arguments'],
                parse=checked['parse'], contract=checked['checks']['contract'],
                source_argument_check=checked['checks']['source_arguments'],
                source_executed=bool(v['source'].get('execution')), source_verdict=v['source'].get('math_verdict', 'NOT_EXECUTED'),
                source_answer=v['source'].get('source_answer'),
                parameter_checks=[dict(label=x['case']['label'], arguments=x['case']['arguments'],
                    expected=x['case'].get('expected'), status=x['status'], executed=x['executed'],
                    passed=x['passed'], actual=x.get('output')) for x in v['parameter_checks']],
                return_ablation=v['return_ablation']['math_verdict'] if v['return_ablation'] else 'NOT_EXECUTED',
                compiled_call_passed=v['compiled']['passed'] if v['compiled'] else None,
                qualified=cover['qualified'], validation_ref=str(folder / 'Validation.json'),
                error_coverage_ref=str(folder / 'Error_Coverage_Validation.json')))
            if attempt:
                sent = json.loads(wire['messages'][1]['content'])['revision']['actual_feedback']
                prev = p.read(folder.parent / f'attempt_{attempt - 1}' / 'Error_Coverage_Validation.json')['public_feedback']
                assert sent == prev
                feedback_audit.append(dict(job_id=job, attempt=attempt, actual_wire_ref=str(channel / 'request.json'),
                    feedback_sha256=fingerprint(sent), matches_actual_prior_validation=True,
                    contract_error=sent['checks']['checks']['contract'],
                    source_binding_error=sent['checks']['checks']['source_arguments'],
                    concrete_coverage_review_present=sent['error_step_coverage']['review'] is not None,
                    actually_executed_parameter_cases=sum(x['executed'] for x in sent['parameter_checks']),
                    source_executed=sent['source']['executed']))

    tasks = {x['task_id']: x for x in p.read(p.RUN / 'Actor_Public_Tasks.json')}
    episodes = []
    for item in handoff['schedule']:
        group = item['group']
        folder = p.LIVE / 'actors' / item['task_id'] / f'repeat_{item["repeat"]}' / group
        lock, score = p.read(folder / 'Locked.json'), p.read(folder / 'score.json')
        require_lock(lock, folder / 'controller.jsonl')
        journal = p.c.rows(folder / 'requests.jsonl')
        reqs = [r['payload'] for r in journal if r['kind'] == 'NO_GOLD_REQUEST']
        responses = [r['payload'] for r in journal if r['kind'] == 'RAW_RESPONSE']
        assert len(reqs) == len(responses) == lock['model_calls'] == 4
        cs = handoff['baseline_cards'] if group == 'B' else handoff['enhanced_cards']
        catalog = p.p.prior.catalog(cs)
        eu = Counter(requests=4, worker_calls=0, worker_seconds=0, tool_wall_seconds=0)
        parsed = []
        for i, (q, r) in enumerate(zip(reqs, responses)):
            wire, raw = q['wire'], r['response']
            assert q['request_id'] == r['request_id'] == item['episode_id'] + f'/s{i}'
            body = json.loads(wire['messages'][1]['content'])
            assert wire['messages'][0]['content'] == SYSTEM
            assert set(body) == {'version', 'problem', 'catalog', 'transcript', 'remaining_requests', 'reply_instruction', 'calls_allowed'}
            assert body['problem'] == tasks[item['task_id']]['problem']
            assert body['catalog'] == catalog and body['remaining_requests'] == 4 - i
            assert body['calls_allowed'] == (i < 2) and body['reply_instruction'] == INSTRUCTIONS[4 - i]
            assert body['transcript'] == lock['public_transcript'][:i]
            assert wire['model'] == raw['model'] == 'deepseek-flash'
            assert wire['max_tokens'] == 4096 and wire['temperature'] == 0 and wire['stream'] is False
            assert wire['thinking'] == {'type': 'disabled'}
            wire_audit.append(http_check(folder, q['request_id'], wire, raw, consumed=True))
            eu.update(usage(raw, (.3, 1.2)))
            eu['ledger_cost_microusd'] += settles[q['request_id']].get('cost_microusd', reserves[q['request_id']]['cost_upper_microusd'])
            parsed.append(dict(slot=i, request_id=q['request_id'], response_id=raw['id'],
                action=parse_action(raw['choices'][0]['message']['content'], remaining_requests=4 - i),
                model=raw['model'], system_fingerprint=raw.get('system_fingerprint')))
        calls = []
        tools = p.c.rows(folder / 'tools.jsonl') if (folder / 'tools.jsonl').exists() else []
        started = [r['payload'] for r in tools if r['kind'] == 'FROZEN_CALL_STARTED']
        finished = {r['payload']['call_id']: r['payload'] for r in tools if r['kind'] == 'FROZEN_CALL_FINISHED'}
        for x in started:
            end = finished[x['call_id']]
            slot = next(z['slot'] for z in parsed if z['action']['action'] == 'call' and z['action']['operation_id'] == x['operation_id'])
            next_body = json.loads(reqs[slot + 1]['wire']['messages'][1]['content'])
            delivery = next_body['transcript'][slot]['feedback'] == end['public_result']
            correct = x['arguments'] == {'n': 10} and end['public_result'].get('value') == 7921
            assert delivery and correct and end['worker_status'] == 'OK'
            assert x['source_sha256'] == handoff['qualified_cards'][0]['source_sha256']
            assert parsed[slot + 1]['action']['answer'] == '7921'
            calls.append(dict(x, **end, result_delivered_to_actor=delivery,
                followup_request_id=reqs[slot + 1]['request_id'], arguments_correct_for_source=correct,
                returned_value_independently_correct=correct, correct_return_use_observed=True,
                interpretation='Next original response explicitly uses returned whole-layout count7921; no re-squaring or submission of89.',
                raw_followup_ref=str(folder / 'http' / fingerprint(reqs[slot + 1]['request_id']) / 'response.complete.bin')))
            eu['worker_calls'] += 1
            eu['worker_seconds'] += end['worker_seconds']
            eu['tool_wall_seconds'] += end['seconds']
        costs[group].update(eu)
        episodes.append(dict(**item, status='COMPLETE', final_answer=lock['final_answer'], verdict=score['math_verdict'],
            catalog_items=len(catalog), catalog_delivered_each_round=True, actions=parsed, calls=calls,
            use_of_other_five_tools=0, no_call_reason='NOT_EXPLICIT' if not calls else None,
            score_ref=str(folder / 'score.json'), lock_ref=str(folder / 'Locked.json'), cost=dict(eu),
            episode_seconds=lock['seconds'], role='SOURCE_TRAINING_DEVELOPMENT_NOT_INDEPENDENT_TRANSFER'))

    assert len(wire_audit) == len(actual_sends) == completion['budget']['calls'] == 21
    assert len(set(x['request_id'] for x in wire_audit)) == 21
    learning_workers = sorted((p.LIVE / 'execution/executions').rglob('result.json'))
    learning_worker_seconds = sum(p.read(f)['seconds'] for f in learning_workers)
    total_workers = len(learning_workers) + sum(len(x['calls']) for x in episodes)
    assert total_workers == completion['budget']['tool_calls'] == 15
    assert not completion['budget']['unknown_or_pending_requests']
    assert sum(c['total_tokens'] for c in costs.values()) == completion['budget']['charged_or_reserved_tokens']
    assert sum(c['ledger_cost_microusd'] for c in costs.values()) == completion['budget']['charged_or_reserved_cost_microusd']
    pairs = []
    for repeat in (0, 1):
        b = next(e for e in episodes if e['repeat'] == repeat and e['group'] == 'B')
        r = next(e for e in episodes if e['repeat'] == repeat and e['group'] == 'R')
        pairs.append(dict(task_id=b['task_id'], repeat=repeat, B=b['verdict'], R=r['verdict'],
            category='BOTH_PASS' if b['verdict'] == r['verdict'] == 'PASS' else 'R_ONLY_PASS',
            B_answer=b['final_answer'], R_answer=r['final_answer']))
    limitation = dict(status='FEEDBACK_COMPLETENESS_LIMITATION', job_id='lcm_1216',
        finding='The two revision wires carried the real OPERATION_CONTRACT_REQUIRED error and NOT_EXECUTED states. They did not include a concrete host review of the extra contract nesting, hardcoded per-class limits, or uncovered original exponent-bound step.',
        consequence='Cannot claim failure after comprehensive targeted error-coverage feedback. This is a delivery failure under the sent feedback plus a postrun static responsibility-selection failure; algorithm correctness untested.',
        no_extra_revision=True, no_new_engineering_or_prompt_trial=True)
    static = dict(job_id='lcm_1216', provenance='POSTRUN_STATIC_REVIEW_ONLY_NOT_SENT_TO_TEACHER', executed=False,
        unique_provider_content_count=len({x['provider_content_sha256'] for x in teachers if x['job_id'] == 'lcm_1216'}),
        findings=[
            'All3 valid JSON responses nest required contract fields under operations.count_square_coprime.contract. Frozen interface requires them directly under the entry; no host unwrap was performed.',
            'source_arguments remains a list. Dependent source argument checks were correctly NOT_EVALUATED while contract was unavailable; postrun observation is not a runtime guard receipt.',
            'Core input limit assumes the class-specific bound has already been solved. Exponent classes, per-class bounds and union are outside the function, so the original error remains possible.',
            'Model adapter hardcodes [1000,333,111,12,1] and loops over5 learned_op calls, violating the frozen single raw-source-argument call plan. No Worker executed this adapter.',
            'p is described as prime/typically prime, but source does not validate primality; checking m%p differs from coprimality for composite p. This is a static scope inconsistency, not a measured counterexample.'],
        coverage_verdict='RELATED_HELPER_ONLY', limitation=limitation,
        source_refs=[x['raw_response_ref'] for x in teachers if x['job_id'] == 'lcm_1216'])
    immutable(post / 'Feedback_Delivery_Audit.json', dict(revisions=feedback_audit, limitation=limitation))
    immutable(post / 'LCM_Static_Responsibility_Review.json', static)
    immutable(post / 'Actual_Request_and_Call_Audit.json', dict(requests=wire_audit, episodes=episodes,
        duplicate_send_count=0, unknown_send_count=0, actual_model_requests=21, worker_calls=total_workers,
        frozen_source_assets_verified=True, old_protected_files_unchanged=len(p.read(p.RUN / 'Preservation.json'))))
    diff = {k: costs['R'][k] - costs['B'][k] for k in costs['B'].keys() | costs['R'].keys()}
    summary = dict(run_id=p.RUN.name, status='CLOSED_BOUNDED_TRAINING_DEVELOPMENT', protocol_sha256=fingerprint(plan),
        sources=p.read(p.RUN / 'Source_Manifest.json')['sources'],
        qualified_count=1, independent_evaluation_tasks=0, source_actor_tasks=1, source_actor_episodes=4,
        source_B_pass=1, source_R_pass=2, paired_added_successes=1, paired_lost_successes=0,
        pairing_unit='Two repeated comparisons of the SAME exposed training task, not2 independent tasks.',
        teacher_requests=5, actor_requests=16, compiler_model_requests=0, worker_calls=total_workers,
        learning_workers=len(learning_workers), actor_workers=2, learning_worker_wall_seconds=learning_worker_seconds,
        worker_wall_seconds=learning_worker_seconds + costs['R']['tool_wall_seconds'],
        source_scores=2, actor_scores=4, guard_only_checks=2,
        independent_parameter_worker_executions=10, unique_legal_parameter_inputs=5,
        costs={k:dict(v) for k,v in costs.items()}, R_minus_B=diff,
        known_usage_peak_uncached_estimate_usd=sum(c['peak_uncached_usage_estimate_usd'] for c in costs.values()),
        cost_note='Frozen official peak rates, ignores cache and time discounts; estimate/bound, not supplier invoice. Ledger is a separate conservative accounting measure.',
        actual_supplier_bill_usd=None, budget=completion['budget'],
        historical_five_tool_acquisition_cost='Not included; this Run marginal cost does not represent acquiring the baseline from scratch.',
        attempts=attempts, teacher_calls=teachers, episodes=episodes, paired_results=pairs,
        feedback_limitation=limitation, qualified_manifest=str(p.RUN / 'Qualified_Draft_Manifest.json'),
        information_condition=p.read(p.RUN / 'Training_Reference_Disclosure.json')['actual_information_condition'],
        independent_generalization_claim=False, code_only_causal_effect_identified=False,
        next_step='Keep the2xn draft; a separate future independent-natural-task protocol may be prepared later. No new panel or revision is started by this closure.')
    immutable(p.OUT / 'Error_Step_Acquisition_Result.json', summary)
    immutable(post / 'Host_Review_Resolution.json', dict(pending_record_is_historical=True,
        all_required_reviews_completed=True, completion_ref=str(p.LIVE / 'Completion.json'),
        actual_status='CLOSED', further_requests_authorized_by_unused_balance=False))
    p.verify()
    return summary


if __name__ == '__main__':
    result = build()
    print(json.dumps({k:result[k] for k in ('status','qualified_count','teacher_requests','actor_requests','worker_calls','source_B_pass','source_R_pass','known_usage_peak_uncached_estimate_usd','R_minus_B')}, ensure_ascii=False, indent=2))
