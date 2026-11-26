"""Additive acquisition checks: execution, source binding and admission are separate.

No model calls, candidate execution or private scoring in this module. The old
frozen checker is deliberately unchanged.
"""
import ast
import copy
import json
import math
from failure_evo.artifact_import import validate_contract, CONTRACT_FIELDS
from failure_evo.contracts import fingerprint
from failure_evo.math_actor_tools import validate_json_value
from failure_evo.math_bounded_protocol import embedded_bytes
from failure_evo.skill_runtime import check_source, sha

VERSION = 'acquisition-feedback-checks-v1'
CHECKS = ('module_safety', 'entry_binding', 'contract', 'source_adapter',
          'source_arguments', 'usage_guide', 'actor_catalog')


def strict_parse(text):
    def pairs(items):
        out = {}
        for key, value in items:
            if key in out:
                raise ValueError('DUPLICATE_JSON_KEY:' + key)
            out[key] = value
        return out
    def constant(value):
        raise ValueError('NONFINITE_JSON_CONSTANT:' + value)
    return json.loads(text, object_pairs_hook=pairs, parse_constant=constant)


def parse_delivery(provider):
    """Never turn a parse rejection into an empty candidate for field checks."""
    report = dict(version=VERSION, provider_sha256=fingerprint(provider),
                  checks={k: dict(status='NOT_EVALUATED', reason='DELIVERY_NOT_PARSED') for k in CHECKS})
    text = ''
    try:
        if len(provider.get('choices', [])) != 1:
            raise ValueError('ONE_PROVIDER_CHOICE_REQUIRED')
        choice = provider['choices'][0]
        text = choice['message']['content']
        if not isinstance(text, str):
            raise ValueError('TEXT_CONTENT_REQUIRED')
        if choice.get('finish_reason') != 'stop':
            raise ValueError('INCOMPLETE_PROVIDER_DELIVERY:' + str(choice.get('finish_reason')))
        candidate = strict_parse(text)
        if not isinstance(candidate, dict):
            raise ValueError('CANDIDATE_OBJECT_REQUIRED')
    except (ValueError, KeyError, TypeError) as exc:
        error = dict(error_type=type(exc).__name__, message=str(exc))
        if isinstance(exc, json.JSONDecodeError):
            lo, hi = max(0, exc.pos - 180), min(len(text), exc.pos + 180)
            error.update(message=exc.msg, line=exc.lineno, column=exc.colno,
                         char_offset=exc.pos, context=text[lo:hi], context_start=lo)
        else:
            error.update(context=text[:360], context_start=0)
        report.update(parse=dict(status='REJECTED', **error),
                      diagnostic_execution_allowed=False, source_execution_allowed=False,
                      admission_status='NOT_EVALUATED', candidate=None)
        return report
    report['parse'] = dict(status='PASS', content_sha256=sha(text))
    return inspect_candidate(candidate, report)


def unique_function(code, name, *, parameterized):
    tree = ast.parse(code)
    if not isinstance(name, str) or not name.isidentifier():
        raise ValueError('EXPLICIT_ENTRY_REQUIRED')
    bindings = []
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.ClassDef, ast.AsyncFunctionDef)):
            if node.name == name:
                bindings.append(node)
        elif isinstance(node, (ast.Import, ast.ImportFrom)):
            if any(a.name == '*' or (a.asname or a.name.split('.')[0]) == name for a in node.names):
                bindings.append(node)
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            if any(n.id == name for t in targets for n in ast.walk(t) if isinstance(n, ast.Name)):
                bindings.append(node)
    if len(bindings) != 1 or not isinstance(bindings[0], ast.FunctionDef):
        raise ValueError('ENTRY_MISSING_OR_AMBIGUOUS')
    fn = bindings[0]
    if fn.decorator_list or fn.args.vararg or fn.args.kwarg or fn.args.kwonlyargs:
        raise ValueError('STATIC_POSITIONAL_ENTRY_REQUIRED')
    names = [a.arg for a in fn.args.posonlyargs + fn.args.args]
    if bool(names) != parameterized:
        raise ValueError('PARAMETERIZED_ENTRY_REQUIRED' if parameterized else 'ZERO_ARGUMENT_ADAPTER_REQUIRED')
    return names


