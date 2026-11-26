#!/usr/bin/env python3
"""Finite offline repair checks. No real sender, Worker, scorer or experiment."""
import copy
import difflib
import json
import sys
from pathlib import Path
REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'scripts'),str(REPO/'FlowEvo/src')]
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_bounded_protocol import (VERSION, RECORD_VERSION, RECORD_WIRE_BYTES,
    MAX_RAW_ACTION_BYTES, actor_messages, capacity_check, public_record, parse_action, embedded_bytes)
from failure_evo.workflow_protocol_v2 import prepare, Limits
from code_math.no_gold import PublicMathTask, NoGoldPolicy
from summarize_artifact_transfer_v2 import records
from failure_evo.math_stream import read, save, sha

ROOT=REPO/'runs/common_interface_offline_repair_20261122'
OUT=REPO/'reports/common_interface_offline_repair_20261122'
PRIOR=REPO/'runs/common_interface_diagnostic_20261122'
PRIOR_OUT=REPO/'reports/common_interface_diagnostic_20261122'
POLICY=NoGoldPolicy(mode=VERSION,actor_requests=4,tool_calls=2,reflection_calls=0)
CHANGED={'FlowEvo/src/code_math/no_gold.py','FlowEvo/src/failure_evo/math_actor_tools.py',
         'FlowEvo/src/failure_evo/math_transport.py'}

def catalog():
    return sorted([dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
        contract_sha256=fingerprint(c['operation_contracts'][c['helper_name']]),
        contract=c['operation_contracts'][c['helper_name']])
        for x in read(PRIOR/'Import_Results.json') for c in x['compiled_operations']],key=lambda x:x['operation_id'])

def preserve():
    manifest=read(ROOT/'Preservation_Manifest.json')
    for group in ('protected_prior_records','older_v2_records'):
        for path,digest in manifest[group].items():
            if sha(REPO/path)!=digest:raise ValueError('OLD_RECORD_CHANGED:'+path)
    for path,digest in manifest['source_snapshot'].items():
        if sha(ROOT/'prior_source_snapshot'/path)!=digest:raise ValueError('SNAPSHOT_CHANGED:'+path)
        if path not in CHANGED and sha(REPO/path)!=digest:raise ValueError('UNRELATED_SOURCE_CHANGED:'+path)
    for path,digest in manifest['algorithms'].items():
        if sha(path)!=digest:raise ValueError('ALGORITHM_CHANGED')
    return dict(latest_records=len(manifest['protected_prior_records']),
                older_records=len(manifest['older_v2_records']),algorithms=len(manifest['algorithms']))

def prepared(messages):
    return prepare(messages,limits=Limits(input_token_upper=POLICY.input_upper,output_tokens=POLICY.output_tokens),
                   temperature=POLICY.temperature)

def interrupted_fixture():
    folder=PRIOR/'real_01/episodes/omni-row-1094/r1/R'
    requests=[r['payload'] for r in records(folder/'requests.jsonl') if r['kind']=='NO_GOLD_REQUEST']
    response=[r['payload']['response'] for r in records(folder/'response_cache.jsonl')][-1]
    last=json.loads(requests[-1]['wire']['messages'][1]['content'])
    old=last['transcript']+[dict(actor=response['text'],feedback=dict(status='UNVERIFIED_WORK_RECORDED',
        error='Continue the fixed schedule. No correctness check has been performed.'))]
    task=PublicMathTask('omni-row-1094',last['problem'])
    projected=[public_record(x['actor'],x['feedback']) for x in old]
    result=prepared(actor_messages(task,catalog(),projected,remaining_requests=1))
    old_stop=read(PRIOR/'postlock/Input_Stop_Reconstruction.json')
    return dict(task_id=task.task_id,old_proxy_upper=old_stop['details']['conservative_input_token_upper'],
        repaired_proxy_upper=result.input_upper,wire_sha256=result.sha256,
        public_record_wire_bytes=[embedded_bytes(x) for x in projected],
        archived_raw_sha256=[x['raw_sha256'] for x in projected],no_request_sent=True,
        original_unabridged_responses_unchanged=True)

