"""New-run per-case oracle amendments. No historical records are rewritten."""
import copy
import types
from pathlib import Path
import spreadsheet_w2_fixtures as old
from failure_evo.workflow_delivery_v3 import return_faults, VERSION
from failure_evo.spreadsheet_domain import canonical


def amended_oracle(spec, fixture, output, guard):
    verdict = old.oracle(spec, fixture, output, guard)
    faults = return_faults(verdict.get('candidate_result', {}))
    extra = []
    result = verdict.get('candidate_result', {})
    if faults:
        extra.append('UNRESOLVED_RETURN_EXCEPTION')
    if spec['skill_id'] == old.BINDING and isinstance(result, dict):
        request = old.read(Path(fixture)/'Request.json')
        if request['operation'] == 'guarded_write':
            expected = spec.get('binding_observations', {})
            actual = result.get('binding_diagnostics')
            if not isinstance(actual, dict):
                extra.append('BINDING_DIAGNOSTICS_MISSING')
            else:
                for key, value in expected.items():
                    # Order is not semantically meaningful for observation lists.
                    got = actual.get(key)
                    if isinstance(value, list) and isinstance(got, list):
                        equal = sorted(map(canonical, value)) == sorted(map(canonical, got))
                    else:
                        equal = value == got
                    if not equal:
                        extra.append('BINDING_OBSERVATION_MISMATCH:' + key)
            if not (Path(output)/'checked.xlsx').is_file() or result.get('output_path') != '/workspace/checked.xlsx':
                extra.append('BINDING_DIAGNOSTIC_COPY_MISSING')
        if spec.get('profile_reference'):
            profile = result.get('profile', {})
            expected = spec['profile_reference']
            if not isinstance(profile, dict) or len(canonical(profile).encode()) > 2048:
                extra.append('PROFILE_SIZE_OR_TYPE')
            observed = {x.get('name'): x for x in profile.get('sheets', []) if isinstance(x, dict)} if isinstance(profile, dict) else {}
            if set(observed) != set(expected):
                extra.append('PROFILE_SHEETS')
            for sheet, values in expected.items():
                for key, value in values.items():
                    if observed.get(sheet, {}).get(key) != value:
                        extra.append('PROFILE_REFERENCE_MISMATCH:' + sheet + '/' + key)
    return {**verdict, 'original_oracle_passed': verdict['passed'],
            'passed': verdict['passed'] and not extra,
            'errors': verdict.get('errors', []) + extra,
            'return_exception_findings': faults, 'oracle_version': VERSION}


def validate_candidate(*args, **kwargs):
    env = dict(old.validate_candidate.__globals__)
    env['oracle'] = amended_oracle
    function = types.FunctionType(old.validate_candidate.__code__, env,
                                  old.validate_candidate.__name__, old.validate_candidate.__defaults__)
    return function(*args, **kwargs)


def binding_reference(fixture, request):
    """Public-fixture oracle only; never imported by Actor/Teacher candidate."""
    from collections import defaultdict
    from decimal import Decimal, InvalidOperation
    import openpyxl
    w = openpyxl.load_workbook(Path(fixture)/'input.xlsx')
    result = {'sheets': []}
    for sheet in w:
        nonempty = [c for row in sheet for c in row if c.value is not None]
        bounds = None if not nonempty else '{}{}:{}{}'.format(
            openpyxl.utils.get_column_letter(min(c.column for c in nonempty)), min(c.row for c in nonempty),
            openpyxl.utils.get_column_letter(max(c.column for c in nonempty)), max(c.row for c in nonempty))
        result['sheets'].append({'name': sheet.title, 'occupied_bounds': bounds})
    result.update(collisions=[], unmatched_rows=[], anchor=None, preserve_conflicts=[],
                  policy_status='NOT_APPLICABLE')
    anchor = request.get('anchor')
    if anchor:
        actual = w[anchor['sheet']][anchor['cell']].value
        result['anchor'] = {**anchor, 'actual': actual, 'matched': actual == anchor['expected']}
    if request['mode'] == 'key_join':
        policy = request.get('key_policy')
        result['policy_status'] = 'EXPLICIT' if policy is not None else 'MISSING'
        if policy is not None:
            def norm(v):
                if isinstance(v, str):
                    if policy['strip']: v = v.strip()
                    if policy['casefold']: v = v.casefold()
                if policy['numeric_equivalence']:
                    try: return ('number', Decimal(str(v)))
                    except InvalidOperation: pass
                return (type(v).__name__, v)
            maps = []
            for kind in ('source', 'target'):
                cfg = request[kind]; rows = defaultdict(list)
                for r in range(cfg['start_row'], cfg['end_row']+1):
                    rows[norm(w[cfg['sheet']][cfg['key_column']+str(r)].value)].append(r)
                maps.append(rows)
                for group in rows.values():
                    if len(group)>1: result['collisions'].append({'sheet':cfg['sheet'], 'rows':group})
            for key, rows in maps[1].items():
                if key not in maps[0]:
                    result['unmatched_rows'] += [{'sheet':request['target']['sheet'], 'row':r} for r in rows]
    for write in request.get('writes', []):
        for region in request.get('preserve_regions', []):
            if write['sheet'] == region['sheet'] and write['cell'] in openpyxl.worksheet.cell_range.CellRange(region['range']):
                result['preserve_conflicts'].append({'sheet':write['sheet'], 'cell':write['cell']})
    w.close()
    return result
