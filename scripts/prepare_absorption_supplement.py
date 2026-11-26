"""One independently authorized replacement for a closed SEND_UNKNOWN revision."""
import argparse
import datetime as dt
import json
import math
from pathlib import Path
import prepare_reasoning_gap_acquisition as origin
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.deadline_transport import receipt_at
from run_natural_failure_acquisition import copy_library

REPO=origin.REPO
RUN=REPO/'runs/absorption_revision_supplement_20261125'
OUT=REPO/'reports'/RUN.name
LIVE=RUN/'real_01'
read,sha,p,c=origin.read,origin.sha,origin.p,origin.c
SOURCES={'absorption':'omni-row-2363'}
DEADLINE='2026-11-30T15:59:59+00:00'
OLD_ID='acquire/absorption/teacher/2'
NEW_ID='supplement/absorption/replacement/1'

def base():return read(RUN/'Baseline/Cards.json')
def example():return read(RUN/'Actor_Call_Example.json')['object']

def check_old_response():
    wire=read(origin.LIVE/'channel/requests'/OLD_ID/'request.json')
    folder=origin.LIVE/'channel/http'/fingerprint(OLD_ID)
    recovered=receipt_at(folder,OLD_ID,fingerprint(wire))
    if recovered:
        receipt,body=recovered
        assert read(folder/'Request_Identity.json')['request_id']==OLD_ID
        raw=json.loads(body);assert receipt['http_status']==200 and isinstance(raw,dict)
        assert raw.get('model')=='deepseek-v4-pro'
        return dict(status='TRUSTED_COMPLETE_OLD_RESPONSE',raw=raw,receipt=receipt,wire=wire)
    return dict(status='NO_TRUSTED_COMPLETE_OLD_RESPONSE',wire=wire,
        partial_bytes=(folder/'response.partial.bin').stat().st_size,
        partial_sha256=sha(folder/'response.partial.bin'),cleanup=read(folder/'Executor_Cleanup.json'))

