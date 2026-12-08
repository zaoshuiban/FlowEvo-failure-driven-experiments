"""Independent Compiled-v2 controller. No model client, scorer or skill package.

Old wf_sb21_runtime is imported unchanged. This version makes optional probe
availability explicit, preserves previous artifacts, and requires a fresh
artifact AND exit=0 for official submission. No private feedback is consumed.
"""
import ast
import copy
import json
from pathlib import Path, PurePosixPath
import shlex
import subprocess
from . import wf_sb21_runtime as old
from .spreadsheet_domain import canonical, digest, EpisodeLimit
from .runtime import BudgetExhausted

VERSION = 'compiled-v2-20261207'


class DeliveryError(ValueError):
    def __init__(self, code, path, rule, actual=None):
        self.detail = dict(error_code=code, expected_path=path,
                           expected_rule=rule, actual_value=actual)
        super().__init__(canonical(self.detail))


def normalize_delivery(value, index):
    """One explicit output alias; never infer a path from code or prose."""
    if not isinstance(value, dict) or set(value) != {'kind', 'plan', 'script'}:
        raise DeliveryError('DELIVERY_FIELDS', '/', 'exact keys: kind, plan, script',
                            list(value) if isinstance(value, dict) else type(value).__name__)
    value = copy.deepcopy(value)
    plan = value['plan']; kind = value['kind']; changes = []
    if kind not in (('probe', 'workflow') if index == 0 else ('workflow',)):
        raise DeliveryError('PROBE_ONLY_FIRST', '/kind',
                            'workflow only after request 0; inspect within the complete workflow script', kind)
    if not isinstance(plan, dict):
        raise DeliveryError('PLAN_TYPE', '/plan', 'object', type(plan).__name__)
    if not isinstance(value['script'], str) or not value['script'].strip():
        raise DeliveryError('SCRIPT_TYPE', '/script', 'nonempty complete Python source')
    try:
        ast.parse(value['script'])
    except SyntaxError as e:
        raise DeliveryError('PYTHON_SYNTAX', '/script', 'valid Python',
                            {'line': e.lineno, 'offset': e.offset, 'message': e.msg}) from e
    if kind == 'workflow':
        if 'output' in plan and 'output_file' not in plan and isinstance(plan['output'], str):
            plan['output_file'] = plan.pop('output')
            changes.append({'from': '/plan/output', 'to': '/plan/output_file',
                            'value': plan['output_file'], 'rule': 'exact_unambiguous_alias_v1'})
        elif 'output' in plan and plan.get('output_file') != plan['output']:
            raise DeliveryError('OUTPUT_PATH_CONFLICT', '/plan/output_file',
                                'one unambiguous output declaration', plan)
        out = plan.get('output_file')
        if not isinstance(out, str):
            raise DeliveryError('OUTPUT_PATH_MISSING', '/plan/output_file',
                                'absolute .xlsx file under /workspace, outside history', out)
        p = PurePosixPath(out)
        if (not p.is_absolute() or not p.is_relative_to('/workspace') or '..' in p.parts
                or p.suffix != '.xlsx' or len(p.parts) < 3
                or p.parts[2] in ('history', '.compiled_v2')):
            raise DeliveryError('OUTPUT_PATH_INVALID', '/plan/output_file',
                                'absolute /workspace/*.xlsx; no traversal or controller/history paths', out)
    return value, changes


