"""Opt-in profile return-type diagnostics; archived v3/v4 verdicts stay intact.

Never decode a string profile into an object or change candidate artifacts.
All numeric, preservation and counterfactual references remain unchanged.
"""
import types
from pathlib import Path
import spreadsheet_w2_fixtures as fixtures
import spreadsheet_w2_validation_v3 as previous
from failure_evo.workflow_delivery_v4 import parse_delivery

VERSION = 'binding-profile-type-oracle-v1'
PROFILE_STRUCTURE = {
    'type': 'object, not JSON text',
    'required': {'sheets': 'array of objects'},
    'sheet_fields': {
        'name': 'string: actual sheet name',
        'occupied_bounds': 'string A1 range or null for an empty sheet',
        'header_map': 'object mapping header text to arrays of column letters',
        'mixed_type_columns': 'array of column-letter strings',
        'duplicate_headers': 'array of header strings',
    },
    'optional_fields': 'Additional descriptive fields are allowed; do not omit required observations.',
    'capacity': 'canonical JSON of the profile object <=2048 UTF-8 bytes',
    'no_implicit_decoding': True,
}


def safe_original_oracle(spec, fixture, output, guard):
    needs_profile = spec.get('profile_reference') or spec.get('oracle', {}).get('profile_sheets')
    artifact = Path(output) / 'Candidate_Result.json'
    if needs_profile and artifact.exists():
        record = fixtures.read(artifact)
        result = record.get('result')
        if isinstance(result, dict):
            profile = result.get('profile')
            error = None
            if not isinstance(profile, dict):
                error = ('PROFILE_TYPE_MISMATCH', '/result/profile', 'must be a JSON object; do not JSON-encode it', profile)
            elif not isinstance(profile.get('sheets'), list):
                error = ('PROFILE_SHEETS_TYPE', '/result/profile/sheets', 'must be an array of sheet objects', profile.get('sheets'))
            else:
                for i, sheet in enumerate(profile['sheets']):
                    if not isinstance(sheet, dict):
                        error = ('PROFILE_SHEET_TYPE', f'/result/profile/sheets/{i}', 'must be an object', sheet)
                        break
            if error:
                code, path, rule, value = error
                return {'passed': False, 'status': 'FAIL', 'errors': [{
                    'error_code': code, 'expected_path': path, 'actual_path_found': path,
                    'expected_rule': rule, 'actual_type': type(value).__name__,
                    'actual_value': value, 'execution_status': 'EXECUTED',
                }], 'candidate_result': result, 'oracle_version': VERSION}
    return fixtures.oracle(spec, fixture, output, guard)


_proxy = types.SimpleNamespace(**vars(fixtures))
_proxy.oracle = safe_original_oracle
_env = dict(previous.amended_oracle.__globals__, old=_proxy)
_amended = types.FunctionType(previous.amended_oracle.__code__, _env)


def oracle(spec, fixture, output, guard):
    # Fail at the exact type boundary; do not invent dependent field failures.
    first = safe_original_oracle(spec, fixture, output, guard)
    if first.get('oracle_version') == VERSION:
        return first
    return _amended(spec, fixture, output, guard)


def validate_candidate(candidate_file, fixture_root, out, pool, dispatch):
    text = Path(candidate_file).read_text()
    parse_delivery(text, fixtures.read(candidate_file)['skill_id'])
    env = dict(fixtures.validate_candidate.__globals__, oracle=oracle)
    fn = types.FunctionType(fixtures.validate_candidate.__code__, env)
    return fn(candidate_file, fixture_root, out, pool, dispatch)
