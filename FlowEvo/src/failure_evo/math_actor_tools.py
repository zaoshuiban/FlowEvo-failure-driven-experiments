"""Default-off public Actor protocol and bounded frozen-function dispatch.

No mathematical algorithm, problem parser, reference answer or private scorer.
"""
import ast
import fcntl
import json
import time
from pathlib import Path
from failure_evo.contracts import canonical, fingerprint
from failure_evo.evidence import EvidenceStore
from failure_evo.skill_runtime import (bundle_from_cards, check_source,
                                      check_development_permission, sha)
from failure_evo.artifact_import import validate_contract

VERSION = 'actor_tools_v1'
SYSTEM = ('Solve the public mathematical problem. You may use only the listed computation operations. '
          'Their results are computations, not final answers to the problem. Choose whether each operation '
          'fits the requested quantity. Return exactly one JSON object: '
          '{"action":"call","operation_id":"listed ID","arguments":{...}} or '
          '{"action":"final","answer":"complete final answer"}. '
          'Every continuation or correction consumes the same request budget. '
          'When final_required is true, you must submit final; tool calls are unavailable. '
          'No external correctness feedback is provided.')

def validate_json_value(value, schema):
    kind=schema.get('type')
    types={'object':dict,'array':list,'string':str,'integer':int,'number':(int,float),'boolean':bool,'null':type(None)}
    if kind not in types or not isinstance(value,types[kind]) or kind in {'integer','number'} and isinstance(value,bool):
        raise ValueError('ARGUMENT_TYPE')
    if 'enum' in schema and value not in schema['enum']:raise ValueError('ARGUMENT_ENUM')
    if kind=='object':
        props=schema.get('properties', {})
        if set(value)-set(props) or not set(schema.get('required',props))<=set(value):raise ValueError('ARGUMENT_KEYS')
        for k,v in value.items():validate_json_value(v,props[k])
        for combination in schema.get('forbidden_properties_combinations',[]):
            if all(k in value and value[k]==v for k,v in combination.items()):
                raise ValueError('ARGUMENT_FORBIDDEN_COMBINATION')
    elif kind=='array':
        if not schema.get('minItems',0)<=len(value)<=schema.get('maxItems',100):raise ValueError('ARGUMENT_LENGTH')
        for v in value:validate_json_value(v,schema['items'])
        if schema.get('uniqueItems') and len({canonical(v) for v in value})!=len(value):
            raise ValueError('ARGUMENT_DUPLICATE_ITEMS')
    elif kind in {'integer','number'}:
        if not schema.get('minimum',-10**12)<=value<=schema.get('maximum',10**12):raise ValueError('ARGUMENT_RANGE')
    elif kind=='string' and len(value)>schema.get('maxLength',4096):raise ValueError('ARGUMENT_LENGTH')

def parse_action(text):
    if not isinstance(text,str) or len(text.encode())>32768:raise ValueError('ACTION_SIZE')
    action=json.loads(text)
    if not isinstance(action,dict):raise ValueError('ACTION_OBJECT_REQUIRED')
    if action.get('action')=='call':
        if set(action)!={'action','operation_id','arguments'} or not isinstance(action['operation_id'],str) or not isinstance(action['arguments'],dict):
            raise ValueError('CALL_FORMAT')
    elif action.get('action')=='final':
        if set(action)!={'action','answer'} or not isinstance(action['answer'],str) or not action['answer'].strip():
            raise ValueError('FINAL_FORMAT')
    else:raise ValueError('UNKNOWN_ACTION')
    return action

def actor_messages(task, catalog, transcript, *, remaining_requests, version=VERSION, system=SYSTEM):
    from code_math.no_gold import PublicMathTask
    if not isinstance(task,PublicMathTask):raise TypeError('PUBLIC_TASK_REQUIRED')
    body=dict(version=version,problem=task.problem,catalog=catalog,transcript=transcript,
              remaining_requests=remaining_requests,final_required=remaining_requests==1)
    messages=[dict(role='system',content=system),dict(role='user',content=canonical(body))]
    validate_actor_messages(messages,version=version,system=system)
    return messages

