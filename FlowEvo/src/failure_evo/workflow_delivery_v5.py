"""Opt-in formula interface v5; v4 and historical candidates remain untouched.

L2 remains an array of strings. One explicitly delimited JSON document is a
machine-readable invocation manual, not a new callable or a prose-match judge.
Its example is executed by spreadsheet_w2_validation_v5 after static checks.
"""
import copy
from pathlib import PurePosixPath
from . import workflow_delivery_v4 as old
from .spreadsheet_domain import canonical

VERSION = 'workflow-call-example-validation-v5'
FORMULA = 'formula_recalc_public_checks'
PREFIX = 'CALL_INTERFACE_V5_JSON:'
KINDS = ['equals', 'blank_allowed', 'nonblank', 'bounds']
PATH_ROLES = {'workbook_path': {'suffix': '.xlsx', 'access': 'read_only'},
              'baseline_path': {'suffix': '.xlsx', 'access': 'read_only', 'optional': True},
              'output_path': {'suffix': '.xlsx', 'access': 'write_copy', 'distinct_from_input': True},
              'diagnostic_output_path': {'suffix': '.json', 'location': 'stdout_redirection', 'request_argument': False}}
HANDOFF = {'consecutive_decline_limit': 2, 'scope': 'episode_skill',
           'action': 'stop_skill_and_finish_with_native_python', 'extra_requests': 0,
           'reset_on': 'non_DECLINE_skill_result'}
DeliveryError = old.DeliveryError
error_feedback = old.error_feedback
return_faults = old.return_faults
finding = old.finding


def interface():
    return {'version': 5, 'assertion_kinds': list(KINDS), 'path_roles': dict(PATH_ROLES),
            'datetime_encoding': {'datetime': 'isoformat', 'date': 'isoformat', 'time': 'isoformat', 'null_substitution': False},
            'decline_handoff': copy.deepcopy(HANDOFF),
            'example': {'fixture': 'normal_scalar_formula/base',
                        'request': {'operation': 'verify_formulas',
                            'workbook_path': '/workspace/input.xlsx',
                            'output_path': '/workspace/checked.xlsx',
                            'targets': [{'sheet': 'Data', 'range': 'D2'}],
                            'assertions': [{'sheet': 'Data', 'cell': 'D2', 'kind': 'equals',
                                'expected': 11, 'public_basis': 'Public fixture A2=4, A3=7; D2=SUM(A2:A3).'}],
                            'preserve_regions': [{'sheet': 'Data', 'range': 'F2'}],
                            'formula_required': True,
                            'remaining_requirements': ['The Actor still verifies and submits the whole task.']},
                        'diagnostic_output_path': '/workspace/check_diagnostics.json'}}


def extract_interface(value):
    """Exact structural marker, strict JSON including duplicate-key rejection."""
    l2=value.get('l2_workflow')
    if not isinstance(l2,list):
        raise DeliveryError('L2_CALL_INTERFACE_TYPE',errors=[finding('L2_CALL_INTERFACE_TYPE',
            '/l2_workflow','array of step strings containing one structured invocation document',l2)])
    found = [(i, s) for i, s in enumerate(l2)
             if isinstance(s, str) and s.startswith(PREFIX)]
    if len(found) != 1:
        raise DeliveryError('L2_CALL_INTERFACE_COUNT', errors=[finding('L2_CALL_INTERFACE_COUNT',
            '/l2_workflow', 'exactly one '+PREFIX+' followed by a strict JSON object', len(found))])
    i, text = found[0]
    try:
        return i, old.strict_object(text[len(PREFIX):])
    except DeliveryError as e:
        raise DeliveryError('L2_CALL_INTERFACE_JSON', errors=[finding('L2_CALL_INTERFACE_JSON',
            '/l2_workflow/'+str(i), 'one complete strict JSON object after marker', str(e))]) from e


