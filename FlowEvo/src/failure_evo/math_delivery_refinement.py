"""Opt-in prompt/feedback revision; strict parser, controller and transport reused.

Only a caller's single-threaded episode scope activates this version. Historical
files and defaults are untouched. Text inspection never dispatches an object.
"""
from contextlib import contextmanager
from contextvars import ContextVar
import json
from unittest.mock import patch

from . import math_bounded_protocol as original
from .contracts import canonical

VERSION = 'shared-delivery-refinement-v1'
ORIGINAL_PARSE = original.parse_action
ORIGINAL_SYSTEM = original.SYSTEM
ORIGINAL_INSTRUCTIONS = dict(original.INSTRUCTIONS)
LAST_ERROR = ContextVar('delivery_refinement_last_error', default=None)


def inspect_failed_message(text, exc):
    """Describe verifiable syntax facts, never recover an execution directive."""
    detail = dict(error_type=type(exc).__name__, error=str(exc)[:180], findings=[])
    if isinstance(exc, json.JSONDecodeError):
        detail.update(line=exc.lineno, column=exc.colno, char_offset=exc.pos)
    text = text if isinstance(text, str) else ''
    decoder = json.JSONDecoder()
    objects = []
    cursor = 0
    # Inspection is bounded by the original allowed response size. Skip an
    # entire decoded object so nested argument dictionaries are not top-level
    # candidates. If the message begins with an incomplete object, do not infer
    # multiple top-level objects from a nested fragment.
    inspect_objects = not text.lstrip().startswith('{')
    if text.lstrip().startswith('{'):
        start = len(text) - len(text.lstrip())
        try:
            value, end = decoder.raw_decode(text, start)
            objects.append((start, end, value))
            cursor = end
            inspect_objects = True
        except (ValueError, TypeError):
            detail['findings'].append('OBJECT_UNPARSEABLE_OR_INCOMPLETE')
    if inspect_objects and len(text.encode()) <= original.MAX_RAW_ACTION_BYTES:
        while cursor < len(text) and len(objects) < 4:
            start = text.find('{', cursor)
            if start < 0:
                break
            try:
                value, end = decoder.raw_decode(text, start)
            except (ValueError, TypeError):
                cursor = start + 1
                continue
            objects.append((start, end, value))
            cursor = end
        if objects:
            if text[:objects[0][0]].strip():
                detail['findings'].append('TEXT_BEFORE_OBJECT')
            if len(objects) > 1:
                detail['findings'].append('MULTIPLE_COMPLETE_JSON_OBJECTS_IN_MESSAGE')
            elif text[objects[0][1]:].strip():
                detail['findings'].append('TEXT_AFTER_OBJECT')
            actions = {x.get('action') for _, _, x in objects if isinstance(x, dict) and isinstance(x.get('action'), str)}
            if 'call' in actions and actions & {'answer', 'draft', 'final'}:
                detail['findings'].append('CALL_AND_ANSWER_OBJECTS_MIXED')
    if not detail['findings']:
        detail['findings'].append('OBJECT_OR_FIELDS_DO_NOT_MATCH_CURRENT_PROTOCOL')
    detail['inspection_only_no_extraction_or_dispatch'] = True
    return detail


def parse_action(text, *, remaining_requests):
    LAST_ERROR.set(None)
    try:
        return ORIGINAL_PARSE(text, remaining_requests=remaining_requests)
    except (ValueError, TypeError, KeyError) as exc:
        LAST_ERROR.set(inspect_failed_message(text, exc))
        raise


def format_feedback(remaining):
    issue = LAST_ERROR.get() or dict(findings=['UNPARSEABLE_OBJECT'], error='No valid single object')
    finding_text = {
        'TEXT_BEFORE_OBJECT': 'Text occurs before a JSON object.',
        'TEXT_AFTER_OBJECT': 'Text occurs after the JSON object.',
        'MULTIPLE_COMPLETE_JSON_OBJECTS_IN_MESSAGE': 'Multiple complete JSON objects occur in this response.',
        'CALL_AND_ANSWER_OBJECTS_MIXED': 'A call object and an answer object are mixed.',
        'OBJECT_UNPARSEABLE_OR_INCOMPLETE': 'The object is unparseable or incomplete.',
        'OBJECT_OR_FIELDS_DO_NOT_MATCH_CURRENT_PROTOCOL': 'The object or fields violate the current protocol.',
        'UNPARSEABLE_OBJECT': 'No valid single JSON object was received.',
    }
    facts = ' '.join(finding_text[x] for x in issue['findings'])
    where = (f" Parser: {issue['error_type']} at character {issue['char_offset']}."
             if 'char_offset' in issue else f" Parser: {issue.get('error', '')}.")
    return (facts + where + ' No tool was executed in this round and no real tool return was produced. '
        'Do not treat your own result narrative as a Worker result. Any correction consumes the remaining '
        'scheduled requests; there is no free retry. Submit exactly one object, with nothing before or after it. '
        'Call objects have only action, operation_id and arguments; explanation belongs only in work/answer '
        'objects. On the final round return only action and answer. No mathematical correctness was checked.')


def prompt_values(example):
    assert ORIGINAL_PARSE(canonical(example), remaining_requests=4) == example
    assert set(example) == {'action', 'operation_id', 'arguments'} and example['action'] == 'call'
    system = ORIGINAL_SYSTEM.replace('Explain first and write the checked answer afterward. ', '')
    system += (' Submit exactly one protocol object, without Markdown, prose or a second object outside it. '
        'A call object permits no explanation field: use only action, operation_id, arguments. '
        'If you provide an explanation in a work/answer object, keep it inside the allowed explanation field. '
        'After submitting a call, stop and wait for the actual public tool feedback; never invent or announce '
        'a tool result before execution. The following old-development fixture illustrates syntax only; '
        'it is not a hint or parameters for the current problem: ' + canonical(example) + '. '
        'For the final scheduled answer use only the required action and answer fields, without a derivation.')
    instructions = dict(ORIGINAL_INSTRUCTIONS)
    instructions[1] = ('Privately check your calculation and the requested quantity. Submit exactly one JSON '
        'object with only action="answer" and answer as the scalar string. No explanation or derivation is '
        'requested. External calls are unavailable; this is the last scheduled response.')
    return system, instructions


@contextmanager
def delivery_scope(example):
    """B/R use one identical opt-in scope; no parser relaxation or extra round."""
    system, instructions = prompt_values(example)
    token = LAST_ERROR.set(None)
    try:
        with patch.multiple(original, VERSION=VERSION, SYSTEM=system, INSTRUCTIONS=instructions,
                            parse_action=parse_action, format_feedback=format_feedback):
            yield
    finally:
        LAST_ERROR.reset(token)