def validate_actor_messages(messages, *, version=VERSION, system=SYSTEM):
    if (len(messages)!=2 or any(set(m)!={'role','content'} or not isinstance(m['content'],str) for m in messages)
            or messages[0]!={'role':'system','content':system} or messages[1]['role']!='user'):
        raise ValueError('UNFROZEN_ACTOR_TEMPLATE')
    body=json.loads(messages[1]['content'])
    if set(body)!={'version','problem','catalog','transcript','remaining_requests','final_required'} or body['version']!=version:
        raise ValueError('NONPUBLIC_ACTOR_PROJECTION')
    if not isinstance(body['problem'],str) or not 1<=len(body['problem'])<=24000:raise ValueError('PUBLIC_PROBLEM_BOUND')
    n=body['remaining_requests']
    if type(n) is not int or not 1<=n<=8 or body['final_required'] is not (n==1):raise ValueError('ACTOR_BUDGET_PROJECTION')
    if not isinstance(body['catalog'],list) or len(body['catalog'])>8:raise ValueError('CATALOG_BOUND')
    for c in body['catalog']:
        if set(c)!={'operation_id','source_sha256','contract_sha256','contract'}:raise ValueError('NONPUBLIC_CATALOG_FIELD')
        validate_contract(c['contract'])
        if fingerprint(c['contract'])!=c['contract_sha256']:raise ValueError('CATALOG_CONTRACT_DRIFT')
    if not isinstance(body['transcript'],list) or len(body['transcript'])>7:raise ValueError('TRANSCRIPT_BOUND')
    for row in body['transcript']:
        if set(row)!={'actor','feedback'} or not isinstance(row['actor'],str):raise ValueError('NONPUBLIC_TRANSCRIPT')
        f=row['feedback']
        if not isinstance(f,dict) or set(f)-{'status','operation_id','source_sha256','value','error'}:
            raise ValueError('NONPUBLIC_TOOL_FEEDBACK')
    if len(canonical(body).encode())>120000:raise ValueError('PUBLIC_TRANSCRIPT_SIZE')
    return body

