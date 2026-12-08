"""Explicit HOST policy around unchanged learned v5 code; opt-in, never global.

Always-loaded instructions are guidance, not proof of semantic compliance.
The production invoker enforces the two-DECLINE handoff on its own invocation
path; general Python remains available. This is not a malicious-code boundary.
"""
import copy,hashlib,json
from pathlib import Path
from . import workflow_skill_package as old
from . import spreadsheet_domain_v22 as common
from .workflow_delivery_v5 import parse_delivery,interface,FORMULA
from .spreadsheet_domain import canonical,EpisodeLimit

VERSION='workflow-host-interface-v5.1'
POLICY={'version':VERSION,'authorship':'HOST_ENGINEERING_NOT_NEW_TEACHER_LEARNING',
    'always_loaded_l2':True,'consecutive_decline_limit':2,'allow_excel_errors_default':False,
    'unchanged_model_code':True,'assertion_provenance':'Actor responsibility; host does not infer task meaning or expected values.'}
SHARED='\nUse only public examples or independent public derivations for expected values. Do not change an expected value merely to match an observed output. Resolve unmet task requirements before finish; a verifier OK is not whole-task correctness.'

def guide():
    ex=interface()['example']['request']
    return ('Always-loaded workflow: verify_formulas only. Kinds: equals, blank_allowed, nonblank, bounds. '
        'workbook_path/baseline_path/output_path are .xlsx; output_path is a distinct diagnostic workbook copy. '
        'JSON diagnostics use stdout redirection to a separate .json path, never output_path. '
        'Example uses a public synthetic fixture, not the current task: '+canonical(ex)+
        '\nWrite adapted public arguments to /workspace/call.json; run python /skills/invoke.py '
        +FORMULA+' /workspace/call.json > /workspace/check_diagnostics.json, then read that JSON. '
        'Inspect cache_values, cache_stats, issues and all remaining requirements. '
        'Default allow_excel_errors=false: target Excel errors block OK even for nonblank. '
        'Use true only when the public task explicitly requires those error values, never to force OK. '
        'After two consecutive DECLINE results stop this skill and finish with native Python within the SAME budget; '
        'changing arguments does not reset the counter and a third invocation is blocked. '
        'Expected assertions must come from public examples or independent derivations, with public_basis. '
        'After observed differs from expected, fix formula/calculation, not expected to obtain OK. '
        'If the assertion itself was mistaken, return to native Python and establish an independent public basis; '
        'do not use the tool output as its own reference. Neither these instructions nor OK proves semantic correctness.')

# Executed in the existing offline container. No credentials, dataset or gold.
HELPER=r'''import json,pathlib
from openpyxl import load_workbook
from openpyxl.cell.cell import ERROR_CODES
from openpyxl.utils.cell import range_boundaries
VERSION='workflow-host-interface-v5.1'
def denied(code,**extra):
 return {'status':'DECLINE','committed':False,'task_complete_claim':False,'issues':[{'code':code,**extra}],
         'host_interface_version':VERSION,'remaining_requirements':['Return to native Python within the same budget; verify the whole task.']}
def before(request,state_file):
 state=json.loads(state_file.read_text()) if state_file.exists() else {'declines':0}
 if state.get('declines',0)>=2:return denied('TWO_DECLINE_HANDOFF_LOCKED',consecutive_declines=state['declines'])
 if type(request.get('allow_excel_errors',False)) is not bool:return denied('ALLOW_EXCEL_ERRORS_MUST_BE_BOOLEAN')
 return None
def after(request,result,state_file,executed):
 if executed:
  errors=[];scan_error=None
  output=result.get('output_path')
  if output:
   try:
    path=pathlib.Path(output).resolve()
    assert path.is_relative_to('/workspace') and path.suffix=='.xlsx'
    w=load_workbook(path,data_only=True,read_only=True)
    try:
     for target in request.get('targets',[]):
      ws=w[target['sheet']]
      lo,top,hi,bottom=range_boundaries(target['range'])
      for row in ws.iter_rows(min_row=top,max_row=bottom,min_col=lo,max_col=hi):
       for cell in row:
        if cell.data_type=='e' or (isinstance(cell.value,str) and cell.value in ERROR_CODES):
         errors.append({'sheet':ws.title,'cell':cell.coordinate,'value':cell.value})
    finally:w.close()
   except Exception as e:scan_error={'type':type(e).__name__,'message':str(e)[:1000]}
  elif result.get('status')=='OK':scan_error={'type':'MISSING_OUTPUT','message':'OK requires an inspectable recalculated workbook.'}
  result['host_error_scan']={'errors':errors,'error_count':len(errors),'scan_error':scan_error,
      'allow_excel_errors':request.get('allow_excel_errors',False)}
  if scan_error or (errors and not request.get('allow_excel_errors',False)):
   result.setdefault('issues',[]).append({'code':'TARGET_EXCEL_ERROR' if not scan_error else 'TARGET_ERROR_SCAN_FAILED',
       'errors':errors,'scan_error':scan_error})
   result.update(status='DECLINE' if not scan_error else 'ERROR',committed=False,
       diagnostic_copy_only=True,task_complete_claim=False)
 state=json.loads(state_file.read_text()) if state_file.exists() else {'declines':0}
 state['declines']=state.get('declines',0)+1 if result.get('status')=='DECLINE' else 0
 state_file.write_text(json.dumps(state))
 result['host_interface_version']=VERSION
 result['handoff']={'consecutive_declines':state['declines'],'stop_skill':state['declines']>=2,'extra_requests':0}
 return result
'''

