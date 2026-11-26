"""One explicitly authorized transport attempt for a proven never-sent slot.

Original run/protocol, NOT_SENT record, request body and budget stay unchanged.
This supplement is not automatic retry and never handles SEND_UNKNOWN.
"""
import argparse
import datetime as dt
import fcntl
import math
from pathlib import Path

import prepare_reasoning_gap_acquisition as p
import run_reasoning_gap_acquisition as r
from failure_evo.contracts import fingerprint, canonical
from failure_evo.math_acquisition import immutable
from failure_evo.pilot_runtime import PilotStop
from failure_evo.run_health import trusted_usage
from failure_evo.network_transport import validate_policy

ROOT=p.RUN/'presend_recovery'
LOGICAL='acquire/digits/teacher/1'
PHYSICAL='presend_recovery/digits/teacher/1'


def inspect():
    plan=p.verify()
    p.check_authorization(plan,p.RUN/'Authorization.json')
    budget=r.account(plan)
    state=budget.request_state(LOGICAL)
    if not state or state['status']!='not_sent' or state.get('network_send_started'):
        raise ValueError('REQUIRES_PROVEN_NOT_SENT')
    if state['connection_attempts']!=3 or state['not_sent'].get('retry_allowed') is not False:
        raise ValueError('UNEXPECTED_ORIGINAL_STATE')
    original=p.LIVE/'channel/requests'/LOGICAL
    wire=p.read(original/'request.json')
    if fingerprint(wire)!=state['request_hash']:
        raise ValueError('ORIGINAL_REQUEST_IDENTITY_DRIFT')
    if wire!=p.read(p.RUN/'Teacher_digits_Request_Preview.json'):
        raise ValueError('FROZEN_PREVIEW_DRIFT')
    cleanup=p.LIVE/'channel/http'/fingerprint(LOGICAL)/'Executor_Cleanup.json'
    if not p.read(cleanup)['stopped']:raise ValueError('OLD_EXECUTOR_NOT_CLEANED')
    policy=dict(plan['network_policy'],max_connect_attempts=1,backoff_seconds=[])
    validate_policy(policy)
    return plan,budget,state,original,wire,policy,cleanup


def prepare():
    plan,budget,state,original,wire,policy,cleanup=inspect()
    proposal=dict(original_run_id=p.RUN.name,original_protocol_sha256=fingerprint(plan),
        version='explicit-proven-presend-environment-recovery-v1',
        original_logical_request_id=LOGICAL,physical_transport_request_id=PHYSICAL,
        wire_sha256=fingerprint(wire),original_request_file_sha256=p.sha(original/'request.json'),
        original_not_sent=state['not_sent'],original_cleanup_sha256=p.sha(cleanup),
        recovery_policy=policy,additional_connection_attempts_max=1,
        additional_model_generation_beyond_original_cap=0,
        total_teacher_requests_max=4,total_actor_requests_max=32,total_model_requests_max=36,
        all_workers_max=60,max_cost_microusd=5000000,
        original_running_deadline_utc=dt.datetime.fromtimestamp(
            p.c.rows(budget.path)[0]['payload']['deadline'],dt.timezone.utc).isoformat(),
        absolute_deadline_utc=p.DEADLINE,wall_clock_extension=False,
        no_request_or_candidate_changes=True,no_unknown_resend=True,no_ledger_reset=True,
        original_not_sent_remains=True,
        response_mapping='New physical send is separately reserved/settled in the SAME ledger. Its exact-body response is linked to original logical slot for ordinary replay; original NOT_SENT stays unchanged. No fourth logical Teacher generation or extra sampling.',
        script_sha256=p.sha(__file__),model_requests_sent_so_far=0,new_workers_so_far=0)
    immutable(ROOT/'Supplement.json',proposal)
    immutable(ROOT/'Supplement_Receipt.json',dict(supplement_sha256=fingerprint(proposal)))
    immutable(ROOT/'Authorization_Template.json',dict(
        recovery_authorized=True,original_protocol_sha256=fingerprint(plan),
        supplement_sha256=fingerprint(proposal),one_extra_presend_connection=True,
        shared_original_budget_only=True,wall_clock_extension=False))
    return proposal


