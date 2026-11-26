"""One explicitly authorized continuation after a proven DNS NOT_SENT.

No frozen file, original request record, ledger configuration, run clock, model
payload or episode order is changed. The one new physical request ID is audited
as an additional preparation attempt, not a resend of an uncertain POST.
"""
import argparse
import datetime as dt
import json
from pathlib import Path
from unittest.mock import patch

import absorption_transfer_run as original
import absorption_transfer_runtime as runtime
import prepare_absorption_transfer as p
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.workflow_protocol_v2 import prepare,Limits

OLD_ID=p.RUN.name+'/abs-direct/r0/D/s0'
NEW_ID=OLD_ID+'/proven-not-sent-continuation-1'

def expected_authorization(plan):
    return dict(run_id=p.RUN.name,original_protocol_sha256=plan['original_protocol_sha256'],
        continuation_sha256=fingerprint(plan),continuation_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',model='deepseek-flash',
        old_not_sent_request_id=OLD_ID,new_physical_request_id=NEW_ID,
        identical_payload_sha256=plan['identical_payload_sha256'],
        maximum_additional_actor_sends=60,maximum_total_actor_sends=120,
        remaining_original_episodes=15,completed_episodes_not_rerun=15,
        total_cost_cap_microusd=6000000,new_independent_budget_microusd=0,
        original_wall_deadline_utc=plan['original_wall_deadline_utc'],
        original_absolute_deadline_utc=p.DEADLINE,no_clock_reset=True,
        no_extra_rounds_or_tasks=True,teacher_requests=0,
        unchanged_send_unknown_global_stop=True,second_continuation_not_authorized=True)

def verify():
    base=original.verify();plan=p.read(p.RUN/'Continuation_Supplement.json')
    assert plan['original_protocol_sha256']==fingerprint(base)
    assert fingerprint(plan)==p.read(p.RUN/'Continuation_Freeze_Receipt.json')['continuation_sha256']
    for rel,h in plan['files'].items():assert p.sha(p.REPO/rel)==h,rel
    ledger=p.origin.c.rows(p.LIVE/'budget.jsonl')
    assert ledger[plan['ledger_prefix_length']-1]['record_hash']==plan['ledger_prefix_final_hash']
    budget=original.account(base)
    state=budget.request_state(OLD_ID)
    assert state['status']=='not_sent' and not state.get('network_send_started')
    assert state['not_sent']['reason']=='gaierror' and state['not_sent']['retry_allowed'] is False
    assert state['connection_attempts']==3
    assert state['request_hash']==plan['identical_payload_sha256']
    assert budget.config['max_calls']==120 and budget.config['max_cost_microusd']==6000000
    assert dt.datetime.fromtimestamp(ledger[0]['payload']['deadline'],dt.timezone.utc).isoformat()==plan['original_wall_deadline_utc']
    return plan

class ContinuationSolver(runtime.Solver):
    def __init__(self,*args,**kwargs):
        allowed=kwargs.get('allowed_request_ids')
        if allowed is None or OLD_ID not in allowed:raise PermissionError('EXACT_ORIGINAL_SCHEDULE_REQUIRED')
        kwargs['allowed_request_ids']=(set(allowed)-{OLD_ID})|{NEW_ID}
        super().__init__(*args,**kwargs)

    def generate_no_gold(self,*,messages,policy,request_id):
        if request_id==OLD_ID:
            if self.group!='D':raise PermissionError('CONTINUATION_GROUP_CONFLICT')
            with runtime.scope():
                actual=runtime.shared.project(messages,self.group)
            wire=prepare(actual,limits=Limits(input_token_upper=policy.input_upper,output_tokens=policy.output_tokens),temperature=policy.temperature)
            plan=p.read(p.RUN/'Continuation_Supplement.json')
            if wire.sha256!=plan['identical_payload_sha256']:
                raise PermissionError('CONTINUATION_PAYLOAD_MISMATCH')
            self.emit('PROVEN_NOT_SENT_CONTINUATION',dict(logical_request_id=OLD_ID,
                physical_request_id=NEW_ID,wire_sha256=wire.sha256,
                original_not_sent_preserved=True,no_unknown_resend=True))
            request_id=NEW_ID
        return super().generate_no_gold(messages=messages,policy=policy,request_id=request_id)

def run(authorization):
    plan=verify();path=Path(authorization)
    if path.resolve()==(p.RUN/'Continuation_Authorization_Template.json').resolve():raise PermissionError('EXPLICIT_CONTINUATION_AUTHORIZATION_REQUIRED')
    if p.read(path)!=expected_authorization(plan):raise PermissionError('EXACT_CONTINUATION_AUTHORIZATION_REQUIRED')
    record=p.read(p.RUN/'Continuation_Authorization_Record.json')
    if not record.get('user_authorized') or record.get('continuation_sha256')!=fingerprint(plan) or record.get('authorization_sha256')!=p.sha(path):
        raise PermissionError('USER_CONTINUATION_AUTHORIZATION_RECORD_REQUIRED')
    now=dt.datetime.now(dt.timezone.utc)
    if now>=dt.datetime.fromisoformat(plan['original_wall_deadline_utc']) or now>=dt.datetime.fromisoformat(p.DEADLINE):
        raise PermissionError('ORIGINAL_CLOCK_EXPIRED_NO_RESET')
    with patch.object(runtime,'Solver',ContinuationSolver):
        return original.run(p.RUN/'Authorization.json')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['verify','run']);parser.add_argument('--authorization',type=Path)
    args=parser.parse_args();out=run(args.authorization) if args.command=='run' else verify()
    print(canonical(out))