def inspect_candidate(candidate, report=None):
    report = report or dict(version=VERSION, parse=dict(status='PASS'), checks={})
    candidate = copy.deepcopy(candidate)
    checks = report['checks']
    def check(name, fn):
        try:
            result = fn()
            checks[name] = dict(status='PASS')
            return result
        except (ValueError, SyntaxError, KeyError, TypeError, AttributeError) as exc:
            checks[name] = dict(status='REJECTED', error_type=type(exc).__name__, message=str(exc)[:1000])
            return None
    def safe(field, limit):
        value = candidate.get(field)
        if not isinstance(value, str) or not value or len(value.encode()) > limit:
            raise ValueError('SOURCE_SIZE_OR_MISSING')
        check_source(value)
    check('module_safety', lambda: safe('code', 16000))
    names = check('entry_binding', lambda: unique_function(candidate.get('code', ''),
                       candidate.get('entry_point'), parameterized=True))
    entry = candidate.get('entry_point')
    operations = candidate.get('operations')
    normalization = 'ALREADY_KEYED'
    if (isinstance(entry, str) and isinstance(operations, dict)
            and CONTRACT_FIELDS <= set(operations) and entry not in operations
            and checks['entry_binding']['status'] == 'PASS'):
        candidate['operations'] = {entry: operations}
        normalization = 'LOSSLESS_CONTRACT_WRAPPER'
    def contract_check():
        ops = candidate.get('operations')
        if not isinstance(ops, dict) or set(ops) != {entry}:
            raise ValueError('ONE_EXPLICIT_OPERATION_REQUIRED')
        contract = ops[entry]
        validate_contract(contract)
        schema = contract['input_schema']
        if (not isinstance(contract['parameters'], dict)
                or names is None or set(contract['parameters']) != set(names)
                or set(schema.get('properties', {})) != set(names)
                or set(schema.get('required', [])) != set(names)
                or schema.get('additionalProperties') is not False):
            raise ValueError('EXPLICIT_CLOSED_PARAMETER_SCHEMA_REQUIRED')
        # Independent per-call type/range validation follows; no source-range gate here.
        return contract
    contract = check('contract', contract_check)
    def adapter_check():
        safe('source_adapter_code', 6000)
        unique_function(candidate['source_adapter_code'], 'recover_source', parameterized=False)
    check('source_adapter', adapter_check)
    if contract is None:
        checks['source_arguments'] = dict(status='NOT_EVALUATED', reason='CONTRACT_OR_ENTRY_UNAVAILABLE')
    else:
        check('source_arguments', lambda: check_arguments(candidate.get('source_arguments'), contract, names))
    guide = candidate.get('usage_guide')
    checks['usage_guide'] = dict(status='RECORDED_FOR_REVIEW' if isinstance(guide, dict) else 'MISSING',
        value=guide, diagnostic_hard_gate=False,
        rule='No substring or paraphrase equality test. Concrete semantic issues belong in source/admission review.')
    if contract is not None:
        def catalog_check():
            item = dict(operation_id='primitive_math_explicit_computation_' + entry + '_' + 'f'*64,
                        source_sha256='f'*64, contract_sha256=fingerprint(contract), contract=contract)
            if embedded_bytes(item) > 2048:
                raise ValueError('ACTOR_CATALOG_CAP_2048')
        check('actor_catalog', catalog_check)
    else:
        checks['actor_catalog'] = dict(status='NOT_EVALUATED', reason='CONTRACT_UNAVAILABLE')
    safe_entry = all(checks[k]['status'] == 'PASS' for k in ('module_safety', 'entry_binding', 'contract'))
    identity = None
    if safe_entry:
        identity = dict(source_sha256=sha(candidate['code']), adapter_sha256=sha(candidate.get('source_adapter_code', '')),
                        contract_sha256=fingerprint(contract), dependency_sha256=fingerprint({}),
                        entry_point=entry, parameter_names=names)
    report.update(candidate=candidate, normalization=normalization, identity=identity,
        diagnostic_execution_allowed=safe_entry,
        source_execution_allowed=safe_entry and all(checks[k]['status'] == 'PASS' for k in ('source_adapter', 'source_arguments')),
        admission_status='NOT_EVALUATED', source_and_parameters='NOT_EXECUTED')
    return report


def check_arguments(arguments, contract, names):
    if not isinstance(arguments, dict) or set(arguments) != set(names):
        raise ValueError('ARGUMENT_BINDING')
    validate_json_value(arguments, contract['input_schema'])
    for relation in contract.get('length_relations', []):
        if set(relation) != {'left', 'right', 'offset'} or type(relation['offset']) is not int:
            raise ValueError('LENGTH_RELATION_FORMAT')
        left, right = arguments[relation['left']], arguments[relation['right']]
        if not isinstance(left, (list, str)) or not isinstance(right, (list, str)):
            raise ValueError('LENGTH_RELATION_REQUIRES_SEQUENCES')
        if len(left) != len(right) + relation['offset']:
            raise ValueError('ARGUMENT_LENGTH_RELATION')
    if len(json.dumps(arguments).encode()) > 32768:
        raise ValueError('ARGUMENT_WIRE_CAP')
    def bounded(v):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if not math.isfinite(v) or abs(v) > 10**32 - 1:
                raise ValueError('DIAGNOSTIC_32_DIGIT_RESOURCE_CAP')
        elif isinstance(v, (list, dict)):
            for x in (v.values() if isinstance(v, dict) else v):
                bounded(x)
    bounded(arguments)
    # A larger integer range must be declared by the candidate, never added here.


def feedback_projection(report):
    """Public check facts only. Raw provider responses are attached separately."""
    return {k: copy.deepcopy(report[k]) for k in (
        'version', 'parse', 'checks', 'normalization', 'identity',
        'diagnostic_execution_allowed', 'source_execution_allowed',
        'admission_status', 'source_and_parameters') if k in report}