class FrozenOperationRuntime:
    """Uses existing DockerWorker positional API without modifying module bytes.

    Scope: JSON parameters on top-level positional functions, stdlib-only module.
    Keyword-only/variadic signatures and external dependency bundles fail closed.
    """
    def __init__(self, cards, *, permission, run_id, task_id, backend, journal, budget=None):
        self.cards={c['primitive_id']:c for c in cards}
        self.permission=permission;self.run_id=run_id;self.task_id=task_id;self.backend=backend
        self.events=EvidenceStore(journal);self.catalog=[]
        self.budget=budget
        for c in cards:
            bundle_from_cards([c],development_permission=permission,run_id=run_id,task_id=task_id)
            if c.get('executable_dependencies', {}).get('modules'):raise ValueError('MATH_DEPENDENCY_EXECUTION_NOT_READY')
            contract=c['operation_contracts'][c['helper_name']];validate_contract(contract)
            self.catalog.append(dict(operation_id=c['primitive_id'],source_sha256=c['source_sha256'],
                contract_sha256=fingerprint(contract),contract=contract))
        self.catalog.sort(key=lambda x:x['operation_id'])

    def invoke(self, action, *, call_id):
        # One durable permission account even if two host callers race.
        with self.events.path.with_suffix('.tool.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX)
            return self._invoke(action,call_id=call_id)

    def _invoke(self, action, *, call_id):
        op=action['operation_id'];c=self.cards.get(op)
        if c is None:return dict(status='DENIED',operation_id=op,error='UNKNOWN_OPERATION')
        try:
            check_development_permission(c,self.permission,run_id=self.run_id,task_id=self.task_id)
            source=Path(c['code_path']).read_text()
            if sha(source)!=c['source_sha256']:raise ValueError('FROZEN_SOURCE_DRIFT')
            check_source(source)
            contract=c['operation_contracts'][c['helper_name']];args=action['arguments']
            validate_json_value(args,contract['input_schema'])
            for rel in contract.get('length_relations',[]):
                if set(rel)!={'left','right','offset'} or len(args[rel['left']])!=len(args[rel['right']])+rel['offset']:
                    raise ValueError('ARGUMENT_LENGTH_RELATION')
            node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name==c['helper_name'])
            if node.args.vararg or node.args.kwarg or node.args.kwonlyargs:raise ValueError('SIGNATURE_NOT_SUPPORTED')
            names=[a.arg for a in node.args.posonlyargs+node.args.args]
            if set(args)!=set(names):raise ValueError('ALL_DECLARED_PARAMETERS_REQUIRED')
        except (ValueError,KeyError,TypeError) as exc:
            return dict(status='DENIED',operation_id=op,error=str(exc)[:160])
        identity=dict(call_id=call_id,run_id=self.run_id,task_id=self.task_id,operation_id=op,
                      source_sha256=c['source_sha256'],contract_sha256=fingerprint(contract),
                      arguments=action['arguments'],permission_sha256=fingerprint(self.permission),
                      worker_manifest=self.backend.manifest())
        rows=self.events.records();old=[r for r in rows if r['payload'].get('call_id')==call_id]
        if old:
            starts=[r['payload'] for r in old if r['kind']=='FROZEN_CALL_STARTED']
            done=[r['payload'] for r in old if r['kind']=='FROZEN_CALL_FINISHED']
            if starts!=[identity]:raise PermissionError('TOOL_REPLAY_IDENTITY_DRIFT')
            if len(done)!=1:raise RuntimeError('UNKNOWN_TOOL_EXECUTION_NO_REISSUE')
            if self.budget and (self.budget.request_state(call_id) or {}).get('status')!='settled':
                raise RuntimeError('TOOL_USAGE_UNSETTLED_NO_REISSUE')
            return done[0]['public_result']
        spent=sum(r['kind']=='FROZEN_CALL_STARTED' and r['payload']['run_id']==self.run_id for r in rows)
        if spent>=self.permission['max_calls']:return dict(status='DENIED',operation_id=op,error='TOOL_BUDGET_EXHAUSTED')
        self.events.append('FROZEN_CALL_STARTED',identity,time.time())
        if self.budget:self.budget.tool(job_id=self.task_id,capability='frozen-math-entry',request_id=call_id,request_hash=fingerprint(identity))
        began=time.monotonic()
        with self.backend(c['code_path']) as worker:
            raw=worker.call(dict(mode='function',function=c['helper_name'],args=[args[k] for k in names],timeout=5))
        elapsed=time.monotonic()-began
        public=dict(status=raw['status'],operation_id=op,source_sha256=c['source_sha256'])
        if raw['status']=='OK' and len(canonical(raw.get('value')).encode())<=8192:public['value']=raw['value']
        else:
            if raw['status']=='OK':public['status']='OUTPUT_LIMIT'
            public['error']=str(raw.get('error',public['status']))[:512]
        self.events.append('FROZEN_CALL_FINISHED',dict(call_id=call_id,public_result=public,
            seconds=elapsed,worker_seconds=raw.get('seconds',0),worker_status=raw['status']),time.time())
        if self.budget:self.budget.settle(call_id,tool_milliseconds=int(elapsed*1000),cost_microusd=0)
        return public

