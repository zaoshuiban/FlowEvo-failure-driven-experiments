"""Run-local common reasoning workflow; unchanged schema and dispatch protocol.

The same text applies to both groups and all tasks. No function is nominated,
no call is compulsory, and either of the first two replies may be a call.
"""
from contextlib import contextmanager
import hashlib
import json
from unittest.mock import patch

import demand_aligned_observation as observation
from failure_evo import math_bounded_protocol as protocol
from failure_evo.contracts import fingerprint
from failure_evo.deadline_solver import DeadlineSolver
from request_time_guard import before_actor, actor_transport_guard

VERSION = 'shared-skill-complete-task-workflow-v1'
COMMON_WORKFLOW = (
    ' Use this common solving workflow: identify the complete requested target and all problem conditions; '
    'identify any subcalculation that a listed operation can perform and check its assumptions against '
    'those conditions before deciding whether to call it. Calling is optional: your own reasoning and '
    'calculation remain available. After a real tool return, distinguish the returned intermediate '
    'quantity from the full requested target and complete every remaining part of the reasoning. '
    'Before final submission, check that the submitted value agrees with the problem conditions, '
    'the calculation and the requested complete quantity. You may call in either of the first two '
    'requests; no preliminary work-only reply is required.')
REPLY_ADDITIONS = {
    4: (' Identify the complete target and conditions, then choose whether a listed operation fits '
        'a needed subcalculation. You may call immediately; a preliminary work reply is not required.'),
    3: (' If there is a real tool return, identify what it measures and what remains to solve. '
        'Recheck assumptions before any further optional call. This request still permits a call.'),
    2: (' Complete the whole requested quantity, including reasoning beyond any intermediate result; '
        'check that your submitted value follows your calculation.'),
    1: (' Privately verify the submitted value against all problem conditions and the complete target, '
        'including any remaining conversion from an intermediate quantity. Use the existing final-answer format.'),
}


@contextmanager
def scope():
    """Idempotent text scope over the already accepted delivery/feedback rules."""
    with observation.scope():
        system=protocol.SYSTEM+COMMON_WORKFLOW
        instructions={k:protocol.INSTRUCTIONS[k]+REPLY_ADDITIONS[k] for k in (4,3,2,1)}
        with patch.multiple(protocol,SYSTEM=system,INSTRUCTIONS=instructions):
            yield


def manifest():
    with scope():
        result=dict(version=VERSION,system=protocol.SYSTEM,
            system_sha256=hashlib.sha256(protocol.SYSTEM.encode('utf-8')).hexdigest(),
            reply_instructions={str(k):protocol.INSTRUCTIONS[k] for k in (4,3,2,1)},
            existing_schema_version=protocol.VERSION,
            body_fields=['version','problem','catalog','transcript','remaining_requests','reply_instruction','calls_allowed'],
            common_to_all_groups_and_tasks=True,forced_calls=False,named_target_function=False,
            preliminary_work_only_reply_required=False,first_two_requests_allow_call=True,
            scheduled_requests=4,tool_call_cap=2,output_tokens=4096)
    result['workflow_sha256']=fingerprint(result)
    return result


def check_messages(messages, expected):
    """Check the exact actual text, rather than a display-only prompt setting."""
    if expected!=manifest():
        raise ValueError('FROZEN_SHARED_WORKFLOW_IDENTITY_DRIFT')
    body=json.loads(messages[1]['content'])
    remaining=body['remaining_requests']
    if messages[0]!={'role':'system','content':expected['system']}:
        raise ValueError('SHARED_SYSTEM_NOT_IN_ACTUAL_REQUEST')
    if hashlib.sha256(messages[0]['content'].encode('utf-8')).hexdigest()!=expected['system_sha256']:
        raise ValueError('SHARED_SYSTEM_HASH_DRIFT')
    if body['reply_instruction']!=expected['reply_instructions'][str(remaining)]:
        raise ValueError('SHARED_REPLY_INSTRUCTION_NOT_IN_ACTUAL_REQUEST')
    if set(body)!=set(expected['body_fields']) or body['calls_allowed'] is not (remaining>=3):
        raise ValueError('EXISTING_SCHEMA_OR_CALL_WINDOW_DRIFT')
    return body


class Solver(DeadlineSolver):
    """Unchanged durable HTTP client plus exact shared-prompt and clock guards.

    The old training Solver re-enters its original prompt scope internally.
    Reuse its underlying DeadlineSolver directly so it cannot replace this
    explicitly frozen common text during validation or sending.
    """
    def __init__(self,*args,clock,expected_catalog,workflow_identity,**kwargs):
        super().__init__(*args,**kwargs)
        self.clock=clock;self.expected_catalog=expected_catalog
        self.workflow_identity=workflow_identity

    def generate_no_gold(self,*,messages,policy,request_id):
        body=check_messages(messages,self.workflow_identity)
        if body['catalog']!=self.expected_catalog:
            raise ValueError('GROUP_CATALOG_DRIFT')
        if policy.actor_requests!=4 or policy.tool_calls!=2 or policy.output_tokens!=4096:
            raise ValueError('UNCHANGED_ACTOR_BUDGET_REQUIRED')
        before_actor(self,request_id,self.clock)
        with scope(),actor_transport_guard(self.clock):
            return super().generate_no_gold(messages=messages,policy=policy,request_id=request_id)
