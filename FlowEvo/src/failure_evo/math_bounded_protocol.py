"""Bounded public replay and controller-owned submission stages.

Raw provider responses remain in the existing request/response journals. This
module selects no answers from prose and invokes no model, Worker or scorer.
"""
import hashlib
import json
import re
from . import math_actor_tools as common
from . import math_scalar_protocol as scalar_protocol
from .contracts import canonical, fingerprint
from .workflow_protocol_v2 import Limits, prepare, PreflightRejected

VERSION = 'actor_tools_diagnostic_v2'
RECORD_VERSION = 'bounded-public-record-v1'
RECORD_WIRE_BYTES = 4096
EXCERPT_WIRE_BYTES = 512
CALL_WIRE_BYTES = 768
FEEDBACK_WIRE_BYTES = 1024
MAX_RAW_ACTION_BYTES = 32768
MARKER = '...[omitted]...'
PUBLIC_FEEDBACK_KEYS = {'status','operation_id','source_sha256','value','error'}
INSTRUCTIONS = {
    4: 'Reason and calculate. You may call one listed operation or provide work/an answer. The controller will continue.',
    3: 'Continue reasoning and calculation using the public records. You may call one listed operation or provide work/an answer.',
    2: 'Provide your current numerical answer. External calls are unavailable. The controller will then offer the same final check to both conditions.',
    1: 'Check your own calculation and the requested quantity. Return the checked numerical answer. External calls are unavailable; this is the last scheduled response.',
}
SYSTEM = (
    'Solve the public mathematical problem. Your own reasoning and calculation are always allowed, '
    'including with an empty catalog. The catalog restricts only external function calls. '
    'Follow the current reply_instruction. To provide a numerical answer at any time use '
    '{"action":"answer","explanation":"your reasoning or check","answer":"7/12"}. '
    'The controller, not an action label, decides when to lock the answer. '
    'When calls_allowed is true you may instead use '
    '{"action":"call","operation_id":"listed ID","arguments":{...}} or '
    '{"action":"work","explanation":"your reasoning"}. '
    'A tool result is not automatically the answer to the problem; check the requested quantity. '
    'Use one JSON object. answer is a scalar string: signed integer, fraction with positive nonzero '
    'denominator, or finite decimal, at most 256 characters; no spaces, formulas, Markdown, '
    'scientific notation or NaN/Infinity. Explain first and write the checked answer afterward. '
    'Explanation is optional for an answer and is never scored. '
    'Both conditions have four scheduled requests, with at most two external calls in the first two. '
    'There is no free extra retry and no correctness feedback. '
    'Records contain deterministic bounded excerpts, not model-written summaries. '
    'Omitted fields are explicitly marked; do not treat excerpts as complete proofs or infer missing values. '
    'Full raw responses and tool receipts are retained by the host.')

def embedded_bytes(value):
    """Exact contribution of a JSON value inside the outer wire content string."""
    return len(canonical(canonical(value)).encode('utf-8')) - 2

def _decode(text):
    if not isinstance(text,str) or len(text.encode('utf-8')) > MAX_RAW_ACTION_BYTES:
        raise ValueError('ACTION_SIZE')
    value=json.loads(text,object_pairs_hook=scalar_protocol._unique,
        parse_constant=lambda _: (_ for _ in ()).throw(ValueError('NONFINITE_JSON')))
    if not isinstance(value,dict):
        raise ValueError('ACTION_OBJECT_REQUIRED')
    action=value.get('action')
    if action in {'answer','draft','final'}:
        checked=scalar_protocol.parse_action(canonical(dict(value,action='final')))
        return dict(checked,action='answer')
    if action=='work':
        if set(value)!={'action','explanation'} or not isinstance(value['explanation'],str) or len(value['explanation'])>24000:
            raise ValueError('WORK_FORMAT')
        value['explanation'].encode('utf-8')
        return value
    return scalar_protocol.parse_action(text)

