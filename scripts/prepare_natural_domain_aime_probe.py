"""Freeze the already prepared TRAIN-only probe. No sender or evaluator is run."""
from dataclasses import asdict
import json
from pathlib import Path

import prepare_natural_domain_with_aime as data
import run_natural_domain_aime_probe as wrapper
probe = wrapper.base

RUN = probe.RUN
REPO = probe.REPO


def prepare():
    if (RUN / 'Freeze.json').exists():
        result = probe.verify()
        data.verify()
        return dict(status='ALREADY_FROZEN_NO_API', protocol_sha256=probe.fingerprint(result))
    checked = data.verify()
    if checked['status'] != 'VERIFIED_TRAIN_AND_FUTURE_METADATA_ONLY':
        raise RuntimeError('DATA_PREPARATION_NOT_READY')
    result = probe.read(RUN / 'Data_Preparation_Result.json')
    if result['status'] != 'DATA_PREPARED_PROBE_NOT_RUN':
        raise RuntimeError('DATA_NOT_READY_FOR_PROBE')
    identity = probe.actor_manifest()
    probe.immutable(RUN / 'Actor_Protocol.json', identity)
    schedule, tasks = probe.schedule_and_tasks(None)
    previews, capacity = [], []
    with probe.scope():
        for item in schedule:
            task = tasks[item['task_id']]
            cap = probe.bp.capacity_check(task, [])
            messages = probe.bp.actor_messages(task, [], [], remaining_requests=4)
            request_id = item['episode_id'] + '/s0'
            probe.check_messages(messages, identity, problem=task.problem,
                                 request_id=request_id, episode_id=item['episode_id'])
            wire = probe.prepare(messages, limits=probe.Limits(input_token_upper=32768,
                                 output_tokens=4096), temperature=0.0)
            previews.append(dict(task_id=task.task_id, request_id=request_id,
                                 body=wire.body, wire_sha256=wire.sha256,
                                 preview_only=True, sent=False))
            capacity.append(dict(task_id=task.task_id, **cap))
    probe.immutable(RUN / 'preparation/Train_Request_Previews.json', previews)
    preflight = dict(status='PASS', tasks=40, data_verification=checked,
        all_actual_s0_wires_checked=True, catalog=[], registered_operations=0,
        all_four_slots_capacity_checked=True,
        max_input_proxy_upper=max(x['full_schedule_input_proxy_upper'] for x in capacity),
        input_proxy_limit=32768, rows=capacity,
        future_payload_opened=False, real_model_requests=0, real_worker_calls=0,
        experimental_scores=0)
    probe.immutable(RUN / 'preparation/Probe_Preflight.json', preflight)
    review = probe.read(RUN / 'preparation/Inherited_Runner_Review.json')
    sources = dict(review['sources'])
    for name in ('scripts/prepare_natural_domain_aime_probe.py', 'scripts/prepare_natural_domain_with_aime.py', 'scripts/run_natural_domain_aime_probe.py'):
        sources[name] = probe.sha(REPO / name)
    for name, expected in sources.items():
        if probe.sha(REPO / name) != expected:
            raise RuntimeError('CODE_CHANGED_SINCE_REVIEW:' + name)
    names = [probe.TASKS_PATH, probe.SCHEDULE_PATH, probe.SCORING_PATH,
        'Actor_Protocol.json', 'Gate_Definition.json', 'Error_Audit_Plan.json',
        'Pricing_Reference.json', 'Source_Provenance_Review.json',
        'Data_Rules.json', 'Data_Rules_Freeze.json',
        'Data_Preparation_Result.json', 'Acceptance.json',
        'preparation/Inherited_Runner_Review.json', 'preparation/Runner_Wrapper_Review.json',
        'frozen_source/prepare_natural_domain_data_v2.py', 'Source_Scope_Decision.json',
        'preparation/Probe_Preflight.json',
        'preparation/Train_Request_Previews.json']
    # Hash TRAIN reference identity only; the runner parses it after answer lock.
    files = {name: probe.sha(RUN / name) for name in names}
    plan = dict(version='natural-domain-math-and-publisher-aime-probe-v1', run_id=RUN.name,
        classification='NATURAL_DOMAIN_PREPARATION_AND_TRAIN_BASELINE_PROBE',
        data_rules='Data_Rules.json', dataset_size=280, train_size=140,
        sealed_future_size=140, experiment_stage='TRAIN_PROBE_ONLY',
        source_scope='MATH native Counting & Probability / Number Theory levels4-5 plus pinned MathArena AIME2025 publisher Number Theory/Combinatorics labels; labels remain separate with provenance and no imputed MATH level',
        source_scope_requires_acknowledgment_in_authorization=True,
        files=files, sources=sources, actor=probe.ACTOR, policy=asdict(probe.POLICY),
        actor_protocol_sha256=identity['actor_protocol_sha256'],
        network_policy=dict(version='pre-send-connect-v1', max_connect_attempts=3,
            connect_timeout_seconds=15, response_timeout_seconds=120,
            backoff_seconds=[2, 5], route={'mode':'direct'}),
        budget=dict(tasks=40, episodes=40, actor_requests=160, teacher_requests=0,
            other_model_requests=0, worker_cap=0, host_scores=40,
            input_proxy_upper=32768, output_tokens=4096, wall_seconds=7200,
            max_cost_microusd=8000000, absolute_deadline_utc=probe.DEADLINE,
            request_total_seconds=600, local_cleanup_seconds=10,
            before_send_allowance_seconds=640, old_balance_reused=False),
        future_access=dict(phase3_required=True, model_requests=0, scoring=0,
            future_loader_in_runner=False, sealed_write_receipt_in_data_manifest=True,
            stat_only_verification=True),
        gate='Gate_Definition.json', outcome_tuning=False, no_resampling=True,
        no_hidden_test_feedback=True, SEND_UNKNOWN='Preserve reservation and stop; never resend',
        new_authorization_required=True, paid_requests_at_freeze=0)
    probe.immutable(RUN / 'Freeze.json', plan)
    probe.immutable(RUN / 'Freeze_Receipt.json', dict(protocol_sha256=probe.fingerprint(plan),
        freeze_file_sha256=probe.sha(RUN / 'Freeze.json'), model_requests=0, worker_calls=0))
    probe.immutable(RUN / 'Authorization_Template.json', probe.authorization_expected(plan))
    wrapper.verify()
    return dict(status='FROZEN_AWAITING_NEW_AUTHORIZATION', protocol_sha256=probe.fingerprint(plan),
                tasks=40, dataset_size=280, real_model_requests=0, real_worker_calls=0,
                max_input_proxy_upper=preflight['max_input_proxy_upper'])


if __name__ == '__main__':
    print(json.dumps(prepare(), ensure_ascii=False, indent=2))
