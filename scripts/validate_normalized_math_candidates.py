#!/usr/bin/env python3
"""Zero-model postlock normalization/validation. Existing algorithms stay frozen."""
import argparse
import ast
import copy
import datetime as dt
import fcntl
import hashlib
import json
import sys
import time
from pathlib import Path

import archived_math_contract_normalizer as adapter
import normalized_math_references as references
import prepare_natural_failure_acquisition as previous
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_acquisition import MathSourceValidator,candidate_identity,require_lock,immutable
from failure_evo.math_actor_tools import validate_json_value
from failure_evo.pilot_runtime import IsolatedCodeSandbox,write_json
from failure_evo.persistent_budget import PersistentBudget
from failure_evo.skill_runtime import bundle_from_cards
from failure_evo.artifact_import import compile_verified_operations
from failure_evo.evidence import EvidenceStore
from core.schemas import ExecutionTrace,AttemptRecord,VerifierFeedback
from memory.primitive_store import PrimitiveStore

REPO=previous.REPO
OLD=previous.RUN
RUN=REPO/'runs/natural_contract_normalization_20261123'
OUT=REPO/'reports'/RUN.name
read=previous.read
sha=previous.sha
SCRIPTS=['scripts/archived_math_contract_normalizer.py','scripts/normalized_math_references.py',
         'scripts/validate_normalized_math_candidates.py','scripts/tests/test_archived_math_contract_normalizer.py']


def archive(source,target):
    source,target=Path(source),Path(target);target.parent.mkdir(parents=True,exist_ok=True)
    raw=source.read_bytes()
    if target.exists() and target.read_bytes()!=raw:raise ValueError('ARCHIVE_IDENTITY_DRIFT')
    if not target.exists():target.write_bytes(raw)
    return dict(original=str(source),copy=str(target),sha256=sha(source))


def preservation():
    previous.verify()
    saved=read(RUN/'Preservation.json')
    for path,digest in saved.items():
        if sha(path)!=digest:raise ValueError('OLD_EXPERIMENT_CHANGED:'+path)
    return dict(protected_files=len(saved),old_closeout=read(OLD/'real_01/Completion.json')['status'])


def static_check(candidate):
    identity,issues=candidate_identity(candidate)
    contract=candidate['operations'][candidate['entry_point']]
    # This is the exact relation format understood by FrozenOperationRuntime;
    # unsupported fields/scalar targets are retained and rejected, not fixed.
    props=contract['input_schema']['properties']
    for relation in contract.get('length_relations',[]):
        if (not isinstance(relation,dict) or set(relation)!={'left','right','offset'}
            or any(props.get(relation.get(k),{}).get('type') not in {'array','string'} for k in ('left','right'))):
            issues.append('UNSUPPORTED_EXISTING_LENGTH_RELATION')
    return identity,issues