def recover(authorization):
    plan,budget,state,original,wire,policy,cleanup=inspect()
    proposal=p.read(ROOT/'Supplement.json')
    digest=fingerprint(proposal)
    if p.sha(__file__)!=proposal['script_sha256']:raise ValueError('SUPPLEMENT_SOURCE_DRIFT')
    if digest!=p.read(ROOT/'Supplement_Receipt.json')['supplement_sha256']:raise ValueError('SUPPLEMENT_DRIFT')
    if authorization is None or Path(authorization).resolve()==(ROOT/'Authorization_Template.json').resolve():
        raise PermissionError('EXPLICIT_SUPPLEMENT_AUTHORIZATION_REQUIRED')
    if p.read(authorization)!=p.read(ROOT/'Authorization_Template.json'):
        raise PermissionError('EXACT_SUPPLEMENT_AUTHORIZATION_REQUIRED')
    grant=p.read(ROOT/'Authorization_Record.json')
    if not grant.get('user_authorized') or grant.get('supplement_sha256')!=digest or grant.get('authorization_sha256')!=p.sha(authorization):
        raise PermissionError('EXPLICIT_SUPPLEMENT_GRANT_REQUIRED')
    with (p.LIVE/'run.lock').open('a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (ROOT/'Recovery_Complete.json').exists():return p.read(ROOT/'Recovery_Complete.json')
        physical=ROOT/'transport'
        existing=budget.request_state(PHYSICAL)
        if (physical/'response.json').exists():
            raw=p.read(physical/'response.json')
        else:
            if existing:raise PilotStop('RECOVERY_ATTEMPT_CONSUMED_NO_AUTOMATIC_RESEND')
            if budget.blocking_requests() or budget.remaining_seconds<=0:raise PilotStop('UNHEALTHY_OR_EXPIRED')
            upper=len(canonical(wire).encode())+256
            budget.reserve_network(upper,r.OUTPUT_CAP,job_id='acquire/digits',capability='teacher',
                request_id=PHYSICAL,request_hash=fingerprint(wire),wire_hash=fingerprint(wire),policy=policy)
            immutable(physical/'request.json',wire)
            from failure_evo.model_api import configured_api_key
            sender=r.ReasoningTeacherTransport(r.teacher_config(plan),p.LIVE/'channel',budget,authorized=True)
            raw=sender.deadline_sender(wire,configured_api_key(),budget=budget,request_id=PHYSICAL,policy=policy)
            immutable(physical/'response.json',raw)
        usage=trusted_usage(raw)
        if not usage:
            budget.settle(PHYSICAL);raise PilotStop('UNKNOWN_USAGE_STOP')
        cost=math.ceil((usage['input_tokens']*1320000+usage['output_tokens']*3960000)/1e6)
        budget.settle(PHYSICAL,tokens=usage['total_tokens'],cost_microusd=cost)
        receipt=dict(logical_request_id=LOGICAL,physical_request_id=PHYSICAL,
            supplement_sha256=digest,wire_sha256=fingerprint(wire),response_sha256=fingerprint(raw),
            usage=usage,provider_usage=raw.get('usage'),price_bound_microusd=cost,
            model_response=raw.get('model'),system_fingerprint=raw.get('system_fingerprint'),
            original_request_status_remains='NOT_SENT',price_kind='peak_uncached_bound_not_invoice',
            reasoning_tokens=raw.get('usage',{}).get('completion_tokens_details',{}).get('reasoning_tokens'))
        immutable(physical/'receipt.json',receipt)
        immutable(original/'response.json',raw)
        immutable(original/'receipt.json',receipt)
        immutable(ROOT/'Recovery_Complete.json',dict(status='ORIGINAL_SLOT_READY_FOR_REPLAY',
            receipt=receipt,budget=budget.snapshot(),no_old_record_overwritten=True))
        return p.read(ROOT/'Recovery_Complete.json')


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    ap.add_argument('command',choices=['prepare','recover'])
    ap.add_argument('--authorization',type=Path)
    args=ap.parse_args()
    result=prepare() if args.command=='prepare' else recover(args.authorization)
    if args.command=='prepare':
        result=dict(supplement_sha256=fingerprint(result),deadline=result['original_running_deadline_utc'],
                    extra_connections=1,extra_generations_beyond_original_cap=0)
    print(canonical(result))
