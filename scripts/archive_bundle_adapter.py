"""Explicit posthoc archive adaptation. No model, execution, or file writes.

Only a complete final-content object with one delivery_schema wrapper is
accepted. The returned candidate is a deep copy of that entire child object;
the old safety/contract/Worker chain still decides whether it may execute.
"""
import ast
import copy
import hashlib
import json

from acquisition_feedback_checks import strict_parse
from failure_evo.contracts import canonical, fingerprint

VERSION = 'one-level-archived-bundle-wrapper-v1'
DIAGNOSTIC_VERSION = 'bundle-field-location-feedback-v1'
PROMPT_VERSION = 'explicit-top-level-delivery-fields-v1'
FIELD_PATH = '/delivery_schema'
REQUIRED_CANDIDATE_FIELDS = (
    'code', 'decision', 'entry_point', 'mode', 'operations',
    'parent_operation_ids', 'reason', 'research_note',
    'source_adapter_code', 'source_arguments', 'usage_guide',
)
CORE_FIELDS = ('code', 'entry_point', 'operations', 'source_adapter_code',
               'source_arguments', 'usage_guide')
TOP_LEVEL_BUNDLE_INSTRUCTION = (
    'Return one JSON object with the candidate fields directly at the top level. '
    'The delivery_schema in the input describes the output structure; it is not '
    'an output wrapper field. Do not nest the bundle under delivery_schema or '
    'any other outer object. Include the complete original candidate fields; '
    'do not omit or invent fields to satisfy this structural instruction.'
)


class _Rejection(ValueError):
    def __init__(self, code, **evidence):
        super().__init__(code)
        self.code, self.evidence = code, evidence


def _sha(raw):
    return hashlib.sha256(raw).hexdigest()


def _requirements(required_fields):
    fields = REQUIRED_CANDIDATE_FIELDS if required_fields is None else tuple(required_fields)
    if any(not isinstance(x, str) or not x for x in fields):
        raise ValueError('INVALID_REQUIRED_FIELD_SPECIFICATION')
    # A caller cannot relax the basic complete-bundle representation.
    return tuple(dict.fromkeys((*fields, *CORE_FIELDS)))


def _formal_object(provider):
    """Read only final content; never consult reasoning_content for recovery."""
    if not isinstance(provider, dict):
        raise _Rejection('PROVIDER_OBJECT_REQUIRED')
    choices = provider.get('choices')
    if not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict):
        raise _Rejection('ONE_PROVIDER_CHOICE_REQUIRED')
    choice = choices[0]
    if choice.get('finish_reason') != 'stop':
        raise _Rejection('INCOMPLETE_PROVIDER_DELIVERY', finish_reason=choice.get('finish_reason'))
    message = choice.get('message')
    text = message.get('content') if isinstance(message, dict) else None
    if not isinstance(text, str) or not text.strip():
        raise _Rejection('COMPLETE_FORMAL_CONTENT_REQUIRED')
    try:
        text.encode('utf-8')
        value = strict_parse(text)
    except json.JSONDecodeError as exc:
        raise _Rejection('INVALID_JSON', error_type=type(exc).__name__,
                         position=exc.pos, line=exc.lineno, column=exc.colno,
                         parser_message=exc.msg,
                         context=text[max(0, exc.pos-120):exc.pos+120]) from exc
    except (ValueError, UnicodeError) as exc:
        raise _Rejection('INVALID_JSON', error_type=type(exc).__name__, parser_message=str(exc)) from exc
    if not isinstance(value, dict):
        raise _Rejection('FORMAL_JSON_OBJECT_REQUIRED')
    return text, value


def _present_bundle_fields(candidate, required_fields):
    missing = [k for k in required_fields if k not in candidate]
    if missing:
        raise _Rejection('CANDIDATE_FIELDS_MISSING', fields=missing)
    for field in ('code', 'source_adapter_code', 'entry_point'):
        if not isinstance(candidate[field], str) or not candidate[field].strip():
            raise _Rejection('CANDIDATE_FIELD_VALUE_REQUIRED', field=field)
    if not candidate['entry_point'].isidentifier():
        raise _Rejection('EXPLICIT_ENTRY_REQUIRED', field='entry_point')
    for field in ('operations', 'source_arguments', 'usage_guide'):
        if not isinstance(candidate[field], dict) or not candidate[field]:
            raise _Rejection('CANDIDATE_OBJECT_FIELD_REQUIRED', field=field)
    # Syntax, signature binding, contract semantics and resource limits remain
    # checks of the unchanged validator, not silent repairs by this adapter.


