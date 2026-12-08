"""Versioned delivery diagnostics; v1 parser and frozen runs remain unchanged.

Production still requires the exact original schema. Archive projection is an
explicit offline operation, never an implicit repair in paid acquisition.
"""
import ast
import hashlib
import json

from . import workflow_skill_package as v1
from .spreadsheet_domain import canonical

VERSION = 'workflow-delivery-diagnostics-v2'
FIELDS = v1.FIELDS
OPERATIONS = v1.OPERATIONS


class DeliveryError(ValueError):
    def __init__(self, code, **details):
        super().__init__(code)
        self.details = {'code': code, 'execution': 'NOT_EXECUTED', **details}


def strict_object(text):
    def pairs(items):
        value = {}
        for key, item in items:
            if key in value:
                raise DeliveryError('DUPLICATE_JSON_KEY', duplicate_key=key)
            value[key] = item
        return value
    def constant(value):
        raise DeliveryError('NON_JSON_CONSTANT', value=value)
    try:
        value = json.loads(text, object_pairs_hook=pairs, parse_constant=constant)
    except json.JSONDecodeError as e:
        raise DeliveryError('JSON_PARSE_ERROR', parser_type=type(e).__name__,
                            position=e.pos, line=e.lineno, column=e.colno,
                            excerpt=text[max(0,e.pos-60):e.pos+60],
                            field_checks='NOT_EVALUATED') from e
    if not isinstance(value, dict):
        raise DeliveryError('TOP_LEVEL_NOT_OBJECT', field_checks='NOT_EVALUATED')
    return value


def field_diagnostics(value):
    return {'required_keys': sorted(FIELDS),
            'missing_keys': sorted(FIELDS-set(value)),
            'unexpected_extra_keys': sorted(set(value)-FIELDS),
            'actual_keys': sorted(value)}


def parse_delivery(content, expected_skill):
    value = strict_object(content)
    fields = field_diagnostics(value)
    if fields['missing_keys'] or fields['unexpected_extra_keys']:
        raise DeliveryError('TOP_LEVEL_DELIVERY_FIELDS', **fields)
    try:
        return v1.parse_delivery(content, expected_skill)
    except (ValueError, TypeError, KeyError, SyntaxError) as e:
        details = dict(check_type=type(e).__name__, **fields)
        if str(e) == 'DECLARED_OPERATIONS':
            details.update(required_operations=OPERATIONS.get(expected_skill),
                           actual_operations=value.get('contract',{}).get('operations'))
        raise DeliveryError(str(e), **details) from e


def error_feedback(exc):
    result = {'type': type(exc).__name__, 'message': str(exc),
              'position': getattr(exc,'pos',None), 'line': getattr(exc,'lineno',None),
              'column': getattr(exc,'colno',None)}
    result.update(getattr(exc, 'details', {}))
    return result


def closed_schema_instruction(skill):
    return ('\nFINAL DELIVERY: return exactly ONE complete JSON object, without markdown or wrapper. '
            'The ONLY legal top-level keys (all required, no extra keys) are: '
            + canonical(sorted(FIELDS)) + '. '
            'l2_workflow IS REQUIRED; it is the L2 list, not an alias. '
            'Do NOT output l3_module, limitations, delivery_schema, or any other top-level key. '
            'Put the entire Python source in code. Scope/refusal limitations belong in contract. '
            'The input delivery_schema describes your output; it is not an output wrapper. '
            'contract.operations for THIS package must equal ' + canonical(OPERATIONS[skill]) +
            '; the shared invocation interface also describes the other package, but does not '
            'authorize adding its operations. Internal Python helpers are allowed. '
            'Supply source_examples as a list and diagnostic_guard as a nonempty string.\n')


def root_segments(text):
    """Validated JSON top-level key/value lexemes, without reserializing values."""
    strict_object(text)
    decoder = json.JSONDecoder(); i=0
    def skip(j):
        while j<len(text) and text[j].isspace(): j+=1
        return j
    i=skip(i); assert text[i]=='{'; i=skip(i+1); result=[]
    while text[i]!='}':
        start=i; key,end=decoder.raw_decode(text,i); i=skip(end)
        assert text[i]==':'; i=skip(i+1); value_start=i
        _,end=decoder.raw_decode(text,i)
        result.append((key,text[start:end],text[value_start:end]))
        i=skip(end)
        if text[i]==',': i=skip(i+1)
        else: assert text[i]=='}'
    return result


def project_archive(content):
    """Only the explicitly authorized two-field removal; fail closed otherwise."""
    value=strict_object(content); removed={'l3_module','limitations'}
    if set(value)!=FIELDS|removed:
        raise DeliveryError('ARCHIVE_PROJECTION_NOT_EXACT', **field_diagnostics(value))
    if not isinstance(value['code'],str) or value['code']!=value['l3_module']:
        raise DeliveryError('DUPLICATE_SOURCE_CONFLICT')
    # These are external bundle fields; no retained value may reference either
    # name. Module code receives only request + semantic_guard, not the bundle.
    for key,item in value.items():
        if key not in removed and any(name in canonical(item) for name in removed):
            raise DeliveryError('REMOVED_FIELD_REFERENCED', field=key)
    segments=root_segments(content)
    projected='{'+','.join(segment for key,segment,_ in segments if key not in removed)+'}'
    normalized=strict_object(projected)
    assert normalized=={key:item for key,item in value.items() if key not in removed}
    before={k:s for k,_,s in segments if k not in removed}
    after={k:s for k,_,s in root_segments(projected)}
    assert before==after
    sha=lambda s:hashlib.sha256(s.encode('utf-8')).hexdigest()
    audit={'version':'explicit-two-field-projection-v1', 'removed_keys':sorted(removed),
        'content_sha256':sha(content),'projected_content_sha256':sha(projected),
        'normalized_object_sha256':sha(canonical(normalized)),
        'source_sha256_before':sha(value['code']), 'source_sha256_after':sha(normalized['code']),
        'retained_value_lexeme_sha256':{k:sha(s) for k,s in before.items()},
        'all_retained_value_lexemes_byte_identical':True,
        'all_retained_decoded_values_equal':True, 'not_an_admission':True}
    return projected,audit


def diagnostic_parse(content, expected_skill):
    """Permit safe offline scope execution, never production admission.

    All v1 static/security checks are run unchanged. Its operations equality
    assertion is isolated by using a function-local expected-operation mapping
    matching the DECLARED list, not by modifying the candidate contract. This
    exception only allows known operations and only formula fixture calls.
    """
    import types
    value=strict_object(content); fields=field_diagnostics(value)
    if fields['missing_keys'] or fields['unexpected_extra_keys']:
        raise DeliveryError('TOP_LEVEL_DELIVERY_FIELDS', **fields)
    declared=value.get('contract',{}).get('operations')
    allowed=set(sum(OPERATIONS.values(),[]))
    if (expected_skill!='formula_recalc_public_checks' or not isinstance(declared,list)
            or any(not isinstance(x,str) for x in declared)
            or len(set(declared))!=len(declared) or not set(declared)<=allowed
            or 'verify_formulas' not in declared):
        raise DeliveryError('DIAGNOSTIC_SCOPE_REJECTED')
    env=dict(v1.parse_delivery.__globals__)
    env['OPERATIONS']={**OPERATIONS,expected_skill:declared}
    check=types.FunctionType(v1.parse_delivery.__code__,env)
    return check(content,expected_skill)