def invoker():
    text=old.INVOKER
    old_body=""" spec.loader.exec_module(module);result=getattr(module,manifest['entry_point'])(request,semantic_guard=True)
 assert isinstance(result,dict) and result.get('status') in ('OK','DECLINE','NEEDS_INFO','ERROR'),'RETURN_CONTRACT'
 assert result.get('task_complete_claim') is False,'NO_TASK_SUCCESS_CLAIM'
 record.update(executed=True,result=result)"""
    new_body=""" from host_interface_v51 import before,after
 state_file=pathlib.Path('/tmp')/('workflow-v51-'+sid+'-'+manifest['package_sha256']+'.json')
 result=before(request,state_file);executed=result is None
 if executed:
  spec.loader.exec_module(module)
  original_request=dict(request);original_request.pop('allow_excel_errors',None)
  result=getattr(module,manifest['entry_point'])(original_request,semantic_guard=True)
 assert isinstance(result,dict) and result.get('status') in ('OK','DECLINE','NEEDS_INFO','ERROR'),'RETURN_CONTRACT'
 assert result.get('task_complete_claim') is False,'NO_TASK_SUCCESS_CLAIM'
 result=after(request,result,state_file,executed)
 record.update(executed=executed,result=result,host_interface_version='workflow-host-interface-v5.1')"""
    assert text.count(old_body)==1
    return text.replace(old_body,new_body)

class Package(old.WorkflowSkillPackage):
    def __init__(self,candidate,run_id):
        parse_delivery(canonical(candidate),FORMULA)
        self.original_candidate_sha256=hashlib.sha256(canonical(candidate).encode()).hexdigest()
        super().__init__(copy.deepcopy(candidate),run_id)
        self.candidate['l2_workflow']=[guide()]
        self.candidate['contract']['host_interface_policy']=copy.deepcopy(POLICY)
        self.identity.update(l2_workflow=self.candidate['l2_workflow'],contract=self.candidate['contract'],
            runtime_version=VERSION,host_policy=POLICY,original_candidate_sha256=self.original_candidate_sha256,
            invoker_sha256=hashlib.sha256(invoker().encode()).hexdigest(),helper_sha256=hashlib.sha256(HELPER.encode()).hexdigest())
        self.sha256=hashlib.sha256(canonical(self.identity).encode()).hexdigest()

def export(packages,root):
    old.export_packages(packages,root);root=Path(root)
    (root/'invoke.py').write_text(invoker());(root/'host_interface_v51.py').write_text(HELPER)

class Actor(old.WorkflowActor):
    def build_request(self,public,blocks,state,**kwargs):
        retained=list(blocks)
        catalog=[dict(row,l2_always_loaded=guide()) for row in self.catalog]
        suffix=SHARED
        if self.packages:
            suffix+='\nOptional frozen formula skill through the same metered bash tool; the complete compact L2 is already loaded below. L3 stays on disk.\n'+canonical(catalog)
        while True:
            wire,bound=common.build_request(public,retained,state,**kwargs)
            wire['messages'][0]['content']+=suffix
            size=len(canonical(wire).encode())+256
            if size<=min(kwargs.get('remaining_input',200000),96000):
                bound.update(input_token_upper=size,workflow_runtime=VERSION,
                    skill_catalog_sha256=hashlib.sha256(canonical(catalog).encode()).hexdigest())
                return wire,bound
            if not retained:raise EpisodeLimit('INPUT_BUDGET')
            retained.pop(0)
