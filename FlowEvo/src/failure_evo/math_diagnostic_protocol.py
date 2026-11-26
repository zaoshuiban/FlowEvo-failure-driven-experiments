"""Fixed four-slot common-interface diagnostic; no task mathematics or scorer."""
import json
from . import math_actor_tools as common
from . import math_scalar_protocol as scalar_protocol
from .contracts import canonical

VERSION = 'actor_tools_diagnostic_v1'
SYSTEM = (
    'Solve the public mathematical problem. Your own reasoning and calculation are always allowed, '
    'including when the operation catalog is empty or no operation fits. The catalog restricts only '
    'external function calls; it does not restrict your ability to think or calculate. '
    'Listed results are computations, not automatically final answers. Decide whether an operation '
    'fits the requested quantity. Both conditions have exactly four scheduled requests. '
    'Requests 1 and 2: reason, calculate, or call one listed operation; at most two external calls total. '
    'Return {"action":"work","explanation":"your reasoning"}, '
    '{"action":"draft","explanation":"your reasoning","answer":"7/12"}, or '
    '{"action":"call","operation_id":"listed ID","arguments":{...}}. '
    'Request 3 (remaining_requests=2): no external calls; produce your provisional solution as '
    '{"action":"draft","explanation":"your reasoning","answer":"7/12"}. This is not a final lock. '
    'Request 4 (remaining_requests=1): independently check your own solution and proposed value '
    'using the public problem and your transcript. Check that the submitted number matches your '
    'calculation and the quantity asked. You may keep or revise your draft. No external calls. '
    'Return {"action":"final","explanation":"your check","answer":"7/12"}; write the checked answer '
    'after the explanation. Only this last response can be locked. '
    'answer must be one string containing a signed integer, fraction with positive nonzero denominator, '
    'or finite decimal, at most 256 characters, with no whitespace, formulas, Markdown, scientific notation, '
    'NaN/Infinity or unnecessary leading zeros. Equivalent fractions and finite decimals compare exactly; '
    'there is no generic tolerance. explanation is optional for draft/final and is never scored. '
    'All requests, including format corrections and failed calls, consume these same four slots. '
    'There is no extra retry after request 4. No correctness feedback or reference answer is supplied.')

def allowed(remaining):
    if remaining in (3, 4):
        return {'call', 'work', 'draft'}
    return {'draft'} if remaining == 2 else {'final'}

def format_feedback(remaining):
    return ('The preceding response required exactly one JSON object with action from '
            + ', '.join(sorted(allowed(remaining)))
            + '. A work object has only action and a string explanation. A draft/final has action, '
            'one scalar string answer, and optional explanation. Put reasoning before the checked answer. '
            'This is structural feedback only; no mathematical correctness has been checked. '
            'For the next response follow the stage indicated by its remaining_requests value.')

def parse_action(text, *, remaining_requests):
    if not isinstance(text, str) or len(text.encode()) > 32768:
        raise ValueError('ACTION_SIZE')
    value = json.loads(text, object_pairs_hook=scalar_protocol._unique,
                       parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))
    if not isinstance(value, dict) or value.get('action') not in allowed(remaining_requests):
        raise ValueError('SCHEDULED_ACTION_REQUIRED')
    if value['action'] == 'work':
        if (set(value) != {'action', 'explanation'} or not isinstance(value['explanation'], str)
                or len(value['explanation']) > 24000):
            raise ValueError('WORK_FORMAT')
        return value
    if value['action'] == 'draft':
        scalar_protocol.parse_action(canonical(dict(value, action='final')))
        return value
    return scalar_protocol.parse_action(text)

def actor_messages(task, catalog, transcript, *, remaining_requests):
    return common.actor_messages(task, catalog, transcript, remaining_requests=remaining_requests,
                                 version=VERSION, system=SYSTEM)

def validate_actor_messages(messages):
    body = common.validate_actor_messages(messages, version=VERSION, system=SYSTEM)
    if body['remaining_requests'] + len(body['transcript']) != 4:
        raise ValueError('FIXED_FOUR_SLOT_PROTOCOL')
    return body
