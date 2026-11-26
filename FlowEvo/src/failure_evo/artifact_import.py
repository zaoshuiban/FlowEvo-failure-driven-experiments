"""Small identity and public-projection helpers for archived operation imports."""
import ast
import json
from pathlib import Path
from failure_evo.contracts import fingerprint
from failure_evo.skill_runtime import check_source, sha, validate_bundle

ORIGINS = {'baseline', 'native_recovery', 'historical_failure_learning',
           'task_only', 'human', 'unknown'}
CONTRACT_FIELDS = {'purpose', 'parameters', 'preconditions', 'output', 'side_effects', 'failure'}

def validate_contract(contract, *, typed=True):
    if not isinstance(contract, dict) or not CONTRACT_FIELDS <= set(contract):
        raise ValueError('OPERATION_CONTRACT_REQUIRED')
    if set(contract) - CONTRACT_FIELDS - {'input_schema', 'length_relations'}:
        raise ValueError('NONPUBLIC_CONTRACT_FIELD')
    if typed and (not isinstance(contract.get('input_schema'), dict)
                  or contract['input_schema'].get('type') != 'object'):
        raise ValueError('TYPED_ARGUMENT_CONTRACT_REQUIRED')
    if len(json.dumps(contract).encode()) > 12000:raise ValueError('CONTRACT_SIZE')

def freeze_baseline(definition, skills, *, stage, increments):
    body = dict(version='baseline-manifest-v1', definition=definition, stage=stage,
                skills=skills, increments=increments)
    digest = fingerprint(body)
    return dict(body, snapshot_sha256=digest, snapshot_id='baseline:'+digest[:24])

def validate_baseline(baseline):
    body = {k:v for k,v in baseline.items() if k not in {'snapshot_id', 'snapshot_sha256'}}
    digest = fingerprint(body)
    if baseline.get('snapshot_sha256') != digest or baseline.get('snapshot_id') != 'baseline:'+digest[:24]:
        raise ValueError('BASELINE_SNAPSHOT_DRIFT')
    for skill in baseline['skills']:
        if not {'artifact_id', 'source_sha256', 'dependency_sha256', 'entry_point',
                'contract_sha256', 'status', 'callable', 'permissions'} <= set(skill):
            raise ValueError('BASELINE_SKILL_IDENTITY_INCOMPLETE')

def validate_artifact(manifest, baseline):
    validate_baseline(baseline)
    required = {'artifact_id','artifact_origin','original_source_run','original_generation_receipt',
                'source_evidence_ids','source_sha256','dependency_sha256','entry_point',
                'contract_sha256','baseline_snapshot_id','baseline_membership','imported_at',
                'source_path','dependencies','operation_contract','source_lineage_ids'}
    if not required <= set(manifest):raise ValueError('ARTIFACT_IDENTITY_INCOMPLETE')
    if manifest['artifact_origin'] not in ORIGINS:raise ValueError('UNKNOWN_ARTIFACT_ORIGIN')
    if manifest['baseline_snapshot_id'] != baseline['snapshot_id']:raise ValueError('BASELINE_MISMATCH')
    identity = ('artifact_id', 'source_sha256', 'dependency_sha256', 'entry_point', 'contract_sha256')
    member = any(all(s.get(k) == manifest[k] for k in identity) and s['callable'] for s in baseline['skills'])
    if manifest['baseline_membership'] != ('baseline' if member else 'increment'):
        raise ValueError('BASELINE_MEMBERSHIP_NOT_SUPPORTED')
    if not member and manifest['artifact_id'] not in baseline['increments']:
        raise ValueError('UNFROZEN_INCREMENT')
    code = Path(manifest['source_path']).read_text()
    if sha(code) != manifest['source_sha256']:raise ValueError('ARTIFACT_SOURCE_DRIFT')
    if fingerprint(manifest['dependencies']) != manifest['dependency_sha256']:raise ValueError('ARTIFACT_DEPENDENCY_DRIFT')
    validate_bundle(manifest['dependencies']);check_source(code)
    for module in manifest['dependencies'].get('modules', {}).values():check_source(module['source'])
    contract = manifest['operation_contract'];validate_contract(contract)
    if fingerprint(contract) != manifest['contract_sha256']:raise ValueError('ARTIFACT_CONTRACT_DRIFT')
    if not any(isinstance(n, ast.FunctionDef) and n.name == manifest['entry_point'] for n in ast.parse(code).body):
        raise ValueError('ARTIFACT_ENTRY_MISSING')
    original = manifest['original_generation_receipt']
    if not isinstance(original, dict) or not {'path', 'sha256', 'model'} <= set(original):
        raise ValueError('ORIGINAL_RECEIPT_REQUIRED')
    if sha(Path(original['path']).read_text()) != original['sha256']:raise ValueError('ORIGINAL_RECEIPT_DRIFT')
    if manifest['artifact_origin']=='historical_failure_learning' and original.get('format')=='hard140-fc-json-v1':
        _validate_fc_receipt(manifest,original)
    elif manifest['artifact_origin']=='historical_failure_learning':
        records=[json.loads(line) for line in Path(original['path']).read_text().splitlines() if line.strip()]
        artifacts=[r.get('payload',{}).get('artifact',{}) for r in records]
        matches=[a for a in artifacts if a.get('code_sha256')==manifest['source_sha256']
                 and sha(a.get('response',{}).get('code',''))==manifest['source_sha256']
                 and a.get('gold_exposed') is False and a.get('response',{}).get('gold_exposed') is False
                 and a.get('model')==original['model']
                 and a.get('source_event_ids')==manifest['source_evidence_ids']]
        if len(matches)!=1:raise ValueError('HISTORICAL_GENERATION_IDENTITY_NOT_PROVEN')
    if not manifest['source_evidence_ids']:raise ValueError('SOURCE_EVIDENCE_REQUIRED')
    return code

