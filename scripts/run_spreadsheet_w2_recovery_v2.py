"""Reuse frozen execution paths in an isolated namespace; no transport rewrite."""
import sys,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import run_spreadsheet_w2_recovery as previous
from prepare_spreadsheet_w2_recovery_v2 import OUT,verify,capacity,revision_wire,check_boundary
from failure_evo.workflow_delivery_v3 import parse_delivery,error_feedback,return_faults
from spreadsheet_w2_validation_v3 import validate_candidate
from spreadsheet_w2_fixtures import read,save
base=previous.base
BudgetExhausted=previous.BudgetExhausted

env=dict(previous.__dict__)
env.update(OUT=OUT,verify=verify,capacity=capacity,revision_wire=revision_wire,check_boundary=check_boundary,
           parse_delivery=parse_delivery,error_feedback=error_feedback,validate_candidate=validate_candidate)

def clone(f):return types.FunctionType(f.__code__,env,f.__name__,f.__defaults__,f.__closure__)
class Runtime(previous.Runtime):
    __init__=clone(previous.Runtime.__init__)
env['Runtime']=Runtime
for name in ['engine','validate','teacher','acquire','main']:
    env[name]=clone(getattr(previous,name));globals()[name]=env[name]

original_engine=engine
def engine():
    scoped=original_engine();compile_original=scoped['compile_probe']
    def compile_checked(rt,candidate,folder):
        result=compile_original(rt,candidate,folder)
        faults=[]
        for p in (folder/'compiled_binding/.workflow_skill_calls').glob('*.json'):
            faults.extend(return_faults(read(p).get('result',{})))
        result.update(original_binding_passed=result['passed'],return_exception_findings=faults)
        result['passed']=result['passed'] and not faults
        save(folder/'Compiled_Binding.json',result)
        return result
    scoped['compile_probe']=compile_checked
    return scoped
env['engine']=engine

if __name__=='__main__':main()
