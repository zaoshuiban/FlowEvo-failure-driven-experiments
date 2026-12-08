"""Freeze one same-TRAIN lightweight Actor probe; no network/model dispatch."""
from dataclasses import asdict
import json
from pathlib import Path

import run_lightweight_actor_probe as probe

RUN = probe.RUN
REPO = probe.REPO
OLD = REPO / 'runs/natural_domain_baseline_probe_aime_20261129'


def prepare():
    if (RUN / 'Freeze.json').exists():
        plan = probe.verify()
        return dict(status='ALREADY_FROZEN_NO_API', protocol_sha256=probe.fingerprint(plan))
    acceptance = probe.read(RUN / 'Acceptance.json')
    if not acceptance['passed'] or acceptance['real_model_requests'] or acceptance['real_worker_calls']:
        raise RuntimeError('ZERO_API_ACCEPTANCE_REQUIRED')
    for name, digest in acceptance['sources'].items():
        if probe.sha(REPO / name) != digest:
            raise RuntimeError('ACCEPTANCE_SOURCE_CHANGED:' + name)
    format_previews = probe.read(RUN / 'preparation/Format_Request_Previews.json')
    for field, name in (
        ('runner_sha256_at_build', 'scripts/run_lightweight_actor_probe.py'),
        ('provider_sha256_at_build', 'scripts/lightweight_probe_provider.py')):
        if format_previews[field] != probe.sha(REPO / name):
            raise RuntimeError('FORMAT_PREVIEW_SOURCE_CHANGED:' + name)
    identity = probe.actor_manifest()
    probe.immutable(RUN / 'Actor_Protocol.json', identity)
    probe.immutable(RUN / 'Provider_Manifest.json', probe.provider_manifest())
    if not (RUN / 'Error_Audit_Plan.json').exists():
        audit = probe.read(OLD / 'Error_Audit_Plan.json')
        audit.update(version='same-forty-train-lightweight-error-audit-v1',
                     previous_probe_comparison='Same already exposed Train tasks; not independent confirmation',
                     model_selection='One prespecified availability-selected 8B Actor; no outcome-based model cycling')
        probe.immutable(RUN / 'Error_Audit_Plan.json', audit)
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
            wire = probe.prepare_openrouter(messages, limits=probe.Limits(input_token_upper=32768,
                                  output_tokens=4096), temperature=0.0)
            previews.append(dict(task_id=task.task_id, request_id=request_id,
                body=wire.body, wire_sha256=wire.sha256, preview_only=True, sent=False))
            capacity.append(dict(task_id=task.task_id, **cap))
    probe.immutable(RUN / 'preparation/Train_Request_Previews.json', previews)
    preflight = dict(status='PASS', tasks=40, all_s0_wires_checked=True,
        catalog=[], registered_operations=0, all_four_slots_capacity_checked=True,
        max_input_proxy_upper=max(x['full_schedule_input_proxy_upper'] for x in capacity),
        input_proxy_limit=32768, rows=capacity, future_payload_opened=False,
        real_model_requests=0, real_worker_calls=0, experimental_scores=0)
    probe.immutable(RUN / 'preparation/Probe_Preflight.json', preflight)
    old_plan = probe.read(OLD / 'Freeze.json')
    sources = dict(old_plan['sources'])
    for name in sources:
        if probe.sha(REPO / name) != sources[name]:
            raise RuntimeError('OLD_FROZEN_CODE_CHANGED:' + name)
    for name in ('scripts/lightweight_probe_provider.py', 'scripts/run_lightweight_actor_probe.py',
                 'scripts/prepare_lightweight_actor_probe.py', 'scripts/test_lightweight_actor_probe.py'):
        sources[name] = probe.sha(REPO / name)
    protocol_source = REPO / 'reports' / RUN.name / 'Lightweight_Probe_Protocol.md'
    protocol_target = RUN / 'Protocol.md'
    if protocol_target.exists() and protocol_target.read_bytes() != protocol_source.read_bytes():
        raise RuntimeError('PROTOCOL_TEXT_ALREADY_EXISTS_WITH_DIFFERENT_BYTES')
    if not protocol_target.exists():
        protocol_target.write_bytes(protocol_source.read_bytes())
    names = [probe.TASKS_PATH, probe.SCHEDULE_PATH, probe.SCORING_PATH, 'Train/Task_Manifest.json',
        'Actor_Protocol.json', 'Provider_Manifest.json', 'Format_Fixtures.json',
        'Data_Reuse_Manifest.json', 'Gate_Definition.json', 'Error_Audit_Plan.json',
        'Model_Selection.json', 'Pricing_Reference.json', 'Provider_Metadata.json',
        'Acceptance.json', 'Protocol.md', 'preparation/Probe_Preflight.json',
        'preparation/Data_Format_Preflight.json',
        'preparation/Independent_Provider_Review.json',
        'preparation/Independent_Data_Format_Review.json',
        'preparation/Train_Request_Previews.json', 'preparation/Format_Request_Previews.json']
    names.extend(str(p.relative_to(RUN)) for p in sorted((RUN / 'preparation/provider_metadata').glob('*.json')))
    files = {name: probe.sha(RUN / name) for name in names}
    plan = dict(version='same-train-lightweight-actor-probe-v1', run_id=RUN.name,
        classification='LIGHTWEIGHT_ACTOR_TRAIN_PROBE_AND_FORMAT_DIAGNOSTIC',
        previous_run=OLD.name, previous_protocol_sha256=probe.fingerprint(old_plan),
        dataset_size=280, train_size=140, sealed_future_size=140,
        experiment_stage='TRAIN_PROBE_ONLY', stage_order=['train', 'format'],
        performance_gate_between_stages=False,
        sources=sources, files=files, actor=probe.ACTOR, policy=asdict(probe.POLICY),
        actor_protocol_sha256=identity['actor_protocol_sha256'],
        provider_manifest_sha256=probe.fingerprint(probe.provider_manifest()),
        network_policy=old_plan['network_policy'],
        budget=dict(tasks=40, episodes=40, math_tasks=40, math_requests=160,
            format_fixtures=4, format_requests=8, total_episodes=44, actor_requests=168,
            teacher_requests=0, other_model_requests=0, worker_cap=0, host_scores=40,
            input_proxy_upper=32768, output_tokens=4096, wall_seconds=7200,
            max_cost_microusd=1000000, absolute_deadline_utc=probe.DEADLINE,
            request_total_seconds=600, local_cleanup_seconds=10,
            before_send_allowance_seconds=640, old_balance_reused=False,
            reservation_policy='Per-request ceiling using input50000/output80000 microUSD per million; usage settlement does not release unobserved currency cost',
            classified_maximum_micro_usd=330456,
            alternative_all_tokens_at_maximum_rate_micro_usd=495600),
        future_access=dict(phase3_required=True, model_requests=0, scoring=0,
            future_loader_in_runner=False, stat_only_verification=True),
        gate='Gate_Definition.json', no_resampling=True, outcome_tuning=False,
        scores_do_not_change_schedule=True, no_automatic_model_switching=True,
        SEND_UNKNOWN='Preserve reservation and stop; never resend',
        new_authorization_required=True, paid_requests_at_freeze=0)
    probe.immutable(RUN / 'Freeze.json', plan)
    probe.immutable(RUN / 'Freeze_Receipt.json', dict(protocol_sha256=probe.fingerprint(plan),
        freeze_file_sha256=probe.sha(RUN / 'Freeze.json'), model_requests=0, worker_calls=0))
    probe.immutable(RUN / 'Authorization_Template.json', probe.authorization_expected(plan))
    probe.verify()
    return dict(status='FROZEN_AWAITING_NEW_AUTHORIZATION', protocol_sha256=probe.fingerprint(plan),
        tasks=40, format_fixtures=4, actor_request_cap=168, cost_cap_usd=1,
        real_model_requests=0, real_worker_calls=0,
        max_input_proxy_upper=preflight['max_input_proxy_upper'])


if __name__ == '__main__':
    print(json.dumps(prepare(), ensure_ascii=False, indent=2))
