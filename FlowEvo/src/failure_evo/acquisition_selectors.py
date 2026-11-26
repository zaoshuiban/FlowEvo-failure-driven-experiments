"""Outcome-directed versus outcome-independent selection over one frozen pool."""
import hashlib
import json
from pathlib import Path

ENGINEERING = {'generation_error', 'DNS', 'NOT_SENT', 'SEND_UNKNOWN', 'evaluator_error'}

def revoked_evidence(record, ledger=None):
    """Revoke a specific historical receipt, never an entire problem identity."""
    path = Path(ledger) if ledger else Path(__file__).resolve().parents[3] / 'reports/failure_acquisition_prepare_20261119/Evidence_Revocations.json'
    if not path.exists():
        return False
    for rev in json.loads(path.read_text())['records']:
        old = rev['original_evidence']
        if record.get('evidence_id') == rev['evidence_id']:
            return True
        hashes = {old.get('evidence_sha256'), rev.get('original_receipt_sha256')} - {None, ''}
        if any(record.get(k) in hashes for k in ('evidence_sha256','source_evidence_sha256','receipt_sha256')):
            return True
        if record.get('evidence_ref') == old.get('evidence_ref'):
            return True
    return False

def validate_training_evidence(record):
    """Validity is independent of outcome, baseline coverage and proposed action."""
    if (revoked_evidence(record) or record.get('data_role') not in {'train', 'development'}
            or record.get('private_material_exposed', False)
            or record.get('failure_type') in ENGINEERING):
        return False
    if record.get('domain')=='math':
        return bool(record.get('observation_kind')=='LOCKED_MATH_SUBMISSION_AND_HOST_SCORE'
            and record.get('execution_confirmed') is True
            and record.get('final_math_verdict') in {'PASS','FAIL'}
            and all(record.get(k) for k in ('locked_sha256','score_receipt_sha256','evidence_id','evidence_ref')))
    if 'evidence_qualification' in record:
        q=record['evidence_qualification']
        return bool(isinstance(q,dict) and q.get('evidence_valid') is True
            and q.get('compatibility') in {'COMPATIBLE','SCOPED_COMPATIBLE'}
            and q.get('input_contract_valid') is True and q.get('expected_result_trusted') is True
            and q.get('reproduced') is True
            and all(record.get(k) for k in ('final_source_sha256','dependency_bundle_sha256','scoring_suite_sha256','evidence_id')))
    return record.get('execution_confirmed') is True

def classify_learning_opportunity(record, baseline_manifest=None):
    if not validate_training_evidence(record):return 'EVIDENCE_INVALID_OR_INCOMPLETE'
    # Membership is established by a frozen snapshot, never by filesystem search.
    baseline = (baseline_manifest or {}).get('skills', [])
    if any(s.get('artifact_id') == record.get('artifact_id') and record.get('artifact_id')
           and s.get('source_sha256') == record.get('final_source_sha256')
           and s.get('callable') is True for s in baseline):return 'BASELINE_CAPABILITY'
    if record.get('artifact_origin') == 'historical_failure_learning':return 'HISTORICAL_LEARNED_ARTIFACT'
    if record.get('recovered_failure') is True or record.get('source_kind') == 'recovered_failure':return 'RECOVERED_FAILURE'
    if record.get('capability_status') == 'EXISTING_CAPABILITY_REUSE_GAP':return 'BASELINE_REUSE_CHECK'
    if record.get('capability_status') == 'NON_ALGORITHMIC_FAILURE':return 'ENGINEERING_ISSUE'
    if record.get('success') is False:
        return 'COVERAGE_UNKNOWN_FAILURE' if record.get('capability_status') == 'CAPABILITY_STATUS_UNKNOWN' else 'REAL_FAILURE'
    return 'VALID_SUCCESS'

def choose_learning_action(opportunity):
    return {'BASELINE_CAPABILITY':'reuse_baseline', 'HISTORICAL_LEARNED_ARTIFACT':'import_historical',
            'RECOVERED_FAILURE':'reuse_recovery', 'COVERAGE_UNKNOWN_FAILURE':'bounded_check',
            'BASELINE_REUSE_CHECK':'bounded_check', 'ENGINEERING_ISSUE':'diagnose_engineering',
            'REAL_FAILURE':'acquire_candidate', 'VALID_SUCCESS':'outcome_independent_candidate'}.get(opportunity, 'skip')

def eligible_failure(record):
    return validate_training_evidence(record) and (record.get('success') is False
        or record.get('recovered_failure') is True or record.get('source_kind') == 'recovered_failure')

def select(pool, mode, limit, seed):
    if mode not in {'G', 'G+F', 'G+U'}:
        raise ValueError('UNKNOWN_GROUP')
    ordered = sorted(pool, key=lambda r: hashlib.sha256((seed + r['problem_id']).encode()).hexdigest())
    allowed = [r for r in ordered if r['data_role'] == 'train' and r.get('formal_training_eligible',True)
               and validate_training_evidence(r)
               and (mode == 'G+U' or mode == 'G+F' and eligible_failure(r))]
    chosen = allowed[:limit] if mode != 'G' else []
    ids = {r['problem_id'] for r in chosen}
    return chosen, [dict(problem_id=r['problem_id'], selected=r['problem_id'] in ids,
                         reason='selected_by_' + mode if r['problem_id'] in ids else 'not_eligible_or_budget',
                         capability_family_id=r['capability_family_id']) for r in ordered]

def validate_roles(rows):
    for r in rows:
        if r.get('data_role') not in {'train','development','evaluation'} or not r.get('capability_family_id'):
            raise ValueError('MISSING_ROLE_OR_CAPABILITY')
        if r['data_role'] != 'development' and (r.get('formal_training_eligible') is False or any(str(r.get(k,'')).startswith('UNRESOLVED') for k in ['source_lineage_id','duplicate_group_id'])):
            raise ValueError('UNRESOLVED_FORMAL_LINEAGE')
        if r['data_role']=='evaluation' and r.get('exposure_status') not in {None,'unexposed'}:
            raise ValueError('EXPOSED_EVALUATION')
    # Mechanism families MAY cross roles; concrete identity / lineage may not.
    for key in ['problem_id', 'source_lineage_id', 'duplicate_group_id']:
        roles = {}
        for r in rows:
            if not r.get(key):raise ValueError('MISSING_IDENTITY:' + key)
            roles.setdefault(r[key], set()).add(r['data_role'])
        if any(len(v)>1 for v in roles.values()):raise ValueError('ROLE_LEAKAGE:' + key)
