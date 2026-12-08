"""Two-package host integration, separate from unchanged model source bytes."""
import copy
import hashlib
import types
from pathlib import Path
from . import workflow_interface_v51 as previous
from . import workflow_skill_package as packages
from . import spreadsheet_domain_v23 as common
from . import spreadsheet_semantic_v22 as semantic
from .workflow_delivery_v4 import parse_delivery as parse_binding
from .workflow_delivery_v5 import parse_delivery as parse_formula,FORMULA
from .spreadsheet_domain import canonical,EpisodeLimit

VERSION='workflow-host-interface-v5.2'
POLICY={**previous.POLICY,'version':VERSION,'stdout_diagnostics':True,
        'decline_reset':'Only a successfully measured change in workbook cell/type/formula semantics; arguments or filenames alone do not reset.',
        'model_code_unchanged':True,'shared_runtime':common.VERSION}
SHARED=previous.SHARED

def formula_guide():
    text=previous.guide()
    text=text.replace('JSON diagnostics use stdout redirection to a separate .json path, never output_path.',
        'JSON diagnostics are returned directly on stdout. Do not redirect them to check_diagnostics.json or reuse an older diagnostic as a current check.')
    text=text.replace(' /workspace/call.json > /workspace/check_diagnostics.json, then read that JSON.',
        ' /workspace/call.json; read the returned JSON directly.')
    text=text.replace('changing arguments does not reset the counter and a third invocation is blocked.',
        'changing arguments does not reset the counter. A changed workbook semantic hash resets it; without actual workbook changes a third invocation is blocked.')
    return text

_old_before=previous.HELPER[previous.HELPER.index('def before('):previous.HELPER.index('def after(')]
_new_before='''def workbook_identity(request):
 from workbook_semantics import workbook_hash
 p=pathlib.Path(request['workbook_path']).resolve()
 assert p.is_relative_to('/workspace') and p.suffix=='.xlsx'
 return workbook_hash(p)
def before(request,state_file):
 state=json.loads(state_file.read_text()) if state_file.exists() else {'declines':0}
 try:
  identity=workbook_identity(request)
 except Exception as e:
  return denied('WORKBOOK_SEMANTIC_IDENTITY_UNAVAILABLE',error_type=type(e).__name__)
 reset=state.get('workbook_semantic_sha256') not in (None,identity)
 if reset:state['declines']=0
 state.update(workbook_semantic_sha256=identity,last_reset_on_semantic_change=reset)
 state_file.write_text(json.dumps(state))
 if state.get('declines',0)>=2:return denied('TWO_DECLINE_HANDOFF_LOCKED',consecutive_declines=state['declines'])
 if type(request.get('allow_excel_errors',False)) is not bool:return denied('ALLOW_EXCEL_ERRORS_MUST_BE_BOOLEAN')
 return None
'''
HELPER=previous.HELPER.replace('workflow-host-interface-v5.1',VERSION).replace(_old_before,_new_before)
HELPER=HELPER.replace("result['host_interface_version']=VERSION", "result['host_interface_version']=VERSION\n result['request_workbook_semantic_sha256']=state.get('workbook_semantic_sha256')\n result['decline_reset_on_semantic_change']=state.get('last_reset_on_semantic_change',False)")

def invoker():
    text=previous.invoker().replace('from host_interface_v51 import before,after','from host_interface_v52 import before,after')
    text=text.replace('workflow-v51-','workflow-v52-').replace('workflow-host-interface-v5.1',VERSION)
    text=text.replace('result=before(request,state_file);executed=result is None',
        "is_formula=sid=='formula_recalc_public_checks'\n result=before(request,state_file) if is_formula else None;executed=result is None")
    text=text.replace('result=after(request,result,state_file,executed)',
        "result=after(request,result,state_file,executed) if is_formula else result")
    return text

def guide(candidate):
    if candidate['skill_id']==FORMULA:return formula_guide()
    return ('Always-loaded workflow for profile_workbook and guarded_write. The compact profile is descriptive, '
        'not a task-specific answer or automatic key/anchor choice. Explicit public bindings remain your responsibility. '
        'Use python /skills/invoke.py explicit_binding_layout_guard /workspace/call.json; read JSON directly from stdout. '
        'No redirection to a reusable diagnostic file. On DECLINE/NEEDS_INFO inspect observed collisions/anchors and '
        'continue with native Python within the same budget; never treat a profile or guard OK as a finished task.\n'
        +canonical(candidate['l2_workflow']))

class Package(packages.WorkflowSkillPackage):
    def __init__(self,candidate,run_id):
        (parse_formula if candidate['skill_id']==FORMULA else parse_binding)(canonical(candidate),candidate['skill_id'])
        self.original_candidate_sha256=hashlib.sha256(canonical(candidate).encode()).hexdigest()
        self.loaded_guide=guide(candidate)
        super().__init__(copy.deepcopy(candidate),run_id)
        package_policy=POLICY if candidate['skill_id']==FORMULA else {
            'version':VERSION,'authorship':'HOST_ENGINEERING_NOT_NEW_TEACHER_LEARNING',
            'always_loaded_l2':True,'stdout_diagnostics':True,'model_code_unchanged':True,
            'semantic_guard':True,'shared_runtime':common.VERSION}
        self.candidate['l2_workflow']=[self.loaded_guide]
        self.candidate['contract']['host_interface_policy']=copy.deepcopy(package_policy)
        self.identity.update(l2_workflow=self.candidate['l2_workflow'],contract=self.candidate['contract'],
            runtime_version=VERSION,host_policy=package_policy,original_candidate_sha256=self.original_candidate_sha256,
            invoker_sha256=hashlib.sha256(invoker().encode()).hexdigest(),helper_sha256=hashlib.sha256(HELPER.encode()).hexdigest(),
            semantic_helper_sha256=hashlib.sha256(Path(semantic.__file__).read_bytes()).hexdigest())
        self.sha256=hashlib.sha256(canonical(self.identity).encode()).hexdigest()

def export(packages_to_export,root):
    packages.export_packages(packages_to_export,root);root=Path(root)
    (root/'invoke.py').write_text(invoker());(root/'host_interface_v52.py').write_text(HELPER)
    (root/'workbook_semantics.py').write_bytes(Path(semantic.__file__).read_bytes())

class Actor(packages.WorkflowActor):
    def build_request(self,public,blocks,state,**kwargs):
        retained=list(blocks)
        catalog=[dict(row,l2_always_loaded=p.loaded_guide) for row,p in zip(self.catalog,self.packages)]
        suffix=SHARED
        if self.packages:suffix+='\nOptional frozen workflow skills via the same metered bash tool. Compact L2 is already loaded; L3 remains on disk.\n'+canonical(catalog)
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