def build_request(public, history, index, probe_used, repairs, remaining_input, remaining_output):
    wire, bound = old.compiled_request(public, False, history,
                    remaining_input=remaining_input, remaining_output=remaining_output)
    tool = copy.deepcopy(old.COMPILE_TOOL)
    params = tool['function']['parameters']
    params['properties']['kind']['enum'] = ['probe', 'workflow'] if index == 0 else ['workflow']
    params['properties']['plan'] = {
        'type': 'object',
        'properties': {
            'output_file': {'type': 'string', 'description': 'Absolute /workspace/*.xlsx output for a full workflow.'},
            'verification': {'type': 'string', 'description': 'Checks of public task requirements executed in the script.'}},
        'description': 'For workflow, explicitly provide output_file and describe verification. Probe only needs an inspection plan.'}
    if index:
        params['properties']['plan']['required'] = ['output_file']
    tool['function']['description'] = ('First request: optional read-only Python probe OR complete workflow.' if index == 0
        else 'Only complete workflow now. Further inspection belongs inside the workflow script; no separate probe.')
    wire['tools'] = [tool]
    wire['messages'][0]['content'] += (
        '\nCOMPILED-V2 DELIVERY: Workflow example: {"kind":"workflow","plan":'
        '{"output_file":"/workspace/output.xlsx","verification":"Describe and execute public checks"},'
        '"script":"Complete Python script that saves the declared workbook and exits zero after checks"}.'
        '\nThe example is a structure, not source to copy literally. A probe can use plan={"inspection":"..."} '
        'and needs no output_file. It is available ONLY on request 0. After that, additional inspection must '
        'be part of the complete workflow script, not a separate probe.'
        '\nBefore EACH workflow attempt, the controller moves any existing declared output into '
        '/workspace/history/attempt_<n>_<filename> and clears the declared output path. '
        'WF_PREVIOUS_OUTPUT points to that preserved copy when present; WF_OUTPUT_PATH is the declared path. '
        'Use immutable /input or an explicitly preserved copy as input; write a fresh declared workbook. '
        'Printing an existing workbook is not delivery. Only exit=0 AND a fresh readable declared workbook '
        'can SUBMIT. Nonzero exit after repairs is a formal failure even if a workbook exists.'
        f'\n[Controller State] request_index={index}; probe_used={probe_used}; repairs_used={repairs}; '
        f'allowed_kind={"probe or workflow" if index == 0 else "workflow only"}; '
        f'request_limit={3+probe_used if index else "3 without probe, 4 with initial probe"}.')
    size = len(canonical(wire).encode()) + 256
    if size > min(remaining_input, 96000) or remaining_output <= 0:
        raise EpisodeLimit('INPUT_OR_OUTPUT_BUDGET')
    wire['max_tokens'] = min(wire['max_tokens'], remaining_output)
    bound.update(input_token_upper=size, controller=VERSION)
    return wire, bound


# This wrapper does no domain solving and does not change the Actor source.
# It records existence/removal BEFORE execution; equality of output hashes is
# not used as a freshness test (rewriting identical correct bytes is legal).
WRAPPER = r'''import hashlib,json,os,pathlib,subprocess,sys,time
spec=json.loads(sys.argv[1]); p=pathlib.Path(spec['output']); root=pathlib.Path('/workspace')
audit=root/'.compiled_v2'; audit.mkdir(exist_ok=True)
rec={'attempt':spec['attempt'],'output_path':str(p),'script_sha256':hashlib.sha256(spec['script'].encode()).hexdigest(),'started_ns':time.time_ns(),'fresh':False}
receipt=audit/('attempt_%03d.json'%spec['attempt'])
def save():
 tmp=receipt.with_suffix('.tmp');tmp.write_text(json.dumps(rec));os.replace(tmp,receipt)
try:
 if p.is_symlink() or not p.parent.resolve().is_relative_to(root):raise ValueError('OUTPUT_SYMLINK_OR_ESCAPE')
 hist=root/'history';hist.mkdir(exist_ok=True)
 if hist.is_symlink() or not hist.resolve().is_relative_to(root):raise ValueError('HISTORY_ESCAPE')
 prior=hist/('attempt_%03d_'%spec['attempt']+p.name)
 if prior.exists():raise ValueError('ATTEMPT_HISTORY_CONFLICT')
 if p.exists():
  if not p.is_file():raise ValueError('OUTPUT_NOT_REGULAR')
  rec['previous_sha256']=hashlib.sha256(p.read_bytes()).hexdigest();os.replace(p,prior);rec['previous_path']=str(prior)
 rec['cleared_before_execution']=not p.exists();save()
 script=root/('wf_compiled_v2_%03d.py'%spec['attempt']);script.write_bytes(spec['script'].encode())
 env=dict(os.environ,WF_OUTPUT_PATH=str(p),WF_PREVIOUS_OUTPUT=rec.get('previous_path',''))
 code=subprocess.run([sys.executable,str(script)],env=env).returncode
 rec['script_exit_code']=code;rec['finished_ns']=time.time_ns()
 rec['fresh']=p.is_file() and not p.is_symlink() and p.resolve().is_relative_to(root)
 if rec['fresh']:
  rec['output_sha256']=hashlib.sha256(p.read_bytes()).hexdigest();rec['output_size']=p.stat().st_size;rec['output_mtime_ns']=p.stat().st_mtime_ns
 save();sys.exit(code if code>=0 else 128-code)
except Exception as e:
 rec['controller_error']=type(e).__name__+':'+str(e);save();raise
'''