def initialize():
    if (RUN/'Initialization.json').exists():return verify_initial()
    origin.verify();old=check_old_response()
    assert read(origin.RUN/'postrun/Closure.json')['unknown_request_id']==OLD_ID
    # Bounded local complete-body/cache inventory; only exact request binding qualifies.
    inventory=[];matches=[]
    for f in sorted(origin.LIVE.rglob('Response_Complete.json')):
        receipt=read(f);inventory.append(dict(path=str(f),sha256=sha(f),request_id=receipt.get('request_id')))
        if receipt.get('request_id')==OLD_ID:matches.append(str(f))
    caches=[]
    for f in sorted(origin.LIVE.rglob('response_cache.jsonl')):
        hit=[r for r in c.rows(f) if r['payload'].get('request_id')==OLD_ID]
        caches.append(dict(path=str(f),sha256=sha(f),matching_rows=len(hit)))
    immutable(RUN/'Unknown_Response_Audit.json',dict(checked_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        original_run=origin.RUN.name,request_id=OLD_ID,wire_sha256=fingerprint(old['wire']),
        status=old['status'],partial_bytes=old.get('partial_bytes'),partial_sha256=old.get('partial_sha256'),
        complete_body_inventory=inventory,complete_matches=matches,cache_inventory=caches,
        original_transport_journal=dict(path=str(origin.LIVE/'channel/transport.jsonl'),sha256=sha(origin.LIVE/'channel/transport.jsonl')),
        local_route='original direct route; no separately configured proxy receipt source',
        provider_retrieval='No provider response ID or confirmed accessible request-level retrieval source was archived for this Chat Completions POST. Official endpoint docs checked; no invented GET or generation request used as query.',
        official_docs='https://api-docs.deepseek.com/api/create-chat-completion/',
        original_unknown_state_and_0_345811_reservation_preserved=True,model_requests=0,
        main_line_independent=True))
    for name in ['Actor_Call_Example.json','Allowed_Training_References.json','Training_Reference_Disclosure.json','Binding_Example.json','Historical_Gap_Evidence.json','Validation_Policy.json']:
        immutable(RUN/name,read(origin.RUN/name))
    for name in ['absorption.json','absorption_Full_Actor_Record.json']:
        immutable(RUN/'sources'/name,read(origin.RUN/'sources'/name))
    immutable(RUN/'private/Independent_Reference_Facts.json',read(origin.RUN/'private/Independent_Reference_Facts.json'))
    immutable(RUN/'Actor_Public_Tasks.json',[x for x in read(origin.RUN/'Actor_Public_Tasks.json') if x['task_id']==SOURCES['absorption']])
    immutable(RUN/'Baseline/Cards.json',copy_library(origin.base(),RUN/'Baseline'))
    immutable(RUN/'Teacher_Request_Preview.json',old['wire'])
    prev=read(origin.LIVE/'jobs/absorption/attempt_0/Validation.json')['public_feedback']
    body=json.loads(old['wire']['messages'][1]['content'])
    assert body['revision']['actual_feedback']==prev
    assert {x['case']['label'] for x in read(origin.LIVE/'jobs/absorption/attempt_0/Validation.json')['parameter_checks']}=={x['label'] for x in read(RUN/'Validation_Policy.json')['cases']['absorption']}
    immutable(RUN/'Replacement_Rules.json',dict(old_id=OLD_ID,new_id=NEW_ID,
        primary='Trusted original response recovered before new send is primary and suppresses replacement. Otherwise exactly one new request is primary; a later old response remains separately archived, never selected by quality.',
        same_wire_sha256=fingerprint(old['wire']),same_first_draft_and_eight_checks=True,
        original_two_sends_not_reset=True,new_teacher_send_cap=1,no_second_revision=True,
        all_eight_existing_cases_must_produce_correct_values=True,no_scope_narrowing_to_bypass_failures=True,
        original_unknown_reservation='KeepUSD0.345811 in original closed ledger, outside this new budget.',
        clock_start='Formal authorized first run creates new ledger; preparation/authorization waiting separate. No reset after start.',
        worker_cap=dict(preparation=0,source_parameters_dependency_compile=11,actor=8,total=19),
        input_boundary='Same exposed training material only; new pair panel and answers never enter Teacher.'))
    protected={str(f.relative_to(REPO)):sha(f) for root in [origin.RUN,origin.OUT] for f in root.rglob('*') if f.is_file() and f.suffix!='.lock'}
    immutable(RUN/'Preservation.json',protected)
    files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file()}
    immutable(RUN/'Initialization.json',dict(files=files,prepared_at_utc=dt.datetime.now(dt.timezone.utc).isoformat(),model_requests=0,workers=0))
    return verify_initial()

def verify_initial():
    origin.verify();init=read(RUN/'Initialization.json')
    for rel,h in init['files'].items():assert sha(RUN/rel)==h,rel
    for rel,h in read(RUN/'Preservation.json').items():assert sha(REPO/rel)==h,rel
    return init

def authorization_expected(plan):
    return dict(run_id=RUN.name,protocol_sha256=fingerprint(plan),paid_api_authorized=True,
        endpoint='https://api.deepseek.com/chat/completions',teacher_model='deepseek-v4-pro',
        thinking={'type':'enabled'},reasoning_effort='high',teacher_output_tokens=32768,
        teacher_requests=1,actor_model='deepseek-flash',conditional_actor_requests=16,total_model_requests=17,
        worker_cap=19,source_host_scores=2,actor_host_scores=4,compiler_model_requests=0,
        max_cost_microusd=2000000,wall_seconds=14400,absolute_deadline_utc=DEADLINE,
        new_request_id=NEW_ID,old_send_unknown_preserved=OLD_ID,old_reservation_not_released=True,
        data_scope='Same complete exposed absorption source, old Actor records, original first draft, eight actual checks and accurate allowed training references/feedback, currentC5 catalog; new delivery and public tool feedback. No new pair panel, future tasks or private scoring code.',
        original_unused_budget_not_reused=True)

