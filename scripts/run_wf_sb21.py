"""Opt-in execution of W0-frozen phases. Default is verify, never paid send.

Uses the existing DeepSeek transport, append-only budget, Docker and official
scorer. The preparation task does not authorize this entry point.
"""
import argparse
import collections
import hashlib
import json
import math
from pathlib import Path
import shutil
import time
from datetime import datetime
import prepare_wf_sb21 as prep
from prepare_wf_sb21 import ROOT,OUT,W0,IMAGE,read,save,digest,canonical,runtime
import run_spreadsheet_w2_execution as base
from failure_evo.spreadsheet_domain import DockerPool,score_output
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.runtime import BudgetExhausted


def check_authorization(auth, phase):
    sha=prep.verify();a=read(auth)
    expected={'run_id':OUT.name,'protocol_sha256':sha,'endpoint':'https://api.deepseek.com/chat/completions',
              'actor_max':1824,'teacher_max':0,'episode_max':92,'usd_cap':10,'online_wall_seconds':86400,
              'deadline':'2026-12-15T23:59:59+08:00'}
    if a.get('approved') is not True or not a.get('user_approval_reference'):
        raise PermissionError('EXPLICIT_NEW_RUN_AUTHORIZATION_REQUIRED')
    for key,value in expected.items():
        if a.get(key)!=value:raise PermissionError('AUTHORIZATION_MISMATCH_'+key)
    if phase not in a.get('phases',[]):raise PermissionError('PHASE_NOT_AUTHORIZED')
    deadline=datetime.fromisoformat(a['deadline']).timestamp()
    if deadline<=time.time():raise PermissionError('AUTHORIZATION_EXPIRED')
    return a,deadline


class Runtime:
    send=base.Runtime.send
    def __init__(self,auth,phase):
        a,self.deadline=check_authorization(auth,phase)
        self.live=OUT/'live';self.live.mkdir(exist_ok=True)
        import fcntl
        self.lock=(self.live/'runner.lock').open('a');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (self.live/'Interruption.json').exists():raise RuntimeError('INTERRUPTED_NO_AUTOMATIC_RESEND')
        self.budget=UsageUpperBudget(self.live/'budget.jsonl',run_id=OUT.name,protocol_hash=a['protocol_sha256'],
            max_calls=1824,max_tokens=92*232000,max_tools=92*129,max_cost_microusd=10000000,
            token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},
            tool_cost_upper_microusd=0,max_tool_milliseconds=92*129*120000,tool_milliseconds_upper=120000,
            wall_seconds=86400)
        self.pool=DockerPool(IMAGE,OUT/'live_slots',1)
        pinned=self.live/'Execution_Authorization.json'
        if pinned.exists():
            assert read(pinned)==a,'AUTHORIZATION_CHANGED'
        else:save(pinned,a)


def require_previous(phase):
    if phase=='integration':return
    previous='integration' if phase=='direct' else 'direct'
    completion=read(OUT/'live'/previous/'Completion.json')
    assert completion['all_planned_processed'] and completion['unresolved']==0,'PREVIOUS_PHASE_INCOMPLETE'
    review=read(OUT/'live'/previous/'Review.json')
    assert review['result_sha256']==digest(OUT/'live'/previous/'Result.json'),'REVIEW_RESULT_IDENTITY'
    assert review['systemic_deployment_defect_unresolved'] is False and review['continue'] is True,'DEVELOPMENT_REVIEW_NOT_PASSED'
    assert review.get('evidence_paths'),'EVIDENCE_REVIEW_REQUIRED'