def prepare():
    if (RUN/'Plan.json').exists():return verify()
    previous.verify();RUN.mkdir(parents=True,exist_ok=True)
    protected={str(p):sha(p) for root in (OLD,previous.OUT) for p in sorted(root.rglob('*')) if p.is_file()}
    immutable(RUN/'Preservation.json',protected)
    selected={e['problem_id']:e for e in read(OLD/'real_01/Selected_Learning_Sources.json')}
    rows=[];groups={}
    for job in range(1,5):
        origin=OLD/f'real_01/learning_jobs/job_{job}'
        event=read(origin/'source_event.json');assert event==selected[event['problem_id']]
        score=read(event['evidence_ref']);lock_path=Path(event['evidence_ref']).parent/'Locked.json'
        lock=read(lock_path);require_lock(lock,event['controller_journal'])
        assert score['locked_sha256']==event['locked_sha256']==lock['locked_sha256']
        assert fingerprint(score)==event['score_receipt_sha256'] and event['data_role']=='train'
        for attempt in range(2):
            ident=f'job_{job}_attempt_{attempt}';dest=RUN/'archives'/ident
            wire_dir=OLD/f'real_01/learning_channel/requests/acquire/job_{job}/teacher/{attempt+1}'
            refs={name:archive(wire_dir/name,dest/name) for name in ('request.json','response.json','receipt.json')}
            refs['model_response']=archive(origin/f'attempt_{attempt}/model_response.json',dest/'model_response.json')
            refs['source_event']=archive(origin/'source_event.json',dest/'source_event.json')
            refs['old_validation']=archive(origin/f'attempt_{attempt}/validation.json',dest/'old_validation.json')
            row=dict(response_id=ident,source_task_id=event['problem_id'],origin_refs=refs,
                     converter_version=adapter.VERSION,converter_sha256=sha(REPO/SCRIPTS[0]))
            try:
                raw=adapter.strict_json((dest/'response.json').read_text())
                row['complete_delivery']=raw.get('choices',[{}])[0].get('finish_reason')=='stop'
                original,normalized,receipt=adapter.from_provider_response(raw)
                stored=adapter.strict_json((dest/'model_response.json').read_text())
                if original!=stored:raise adapter.NormalizationError('RAW_AND_ARCHIVED_CANDIDATE_DIFFER')
                request=adapter.strict_json((dest/'request.json').read_text())
                payload=adapter.strict_json(request['messages'][1]['content'])
                if payload['source']!=event['public_source']:raise adapter.NormalizationError('ORIGINAL_SOURCE_REQUEST_MISMATCH')
                provider_receipt=read(dest/'receipt.json')
                if provider_receipt['wire_sha256']!=fingerprint(request):raise adapter.NormalizationError('ORIGINAL_WIRE_RECEIPT_MISMATCH')
                for field,name in [('code','Source.py'),('source_adapter_code','Source_Adapter.py')]:
                    rawbytes=normalized[field].encode('utf-8');path=dest/name
                    if path.exists() and path.read_bytes()!=rawbytes:raise ValueError('CANDIDATE_BYTE_DRIFT')
                    path.write_bytes(rawbytes)
                    old_name='Model_Candidate.py' if field=='code' else 'Model_Source_Adapter.py'
                    if (origin/f'attempt_{attempt}'/old_name).read_bytes()!=rawbytes:raise ValueError('ORIGINAL_SOURCE_BYTES_DIFFER')
                immutable(dest/'Normalized_Candidate.json',normalized)
                row.update(status='NORMALIZED',normalization=receipt,original_operations=original['operations'],
                    normalized_operations=normalized['operations'],normalized_candidate=str(dest/'Normalized_Candidate.json'),
                    normalized_contract_sha256=fingerprint(normalized['operations']),
                    original_source_sha256=adapter.source_sha(original['code']),normalized_source_sha256=adapter.source_sha(normalized['code']))
                identity,issues=static_check(normalized)
                key=fingerprint(dict(source_sha256=row['original_source_sha256'],entry_point=normalized['entry_point'],
                    operations=normalized['operations'],source_arguments=normalized['source_arguments'],
                    source_adapter_sha256=adapter.source_sha(normalized['source_adapter_code']),dependencies={},
                    task_id=event['problem_id'],problem_sha256=fingerprint(event['public_source']['problem']),
                    score_receipt_sha256=event['score_receipt_sha256']))
                group_id='candidate_'+key[:16];row['validation_group']=group_id
                if group_id not in groups:
                    groups[group_id]=dict(group_id=group_id,identity_key=key,response_ids=[],source_task_id=event['problem_id'],
                        candidate_path=row['normalized_candidate'],source_event_path=refs['source_event']['copy'],
                        identity=identity,static_issues=issues)
                groups[group_id]['response_ids'].append(ident)
            except (adapter.NormalizationError,SyntaxError) as exc:
                row.update(status='NORMALIZATION_REJECTED',reason=str(exc),execution_status='NOT_EXECUTED')
            rows.append(row)
    immutable(RUN/'Transformation_Manifest.json',rows)
    reference_seconds=0
    for group in groups.values():
        folder=RUN/'validation'/group['group_id'];folder.mkdir(parents=True,exist_ok=True)
        if not group['static_issues']:
            began=time.monotonic();ref=references.plan(read(group['candidate_path']));elapsed=time.monotonic()-began
            reference_seconds+=elapsed
            ref.update(reference_generator_sha256=sha(REPO/SCRIPTS[1]),host_seconds=elapsed,
                candidate_identity=group['identity'],reviewer='Codex host: explicit arithmetic/enumeration; no experiment model request')
            immutable(folder/'Reference_Plan.json',ref);group['reference_plan']=str(folder/'Reference_Plan.json')
    immutable(RUN/'Validation_Groups.json',list(groups.values()))
    inputs={str(p.relative_to(RUN)):sha(p) for p in RUN.rglob('*') if p.is_file()}
    plan=dict(version='postlock-contract-normalization-v1',run_id=RUN.name,parent_protocol_sha256=fingerprint(previous.verify()),
        converter_version=adapter.VERSION,scripts={n:sha(REPO/n) for n in SCRIPTS},inputs=inputs,
        models=0,cost_usd=0,max_workers=11*len(groups),timeout_seconds=5,wall_seconds=3600,
        max_parameter_checks_per_group=8,worker=previous.old.backend().manifest(),
        scope='Only wrap operations under the original entry; validate original bytes and recovery flow. No old-run edits, no future task material.',
        parameter_plan='Independent fixed small cases and supported boundaries prepared before execution; retain checks even if source is wrong.',
        source_insufficiency='Underdetermined public problem remains undetermined; retain available scorer verdict separately, no fabricated source mapping.',
        no_teacher_or_solver_instantiated=True,no_future_evaluation=True,host_reference_seconds=reference_seconds)
    immutable(RUN/'Plan.json',plan)
    immutable(RUN/'Plan_Receipt.json',dict(sha256=fingerprint(plan)))
    return dict(status='PREPARED_ZERO_MODEL',rows=len(rows),normalized=sum(r['status']=='NORMALIZED' for r in rows),
                groups=len(groups),static_eligible=sum(not g['static_issues'] for g in groups.values()),max_workers=plan['max_workers'],plan_sha256=fingerprint(plan))


