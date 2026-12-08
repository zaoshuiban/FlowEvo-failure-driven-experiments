"""Bounded new-run wrapper over the frozen W2 engine. No implicit old retry.

Original actor, transport, fixture oracle, compilation and Gate functions are
reused with a function-local namespace; the old module/files are not mutated.
"""
import argparse
import hashlib
import math
import sys
import time
import types
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import run_spreadsheet_w2_execution as base
from prepare_spreadsheet_w2_recovery import OUT,verify,capacity,revision_wire,check_boundary
from failure_evo.workflow_delivery_v2 import parse_delivery,error_feedback
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.runtime import BudgetExhausted
from failure_evo.spreadsheet_domain import canonical,digest,DockerPool
from spreadsheet_w2_fixtures import read,save,validate_candidate,FORMULA,BINDING


class Runtime(base.Runtime):
    def __init__(self,authorization):
        verify();a=read(authorization);p=read(OUT/'Protocol.json');f=read(OUT/'Freeze.json')
        expected={'run_id':p['run_id'],'protocol_sha256':f['sha256'],
            'endpoint':'https://api.deepseek.com/chat/completions','teacher_max':p['teacher_max'],
            'actor_max':p['gate_actor_requests_max'],'local_probes_max':p['local_probe_total_max'],
            'gate_episodes_max':p['gate_episodes_max'],'usd_cap':p['usd_cap'],
            'online_wall_seconds':p['online_wall_seconds'],'deadline':p['deadline']}
        if a.get('approved') is not True or not a.get('user_approval_reference'):
            raise PermissionError('EXPLICIT_NEW_RUN_AUTHORIZATION_REQUIRED')
        for key,value in expected.items():
            if a.get(key)!=value:raise PermissionError('AUTHORIZATION_MISMATCH_'+key)
        self.deadline=datetime.fromisoformat(p['deadline']).timestamp()
        if time.time()>=self.deadline:raise PermissionError('AUTHORIZATION_EXPIRED')
        live=OUT/'live';live.mkdir(exist_ok=True)
        import fcntl
        self.lock=(live/'runner.lock').open('a+');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (live/'Interruption.json').exists():raise RuntimeError('INTERRUPTION_NO_AUTOMATIC_RETRY')
        teacher=p['teacher_max'];episodes=p['gate_episodes_max'];local=p['local_probe_total_max']
        self.budget=UsageUpperBudget(live/'budget.jsonl',run_id=OUT.name,protocol_hash=f['sha256'],
            max_calls=teacher+p['gate_actor_requests_max'],max_tokens=teacher*(524288+32768)+episodes*232000,
            max_tools=local+episodes*129,max_cost_microusd=p['usd_cap']*1000000,
            token_rate_microusd_per_million=3960000,model_rates={'teacher':[1320000,3960000],'actor':[300000,1200000]},
            tool_cost_upper_microusd=0,max_tool_milliseconds=(local+episodes*129)*120000,
            tool_milliseconds_upper=120000,wall_seconds=p['online_wall_seconds'])
        self.pool=DockerPool(base.IMAGE,OUT/'global_slots',1);self.live=live;self.local_cap=local
        self.local_used=read(OUT/'zero_api/Acceptance.json')['worker_calls']
        self.local_records=read(live/'Local_Dispatches.json') if (live/'Local_Dispatches.json').exists() else []
        self.teacher_records=read(live/'Teacher_Dispatches.json') if (live/'Teacher_Dispatches.json').exists() else []

    def local(self,label):
        if self.local_used+len(self.local_records)>=self.local_cap:raise BudgetExhausted('LOCAL_PROBE_LIMIT')
        key=self.budget.tool(job_id='local',capability='local_validation',request_id=label,
            request_hash=hashlib.sha256(label.encode()).hexdigest())
        self.local_records.append({'id':label,'status':'RESERVED','budget_key':key})
        save(self.live/'Local_Dispatches.json',self.local_records);return key