def parse_action(text, *, remaining_requests):
    if remaining_requests not in INSTRUCTIONS:
        raise ValueError('FIXED_FOUR_SLOTS_REQUIRED')
    action=_decode(text)
    if remaining_requests<=2 and action['action']!='answer':
        raise ValueError('NUMERICAL_ANSWER_REQUIRED')
    return action

def format_feedback(remaining):
    return ('The previous response did not satisfy the public JSON/answer contract. '
            'No mathematical correctness was checked. Follow the current reply_instruction; '
            'use the same action answer for numerical submissions at every stage.')

def excerpt(text):
    if embedded_bytes(text)<=EXCERPT_WIRE_BYTES:
        return text,False
    low,high=0,len(text)//2
    def cut(n):return text[:n]+MARKER+(text[-n:] if n else '')
    while low<high:
        mid=(low+high+1)//2
        if embedded_bytes(cut(mid))<=EXCERPT_WIRE_BYTES:low=mid
        else:high=mid-1
    return cut(low),True

def bounded_value(value, limit):
    if embedded_bytes(value)<=limit:
        return value
    return dict(omitted=True,sha256=fingerprint(value),
                serialized_utf8_bytes=len(canonical(value).encode('utf-8')))

def public_record(raw, feedback):
    """Fixed public projection; no gold, semantic summarization or prose extraction."""
    if not isinstance(feedback,dict) or set(feedback)-PUBLIC_FEEDBACK_KEYS:
        raise ValueError('NONPUBLIC_FEEDBACK_FIELD')
    if not isinstance(feedback.get('status'),str):
        raise ValueError('PUBLIC_FEEDBACK_STATUS_REQUIRED')
    raw_bytes=raw.encode('utf-8')
    try:action=_decode(raw)
    except (ValueError,TypeError,KeyError):
        action=None
    text=action.get('explanation','') if action is not None else raw
    shown,truncated=excerpt(text)
    result=dict(version=RECORD_VERSION,raw_sha256=hashlib.sha256(raw_bytes).hexdigest(),
        raw_utf8_bytes=len(raw_bytes),action=action['action'] if action else 'unparseable',
        answer=action.get('answer') if action else None,excerpt=shown,excerpt_truncated=truncated,
        excerpt_source='explanation' if action else 'raw_response',
        call=bounded_value({k:action[k] for k in ('operation_id','arguments')},CALL_WIRE_BYTES)
             if action and action['action']=='call' else None,
        feedback=bounded_value(feedback,FEEDBACK_WIRE_BYTES))
    validate_record(result)
    return result

def validate_record(row):
    keys={'version','raw_sha256','raw_utf8_bytes','action','answer','excerpt','excerpt_truncated',
          'excerpt_source','call','feedback'}
    if not isinstance(row,dict) or set(row)!=keys or row['version']!=RECORD_VERSION:
        raise ValueError('PUBLIC_RECORD_FIELDS')
    if (not isinstance(row['raw_sha256'],str) or not re.fullmatch('[0-9a-f]{64}',row['raw_sha256'])
        or type(row['raw_utf8_bytes']) is not int or row['raw_utf8_bytes']<0):
        raise ValueError('PUBLIC_RECORD_IDENTITY')
    if row['action'] not in {'work','answer','call','unparseable'}:
        raise ValueError('PUBLIC_RECORD_ACTION')
    if row['answer'] is not None:
        scalar_protocol.scalar(row['answer'])
        if row['action']!='answer':raise ValueError('ANSWER_WITHOUT_STRUCTURED_SUBMISSION')
    if (not isinstance(row['excerpt'],str) or embedded_bytes(row['excerpt'])>EXCERPT_WIRE_BYTES
        or type(row['excerpt_truncated']) is not bool
        or row['excerpt_source'] not in {'explanation','raw_response'}):
        raise ValueError('PUBLIC_EXCERPT_BOUND')
    if row['call'] is not None and embedded_bytes(row['call'])>CALL_WIRE_BYTES:
        raise ValueError('PUBLIC_CALL_BOUND')
    feedback=row['feedback']
    if not isinstance(feedback,dict) or embedded_bytes(feedback)>FEEDBACK_WIRE_BYTES:
        raise ValueError('PUBLIC_FEEDBACK_BOUND')
    if feedback.get('omitted') is True:
        if set(feedback)!={'omitted','sha256','serialized_utf8_bytes'}:
            raise ValueError('OMITTED_FEEDBACK_FIELDS')
    elif set(feedback)-PUBLIC_FEEDBACK_KEYS or not isinstance(feedback.get('status'),str):
        raise ValueError('NONPUBLIC_FEEDBACK_FIELD')
    if embedded_bytes(row)>RECORD_WIRE_BYTES:
        raise ValueError('PUBLIC_RECORD_WIRE_BOUND')