def verify():
    plan=read(RUN/'Plan.json')
    if fingerprint(plan)!=read(RUN/'Plan_Receipt.json')['sha256']:raise ValueError('PLAN_IDENTITY')
    for rel,digest in plan['scripts'].items():
        if sha(REPO/rel)!=digest:raise ValueError('ADAPTER_OR_DRIVER_DRIFT:'+rel)
    for rel,digest in plan['inputs'].items():
        if sha(RUN/rel)!=digest:raise ValueError('FROZEN_INPUT_DRIFT:'+rel)
    preservation();return plan


def budget(plan):
    limit=plan['max_workers']
    return PersistentBudget(RUN/'execution/budget.jsonl',run_id=RUN.name,protocol_hash=fingerprint(plan),
        max_calls=0,max_tokens=0,max_tools=limit,max_cost_microusd=0,token_rate_microusd_per_million=0,
        tool_cost_upper_microusd=0,max_tool_milliseconds=limit*15000,tool_milliseconds_upper=15000,wall_seconds=plan['wall_seconds'])


def parameter_check(case,candidate,identity,validator,group_id,index,folder):
    path=folder/f'parameter_{index}.json'
    if path.exists():
        value=read(path)
        if value['case']!=case:raise ValueError('PARAMETER_REPLAY_DRIFT')
        return value
    contract=candidate['operations'][candidate['entry_point']]
    try:validate_json_value(case['arguments'],contract['input_schema'])
    except ValueError as exc:
        value=dict(case=case,status='CONTRACT_REJECTED',executed=False,
            passed=case.get('expect_contract_rejection') is True,reason=str(exc))
    else:
        args=[case['arguments'][n] for n in identity['parameter_names']]
        code='from flowevo_skills import learned_op\nimport json\nprint(json.dumps({"value": learned_op(*'+repr(args)+')}))\n'
        raw=validator.execute(code,validator.bundle(candidate,identity),group_id,f'parameter_{index}')
        actual=None;parsed=False
        if raw['passed']:
            try:
                obj=adapter.strict_json(raw['stdout']);assert set(obj)=={'value'}
                actual=obj['value'];parsed=True
            except (ValueError,TypeError,AssertionError):pass
        returned=[e for e in raw['skill_events'] if e['event']=='returned' and e['sha256']==identity['source_sha256']]
        if case.get('expect_error'):
            passed=not raw['passed'] and not raw['timeout'] and case['expect_error'] in raw['stderr']
            status='EXPECTED_EXECUTION_EXCEPTION' if passed else 'UNEXPECTED_EXECUTION_RESULT'
        elif raw['timeout']:passed=False;status='EXECUTION_TIMEOUT'
        elif not raw['passed']:passed=False;status='EXECUTION_EXCEPTION'
        else:
            passed=parsed and len(returned)==1 and fingerprint(actual)==fingerprint(case.get('expected'))
            status='VERIFIED_PASS' if passed else 'RESULT_WRONG' if parsed else 'OUTPUT_UNVERIFIABLE'
        value=dict(case=case,status=status,executed=True,passed=bool(passed),actual=actual,execution=raw)
    immutable(path,value);return value