def solve_actor_tools(controller, task, episode_id):
    policy=controller.policy;runtime=controller.tools
    parser=parse_action
    bounded=policy.mode=='actor_tools_diagnostic_v2'
    diagnostic=policy.mode in {'actor_tools_diagnostic_v1','actor_tools_diagnostic_v2'}
    scalar=policy.mode in {'actor_tools_v2','actor_tools_diagnostic_v1','actor_tools_diagnostic_v2'}
    if scalar:
        from failure_evo.math_scalar_protocol import parse_action as parser, FORMAT_FEEDBACK
    if bounded:
        from failure_evo import math_bounded_protocol as fixed
    elif diagnostic:
        from failure_evo import math_diagnostic_protocol as fixed
    catalog=runtime.catalog if runtime is not None else []
    draft=None
    responses=[];transcript=[];calls=[];final=None;explanation=None;invalid_final=False
    for step in range(policy.actor_requests):
        remaining=policy.actor_requests-step
        from code_math.no_gold import solver_messages
        messages=solver_messages(task,profile=policy.mode,catalog=catalog,transcript=transcript,remaining_requests=remaining)
        response=controller.client.generate_no_gold(messages=messages,policy=policy,request_id=f'{episode_id}/s{step}')
        responses.append(response)
        try:action=fixed.parse_action(response['text'],remaining_requests=remaining) if diagnostic else parser(response['text'])
        except (ValueError,TypeError,KeyError):
            if scalar:
                try:
                    label=json.loads(response['text']).get('action')
                    invalid_final=invalid_final or (remaining==1 and label in {'answer','draft','final'} if bounded else label=='final')
                except (ValueError,AttributeError,TypeError):pass
            feedback=dict(status='FORMAT_ERROR',error=fixed.format_feedback(remaining) if diagnostic else FORMAT_FEEDBACK if scalar else 'Return one JSON call or final object in the declared format.')
        else:
            if action['action']=='final' or bounded and remaining==1 and action['action']=='answer':
                final=action['answer'];explanation=action.get('explanation');break
            if diagnostic and action['action'] in {'work','draft','answer'}:
                if remaining==2 and action['action'] in {'draft','answer'}:draft=action
                feedback=dict(status='UNVERIFIED_WORK_RECORDED',error='Continue the fixed schedule. No correctness check has been performed.')
            elif remaining==1:feedback=dict(status='DENIED',error='FINAL_REQUEST_SLOT_RESERVED')
            elif len(calls)>=policy.tool_calls:feedback=dict(status='DENIED',error='EPISODE_TOOL_BUDGET_EXHAUSTED')
            elif runtime is None:feedback=dict(status='DENIED',error='NO_OPERATIONS_AVAILABLE')
            else:
                feedback=runtime.invoke(action,call_id=f'{episode_id}/tool{step}')
                calls.append(feedback)
        # Only the Actor's own output and explicitly projected public feedback.
        transcript.append(fixed.public_record(response['text'],feedback) if bounded else dict(actor=response['text'][:32768],feedback=feedback))
    result=dict(final_output='The answer is '+final if final is not None else '',
                actor_status='FINAL_SUBMITTED' if final is not None else 'ACTOR_BUDGET_EXHAUSTED',
                selection='actor_final' if final is not None else 'no_final',responses=responses,
                operator_events=calls,public_transcript=transcript,
                model_calls=len(responses),input_tokens=sum(r['usage']['prompt_tokens'] for r in responses),
                output_tokens=sum(r['usage']['completion_tokens'] for r in responses),
                reasoning_tokens=sum(r.get('reasoning_tokens',0) for r in responses),
                tool_seconds=0,fallback=False)
    if scalar:
        result.update(final_answer=final,explanation=explanation,
            delivery_status='VALID_FINAL' if final is not None else ('INVALID_FINAL_FORMAT' if invalid_final else 'NO_FINAL'),
            execution_status='COMPLETE' if final is not None else 'BUDGET_STOP')
    if diagnostic:
        result.update(scheduled_requests=4,draft_answer=draft['answer'] if draft else None,
                      draft_explanation=draft.get('explanation') if draft else None,
                      draft_delivery_status='VALID_DRAFT' if draft else 'NO_VALID_DRAFT',
                      final_check_request_id=f'{episode_id}/s3',
                      only_final_slot_locked=True)
    if bounded:
        result['public_record_policy']=dict(version=fixed.RECORD_VERSION,max_record_wire_bytes=fixed.RECORD_WIRE_BYTES,
            raw_response_archive='existing requests.jsonl and response_cache.jsonl; unmodified full text')
    return result