def run(phase,authorization):
    require_previous(phase)
    rt=Runtime(authorization,phase)
    manifest=read(OUT/'Development_Panels.private.json')
    tasks={x['id']:x for x in manifest['A4']+manifest['D20']}
    schedule=manifest['schedules'][phase]
    phase_root=rt.live/phase
    if phase_root.exists():raise RuntimeError('PHASE_ALREADY_STARTED_NO_AUTOMATIC_REPLAY')
    phase_root.mkdir()
    save(phase_root/'Started.json',{'at':time.time(),'schedule':schedule,'all_models_counted':True})
    for index,item in enumerate(schedule):
        prep.verify()
        if index%2==0 and rt.budget.snapshot()['remaining_cost_microusd']<196800:
            save(phase_root/'Pair_Budget_Stop.json',{'index':index,'status':'NOT_RUN_PAIR_RESERVE','snapshot':rt.budget.snapshot()});break
        tid,arm=item['task_id'],item['arm'];r=tasks[tid];enhanced=arm.startswith('R_')
        target=phase_root/arm/tid;target.mkdir(parents=True)
        source=target/'public';source.mkdir()
        assert digest(r['input_path'])==r['input_sha256']
        shutil.copyfile(r['input_path'],source/'input.xlsx')
        public={k:r[k] for k in ('id','instruction','instruction_type','answer_position','group_id','input_sha256')}
        save(target/'Public_Task.json',public)
        episode_class=runtime.CompiledEpisode if phase=='compiled' else runtime.LibraryEpisode
        class Metered(episode_class):
            def bash(self,command):
                started=time.monotonic()
                key=rt.budget.tool(job_id=tid,capability='actor_tool',request_id=f'{phase}/{arm}/{tid}/tool/{self.calls}',request_hash=hashlib.sha256(command.encode()).hexdigest())
                result=super().bash(command)
                rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-started)*1000)))
                return result
        def request(w,b,i):
            return rt.send(w,'actor',f'{phase}/{arm}/{tid}/{i}',target/'http'/str(i),b['input_token_upper'],session.remaining)
        with Metered(rt.pool,source,target/'container',skill_package=OUT/'deployment' if enhanced else None,
                     run_id=OUT.name,episode_id=f'{phase}/{arm}/{tid}',arm=arm) as session:
            if phase=='compiled':locked=runtime.run_compiled(public,session,request,target/'episode',enhanced)
            else:locked=runtime.DirectActor(enhanced).run(public,session,request,target/'episode')
        score={'verdict':'FAIL','reason':locked.get('reason')}
        if locked['status']=='LOCKED_UNSCORED':
            assert digest(r['golden_path'])==r['golden_sha256']
            key=rt.budget.tool(job_id=tid,capability='scoring',request_id=f'{phase}/{arm}/{tid}/score',request_hash=locked['output_sha256'])
            started=time.monotonic()
            score=score_output(rt.pool,r['golden_path'],locked['output_path'],public,target/'.private/score',W0/'upstream/evaluation.py')
            rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-started)*1000)))
        save(target/'.private/Result.json',{'id':tid,**locked,'score':score})
        if enhanced and not session.collector.summary()['audit_complete']:
            save(rt.live/'Interruption.json',{'status':'AUDIT_INCOMPLETE','episode_id':f'{phase}/{arm}/{tid}','no_automatic_resend':True})
            break
        print(canonical({'phase':phase,'processed':index+1,'planned':len(schedule)}),flush=True)
        if locked['status']=='INCOMPLETE':break
    summarize(phase)


def summarize(phase):
    panel=read(OUT/'Development_Panels.private.json');rows=[]
    for item in panel['schedules'][phase]:
        p=OUT/'live'/phase/item['arm']/item['task_id'];file=p/'.private/Result.json'
        r=read(file) if file.exists() else None
        state='NOT_RUN' if not p.exists() else 'INCOMPLETE'
        if r:
            state=r['score']['verdict'] if r['status']=='LOCKED_UNSCORED' else ('INCOMPLETE' if r['status']=='INCOMPLETE' else 'FAIL_NO_FINISH')
        u=collections.Counter()
        for f in (p/'episode').glob('response_*.json'):
            usage=read(f)['usage'];u.update(requests=1,input_tokens=usage['prompt_tokens'],output_tokens=usage['completion_tokens'],cache_hit_tokens=usage.get('prompt_cache_hit_tokens',0))
        audit=read(p/'container/Audit_Summary.json') if (p/'container/Audit_Summary.json').exists() else None
        rows.append({**item,'state':state,'usage':dict(u),'audit':audit,'result_path':str(file.relative_to(ROOT)) if r else None})
    pairs=[]
    ids=sorted({r['task_id'] for r in rows})
    for tid in ids:
        b=next(x for x in rows if x['task_id']==tid and x['arm'].startswith('B_'))
        r=next(x for x in rows if x['task_id']==tid and x['arm'].startswith('R_'))
        resolved=all(x['state'] in ('PASS','FAIL','FAIL_NO_FINISH') for x in (b,r))
        category=('BOTH_PASS' if b['state']==r['state']=='PASS' else 'R_ONLY_PASS' if r['state']=='PASS' else 'B_ONLY_PASS' if b['state']=='PASS' else 'BOTH_FAIL') if resolved else 'UNRESOLVED'
        pairs.append({'task_id':tid,'B':b['state'],'R':r['state'],'category':category})
    result={'phase':phase,'rows':rows,'pairs':pairs,'counts':dict(collections.Counter(x['category'] for x in pairs)),'Future_started':False}
    root=OUT/'live'/phase;save(root/'Result.json',result)
    save(root/'Completion.json',{'all_planned_processed':all(x['state']!='NOT_RUN' for x in rows),
         'unresolved':sum(x['state'] in ('NOT_RUN','INCOMPLETE','UNVERIFIED') for x in rows),
         'status':'REQUIRES_EVIDENCE_REVIEW_NOT_AUTOMATIC_ADVANCE','Future_started':False})


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--phase',choices=['verify','integration','direct','compiled'],default='verify');p.add_argument('--authorization')
    args=p.parse_args()
    if args.phase=='verify':print(prep.verify())
    elif not args.authorization:p.error('W0 does not authorize paid execution. Matching --authorization required.')
    else:run(args.phase,args.authorization)