def validate(rt,raw,skill,folder):
    folder.mkdir(parents=True,exist_ok=False);choice=raw.get('choices',[{}])[0]
    content=choice.get('message',{}).get('content')
    if isinstance(content,str):(folder/'formal_content.txt').write_bytes(content.encode())
    try:
        if choice.get('finish_reason')!='stop' or not isinstance(content,str):raise ValueError('INCOMPLETE_FINAL_DELIVERY')
        candidate=parse_delivery(content,skill)
    except (ValueError,TypeError,KeyError,SyntaxError) as e:
        result={'parse':'REJECTED','root_error':error_feedback(e),'matrix':'NOT_EVALUATED',
            'source':'NOT_EVALUATED','compiled_binding':'NOT_EVALUATED','execution':'NOT_EXECUTED','qualified_local':False}
        save(folder/'Validation.json',result);return result,content or ''
    save(folder/'Candidate.json',candidate);summaries={};feedback={};metadata_errors=[]
    for name,fixtures in [('counterfactual',OUT/'fixtures'),('source',OUT/'source_checks')]:
        prefix=str(folder.relative_to(rt.live))+'/'+name
        summaries[name]=validate_candidate(folder/'Candidate.json',fixtures,folder/name,rt.pool,lambda label:rt.local(prefix+'/'+label))
        rt.settle_local(prefix,folder/name)
        feedback[name]=read(folder/name/'Validation.json')
        for row in feedback[name]:
            result=row['oracle'].get('candidate_result',{})
            if not isinstance(result,dict):continue
            for observed in result.get('array_metadata',[]) or []:
                if isinstance(observed,dict) and observed.get('error'):
                    metadata_errors.append({'test_id':row['test_id'],'variant':row['variant'],
                        'guard':row['guard'],'evidence':'ACTUAL_CANDIDATE_RETURN','error':observed['error']})
    local_ok=all(s['all_matrix_passed'] for s in summaries.values()) and not metadata_errors
    binding=engine()['compile_probe'](rt,candidate,folder) if local_ok else {'passed':False,'status':'NOT_EXECUTED_PRIOR_CHECK_FAILED'}
    result={'parse':'PASS','execution':'EXECUTED','checks':summaries,'metadata_inspection_errors':metadata_errors,
        'compiled_binding':binding,'qualified_local':local_ok and binding['passed'],
        'public_case_feedback':feedback,'claim':'Local operation validation only; full-task value awaits Gate.'}
    save(folder/'Validation.json',result);return result,content


def teacher(rt,skill,round_id,wire):
    if len(rt.teacher_records)>=4:raise BudgetExhausted('TEACHER_TOTAL')
    if sum(r['skill']==skill for r in rt.teacher_records)>=2:raise BudgetExhausted('TEACHER_SKILL_LIMIT')
    folder=rt.live/'teacher'/skill/round_id
    if folder.exists():raise RuntimeError('TEACHER_ROUND_EXISTS_NO_RESEND')
    folder.mkdir(parents=True);bound=capacity(wire);check_boundary(wire)
    save(folder/'request.json',wire);save(folder/'Capacity.json',bound)
    rid='teacher/'+skill+'/'+round_id
    rt.teacher_records.append({'request_id':rid,'skill':skill,'phase':'learn','folder':str(folder),'status':'RESERVED'})
    save(rt.live/'Teacher_Dispatches.json',rt.teacher_records)
    raw=rt.send(wire,'teacher',rid,folder/'http',bound['wire_bytes_plus_256']);save(folder/'response.json',raw)
    result,content=validate(rt,raw,skill,folder/'validation')
    rt.teacher_records[-1]['status']='COMPLETE';save(rt.live/'Teacher_Dispatches.json',rt.teacher_records)
    return result,content,folder


def acquire(rt):
    if (rt.live/'Acquisition_Complete.json').exists() or rt.teacher_records:
        raise RuntimeError('ACQUISITION_ALREADY_STARTED_NO_AUTOMATIC_RESTART')
    qualified=[];outcomes=[]
    for skill in (FORMULA,BINDING):
        initial=read(OUT/'teacher_previews'/f'{skill}.json');wire=initial
        for attempt in range(2):
            result,content,folder=teacher(rt,skill,f'learn_{attempt}',wire)
            outcomes.append({'skill_id':skill,'round':attempt,'result':str(folder/'validation/Validation.json')})
            if result['qualified_local']:
                qualified.append({'skill_id':skill,'eligible':True,'candidate':str(folder/'validation/Candidate.json'),
                    'source_sha256':result['compiled_binding']['source_sha256'],'package_sha256':result['compiled_binding']['package_sha256']});break
            if attempt==0:wire=revision_wire(initial,content,result)
    save(rt.live/'Qualified_Local_Drafts.json',qualified)
    save(rt.live/'Acquisition_Complete.json',{'outcomes':outcomes,'qualified':len(qualified),
        'new_teacher_requests':len(rt.teacher_records),'no_future_started':True,'local_draft_not_global_active':True})


def engine():
    env=dict(base.__dict__);env.update(OUT=OUT,verify=verify,capacity=capacity,revision_wire=revision_wire,parse_delivery=parse_delivery)
    # Only reuse these unchanged functions, never old acquisition/revision entry.
    for name in ('compile_probe','gate_tasks','gate'):
        f=getattr(base,name);env[name]=types.FunctionType(f.__code__,env,f.__name__,f.__defaults__,f.__closure__)
    return env


def main():
    p=argparse.ArgumentParser();p.add_argument('command',choices=['acquire','baseline','single','package'])
    p.add_argument('--authorization',required=True);p.add_argument('--skill');a=p.parse_args()
    rt=Runtime(a.authorization)
    if a.command=='acquire':acquire(rt)
    else:engine()['gate'](rt,a.command,a.skill)


if __name__=='__main__':main()
