"""New-run checks only. Frozen v1/v2 parsers and archived verdicts are untouched."""
import re
from . import workflow_delivery_v2 as prior

VERSION = 'workflow-delivery-and-return-diagnostics-v3'
FIELDS = prior.FIELDS
OPERATIONS = prior.OPERATIONS
DeliveryError = prior.DeliveryError
error_feedback = prior.error_feedback
strict_object = prior.strict_object


def operation_diagnostics(value, skill):
    contract = value.get('contract')
    actual = contract.get('operations') if isinstance(contract, dict) else None
    required = OPERATIONS[skill]
    valid = isinstance(actual, list) and all(isinstance(x, str) for x in actual)
    return dict(required_operations=required, actual_operations=actual,
                missing_operations=sorted(set(required)-set(actual)) if valid else required,
                unexpected_operations=sorted(set(actual)-set(required)) if valid else [],
                operations_type_valid=valid,
                duplicate_operations=sorted({x for x in actual if actual.count(x)>1}) if valid else [])


def parse_delivery(content, expected_skill):
    # Parse failures never become missing-field errors. Independent field and
    # operation findings are included together once the JSON exists.
    value = strict_object(content)
    details = {**prior.field_diagnostics(value), **operation_diagnostics(value, expected_skill)}
    if details['missing_keys'] or details['unexpected_extra_keys']:
        raise DeliveryError('TOP_LEVEL_DELIVERY_FIELDS', **details)
    if (not details['operations_type_valid'] or details['missing_operations'] or
            details['unexpected_operations'] or details['duplicate_operations']):
        raise DeliveryError('DECLARED_OPERATIONS', **details)
    try:
        return prior.parse_delivery(content, expected_skill)
    except DeliveryError as e:
        extra = {**e.details, **details}
        extra.pop('code', None)
        raise DeliveryError(str(e), **extra) from e


def closed_schema_instruction(skill):
    return prior.closed_schema_instruction(skill) + (
        '\nEvery return, including DECLINE/NEEDS_INFO, must preserve actual observations. '
        'An exception stored in metadata is still an unresolved implementation error. '
        'Never report OK after suppressing such an error. Excel cell error values are data, '
        'not Python exceptions. The checks inspect diagnostic fields separately from cell values.\n')


# Values copied from workbook cells are untrusted *data*, not execution status.
# Test cases distinguish these from error/exception fields in the same record.
def workbook_data_field(path, key):
    # Only known workbook observation locations are exempt. An error disguised
    # as metadata.value/metadata.actual must still be checked.
    if key in {'remaining_requirements', 'public_basis', 'cache_stats'}:
        return True
    if path.startswith('/cache_values/') and key == 'value':
        return True
    if path.startswith('/checks/') and key in {'value', 'observed', 'expected', 'actual'}:
        return True
    if path.startswith('/binding_diagnostics/') and key in {'expected', 'actual', 'key', 'raw_key', 'normalized_key', 'name'}:
        return True
    if path.startswith('/profile/') and key in {'name', 'header_map', 'duplicate_headers', 'formula', 'formula_text'}:
        return True
    return False
ERROR_KEYS = {'exception', 'exception_type', 'traceback', 'error', 'errors', 'error_type'}
PYTHON_FAULT = re.compile(
    r'Traceback \(most recent call last\)|\b(?:AttributeError|TypeError|ValueError|'
    r'RuntimeError|KeyError|IndexError|NameError|UnboundLocalError|ImportError|'
    r'ModuleNotFoundError|SyntaxError|OSError|FileNotFoundError|PermissionError|'
    r'TimeoutError|ZeroDivisionError|AssertionError|NotImplementedError)\b|'
    r'\b(?:Python|unhandled|uncaught)\s+(?:exception|error)\b|'
    r'\bException\s*:|\bhas no attribute\b', re.I)


def return_faults(value):
    """Report paths; never silently convert legacy test booleans in place."""
    faults = []
    def walk(item, path):
        if isinstance(item, dict):
            for key, child in item.items():
                at = path + '/' + str(key)
                if key in ERROR_KEYS and child not in (None, '', [], {}, False, 0):
                    faults.append({'path': at, 'kind': 'UNRESOLVED_ERROR_FIELD', 'actual': child})
                elif not workbook_data_field(path, key):
                    walk(child, at)
        elif isinstance(item, list):
            for index, child in enumerate(item):
                walk(child, path + '/' + str(index))
        elif isinstance(item, str) and PYTHON_FAULT.search(item):
            faults.append({'path': path, 'kind': 'PYTHON_EXCEPTION_TEXT', 'actual': item})
    walk(value, '')
    return faults