def compile_draft(group,candidate,event,source,checks,validator,folder):
    entry=candidate['entry_point'];identity=group['identity']
    feedback=VerifierFeedback(benchmark='math',task_id=event['problem_id'],passed=True,
        summary='Postlock archived-code validation passed; public status only. See this run source and parameter receipts.')
    trace=ExecutionTrace(trace_id=RUN.name+'_'+group['group_id'],task_id=event['problem_id'],family='math',benchmark='math',
        query=candidate['operations'][entry]['purpose'],success=True,code_history=[candidate['code']],
        attempts=[AttemptRecord(attempt_index=0,stage='archived_contract_normalization',candidate_code=candidate['code'],verifier_feedback=feedback)],
        verifier_feedback=[feedback],executable_dependencies={},validated_entry_point=entry,
        independent_source_ids=[event['source_lineage_id']],operation_contracts=candidate['operations'],
        episode_provenance='archived_teacher_candidate_normalized_no_new_model',task_pattern='normalized_'+identity['contract_sha256'][:12])
    immutable(folder/'Compiler_Public_Trace.json',trace.model_dump(mode='json'))
    store=PrimitiveStore(str(RUN/'draft_library/primitives.json'),str(RUN/'draft_library/modules'))
    cards=compile_verified_operations(trace,store,max_operations=1)
    if len(cards)!=1:return dict(status='COMPILER_REJECTED',passed=False)
    card=cards[0]
    if card['source_sha256']!=identity['source_sha256']:raise ValueError('COMPILED_SOURCE_CHANGED')
    stored=store.get(card['primitive_id']);stored.status='draft';stored.provenance='archived_contract_normalization'
    stored.artifact_manifest=dict(normalization_run=RUN.name,response_ids=group['response_ids'],
        source_sha256=identity['source_sha256'],contract_sha256=identity['contract_sha256'],no_new_model=True,
        validation_group=group['group_id'],source_receipt=str(folder/'source.json'),parameter_receipts=str(folder),
        scope='Restricted to documented source and tested parameter cases; no future transfer evidence or permission.')
    store.upsert(stored);card=stored.model_dump(mode='json')
    permission=dict(version='draft-permission-v1',scope='training_support',run_id=RUN.name,
        task_ids=[event['problem_id']],max_calls=1,allowed={card['primitive_id']:dict(source_sha256=card['source_sha256'],
            contract_sha256=identity['contract_sha256'],dependency_sha256=fingerprint(card['executable_dependencies']),entry_point=entry)})
    bundle=bundle_from_cards([card],development_permission=permission,run_id=RUN.name,task_id=event['problem_id'])
    name=next(iter(bundle['entries']));case=next(c['case'] for c in checks if c['executed'] and c['passed'] and 'expected' in c['case'])
    args=[case['arguments'][n] for n in identity['parameter_names']]
    code='from flowevo_skills import '+name+'\nimport json\nprint(json.dumps({"value": '+name+'(*'+repr(args)+')}))\n'
    raw=validator.execute(code,bundle,group['group_id'],'compiled_entry')
    try:passed=raw['passed'] and adapter.strict_json(raw['stdout'])=={'value':case['expected']}
    except ValueError:passed=False
    if not passed:
        stored.validation_status='compiled_probe_failed';store.upsert(stored)
        return dict(status='COMPILED_PROBE_FAILED',passed=False,execution=raw)
    immutable(folder/'Draft_Permission.json',permission)
    return dict(status='RESTRICTED_DRAFT_VERIFIED',passed=True,card=card,compiled_probe=raw,
        tested_parameters=[c['case'] for c in checks],future_permission=False)