def normalize_archived_response(provider, required_fields=None):
    """Unwrap exactly one confirmed envelope; preserve all child fields/bytes."""
    fields = _requirements(required_fields)
    audit = dict(version=VERSION, field_path=FIELD_PATH,
                 status='REJECTED', original_content_sha256=None,
                 normalized_object_sha256=None, source_utf8_bytes=None,
                 source_sha256=None, adapter_utf8_bytes=None, adapter_sha256=None,
                 source_bytes_unchanged=False, adapter_bytes_unchanged=False,
                 reasoning_used=False, recursive_search=False,
                 fields_added=[], fields_removed=[], operations_adaptation='NOT_PERFORMED',
                 required_fields=list(fields), execution_status='NOT_EXECUTED',
                 rejection=None)
    # Preserve content identity even if parsing fails; this does not authorize
    # using an incomplete response as a candidate.
    try:
        text = provider['choices'][0]['message'].get('content')
        if isinstance(text, str):
            audit['original_content_sha256'] = _sha(text.encode('utf-8'))
    except (KeyError, IndexError, TypeError, AttributeError, UnicodeError):
        pass
    try:
        text, outer = _formal_object(provider)
        audit['original_content_sha256'] = _sha(text.encode('utf-8'))
        audit['original_content_utf8_bytes'] = len(text.encode('utf-8'))
        audit['original_object_sha256'] = fingerprint(outer)
        audit['original_top_level_keys'] = list(outer)
        if set(outer) != {'delivery_schema'}:
            raise _Rejection('BUNDLE_WRAPPER_CONFLICT' if 'delivery_schema' in outer else 'EXACT_SINGLE_WRAPPER_REQUIRED',
                             actual_top_level_keys=list(outer))
        inner = outer['delivery_schema']
        if not isinstance(inner, dict):
            raise _Rejection('WRAPPER_VALUE_OBJECT_REQUIRED')
        if 'delivery_schema' in inner:
            raise _Rejection('NESTED_WRAPPER_REJECTED', actual_path='/delivery_schema/delivery_schema')
        _present_bundle_fields(inner, fields)
        source_before = inner['code'].encode('utf-8')
        adapter_before = inner['source_adapter_code'].encode('utf-8')
        candidate = copy.deepcopy(inner)
        source_after = candidate['code'].encode('utf-8')
        adapter_after = candidate['source_adapter_code'].encode('utf-8')
        if candidate != inner or source_before != source_after or adapter_before != adapter_after:
            raise _Rejection('LOSSLESS_IDENTITY_FAILED')
        audit.update(status='LOSSLESS_SINGLE_WRAPPER_REMOVED',
                     normalized_object_sha256=fingerprint(candidate),
                     original_child_object_sha256=fingerprint(inner),
                     field_equivalence=True, source_utf8_bytes=len(source_before),
                     source_sha256=_sha(source_before), source_sha256_after=_sha(source_after),
                     adapter_utf8_bytes=len(adapter_before), adapter_sha256=_sha(adapter_before),
                     adapter_sha256_after=_sha(adapter_after),
                     source_bytes_unchanged=True, adapter_bytes_unchanged=True,
                     original_source_path='/delivery_schema/code', normalized_source_path='/code',
                     original_adapter_path='/delivery_schema/source_adapter_code',
                     normalized_adapter_path='/source_adapter_code')
        return dict(accepted=True, candidate=candidate, audit=audit)
    except (_Rejection, UnicodeError) as exc:
        if isinstance(exc, _Rejection):
            audit['rejection'] = dict(code=exc.code, **exc.evidence)
        else:
            audit['rejection'] = dict(code='INVALID_UTF8_TEXT', error_type=type(exc).__name__, message=str(exc))
        return dict(accepted=False, candidate=None, audit=audit)