def _body(task,catalog,transcript,remaining):
    return dict(version=VERSION,problem=task.problem,catalog=catalog,transcript=transcript,
        remaining_requests=remaining,reply_instruction=INSTRUCTIONS[remaining],calls_allowed=remaining>=3)

def _messages(body):
    return [dict(role='system',content=SYSTEM),dict(role='user',content=canonical(body))]

def capacity_check(task,catalog):
    """Reserve all three possible records before the first request, without truncating task/catalog."""
    from code_math.no_gold import PublicMathTask
    if not isinstance(task,PublicMathTask):raise TypeError('PUBLIC_TASK_REQUIRED')
    limits=Limits(input_token_upper=32768,output_tokens=4096)
    bases=[prepare(_messages(_body(task,catalog,[],n)),limits=limits,temperature=0.0).input_upper
           for n in (4,3,2,1)]
    upper=max(bases)+3*RECORD_WIRE_BYTES+2  # Two JSON list commas, each one wire byte.
    info=dict(base_input_proxy_upper=max(bases),max_public_records=3,record_wire_bytes=RECORD_WIRE_BYTES,
        transcript_wire_upper=3*RECORD_WIRE_BYTES+2,full_schedule_input_proxy_upper=upper,
        input_limit=limits.input_token_upper,output_token_limit=limits.output_tokens,
        input_metric='serialized UTF8 bytes plus envelope margin, not provider tokenizer count')
    if upper>limits.input_token_upper:
        raise PreflightRejected('FOUR_SLOT_INPUT_CAPACITY',info)
    return info

def actor_messages(task,catalog,transcript,*,remaining_requests):
    capacity_check(task,catalog)
    messages=_messages(_body(task,catalog,transcript,remaining_requests))
    validate_actor_messages(messages)
    return messages

def validate_actor_messages(messages):
    if (len(messages)!=2 or messages[0]!={'role':'system','content':SYSTEM}
        or any(set(m)!={'role','content'} or not isinstance(m['content'],str) for m in messages)
        or messages[1]['role']!='user'):
        raise ValueError('UNFROZEN_BOUNDED_TEMPLATE')
    body=json.loads(messages[1]['content'])
    if set(body)!={'version','problem','catalog','transcript','remaining_requests','reply_instruction','calls_allowed'} or body['version']!=VERSION:
        raise ValueError('NONPUBLIC_ACTOR_PROJECTION')
    n=body['remaining_requests']
    if type(n) is not int or n not in INSTRUCTIONS or body['reply_instruction']!=INSTRUCTIONS[n] or body['calls_allowed'] is not (n>=3):
        raise ValueError('CONTROLLER_STAGE_DRIFT')
    if not isinstance(body['transcript'],list) or len(body['transcript'])!=4-n:
        raise ValueError('FIXED_FOUR_SLOT_PROTOCOL')
    # Reuse the existing public problem and fixed-catalog allowlist checks.
    common_body=dict(version=VERSION,problem=body['problem'],catalog=body['catalog'],
                     transcript=[],remaining_requests=n,final_required=n==1)
    common.validate_actor_messages(_messages(common_body),version=VERSION,system=SYSTEM)
    for row in body['transcript']:validate_record(row)
    from code_math.no_gold import PublicMathTask
    capacity_check(PublicMathTask('public-capacity-check',body['problem']),body['catalog'])
    return body
