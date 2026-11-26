"""Frozen scalar delivery protocol. No answers, labels, or task-specific routing."""
import json
import re
from fractions import Fraction
from . import math_actor_tools as common

VERSION = 'actor_tools_v2'
SCORER_VERSION = 'exact-scalar-v2'
GRAMMAR = r'[+-]?(?:0|[1-9][0-9]*)(?:/[1-9][0-9]*|\.[0-9]+)?'
FORMAT_FEEDBACK = ('Return one JSON call or final object. answer must be a string containing exactly '
    'one integer, fraction with positive nonzero denominator, or finite decimal (at most 256 characters); '
    'move any explanation into the optional explanation string. No whitespace, formulas or Markdown in answer.')
SYSTEM = ('Solve the public mathematical problem. You may use only the listed computation operations. '
    'Their results are computations, not final answers to the problem. Choose whether an operation fits '
    'the requested quantity. Return exactly one JSON object: '
    '{"action":"call","operation_id":"listed ID","arguments":{...}} or '
    '{"action":"final","answer":"7/12","explanation":"optional explanation"}. '
    'answer is a string with exactly one signed integer, fraction with a positive nonzero integer denominator, '
    'or finite decimal. Use digits before the decimal point, no unnecessary leading zeros, no spaces, '
    'no scientific notation, no formulas, no Markdown, no NaN/Infinity, and at most 256 characters. '
    'Equivalent fractions and finite decimals are compared exactly; there is no generic tolerance. '
    'explanation is optional and never scored. A valid final is immediately locked. '
    'Every continuation, tool-error response and format correction consumes the same request budget. '
    'When final_required is true, only final is allowed. No external correctness feedback is provided.')

def scalar(value):
    if not isinstance(value,str) or len(value)>256 or re.fullmatch(GRAMMAR,value) is None:
        raise ValueError('SCALAR_FORMAT')
    return Fraction(value)

def _unique(pairs):
    out={}
    for k,v in pairs:
        if k in out:raise ValueError('DUPLICATE_JSON_KEY')
        out[k]=v
    return out

def parse_action(text):
    if not isinstance(text,str) or len(text.encode())>32768:raise ValueError('ACTION_SIZE')
    a=json.loads(text,object_pairs_hook=_unique,parse_constant=lambda _:(_ for _ in ()).throw(ValueError('NONFINITE_JSON')))
    if not isinstance(a,dict):raise ValueError('ACTION_OBJECT_REQUIRED')
    if a.get('action')=='final':
        if not {'action','answer'}<=set(a) or set(a)-{'action','answer','explanation'}:raise ValueError('FINAL_FIELDS')
        scalar(a['answer'])
        if 'explanation' in a and (not isinstance(a['explanation'],str) or len(a['explanation'])>24000):
            raise ValueError('EXPLANATION_FORMAT')
        return a
    return common.parse_action(text)

def actor_messages(task,catalog,transcript,*,remaining_requests):
    return common.actor_messages(task,catalog,transcript,remaining_requests=remaining_requests,version=VERSION,system=SYSTEM)

def validate_actor_messages(messages):
    return common.validate_actor_messages(messages,version=VERSION,system=SYSTEM)

def grade_locked(locked,gold):
    """Host-only exact scorer: explanation and tool values are never consulted."""
    if locked.get('delivery_status')!='VALID_FINAL':return 'UNVERIFIED'
    try:return 'PASS' if scalar(locked['final_answer'])==scalar(gold) else 'FAIL'
    except (KeyError,ValueError,ZeroDivisionError):return 'UNVERIFIED'