def check_authorization(plan,path):
    if path is None or Path(path).resolve()==(RUN/'Authorization_Template.json').resolve():raise PermissionError('NEW_SUPPLEMENT_AUTHORIZATION_REQUIRED')
    if read(path)!=authorization_expected(plan):raise PermissionError('EXACT_SUPPLEMENT_GRANT_REQUIRED')
    r=read(RUN/'Authorization_Record.json')
    if not r.get('user_authorized') or r.get('protocol_sha256')!=fingerprint(plan) or r.get('authorization_sha256')!=sha(path):raise PermissionError('USER_GRANT_REQUIRED')
    if dt.datetime.now(dt.timezone.utc)>=dt.datetime.fromisoformat(DEADLINE):raise PermissionError('AUTHORIZATION_EXPIRED')

def freeze():
    if (RUN/'Freeze.json').exists():return verify()
    verify_initial();assert read(RUN/'Time_Guard_Acceptance.json')['passed']
    assert read(RUN/'Offline_Acceptance.json')['passed']
    protocol=OUT/'Absorption_Supplement_Protocol.md';assert protocol.exists()
    sources=dict(read(origin.RUN/'Freeze.json')['scripts']);sources.update(read(origin.RUN/'Freeze.json')['inherited'])
    for f in (REPO/'FlowEvo/src').rglob('*.py'):sources[str(f.relative_to(REPO))]=sha(f)
    for name in ['prepare_absorption_supplement.py','run_absorption_supplement.py','request_time_guard.py','tests/test_new_transfer_preparation.py']:
        sources['scripts/'+name]=sha(REPO/'scripts'/name)
    sources[str(protocol.relative_to(REPO))]=sha(protocol)
    files={str(f.relative_to(RUN)):sha(f) for f in RUN.rglob('*') if f.is_file() and f.suffix not in {'.lock','.log'}}
    budget=dict(teacher_requests=1,actor_requests=16,total_model_requests=17,teacher_input_upper=131072,teacher_output_upper=32768,
        actor_input_upper=32768,actor_output_upper=4096,max_tokens=163840+16*36864,worker_cap=19,preparation_workers=0,
        source_host_scores=2,actor_host_scores=4,max_cost_microusd=2000000,wall_seconds=14400,
        supplier_classified_peak_upper_usd=(131072*1.32+32768*3.96+16*(32768*.30+4096*1.20))/1e6,
        ledger_conservative_upper_microusd=math.ceil(163840*3.96)+16*math.ceil(36864*1.2),
        teacher_min_presend_seconds=790,actor_min_presend_seconds=640,request_total_seconds=600,cleanup_seconds=10,
        unknown_policy='Stop this line and preserve new reserve. Original unknown remains separately reserved; never resend.',
        absolute_deadline_utc=DEADLINE,clock_start='First authorized formal execution; new ledger created only then.')
    immutable(RUN/'Budget_Preview.json',budget);files['Budget_Preview.json']=sha(RUN/'Budget_Preview.json')
    plan=dict(run_id=RUN.name,role='EXPOSED_TRAINING_SUPPLEMENT_NOT_PAIR_TRANSFER',network_policy=read(origin.RUN/'Freeze.json')['network_policy'],
        budget=budget,sources=sources,files=files,new_teacher_id=NEW_ID,old_id=OLD_ID,no_additional_revision=True,
        primary_response_rule=read(RUN/'Replacement_Rules.json')['primary'])
    immutable(RUN/'Freeze.json',plan);immutable(RUN/'Freeze_Receipt.json',dict(protocol_sha256=fingerprint(plan)))
    immutable(RUN/'Authorization_Template.json',authorization_expected(plan));return verify()

def verify():
    verify_initial();plan=read(RUN/'Freeze.json')
    assert fingerprint(plan)==read(RUN/'Freeze_Receipt.json')['protocol_sha256']
    for rel,h in plan['sources'].items():assert sha(REPO/rel)==h,rel
    for rel,h in plan['files'].items():assert sha(RUN/rel)==h,rel
    return plan

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','freeze','verify','run']);parser.add_argument('--authorization',type=Path);a=parser.parse_args()
    if a.command=='run':
        from run_absorption_supplement import run
        value=run(a.authorization)
    else:value=globals()[a.command]()
    print(canonical(value))
