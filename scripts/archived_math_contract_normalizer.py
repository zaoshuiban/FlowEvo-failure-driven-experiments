"""Deterministic archival metadata adapter. No imports, execution or model calls."""
import ast
import copy
import hashlib
import json
import keyword

VERSION = 'archived-math-contract-wrap-v1'
REQUIRED = {'purpose', 'parameters', 'preconditions', 'output', 'side_effects', 'failure', 'input_schema'}


class NormalizationError(ValueError):
    pass


def strict_json(text):
    def unique(pairs):
        value = {}
        for key, item in pairs:
            if key in value:
                raise NormalizationError('DUPLICATE_JSON_KEY:' + key)
            value[key] = item
        return value
    def nonfinite(value):
        raise NormalizationError('NONFINITE_JSON:' + value)
    try:
        return json.loads(text, object_pairs_hook=unique, parse_constant=nonfinite)
    except NormalizationError:
        raise
    except (ValueError, TypeError) as exc:
        raise NormalizationError('INCOMPLETE_OR_INVALID_JSON') from exc


def source_sha(source):
    return hashlib.sha256(source.encode('utf-8')).hexdigest()


def normalize(candidate):
    """Wrap one unambiguous contract, preserving every other field and value."""
    if not isinstance(candidate, dict):
        raise NormalizationError('CANDIDATE_OBJECT_REQUIRED')
    entry = candidate.get('entry_point')
    if not isinstance(entry, str) or not entry.isidentifier() or keyword.iskeyword(entry):
        raise NormalizationError('EXPLICIT_ENTRY_REQUIRED')
    code = candidate.get('code')
    if not isinstance(code, str) or not code:
        raise NormalizationError('COMPLETE_SOURCE_REQUIRED')
    try:
        tree = ast.parse(code)
    except SyntaxError as exc:
        raise NormalizationError('SOURCE_SYNTAX_ERROR') from exc
    functions = [n for n in tree.body if isinstance(n, ast.FunctionDef)]
    matches = [n for n in functions if n.name == entry]
    if len(matches) != 1:
        raise NormalizationError('ENTRY_MISSING_OR_MULTIPLY_DEFINED')
    target = matches[0]
    # Other named functions are allowed. Only ambiguity about the declared
    # entry prevents this metadata-only operation.
    for node in tree.body:
        if node is target:
            if node.decorator_list:
                raise NormalizationError('DYNAMIC_ENTRY_DECORATOR_REQUIRES_REVIEW')
            continue
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            if node.name == entry:
                raise NormalizationError('ENTRY_BINDING_CONFLICT')
            continue
        for item in ast.walk(node):
            if isinstance(item, ast.Name) and isinstance(item.ctx, (ast.Store, ast.Del)) and item.id == entry:
                raise NormalizationError('ENTRY_BINDING_CONFLICT')
            if isinstance(item, ast.alias) and ((item.asname or item.name.split('.')[0]) == entry or item.name == '*'):
                raise NormalizationError('ENTRY_IMPORT_CONFLICT')
            if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and item.name == entry:
                raise NormalizationError('CONDITIONAL_ENTRY_BINDING')
    operations = candidate.get('operations')
    if not isinstance(operations, dict):
        raise NormalizationError('OPERATIONS_OBJECT_REQUIRED')
    if set(operations) == {entry}:
        contract = operations[entry]
        status = 'ALREADY_NORMALIZED'
    elif REQUIRED <= set(operations):
        if entry in operations or any(n.name in operations for n in functions):
            raise NormalizationError('MIXED_CONTRACT_AND_ENTRY_KEYS')
        contract = operations
        status = 'WRAPPED_FLAT_CONTRACT'
    else:
        raise NormalizationError('INCOMPLETE_OR_AMBIGUOUS_CONTRACT')
    if not isinstance(contract, dict) or not REQUIRED <= set(contract):
        raise NormalizationError('INCOMPLETE_CONTRACT')
    for field in REQUIRED - {'parameters', 'input_schema'}:
        if not isinstance(contract[field], str) or not contract[field].strip():
            raise NormalizationError('MISSING_CONTRACT_MEANING:' + field)
    args = target.args
    names = [a.arg for a in args.posonlyargs + args.args]
    if not names or args.vararg or args.kwarg or args.kwonlyargs:
        raise NormalizationError('UNSUPPORTED_ENTRY_SIGNATURE')
    if not isinstance(contract['parameters'], dict) or set(contract['parameters']) != set(names):
        raise NormalizationError('PARAMETER_DEFINITIONS_NOT_COMPLETE')
    schema = contract['input_schema']
    if (not isinstance(schema, dict) or schema.get('type') != 'object'
            or not isinstance(schema.get('properties'), dict) or set(schema['properties']) != set(names)
            or not isinstance(schema.get('required'), list) or set(schema['required']) != set(names)
            or len(schema['required']) != len(names)):
        raise NormalizationError('PARAMETER_SCHEMA_CONFLICT_OR_MISSING')
    if not isinstance(candidate.get('source_arguments'), dict) or set(candidate['source_arguments']) != set(names):
        raise NormalizationError('SOURCE_ARGUMENT_MAPPING_MISSING')
    if not isinstance(candidate.get('source_adapter_code'), str) or not candidate['source_adapter_code']:
        raise NormalizationError('SOURCE_RECOVERY_FLOW_MISSING')
    normalized = copy.deepcopy(candidate)
    normalized['operations'] = {entry: copy.deepcopy(contract)}
    if any(normalized[k] != value for k, value in candidate.items() if k != 'operations'):
        raise AssertionError('NONCONTRACT_MUTATION')
    assert normalized['operations'][entry] == contract
    assert source_sha(normalized['code']) == source_sha(code)
    return normalized, dict(status=status, entry_point=entry,
        module_functions=[n.name for n in functions], source_sha256=source_sha(code),
        source_adapter_sha256=source_sha(candidate['source_adapter_code']),
        original_contract=copy.deepcopy(contract), values_unchanged=True,
        parameter_names=names, unknown_fields_preserved=sorted(set(contract) - REQUIRED - {'length_relations'}))


def from_provider_response(raw):
    if not isinstance(raw, dict) or len(raw.get('choices', [])) != 1:
        raise NormalizationError('ONE_PROVIDER_CHOICE_REQUIRED')
    choice = raw['choices'][0]
    if choice.get('finish_reason') != 'stop':
        raise NormalizationError('INCOMPLETE_PROVIDER_DELIVERY:' + str(choice.get('finish_reason')))
    candidate = strict_json(choice['message']['content'])
    normalized, receipt = normalize(candidate)
    repeated, second = normalize(normalized)
    assert repeated == normalized and second['status'] == 'ALREADY_NORMALIZED'
    receipt['idempotence_verified'] = True
    return candidate, normalized, receipt
