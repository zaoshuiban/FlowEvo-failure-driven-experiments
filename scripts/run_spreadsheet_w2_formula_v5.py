"""V5 formula-only paid entry. Pending NEW authorization; no binding, no retry.

Stages reuse the frozen actor/Gate engine. Exposed Gate24 development review remains an auditable
local evidence review, not an automatic model judge or a new Teacher phase.
"""
import argparse,json,sys,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import run_spreadsheet_w2_recovery as previous
import run_spreadsheet_w2_recovery_v2 as v2
from prepare_spreadsheet_w2_formula_v5 import OUT,verify,capacity,revision_wire,check_boundary
from failure_evo.workflow_delivery_v5 import parse_delivery,error_feedback,return_faults,DeliveryError,finding
from failure_evo import teacher_sse_transport_v2 as teacher_sse_transport
from failure_evo import deadline_transport
from failure_evo.workflow_skill_package import WorkflowSkillPackage,WorkflowActor
from failure_evo.spreadsheet_domain import canonical,EpisodeLimit
from spreadsheet_w2_validation_v5 import validate_candidate
from spreadsheet_w2_fixtures import read,save,FORMULA
BudgetExhausted=previous.BudgetExhausted

def routed_post(wire,key,**kwargs):
    if wire.get('stream') is True:return teacher_sse_transport.post_with_deadline(wire,key,**kwargs)
    # Actor remains on the original non-streaming transport and limits.
    kwargs['limits']=dict(deadline_transport.LIMITS)
    return deadline_transport.post_with_deadline(wire,key,**kwargs)

env=dict(previous.__dict__)
env.update(OUT=OUT,verify=verify,capacity=capacity,revision_wire=revision_wire,check_boundary=check_boundary,
    parse_delivery=parse_delivery,error_feedback=error_feedback,validate_candidate=validate_candidate)
def clone(f,namespace=env):
    result=types.FunctionType(f.__code__,namespace,f.__name__,f.__defaults__,f.__closure__)
    result.__kwdefaults__=f.__kwdefaults__;return result

send_env=dict(previous.base.Runtime.send.__globals__);send_env['post_with_deadline']=routed_post
send_env['LIMITS']=dict(teacher_sse_transport.LIMITS)
class Runtime(previous.Runtime):
    __init__=clone(previous.Runtime.__init__)
    _send=clone(previous.base.Runtime.send,send_env)
    def send(self,wire,role,*args,**kwargs):
        if role=='teacher':
            if wire.get('model')!='deepseek-v4-pro' or wire.get('stream') is not True or wire.get('stream_options')!={'include_usage':True}:
                raise ValueError('FROZEN_TEACHER_SSE_REQUIRED')
            if wire.get('thinking')!={'type':'enabled'} or wire.get('reasoning_effort')!='high' or wire.get('max_tokens')!=32768:
                raise ValueError('FROZEN_TEACHER_CONFIG_REQUIRED')
            if wire.get('tools'):raise ValueError('NO_TEACHER_TOOL_CALLS')
        elif role=='actor':
            if wire.get('stream') is True:raise ValueError('ACTOR_PROTOCOL_UNCHANGED')
        else:raise ValueError('UNAUTHORIZED_MODEL_ROLE')
        return self._send(wire,role,*args,**kwargs)
env['Runtime']=Runtime
validate=clone(previous.validate);env['validate']=validate
original_teacher=clone(previous.teacher)
def teacher(rt,skill,round_id,wire):
    if skill!=FORMULA:raise ValueError('FORMULA_ONLY_NEW_RUN')
    if len(rt.teacher_records)>=2:raise BudgetExhausted('TEACHER_TOTAL_TWO')
    return original_teacher(rt,skill,round_id,wire)
env['teacher']=teacher

def acquire(rt):
    if (rt.live/'Acquisition_Complete.json').exists() or rt.teacher_records:raise RuntimeError('ALREADY_STARTED_NO_RESEND')
    initial=read(OUT/'teacher_previews'/f'{FORMULA}.json');wire=initial;qualified=[];outcomes=[]
    for attempt in range(2):
        result,content,folder=teacher(rt,FORMULA,f'learn_{attempt}',wire)
        outcomes.append({'skill_id':FORMULA,'round':attempt,'result':str(folder/'validation/Validation.json')})
        if result['qualified_local']:
            qualified.append({'skill_id':FORMULA,'eligible':True,'candidate':str(folder/'validation/Candidate.json'),
                'source_sha256':result['compiled_binding']['source_sha256'],'package_sha256':result['compiled_binding']['package_sha256']});break
        if attempt==0:wire=revision_wire(initial,content,result)
    save(rt.live/'Qualified_Local_Drafts.json',qualified)
    save(rt.live/'Acquisition_Complete.json',{'outcomes':outcomes,'qualified':len(qualified),'new_teacher_requests':len(rt.teacher_records),
        'no_future_started':True,'local_draft_not_global_active':True,'binding_requests':0})
env['acquire']=acquire

original_engine=clone(previous.engine)
def engine():
    scoped=original_engine();original=scoped['compile_probe']
    original_gate=scoped['gate']
    def bounded_gate(rt,stage,skill=None):
        if stage not in ('baseline','single'):raise ValueError('GATE14_DEV_FUTURE_NOT_SCHEDULED_V5')
        return original_gate(rt,stage,skill)
    scoped['gate']=bounded_gate
    def compile_checked(rt,candidate,folder):
        parse_delivery(canonical(candidate),FORMULA)
        result=original(rt,candidate,folder);faults=[]
        for p in (folder/'compiled_binding/.workflow_skill_calls').glob('*.json'):faults.extend(return_faults(read(p).get('result',{})))
        result.update(return_exception_findings=faults)
        if result['catalog'].get('status')!='PASS':
            result['catalog']['errors']=[finding('ACTOR_REQUEST_CAPACITY','/compiled_actor_request',
                'full shared Actor request, including actual catalog, <=96000 byte upper and remaining episode input budget',result['input_upper'],'/compiled_actor_request')]
        result['passed']=result['passed'] and not faults;save(folder/'Compiled_Binding.json',result);return result
    scoped['compile_probe']=compile_checked
    # Every scoped export (compile AND Gate) passes the new complete validator.
    class CheckedPackage(WorkflowSkillPackage):
        def __init__(self,candidate,run_id):
            parse_delivery(canonical(candidate),FORMULA);super().__init__(candidate,run_id)
    scoped['WorkflowSkillPackage']=CheckedPackage
    # Function globals share scoped dict, so compile and gate see this class.
    return scoped
env['engine']=engine

def main():
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['acquire','baseline','single']);ap.add_argument('--authorization',required=True)
    args=ap.parse_args();rt=Runtime(args.authorization)
    if args.command=='acquire':acquire(rt)
    else:engine()['gate'](rt,args.command,FORMULA if args.command=='single' else None)
if __name__=='__main__':main()