def run():
    plan=verify();(RUN/'execution').mkdir(exist_ok=True)
    with (RUN/'execution/run.lock').open('a') as guard:
        fcntl.flock(guard,fcntl.LOCK_EX|fcntl.LOCK_NB)
        account=budget(plan)
        if account.blocking_requests():raise RuntimeError('UNKNOWN_EXECUTION_NO_REISSUE')
        sandbox=IsolatedCodeSandbox(image=plan['worker']['image'],budget=account,root=RUN/'execution',timeout_seconds=5)
        def private_reference(tid):
            # MathSourceValidator persists the original adapter's submission first.
            value=read(OLD/'private/Train_Scoring.json')[tid]['gold_answer']
            return value
        validator=MathSourceValidator(sandbox=sandbox,private_reference=private_reference,root=RUN/'validation')
        for group in read(RUN/'Validation_Groups.json'):
            folder=RUN/'validation'/group['group_id'];result_path=folder/'Result.json'
            if result_path.exists():continue
            candidate=read(group['candidate_path']);event=read(group['source_event_path'])
            result=dict(group_id=group['group_id'],response_ids=group['response_ids'],source_task_id=group['source_task_id'],
                entry_point=candidate['entry_point'],original_source_sha256=adapter.source_sha(candidate['code']),
                static_issues=group['static_issues'],normalization_only=True,new_models=0)
            if group['static_issues']:
                result.update(status='STATIC_OR_CONTRACT_REJECTED',source_status='NOT_EXECUTED',parameter_status='NOT_EXECUTED')
                immutable(result_path,result);continue
            identity=group['identity'];ref=read(group['reference_plan'])
            source=validator.source(event,candidate,identity,group['group_id'],folder)
            result['source']=source
            if source['execution']['timeout']:source_status='EXECUTION_TIMEOUT'
            elif not source['execution']['passed']:source_status='EXECUTION_EXCEPTION'
            elif ref.get('status')!='INDEPENDENT_REFERENCE_READY':source_status='TRUSTED_REFERENCE_UNAVAILABLE'
            elif not ref['source_reference']['determinate']:source_status='SOURCE_MATERIAL_INSUFFICIENT'
            elif not source['source_argument_mapping_verified']:source_status='SOURCE_MAPPING_NOT_VERIFIED'
            elif source['source_answer']!=ref['source_reference']['expected_answer']:
                source_status='SOURCE_RESULT_WRONG'
            elif source['math_verdict']!='PASS':source_status='SCORING_REFERENCE_CONFLICT'
            elif not ref['source_reference'].get('source_arguments_match_public_problem',True):source_status='SOURCE_ARGUMENT_SEMANTICS_MISMATCH'
            else:source_status='VERIFIED_PASS'
            result['source_status']=source_status;result['source_reference']=ref.get('source_reference')
            ablation=None
            if source_status=='VERIFIED_PASS':
                ablation=validator.source(event,candidate,identity,group['group_id'],folder,ablate=True)
                result['return_use_verified']=ablation['math_verdict']!='PASS'
            checks=[]
            if ref['status']=='INDEPENDENT_REFERENCE_READY':
                if len(ref['checks'])>plan['max_parameter_checks_per_group']:raise ValueError('PARAMETER_BUDGET')
                for i,case in enumerate(ref['checks']):checks.append(parameter_check(case,candidate,identity,validator,group['group_id'],i,folder))
                result.update(parameter_status='VERIFIED_PASS' if all(c['passed'] for c in checks) else 'PARAMETER_CHECK_FAILED',parameter_checks=checks)
            else:result['parameter_status']='TRUSTED_REFERENCE_UNAVAILABLE'
            if source_status=='VERIFIED_PASS' and result.get('return_use_verified') and result['parameter_status']=='VERIFIED_PASS':
                result['draft']=compile_draft(group,candidate,event,source,checks,validator,folder)
                result['status']=result['draft']['status']
            else:result['status']='VALIDATED_WITH_BLOCKERS_NO_DRAFT'
            immutable(result_path,result)
        verify()
        immutable(RUN/'Completion.json',dict(status='OFFLINE_VALIDATION_COMPLETE',models=0,budget=account.snapshot(),
            future_tasks_run=0,old_result_unchanged=True))
    return report()