def _validate_fc_receipt(manifest,original):
    """Bind an archived FC compiler chain, without importing private replay code."""
    files={}
    for key,ref in original['chain'].items():
        raw=Path(ref['path']).read_text()
        if sha(raw)!=ref['sha256']:raise ValueError('ORIGINAL_CHAIN_DRIFT')
        files[key]=[json.loads(l) for l in raw.splitlines() if l.strip()] if key in {'compiler','provider'} else json.loads(raw)
    response=json.loads(Path(original['path']).read_text())
    if (response['origin']!='DEEPSEEK' or response['model']!=original['model'] or
        sha(response['code'])!=manifest['source_sha256'] or
        json.loads(response['raw_response']['choices'][0]['message']['content'])['code']!=response['code']):
        raise ValueError('ORIGINAL_MODEL_CODE_NOT_BOUND')
    analysis=files['analysis_input'];code=files['code_input']
    if set(analysis)!={'source_tasks','failure_evidence'} or set(code)!={'source_tasks','analysis'}:
        raise ValueError('NONPUBLIC_FC_INPUT')
    if analysis['source_tasks']!=code['source_tasks'] or any(set(t)!={'task_id','problem'} for t in code['source_tasks']):
        raise ValueError('FC_SOURCE_TASK_DRIFT')
    if set(analysis['failure_evidence'])-{'task_id','correct','attempt_index','wrong_answer','output','finish_reason','locked_sha256','evidence_id'}:
        raise ValueError('NONPUBLIC_FAILURE_INPUT')
    if analysis['failure_evidence']['correct'] is not False or [analysis['failure_evidence']['evidence_id']]!=manifest['source_evidence_ids']:
        raise ValueError('FC_FAILURE_NOT_BOUND')
    if json.loads(files['analysis_response']['code'])!=code['analysis']:raise ValueError('FC_ANALYSIS_DRIFT')
    rows=files['compiler']
    for stage,public in [('analysis',analysis),('code',code)]:
        matches=[r['payload'] for r in rows if r['kind']=='GENERATION_REQUESTED' and r['payload'].get('stage')==stage]
        if len(matches)!=1 or matches[0]['arm']!='FC' or matches[0]['public_input']!=public:
            raise ValueError('FC_COMPILER_REQUEST_NOT_BOUND')
    matches=[r['payload'] for r in rows if r['kind']=='GENERATION_COMPLETED' and r['payload'].get('content_sha256')==manifest['source_sha256']]
    if len(matches)!=1 or matches[0]['content']!=response['code'] or matches[0]['model']!=response['model']:
        raise ValueError('FC_COMPILER_RESULT_NOT_BOUND')
    sends=[r['payload'] for r in files['provider'] if r['kind']=='SEND_STARTED' and r['payload']['wire_sha256']==response['wire_sha256']]
    if len(sends)!=1 or sends[0]['origin']!='DEEPSEEK':raise ValueError('FC_WIRE_NOT_BOUND')
    raws=[r['payload']['response'] for r in files['provider'] if r['kind']=='RAW_RESPONSE' and r['payload']['key']==sends[0]['key']]
    if len(raws)!=1 or raws[0]!=response['raw_response']:raise ValueError('FC_RESPONSE_NOT_BOUND')

def validation_projection(receipt, manifest):
    """Read a host receipt, return only identity/status/reference to the compiler.

    Private executed_code, failing assertions, expected values and feedback are
    deliberately not copied, even if present in the input receipt.
    """
    identity = ('source_sha256', 'dependency_sha256', 'entry_point', 'contract_sha256')
    if any(receipt.get(k) != manifest[k] for k in identity):raise ValueError('VALIDATION_IDENTITY_MISMATCH')
    if receipt.get('kind') != 'frozen-entry-validation-v1' or receipt.get('passed') is not True:
        raise ValueError('ACTUAL_ENTRY_VALIDATION_REQUIRED')
    ref = receipt.get('receipt_ref', {})
    raw = Path(ref['path']).read_text()
    if sha(raw) != ref.get('sha256'):raise ValueError('VALIDATION_RECEIPT_DRIFT')
    stored = json.loads(raw)
    if any(stored.get(k) != receipt[k] for k in (*identity, 'kind', 'passed')):
        raise ValueError('VALIDATION_RECEIPT_NOT_BOUND')
    if stored.get('origin') != 'LOCAL_DOCKER' or not stored.get('worker_manifest') or not stored.get('checks'):
        raise ValueError('REAL_WORKER_VALIDATION_REQUIRED')
    if not all(c.get('passed') is True and c.get('result', {}).get('status') == 'OK' for c in stored['checks']):
        raise ValueError('ENTRY_VALIDATION_FAILED')
    return dict(kind=receipt['kind'], passed=True, receipt_ref=ref,
                **{k:receipt[k] for k in identity})

def compile_verified_operations(trace, store, *, manifest=None, max_operations=None):
    """Shared final step; caller must establish a bound validation first."""
    from compiler.primitive_compiler import PrimitiveCompiler
    candidates = PrimitiveCompiler().compile_success_primitives(trace)
    valid = []
    for candidate in candidates:
        try:validate_contract(candidate.card.operation_contracts.get(candidate.card.helper_name, {}), typed=False)
        except ValueError:continue
        valid.append(candidate)
    if max_operations is not None:valid = valid[:max_operations]
    cards = []
    for candidate in valid:
        if manifest:
            candidate.card.artifact_manifest = manifest
            candidate.card.provenance = 'historical_artifact_import'
        cards.append(store.observe_candidate(candidate.card, candidate.code).model_dump(mode='json'))
    return cards
