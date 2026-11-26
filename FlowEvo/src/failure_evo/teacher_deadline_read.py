"""Opt-in Teacher read wait under the existing absolute request deadline.

No wire/streaming change and no new HTTP implementation. Reuse the archived
single-POST child, durable body receipts and killable parent verbatim. Only its
post-connect socket wait is changed from the legacy idle limit to the remaining
total allowance. The parent's monotonic deadline still bounds every read.
"""
from pathlib import Path
import time
from unittest.mock import patch

from . import deadline_transport as legacy
from .contracts import fingerprint

VERSION = 'teacher-read-under-existing-total-deadline-v1'
_legacy_child = legacy._child


def _deadline_read_child(pipe, identity, wire, key, policy, limits, folder, deadline, factory):
    effective = dict(policy)
    effective['response_timeout_seconds'] = max(.001, deadline-time.monotonic())
    pipe.send(('TEACHER_READ_DEADLINE_POLICY', dict(
        legacy_idle_seconds=policy['response_timeout_seconds'],
        request_deadline_monotonic=deadline, total_seconds=limits['total_seconds'],
        mode='WAIT_WITHIN_TOTAL_DEADLINE_NO_IDLE_CUTOFF', streaming_changed=False)))
    # The legacy child additionally clamps this at the send boundary; the parent
    # terminates it at the original deadline even if keep-alives keep arriving.
    return _legacy_child(pipe, identity, wire, key, effective, limits, folder, deadline, factory)


def post_teacher_with_deadline(body, key, *, budget, request_id, policy, folder,
                               emit=lambda *a: None, limits=None, connection_factory=None):
    limits = dict(legacy.LIMITS if limits is None else limits)
    if not (0 < limits['total_seconds'] <= 600 and 0 < limits['cleanup_seconds'] <= 10):
        raise ValueError('TEACHER_EXISTING_TOTAL_AND_CLEANUP_BOUNDS')
    if body.get('model') != 'deepseek-v4-pro' or body.get('stream') is not False:
        raise ValueError('TEACHER_ONLY_NONSTREAMING_WIRE')
    folder = Path(folder)
    legacy.durable_json(folder/'Teacher_Read_Policy.json', dict(
        version=VERSION, base_transport_version='killable-http-total-deadline-v1',
        legacy_network_policy_sha256=fingerprint(policy),
        legacy_response_idle_seconds=policy['response_timeout_seconds'],
        effective_response_wait='remaining request total allowance, including connect/send/header/body',
        total_seconds=limits['total_seconds'], cleanup_seconds=limits['cleanup_seconds'],
        request_id=request_id, wire_sha256=fingerprint(body), wire_unchanged=True,
        implicit_post_retries=0, streaming=False))
    try:
        with patch.object(legacy, '_child', _deadline_read_child), patch.object(legacy, 'VERSION', VERSION):
            return legacy.post_with_deadline(body, key, budget=budget, request_id=request_id,
                policy=policy, folder=folder, emit=emit, limits=limits, connection_factory=connection_factory)
    except BaseException:
        # Parent interruption already runs the existing bounded finally/cleanup.
        # Preserve the unknown charge even when cancellation skips its final
        # normal-return classification. Never mark an EOF-proven body incomplete.
        state = budget.request_state(request_id)
        complete = legacy.receipt_at(folder, request_id, fingerprint(body))
        if state and state.get('network_send_started') and state['status']=='reserved' and complete is None:
            budget.settle(request_id)
            emit('SEND_UNKNOWN', dict(request_id=request_id, error_type='PARENT_INTERRUPTION',
                 no_retry=True, executor_stopped=True))
        raise