def diagnose_bundle_structure(provider, required_fields=None):
    """Position-aware feedback only. This never unwraps or executes a bundle."""
    fields = _requirements(required_fields)
    result = dict(version=DIAGNOSTIC_VERSION, execution_status='NOT_EXECUTED',
                  parse_status='NOT_EVALUATED', diagnostics=[], candidate_inspected=False)
    try:
        _, outer = _formal_object(provider)
    except _Rejection as exc:
        result['parse_status'] = 'REJECTED'
        result['diagnostics'].append(dict(code=exc.code, **exc.evidence,
                                          execution_status='NOT_EXECUTED'))
        return result
    result['parse_status'] = 'PASS'
    nested = outer.get('delivery_schema')
    if isinstance(nested, dict):
        misplaced = [k for k in fields if k not in outer and k in nested]
        if misplaced:
            result['diagnostics'].append(dict(code='BUNDLE_WRAPPER_MISMATCH',
                actual_path='/delivery_schema/code' if 'code' in misplaced else '/delivery_schema/'+misplaced[0],
                expected_path='/code' if 'code' in misplaced else '/'+misplaced[0],
                fields=[dict(field=k, actual_path='/delivery_schema/'+k, expected_path='/'+k) for k in misplaced],
                message='Candidate fields exist one level below the required top-level fields; they are not absent from the response.',
                execution_status='NOT_EXECUTED'))
        if set(outer) != {'delivery_schema'}:
            result['diagnostics'].append(dict(code='BUNDLE_WRAPPER_CONFLICT',
                actual_path='/', actual_top_level_keys=list(outer), execution_status='NOT_EXECUTED'))
        if 'delivery_schema' in nested:
            result['diagnostics'].append(dict(code='NESTED_WRAPPER_REJECTED',
                actual_path='/delivery_schema/delivery_schema', expected_path='/', execution_status='NOT_EXECUTED'))
        # Do not recursively inspect misplaced code or manufacture downstream
        # safety/contract failures while the bundle interface is unresolved.
        return result
    for key in fields:
        if key not in outer:
            result['diagnostics'].append(dict(code='CANDIDATE_FIELD_MISSING', field=key,
                actual_path=None, expected_path='/'+key, execution_status='NOT_EXECUTED'))
    for key, limit in (('code',16000), ('source_adapter_code',6000)):
        value = outer.get(key)
        if key not in outer:
            continue
        if not isinstance(value,str) or not value:
            result['diagnostics'].append(dict(code='SOURCE_FIELD_EMPTY_OR_WRONG_TYPE',
                actual_path='/'+key, expected_path='/'+key, execution_status='NOT_EXECUTED'))
            continue
        size = len(value.encode('utf-8'))
        if size > limit:
            result['diagnostics'].append(dict(code='SOURCE_LENGTH_EXCEEDED',
                actual_path='/'+key, expected_path='/'+key, actual_utf8_bytes=size,
                limit_utf8_bytes=limit, execution_status='NOT_EXECUTED'))
            continue
        try:
            ast.parse(value)
        except SyntaxError as exc:
            result['diagnostics'].append(dict(code='SOURCE_SYNTAX_ERROR',
                actual_path='/'+key, expected_path='/'+key, line=exc.lineno,
                column=exc.offset, message=exc.msg, execution_status='NOT_EXECUTED'))
    result['contract_check'] = 'DEFER_TO_EXISTING_VALIDATOR'
    result['execution_result'] = 'NOT_EXECUTED'
    return result


def top_level_teacher_messages(messages):
    """Versioned future prompt projection; no mutation, network, or old replay."""
    projected = copy.deepcopy(messages)
    user_count = 0
    system_count = 0
    for message in projected:
        if message.get('role') == 'system':
            content = message['content']
            if not isinstance(content,str):
                raise ValueError('TEXT_SYSTEM_MESSAGE_REQUIRED')
            content = content.replace(
                'Return one complete strict JSON bundle under delivery_schema',
                'Return one complete strict JSON bundle matching the structure described by delivery_schema')
            if TOP_LEVEL_BUNDLE_INSTRUCTION not in content:
                content += ' ' + TOP_LEVEL_BUNDLE_INSTRUCTION
            message['content'] = content
            system_count += 1
        elif message.get('role') == 'user':
            body = strict_parse(message['content'])
            if not isinstance(body,dict) or not isinstance(body.get('delivery_schema'),dict):
                raise ValueError('EXISTING_DELIVERY_SCHEMA_REQUIRED')
            instructions = body.get('instructions')
            if not isinstance(instructions,str):
                raise ValueError('EXISTING_TEXT_INSTRUCTIONS_REQUIRED')
            if TOP_LEVEL_BUNDLE_INSTRUCTION not in instructions:
                body['instructions'] = instructions + ' ' + TOP_LEVEL_BUNDLE_INSTRUCTION
            message['content'] = canonical(body)
            user_count += 1
    if system_count != 1 or user_count != 1:
        raise ValueError('ONE_SYSTEM_AND_ONE_USER_MESSAGE_REQUIRED')
    return projected