def report():
    plan=verify();OUT.mkdir(parents=True,exist_ok=True)
    manifest=read(RUN/'Transformation_Manifest.json');groups=read(RUN/'Validation_Groups.json')
    results=[read(RUN/'validation'/g['group_id']/'Result.json') for g in groups]
    drafts=[r['draft']['card'] for r in results if r.get('draft',{}).get('passed')]
    result=dict(status='OFFLINE_VALIDATION_COMPLETE',run_id=RUN.name,parent_run=OLD.name,
        plan_sha256=fingerprint(plan),converter_version=adapter.VERSION,converter_sha256=plan['scripts'][SCRIPTS[0]],
        deliveries_inspected=len(manifest),complete_deliveries=sum(r.get('complete_delivery',False) for r in manifest),
        normalized=sum(r['status']=='NORMALIZED' for r in manifest),rejected=sum(r['status']!='NORMALIZED' for r in manifest),
        unique_candidate_groups=len(groups),executed_groups=sum('source' in r for r in results),
        source_verified_groups=sum(r.get('source_status')=='VERIFIED_PASS' for r in results),
        parameter_verified_groups=sum(r.get('parameter_status')=='VERIFIED_PASS' for r in results),
        restricted_drafts=len(drafts),source_bytes_preserved=all(r.get('original_source_sha256')==r.get('normalized_source_sha256') for r in manifest if r['status']=='NORMALIZED'),
        real_model_requests=0,future_tasks_run=0,old_result='NO_EVALUABLE_ACQUIRED_TREATMENT',
        preservation=preservation(),budget=budget(plan).snapshot(),transformations=manifest,validation_results=results,
        drafts=drafts,interpretation='Contract wrapping does not establish correctness; parameter-only success does not establish the source recovery or future transfer.')
    immutable(RUN/'Draft_Manifest.json',dict(cards=drafts,scope='restricted draft; no future evaluation permission',model_calls=0))
    write_json(OUT/'Contract_Normalization_Result.json',result)
    return {k:v for k,v in result.items() if k not in {'transformations','validation_results','drafts'}}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['prepare','verify','run','report']);args=parser.parse_args()
    value=prepare() if args.command=='prepare' else dict(status='VERIFIED',sha256=fingerprint(verify())) if args.command=='verify' else run() if args.command=='run' else report()
    print(canonical(value))
