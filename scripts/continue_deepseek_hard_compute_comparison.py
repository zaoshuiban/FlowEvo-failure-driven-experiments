"""One user-authorized continuation of untouched units; never resend unknowns."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path
import argparse
import fcntl
import json
import math
import urllib.request

import run_deepseek_hard_compute_comparison as base

ROOT = base.RUN / 'continuation_01'
SOURCE = Path(__file__).resolve()


def selection(schedule, previous):
    done = previous['processed']
    assert done == 24 and done % 2 == 0
    result = schedule[done:]
    assert len(result) == 48 and len({x['request_id'] for x in result}) == 48
    return result


def prepare():
    if (ROOT / 'Freeze.json').exists():
        return verify()
    original = base.verify()
    previous = base.read(base.LIVE / 'Completion.json')
    assert previous['status'] == 'PAUSED'
    assert previous['stop_reason'] == 'CONSECUTIVE_TRANSPORT_EPISODE_FAILURE_LIMIT'
    assert previous['locked'] == 22 and previous['missing'] == 2
    budget = base.account(original)
    assert budget.snapshot()['calls'] == 24 and not budget.blocking_requests()
    old_rows = base.EvidenceStore(base.LIVE / 'budget.jsonl').records()
    active_seconds = datetime.fromisoformat(previous['ended_utc']).timestamp() - old_rows[0]['at']
    child_seconds = math.floor(base.WALL_SECONDS - active_seconds)
    assert child_seconds >= 640
    schedule = base.read(base.RUN / 'Schedule.json')
    remaining = selection(schedule, previous)
    for item in remaining:
        assert not (base.LIVE / 'episodes' / item['task_id'] / item['group']).exists()
    old_files = {}
    for item in schedule[:24]:
        folder = base.LIVE / 'episodes' / item['task_id'] / item['group']
        for path in folder.rglob('*'):
            if path.is_file():
                old_files[str(path.relative_to(base.REPO))] = base.sha(path)
        if (folder / 'Sealed.json').exists():
            sealed = base.read(folder / 'Sealed.json')
            assert sealed['status'] == 'SEND_UNKNOWN'
            proof = base.read(budget.seal_dir / (base.fingerprint(item['request_id']) + '.json'))
            base.recovery.validate_seal(budget, item['request_id'], proof)
    request = urllib.request.Request('https://api.deepseek.com/user/balance',
        headers={'Authorization': 'Bearer ' + base.configured_api_key()}, method='GET')
    with urllib.request.urlopen(request, timeout=15) as response:
        balance = json.load(response)
    assert balance.get('is_available') is True
    base.immutable(ROOT / 'Balance_Before_Continuation.json', dict(
        checked_utc=datetime.now(timezone.utc).isoformat(), model_generation=False,
        endpoint='https://api.deepseek.com/user/balance', balance=balance))
    base.immutable(ROOT / 'Schedule.json', remaining)
    base.immutable(ROOT / 'Prior_Evidence_Index.json', old_files)
    base.immutable(ROOT / 'Budget_Prefix.json', dict(
        content=(base.LIVE / 'budget.jsonl').read_text(), sha256=base.sha(base.LIVE / 'budget.jsonl')))
    base.immutable(ROOT / 'Budget_Baseline.json', dict(
        parent_snapshot=budget.snapshot(), original_opened_utc=datetime.fromtimestamp(old_rows[0]['at'], timezone.utc).isoformat(),
        original_deadline_unix=old_rows[0]['payload']['deadline'],
        original_active_seconds_to_pause=active_seconds, continuation_wall_seconds=child_seconds,
        continuation_cost_cap_microusd=8000000-budget.snapshot()['charged_or_reserved_cost_microusd'],
        max_new_requests=48, combined_requests_cap=72, combined_cost_cap_microusd=8000000,
        old_unknown_reservations_retained=True,
        time_policy='Original expired clock preserved; user-authorized continuation uses only the unused part of the original four-hour active-run allowance. The inactive pause gap is excluded by this explicit supplement. The new segment cannot pause/reset its clock.'))
    base.immutable(ROOT / 'Protocol.json', dict(
        classification='USER_AUTHORIZED_TRANSPORT_CONTINUATION_UNTOUCHED_UNITS_ONLY',
        base_run=base.RUN.name, base_protocol_sha256=base.fingerprint(original),
        previous_completion_sha256=base.sha(base.LIVE / 'Completion.json'),
        preserved_locked=22, preserved_unknown=2, remaining_tasks=24, remaining_requests=48,
        new_independent_budget=False, total_cap_usd=8, total_calls_cap=72,
        original_wall_clock_record_unchanged=True, original_absolute_deadline_unchanged=True,
        new_segment_only_unused_active_time=True, inactive_pause_gap_excluded_by_new_supplement=True,
        configurations_prompts_output_caps_tasks_order_and_scoring_unchanged=True,
        concurrency=2, no_unknown_resend=True, no_finished_episode_rerun=True,
        rule_change='One explicit re-entry after the original two-consecutive-failure pause, authorized by the user saying continue. Any new missing/unknown result pauses this continuation after current in-flight pair cleanup. No further automatic re-entry.',
        previous_unknown_reservations_retained=True,
        outcome_independent=True, no_math_scores_loaded_before_continuation=True,
        health_probe_is_not_generation_delivery_proof=True))
    assert base.recovery.pause_reason(3, 1)
    base.immutable(ROOT / 'Acceptance.json', dict(passed=True, checks=[
        'only_original48_untouched_request_ids', 'no_rerun_of22_locked_or2_unknown',
        'both_unknown_cleanup_and_reservation_proofs_valid',
        'original_clock_and_ledger_preserved_child_uses_only_remaining_active_time_and_money',
        'next_unknown_hits_existing_cumulative_pause_threshold',
        'unchanged_wire_and_transport_via_original_execute'], model_calls=0, worker_calls=0))
    files = {p.name: base.sha(p) for p in ROOT.iterdir() if p.is_file()}
    base.immutable(ROOT / 'Freeze.json', dict(files=files, source_sha256=base.sha(SOURCE)))
    base.immutable(ROOT / 'Authorization.json', dict(
        type='DIRECT_USER_CONTINUE_AFTER_EXPLICIT_REMAINING_SCOPE_NOTICE',
        user_text='继续', continuation_sha256=base.fingerprint(base.read(ROOT / 'Freeze.json')),
        independent_new_budget=False, cap_usd=8))
    return verify()


def verify():
    base.verify()
    plan = base.read(ROOT / 'Freeze.json')
    assert base.sha(SOURCE) == plan['source_sha256']
    for name, digest in plan['files'].items():
        assert base.sha(ROOT / name) == digest, name
    auth = base.read(ROOT / 'Authorization.json')
    assert auth['continuation_sha256'] == base.fingerprint(plan)
    for name, digest in base.read(ROOT / 'Prior_Evidence_Index.json').items():
        assert base.sha(base.REPO / name) == digest, name
    prefix = base.read(ROOT / 'Budget_Prefix.json')
    assert (base.LIVE / 'budget.jsonl').read_text() == prefix['content']
    policy = base.read(ROOT / 'Protocol.json')
    assert base.sha(base.LIVE / 'Completion.json') == policy['previous_completion_sha256']
    return plan


def account(plan):
    limits = base.read(ROOT / 'Budget_Baseline.json')
    schedule = base.read(ROOT / 'Schedule.json')
    folders = {x['request_id']: base.LIVE / 'episodes' / x['task_id'] / x['group'] for x in schedule}
    return base.recovery.ContinuationBudget(ROOT / 'budget.jsonl',
        run_id=base.RUN.name + '_continuation_01', protocol_hash=base.fingerprint(plan),
        max_calls=48, max_tokens=48*(base.INPUT_UPPER+base.OUTPUT_UPPER), max_tools=0,
        max_cost_microusd=limits['continuation_cost_cap_microusd'],
        token_rate_microusd_per_million=3960000, model_rates=base.PEAK_RATES,
        tool_cost_upper_microusd=0, max_tool_milliseconds=0, tool_milliseconds_upper=15000,
        wall_seconds=limits['continuation_wall_seconds'],
        seal_dir=ROOT / 'quarantined_requests', request_folders=folders)


def combined_snapshot(child):
    parent = base.account(base.verify()).snapshot()
    current = child.snapshot()
    result = dict(parent)
    for key in ('calls', 'tool_calls', 'charged_or_reserved_tokens', 'charged_or_reserved_cost_microusd',
                'charged_or_reserved_tool_milliseconds', 'connection_attempts'):
        result[key] = parent[key] + current[key]
    result['unknown_or_pending_requests'] = parent['unknown_or_pending_requests'] + current['unknown_or_pending_requests']
    result['not_sent_requests'] = parent['not_sent_requests'] + current['not_sent_requests']
    result['remaining_calls'] = 72-result['calls']
    result['remaining_cost_microusd'] = 8000000-result['charged_or_reserved_cost_microusd']
    result['remaining_tokens'] = 72*(base.INPUT_UPPER+base.OUTPUT_UPPER)-result['charged_or_reserved_tokens']
    assert result['calls'] <= 72 and result['remaining_cost_microusd'] >= 0
    return result


def run():
    plan = verify()
    with (base.LIVE / 'run.lock').open('a') as handle:
        fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        if (ROOT / 'Completion.json').exists():
            return base.read(ROOT / 'Completion.json')
        budget = account(plan)
        tasks = base.read(base.RUN / 'Tasks.json')
        schedule = base.read(ROOT / 'Schedule.json')
        results = []
        stop = None
        start_calls = budget.snapshot()['calls']
        assert start_calls == 0
        try:
            for offset in range(0, len(schedule), 2):
                verify()
                combined_snapshot(budget)
                assert not budget.blocking_requests()
                pair = schedule[offset:offset+2]
                print(base.canonical(dict(event='CONTINUATION_PAIR_START',
                    task=pair[0]['task_index']+1, total_tasks=36, task_id=pair[0]['task_id'])), flush=True)
                with ThreadPoolExecutor(max_workers=2) as pool:
                    futures = [pool.submit(base.execute, x, tasks[x['task_index']], budget) for x in pair]
                    errors = []
                    pair_results = []
                    for future in futures:
                        try:
                            pair_results.append(future.result())
                        except Exception as exc:
                            errors.append(exc)
                    results.extend(pair_results)
                    if errors:
                        raise errors[0]
                if any(x['status'] != 'LOCKED' for x in pair_results):
                    stop = 'NEW_TRANSPORT_MISSING_AFTER_AUTHORIZED_CONTINUATION'
                    break
        except Exception as exc:
            stop = type(exc).__name__ + ': ' + str(exc)
            base.immutable(ROOT / 'Interruption.json', dict(reason=stop, budget=budget.snapshot()))
        all_locks = list((base.LIVE / 'episodes').glob('*/*/Locked.json'))
        all_seals = list((base.LIVE / 'episodes').glob('*/*/Sealed.json'))
        result = dict(status='ALL_SCHEDULE_PROCESSED_WITH_MISSING' if len(results)==48 and stop is None else 'PAUSED',
            stop_reason=stop, processed=len(all_locks)+len(all_seals), locked=len(all_locks), missing=len(all_seals),
            not_started=72-len(all_locks)-len(all_seals), continuation_results=len(results),
            original_completion_preserved=True, budget=combined_snapshot(budget),
            continuation_budget=budget.snapshot(),
            ended_utc=datetime.now(timezone.utc).isoformat(), future_payload_reads=0)
        assert result['budget']['calls'] <= 72
        base.immutable(ROOT / 'Completion.json', result)
        verify()
        return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['prepare', 'verify', 'run'])
    args = parser.parse_args()
    print(base.canonical(globals()[args.command]()))
