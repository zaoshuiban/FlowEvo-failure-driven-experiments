"""New opt-in controller: explicit probe example and isolated timeout recovery.

Rebind frozen function globals locally; never mutate a v3.1 module/class/global.
Layer A, provenance, numerical task handling and normal routes remain inherited.
No model client, paid runner or Future dataset loader is supplied here.
"""
import types
import subprocess
import time
from pathlib import Path
from . import compiled_v31 as old
from . import compiled_v32_executor as executor
from .spreadsheet_domain import canonical,EpisodeLimit

VERSION='compiled-v3.2-router-1'
PROBE_EXAMPLE={'kind':'probe','plan':{'inspection':'Read sheet names and dimensions from the original workbook; do not write files.'},
    'script':"import openpyxl\nw = openpyxl.load_workbook('/input/input.xlsx', read_only=True)\nprint([(s.title, s.max_row, s.max_column) for s in w.worksheets])\nw.close()",'public_checks':[]}


def build_compiled_request(public,history,index,probe,repairs,remaining_input,remaining_output,locked):
    wire,bound=old.build_compiled_request(public,history,index,probe,repairs,remaining_input,remaining_output,locked)
    system=wire['messages'][0]['content'].replace('Compiled-v3.1:', 'Compiled-v3.2:',1)
    system+='\nPLAN MUST ALWAYS BE A JSON OBJECT, never a prose string. '
    if index==0:
        system+='Complete legal read-only probe example (available only at request_index=0): '+canonical(PROBE_EXAMPLE)
    else:
        system+='Only kind=workflow is legal now; do additional inspection inside the complete workflow script.'
    wire['messages'][0]['content']=system
    plan=wire['tools'][0]['function']['parameters']['properties']['plan']
    plan['properties']['inspection']={'type':'string','description':'Read-only inspection plan for the optional request-0 probe.'}
    plan['description']='JSON object, not a string. Probe: {"inspection":"read-only checks"}. Workflow: {"output_file":"/workspace/output.xlsx","verification":"public checks"}.'
    upper=len(canonical(wire).encode())+256
    if upper>min(remaining_input,96000):raise EpisodeLimit('INPUT_BUDGET')
    bound.update(input_token_upper=upper,controller=VERSION)
    return wire,bound


def _bind(fn,overrides):
    return types.FunctionType(fn.__code__,dict(fn.__globals__,**overrides),fn.__name__,fn.__defaults__,fn.__closure__)


_run_compiled=_bind(old.run_compiled,{'build_compiled_request':build_compiled_request})


def run_compiled(public,session,request,archive,guard,state,lock):
    result,events=_run_compiled(public,session,request,archive,guard,state,lock)
    if getattr(session,'timeout_cleanup_failure',None) and result.get('reason')!='EXECUTOR_TERMINAL':
        # A failed probe may also change the workspace. Timeout isolation must
        # precede the legacy PROBE_READONLY_CONTRACT -> Direct fallback branch.
        original=dict(result)
        result.update(status='INCOMPLETE',reason='EXECUTOR_TERMINAL')
        (Path(archive)/'Timeout_Isolation_Priority.json').write_text(canonical({'original':original,'result':result}))
    return result,events


def run_router(public,source,pool,request,archive,meter=None):
    sessions=[];began=time.monotonic()
    class Session(executor.CompiledEpisode):
        def __init__(self,*a,**kw):
            super().__init__(*a,**kw);sessions.append(self)
    v2=types.SimpleNamespace(**(vars(old.v2)|{'CompiledEpisode':Session}))
    router=_bind(old.run_router,{'v2':v2,'run_compiled':run_compiled,'VERSION':VERSION})
    try:
        result=router(public,source,pool,request,archive,meter)
    except (OSError,subprocess.TimeoutExpired) as exc:
        if not any(getattr(s,'timeout_cleanup_failure',None) for s in sessions):raise
        # Context-exit disposal may itself fail when Docker is unavailable.
        # Still classify health/isolation; never swallow model-send errors.
        result={'status':'INCOMPLETE','reason':'EXECUTOR_TERMINAL','controller':VERSION,
                'context_exit_error':{'type':type(exc).__name__,'message':str(exc)},
                'usage_accounting':'Use original ledger and archived requests; no estimated success.'}
    failed=[s for s in sessions if getattr(s,'timeout_cleanup_failure',None)]
    if failed and result['status']=='INCOMPLETE' and result.get('reason')=='EXECUTOR_TERMINAL':
        def recover():return executor.recover_episode([s.name for s in sessions],pool.image,Path(archive)/'executor_recovery')
        # One logical recovery dispatch, including one tiny echo-container
        # attempt; all control-plane CLI calls and wall time have raw receipts.
        started=time.monotonic();evidence=meter('executor_recovery',VERSION,recover) if meter else recover()
        result.update(executor_recovery=evidence,timeout_cleanup_failures=[s.timeout_cleanup_failure for s in failed],
            recovery_dispatches=1,recovery_container_attempts=1,recovery_wall_seconds=time.monotonic()-started)
    result['wall_seconds']=time.monotonic()-began
    result['batch_action']=executor.batch_action(result)
    (Path(archive)/'Locked_v32.json').write_text(canonical(result))
    return result


run_batch=executor.run_batch