def synthetic_cases():
    # Raw text byte/escaping boundaries are tested independently of any tokenizer.
    # Each synthetic provider receipt may report the allowed 4096 output tokens.
    prefix='{"action":"answer","explanation":"'
    suffix='","answer":"1"}'
    escaped=('\\\"\\\\\\n'*10000)
    explanation=escaped[:(MAX_RAW_ACTION_BYTES-len(prefix)-len(suffix))//6*6]
    edge=prefix+explanation+'x'*(MAX_RAW_ACTION_BYTES-len((prefix+explanation+suffix).encode()))+suffix
    assert len(edge.encode())==MAX_RAW_ACTION_BYTES
    return [
        ('max_raw_action_bytes',edge,dict(status='OK',value='1')),
        ('unicode_escape_heavy',canonical(dict(action='answer',answer='1',explanation=('汉字😀\\\"\n\t'*5000))),dict(status='OK',value='3')),
        ('invalid_truncated_json','{"action":"answer","explanation":"'+('x'*65536),dict(status='FORMAT_ERROR',error='Structural JSON error only.')),
        ('overlong_public_return',canonical(dict(action='call',operation_id=catalog()[0]['operation_id'],arguments=dict(nums=[1,2,3],ops=['+','*']))),dict(status='OK',value='x'*8192)),
        ('large_call_and_error',canonical(dict(action='call',operation_id='x'*1200,arguments={'x':'y'*20000})),dict(status='DENIED',error='\\\"\n'*3000)),
    ]

def capacity_matrix():
    tasks=[PublicMathTask.parse(t) for t in read(PRIOR/'Public_Tasks.json')]
    cases=synthetic_cases();result=[]
    for task in tasks:
        for arm in ('G','R'):
            cat=catalog() if arm=='R' else []
            bound=capacity_check(task,cat)
            maximum=0
            for name,raw,feedback in cases:
                row=public_record(raw,feedback)
                assert embedded_bytes(row)<=RECORD_WIRE_BYTES
                for n in (4,3,2,1):
                    wire=prepared(actor_messages(task,cat,[copy.deepcopy(row) for _ in range(4-n)],remaining_requests=n))
                    assert wire.input_upper<=bound['full_schedule_input_proxy_upper']<=32768
                    maximum=max(maximum,wire.input_upper)
            result.append(dict(task_id=task.task_id,group=arm,capacity=bound,largest_synthetic_wire_proxy=maximum))
    return dict(task_group_checks=len(result),synthetic_scenarios=len(cases),wire_checks=len(result)*len(cases)*4,
        simulated_output_token_limit=4096,tokenizer_simulation=False,
        raw_test_sizes={name:len(raw.encode()) for name,raw,_ in cases},rows=result)

def historical_replay():
    tasks=read(PRIOR/'Public_Tasks.json');bytask={t['task_id']:PublicMathTask.parse(t) for t in tasks}
    requests=[];accepted_aliases=[]
    for folder in sorted((PRIOR/'real_01/episodes').glob('*/r1/*')):
        tid=folder.parent.parent.name;arm=folder.name
        for row in records(folder/'requests.jsonl'):
            if row['kind']!='NO_GOLD_REQUEST':continue
            q=row['payload'];body=json.loads(q['wire']['messages'][1]['content'])
            projected=[public_record(x['actor'],x['feedback']) for x in body['transcript']]
            new=prepared(actor_messages(bytask[tid],catalog() if arm=='R' else [],projected,
                                       remaining_requests=body['remaining_requests']))
            requests.append(dict(request_id=q['request_id'],original_wire_sha256=q['wire_sha256'],
                                 new_offline_wire_sha256=new.sha256,input_proxy_upper=new.input_upper,no_send=True))
        for row in records(folder/'response_cache.jsonl'):
            if not row['payload']['request_id'].endswith('/s2'):continue
            text=row['payload']['response']['text']
            try:old=json.loads(text)
            except ValueError:continue
            if old.get('action')=='final':
                current=parse_action(text,remaining_requests=2)
                assert current['action']=='answer' and current['answer']==old['answer']
                accepted_aliases.append(dict(request_id=row['payload']['request_id'],unchanged_answer=old['answer'],
                    accepted_as='controller_provisional_answer',old_scores_unchanged=True))
    return dict(actual_sent_wires_replayed=len(requests),requests=requests,
                third_slot_final_aliases_accepted=accepted_aliases,new_model_calls=0,new_worker_calls=0,new_grades=0)

def main():
    protected=preserve()
    matrix=capacity_matrix();interruption=interrupted_fixture();history=historical_replay()
    OUT.mkdir(parents=True,exist_ok=True)
    result=dict(status='OFFLINE_CHECKS_PASS',mode=VERSION,public_record_policy=RECORD_VERSION,
        record_wire_cap=RECORD_WIRE_BYTES,interruption=interruption,capacity_matrix=matrix,
        historical_replay=history,preserved=protected,real_model_requests=0,real_worker_calls=0,
        private_score_calls=0,new_experiment_started=False)
    save(ROOT/'Offline_Checks.json',result)
    print(canonical(dict(status=result['status'],interruption=interruption,
        wire_checks=matrix['wire_checks'],largest_guaranteed_proxy=max(x['capacity']['full_schedule_input_proxy_upper'] for x in matrix['rows']),
        historical_wires=history['actual_sent_wires_replayed'],aliases=len(history['third_slot_final_aliases_accepted']),
        new_model_calls=0,new_worker_calls=0,new_grades=0)))

if __name__=='__main__':main()