class CompiledEpisode(old.CompiledEpisode):
    def execute_workflow(self, script, output, attempt):
        spec = canonical({'script': script, 'output': output, 'attempt': attempt})
        result = self.bash('python -c '+shlex.quote(WRAPPER)+' '+shlex.quote(spec))
        receipt = {'attempt': attempt, 'fresh': False, 'status': 'RECEIPT_UNAVAILABLE'}
        if not result.get('terminal'):
            p = subprocess.run(['docker', 'exec', self.name, 'cat',
                                f'/workspace/.compiled_v2/attempt_{attempt:03}.json'],
                               capture_output=True, timeout=min(5, max(1, self.remaining)))
            if p.returncode == 0:
                receipt = json.loads(p.stdout)
        (self.archive/f'Fresh_Output_{attempt:03}.json').write_text(canonical(receipt))
        return result, receipt


def run(public, session, request, archive):
    archive = Path(archive); archive.mkdir(parents=True, exist_ok=False)
    history=[]; requests=repairs=probe=ins=outs=attempt=0; events=[]
    locked={'status':'FAIL','reason':'NO_DELIVERY'}
    while requests < 3+probe:
        try:
            wire,bound=build_request(public,history,requests,probe,repairs,200000-ins,32000-outs)
            (archive/f'request_{requests}.json').write_text(canonical(wire))
            raw=request(wire,bound,requests)
        except EpisodeLimit as e:
            locked={'status':'FAIL','reason':str(e)};break
        except BudgetExhausted as e:
            locked={'status':'INCOMPLETE','reason':str(e)};break
        index=requests;requests+=1
        (archive/f'response_{index}.json').write_text(canonical(raw))
        usage=raw['usage'];ins+=usage['prompt_tokens'];outs+=usage['completion_tokens']
        assert usage['prompt_tokens']<=bound['input_token_upper'] and usage['completion_tokens']<=wire['max_tokens'],'USAGE_EXCEEDS_RESERVE'
        msg=raw['choices'][0]['message'];call_id='invalid';artifact=None;receipt={};kind='workflow';error=None
        plan={};value=None
        try:
            if raw['choices'][0].get('finish_reason') not in ('stop','tool_calls'):
                raise DeliveryError('INCOMPLETE_DELIVERY','/finish_reason','stop or tool_calls')
            calls=msg.get('tool_calls',[])
            if len(calls)!=1 or calls[0]['function']['name']!='deliver_workflow':
                raise DeliveryError('CALL_SHAPE','/tool_calls','exactly one deliver_workflow call')
            call=calls[0];call_id=call['id']
            value,changes=normalize_delivery(old.common.old.strict_json(call['function']['arguments']),index)
            plan=value['plan'];kind=value['kind']
            events.extend({'event':'delivery_normalization','request':index,**c} for c in changes)
            if kind=='probe':
                probe=1;before=session.workspace_state()
                script=f'/workspace/wf_compiled_probe_{index}.py'
                cmd='python -c '+shlex.quote('import pathlib; pathlib.Path('+repr(script)+').write_bytes('+repr(value['script'].encode())+')')+' && python '+shlex.quote(script)
                feedback=session.bash(cmd);after=session.workspace_state()
                def books(state):
                    return {x['path']:x.get('content_sha256') for x in state.get('files',[]) if x['path'].endswith('.xlsx')}
                if before.get('status')!='COMPLETE' or after.get('status')!='COMPLETE' or books(before)!=books(after):
                    events.append({'event':'probe_contract_violation','request':index})
                    locked={'status':'FAIL','reason':'PROBE_READONLY_CONTRACT'};break
                events.append({'event':'compile_execute','request':index,'kind':kind,'feedback_status':feedback['status']})
                if feedback.get('terminal'):
                    locked={'status':'INCOMPLETE','reason':'PROBE_EXECUTOR_TERMINAL'};break
                history.extend([msg,{'role':'tool','tool_call_id':call_id,'content':canonical(feedback)}]);continue
            feedback,receipt=session.execute_workflow(value['script'],plan['output_file'],attempt);attempt+=1
            fresh=(receipt.get('cleared_before_execution') is True and receipt.get('fresh') is True
                   and receipt.get('output_path')==plan['output_file']
                   and receipt.get('script_sha256')==__import__('hashlib').sha256(value['script'].encode()).hexdigest())
            if fresh:
                artifact=session.artifact(plan['output_file'])
                if artifact and digest(artifact)!=receipt.get('output_sha256'):
                    raise RuntimeError('ARTIFACT_IDENTITY_CONFLICT')
                if artifact:
                    snapshot=archive/f'attempt_{attempt-1:03}.xlsx'
                    __import__('shutil').copyfile(artifact,snapshot);artifact=snapshot
            feedback=dict(feedback,controller_artifact={'fresh':fresh,'readable':bool(artifact),
                'previous_path':receipt.get('previous_path'),'reason':None if fresh and artifact else 'NO_FRESH_OUTPUT' if not fresh else 'INVALID_WORKBOOK'})
            events.append({'event':'compile_execute','request':index,'attempt':attempt-1,'kind':kind,
                           'feedback_status':feedback['status'],'exit_code':feedback.get('exit_code'),
                           'fresh':fresh,'readable':bool(artifact),'receipt':receipt})
        except (ValueError,KeyError,TypeError,AssertionError,SyntaxError) as e:
            error=e.detail if isinstance(e,DeliveryError) else {'error_code':type(e).__name__,'message':str(e)}
            feedback={'status':'DELIVERY_CONTRACT_ERROR','exit_code':1,'diagnostic':error}
            events.append({'event':'compile_parse_error','request':index,'error':error})
        decision=old.repair_decision(exit_code=feedback.get('exit_code'),readable=bool(artifact),
            timeout=feedback.get('status')=='TIMEOUT',tool_error=error is not None,
            repairs=repairs,requests=requests,probe_used=probe,
            budget_ok=ins<200000 and outs<32000 and session.remaining>=640 and session.calls<128 and not feedback.get('terminal'))
        events.append({'event':'repair_trigger','request':index,'decision':decision,
                       'stdout_not_used_to_trigger':True,'self_check_declared':bool(plan.get('verification'))})
        if decision=='REPAIR':
            repairs+=1
            if error:
                history.append({'role':'user','content':'Common delivery contract rejected: '+canonical(feedback)})
            else:
                history.extend([msg,{'role':'tool','tool_call_id':call_id,'content':canonical(feedback)}])
            continue
        if decision=='SUBMIT' and artifact and feedback.get('exit_code')==0:
            locked={'status':'LOCKED_UNSCORED','execution_decision':'SUBMIT','exit_code':0,
                    'fresh_output':True,'output_path':str(artifact),'output_sha256':digest(artifact)}
        else:
            locked={'status':'FAIL','reason':decision,'exit_code':feedback.get('exit_code'),
                    'artifact_failure':feedback.get('controller_artifact'),
                    'diagnostic_artifact_path':str(artifact) if artifact else None,
                    'diagnostic_artifact_not_officially_scored':True}
        break
    locked.update(requests=requests,repairs=repairs,probe_used=probe,input_tokens=ins,output_tokens=outs,
                  tool_calls=session.calls,controller=VERSION)
    (archive/'Locked.json').write_text(canonical(locked))
    (archive/'Controller_Events.json').write_text(canonical(events))
    return locked
