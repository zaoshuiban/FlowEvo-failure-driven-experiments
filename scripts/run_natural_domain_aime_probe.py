"""Run identity wrapper for the publisher-classified AIME text-only probe.

The original closed/unexecuted MATH-only assets and source are untouched.
Actor protocol, controller, authorization, transport, budgets and scorer are
delegated to the existing runner. This file adds no model or Worker entry.
"""
import argparse
from pathlib import Path

import run_natural_domain_probe as base

VERSION = 'natural-domain-aime-probe-run-identity-wrapper-v1'
ORIGINAL_RUN = base.REPO/'runs/natural_domain_baseline_probe_20261129'
RUN = base.REPO/'runs/natural_domain_baseline_probe_aime_20261129'
LIVE = RUN/'real_01'
base.RUN = RUN
base.LIVE = LIVE

# The original functions resolve RUN/LIVE in their own module at call time.
# No policy, prompt, request identity format, limit or transport is replaced.
REPO = base.REPO
POLICY = base.POLICY
ACTOR = base.ACTOR
DEADLINE = base.DEADLINE
actor_manifest = base.actor_manifest
authorization_expected = base.authorization_expected
check_authorization = base.check_authorization


def verify():
    plan = base.verify()
    wrapper = 'scripts/run_natural_domain_aime_probe.py'
    if plan['sources'].get(wrapper) != base.sha(REPO/wrapper):
        raise ValueError('RUN_IDENTITY_WRAPPER_NOT_FROZEN')
    return plan


def run(authorization):
    # Keep the wrapper identity in the frozen source closure. The delegated
    # entry then independently checks the exact new-Run user authorization.
    verify()
    return base.run(authorization)


def acceptance_reference():
    """Reference an existing local fixture; never rerun its fake responses."""
    path = ORIGINAL_RUN/'Acceptance.json'
    old = base.read(path)
    if old.get('passed') is not True:
        raise ValueError('ORIGINAL_TEXT_ONLY_FIXTURE_NOT_PASSED')
    if old['runner_sha256'] != base.sha(REPO/'scripts/run_natural_domain_probe.py'):
        raise ValueError('ORIGINAL_RUNNER_CHANGED_SINCE_FIXTURE')
    if old['actor_protocol_sha256'] != actor_manifest()['actor_protocol_sha256']:
        raise ValueError('SHARED_TEXT_ONLY_PROTOCOL_CHANGED')
    if any(old.get(k) != 0 for k in ('real_model_requests','real_network_requests','real_worker_calls')):
        raise ValueError('EXPECTED_ZERO_REAL_CALL_FIXTURE')
    for kind in ('requests','controller','budget'):
        if base.sha(old['evidence'][kind]) != old['evidence'][kind+'_sha256']:
            raise ValueError('ARCHIVED_FIXTURE_EVIDENCE_DRIFT:'+kind)
    return dict(version=VERSION,passed=True,run_id=RUN.name,
        validation_mode='REFERENCE_TO_EXISTING_IDENTICAL_ACTOR_LOCAL_FIXTURE',
        original_run_id=ORIGINAL_RUN.name,original_acceptance_path=str(path),
        original_acceptance_sha256=base.sha(path),
        runner_sha256=base.sha(REPO/'scripts/run_natural_domain_probe.py'),
        wrapper_sha256=base.sha(__file__),
        actor_protocol_sha256=actor_manifest()['actor_protocol_sha256'],
        inherited_checks={k:old[k] for k in (
            'empty_catalog_in_all_actual_wires','no_runtime_or_library',
            'attempted_call_denied_without_dispatch','work_accepted','last_slot_only_lock',
            'host_did_not_select_from_explanation_or_draft','complete_lock_replay_no_resend',
            'worker_zero_budget_enforced','absent_authorization_rejected')},
        inherited_fixture_provider_envelopes=old['fixture_provider_envelopes'],
        new_fixture_provider_envelopes=0,new_fixture_host_scores=0,
        real_model_requests=0,real_network_requests=0,real_worker_calls=0,
        no_new_validation_execution=True,no_new_or_inherited_paid_authorization=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('command',choices=['manifest','verify','acceptance','run'])
    parser.add_argument('--authorization',type=Path)
    args=parser.parse_args()
    if args.command=='manifest':result=actor_manifest()
    elif args.command=='verify':result=verify()
    elif args.command=='acceptance':
        result=acceptance_reference()
        base.immutable(RUN/'Acceptance.json',result)
    else:result=run(args.authorization)
    print(base.canonical(result))