def audit_delivery(content, expected_skill):
    value, audit = old.audit_delivery(content, expected_skill)
    audit['version'] = VERSION
    if expected_skill != FORMULA:
        audit['errors'].append(finding('V5_FORMULA_ONLY','/skill_id',FORMULA,expected_skill))
        return value, audit
    try:
        i, obj = extract_interface(value)
    except DeliveryError as e:
        audit['errors'].extend(error_feedback(e).get('errors', []))
        return value, audit
    base = '/l2_workflow/'+str(i)+'/CALL_INTERFACE_V5_JSON'
    def err(path, rule, got):
        audit['errors'].append(finding('L2_CALL_INTERFACE', base+path, rule, got, base+path))
    template = interface()
    def keys(obj, required, path):
        if not isinstance(obj, dict): err(path, 'object', obj); return False
        for k in sorted(set(required)-set(obj)): err(path+'/'+k, 'required at exact path', None)
        for k in sorted(set(obj)-set(required)): err(path+'/'+k, 'no unexpected field', obj[k])
        return True
    keys(obj, template, '')
    for key in ('version', 'assertion_kinds', 'path_roles', 'datetime_encoding', 'decline_handoff'):
        if obj.get(key) != template[key]: err('/'+key, 'must equal '+canonical(template[key]), obj.get(key))
    example = obj.get('example')
    if keys(example, template['example'], '/example'):
        if example.get('fixture') != template['example']['fixture']:
            err('/example/fixture', 'existing public normal_scalar_formula/base', example.get('fixture'))
        req = example.get('request')
        if keys(req, template['example']['request'], '/example/request'):
            # This is a fixed public interface exercise, not a benchmark answer.
            # Text explanations are not compared verbatim.
            for k in ('operation','workbook_path','output_path','targets','preserve_regions','formula_required'):
                if req.get(k) != template['example']['request'][k]: err('/example/request/'+k,
                    'fixed public example value '+canonical(template['example']['request'][k]), req.get(k))
            assertions=req.get('assertions')
            if not isinstance(assertions,list) or len(assertions)!=1:
                err('/example/request/assertions','one complete public equals assertion',assertions)
            else:
                a=assertions[0];path='/example/request/assertions/0'
                if keys(a, template['example']['request']['assertions'][0],path):
                    for k in ('sheet','cell','kind','expected'):
                        if a.get(k)!=template['example']['request']['assertions'][0][k]:
                            err(path+'/'+k,'public fixed example value',a.get(k))
                    if not isinstance(a.get('public_basis'),str) or not a['public_basis'].strip():err(path+'/public_basis','nonempty public basis',a.get('public_basis'))
            remaining=req.get('remaining_requirements')
            if not isinstance(remaining,list) or not remaining or not all(isinstance(s,str) and s.strip() for s in remaining):
                err('/example/request/remaining_requirements','nonempty list of task handoff strings',remaining)
        d=example.get('diagnostic_output_path');p=PurePosixPath(d) if isinstance(d,str) else None
        if p is None or p.parent!=PurePosixPath('/workspace') or p.suffix!='.json':
            err('/example/diagnostic_output_path','/workspace/<filename>.json, separate from request.output_path',d)
    return value,audit


def parse_delivery(content,expected_skill):
    value,audit=audit_delivery(content,expected_skill)
    if audit['errors']:raise DeliveryError('STATIC_VALIDATION_FAILED',**audit)
    old.parse_delivery(content,expected_skill)
    return value


def skeleton(skill):
    value=old.skeleton(skill)
    value['l2_workflow'] += [PREFIX+canonical(interface()),
        'Write the example.request JSON to /workspace/call.json. Run python /skills/invoke.py '
        +FORMULA+' /workspace/call.json > /workspace/check_diagnostics.json. The workbook is checked.xlsx; '
        'the JSON file is diagnostic stdout, never request.output_path. Adapt only to actual public task inputs.',
        'After two consecutive DECLINE results from this skill without alignment, stop using the skill in this '
        'episode and finish via native Python, within the original remaining budget. Changing arguments does '
        'not reset this count. A skill result is not whole-task success.']
    return value


def closed_schema_instruction(skill):
    return (old.closed_schema_instruction(skill).split('\n',1)[0]+'\n'
        'V5: include exactly one CALL_INTERFACE_V5_JSON document in l2_workflow as shown. '
        'It is parsed AND executed through the production invoker on the public fixture. '
        'Supported assertion kinds are exactly equals, blank_allowed, nonblank, bounds. '
        'Unknown kind is a structural error even with semantic_guard=False: return ERROR or DECLINE, '
        'committed=False, and a nonempty issues list with {code:"UNSUPPORTED_ARGUMENT", path: '
        '"/assertions/<index>/kind", actual_value:<bad kind>, allowed_values:[all four legal kinds]}. '
        'All return fields, including nested diagnostics and cache_values, must serialize with ordinary '
        'json.dumps without a default encoder. Datetime/date/time values use ISO 8601 strings and keep their '
        'actual values, not null placeholders. Keep all original matrix/source requirements. '
        'The two-DECLINE handoff is an Actor instruction; do not claim the controller forces compliance.\n'
        +canonical(skeleton(skill)))
