"""Authorized conditional Stage2 -> Stage3, existing transport/scorer/budget.

No Teacher, skill mount, future task access, or automatic retry/resampling.
"""
import argparse
import hashlib
import math
import shutil
import time
from datetime import datetime
from pathlib import Path
import prepare_compiled_v2 as prep
from prepare_compiled_v2 import ROOT,OUT,W0,IMAGE,read,save,digest,canonical,v2
import run_spreadsheet_w2_execution as base
from failure_evo.spreadsheet_domain import DockerPool,score_output
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.runtime import BudgetExhausted


class Runtime:
    def __init__(self,authorization):
        sha=prep.verify();p=read(OUT/'Protocol.json');a=read(authorization)
        assert a.get('approved') is True and a.get('user_approval_reference'),'EXPLICIT_AUTHORIZATION_REQUIRED'
        for k in ['run_id','endpoint','teacher_max','actor_max','episode_max','usd_cap','online_wall_seconds','deadline']:
            assert a.get(k)==p[k],('AUTHORIZATION_MISMATCH',k)
        assert a['protocol_sha256']==sha and a['phases']==['stage2','stage3'] and not a['future_authorized']
        self.deadline=datetime.fromisoformat(p['deadline']).timestamp()
        assert time.time()<self.deadline,'AUTHORIZATION_EXPIRED'
        self.live=OUT/'live';self.live.mkdir(exist_ok=True)
        import fcntl
        self.lock=(self.live/'runner.lock').open('a');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (self.live/'Interruption.json').exists():raise RuntimeError('INTERRUPTED_NO_AUTOMATIC_RESEND')
        self.budget=UsageUpperBudget(self.live/'budget.jsonl',run_id=OUT.name,protocol_hash=sha,
            max_calls=1520,max_tokens=100*232000,max_tools=100*129,max_cost_microusd=10000000,
            token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},
            tool_cost_upper_microusd=0,max_tool_milliseconds=100*129*120000,
            tool_milliseconds_upper=120000,wall_seconds=86400)
        self.pool=DockerPool(IMAGE,OUT/'live_slots',1)
        save(self.live/'Execution_Authorization.json',a)
        self.phase=None

    def send(self,wire,role,rid,folder,bound,remaining=None):
        assert role=='actor' and wire['model']=='deepseek-flash'
        assert wire['thinking']=={'type':'disabled'} and wire['temperature']==0 and wire['stream'] is False
        # Reserve before sending; a complete response reconciles via the same
        # old budget class. Pending/unknown retains its entire reservation.
        if self.phase=='stage2':
            reserve=(bound*300000+wire['max_tokens']*1200000+999999)//1000000
            current=self.budget.snapshot()['charged_or_reserved_cost_microusd']
            if current+reserve>500000:
                save(Path(folder).parent/'Not_Sent.json',{'request_id':rid,'status':'NOT_SENT_STAGE2_COST_CAP',
                    'charged_or_reserved_microusd':current,'requested_reserve_microusd':reserve,'cap_microusd':500000})
                raise BudgetExhausted('NOT_SENT_STAGE2_COST_CAP')
        return base.Runtime.send(self,wire,role,rid,folder,bound,remaining)


def run_phase(rt,phase):
    from summarize_compiled_v2 import summarize
    panels=read(OUT/'Panels.private.json');schedule=panels['schedules'][phase]
    root=rt.live/phase
    if root.exists():raise RuntimeError('PHASE_ALREADY_STARTED_NO_AUTOMATIC_REPLAY')
    if phase=='stage3':
        gate=read(rt.live/'stage2/Gate.json')
        assert gate['continue_stage3'] is True,'STAGE2_GATE_NOT_PASSED'
        assert gate['result_sha256']==digest(rt.live/'stage2/Result.json')
    root.mkdir();rt.phase=phase
    save(root/'Started.json',{'time':time.time(),'schedule':schedule,'phase':phase,'future_read':False})
    for i,item in enumerate(schedule):
        prep.verify()
        if phase=='stage3' and i%2==0 and rt.budget.snapshot()['remaining_cost_microusd']<196832:
            save(root/'Stop.json',{'reason':'NOT_SENT_PAIR_BUDGET','index':i});break
        tid,arm=item['task_id'],item['arm'];record=panels['tasks'][tid];target=root/arm/tid
        target.mkdir(parents=True);source=target/'public';source.mkdir()
        assert digest(record['input_path'])==record['input_sha256']
        shutil.copyfile(record['input_path'],source/'input.xlsx')
        public={k:record[k] for k in ('id','instruction','instruction_type','answer_position','group_id','input_sha256')}
        save(target/'Public_Task.json',public)
        episode_class=v2.CompiledEpisode if arm=='B_COMPILED_V2' else v2.old.LibraryEpisode
        class Metered(episode_class):
            def bash(self,command):
                started=time.monotonic()
                key=rt.budget.tool(job_id=tid,capability='actor_tool',
                    request_id=f'{phase}/{arm}/{tid}/tool/{self.calls}',request_hash=hashlib.sha256(command.encode()).hexdigest())
                value=super().bash(command)
                rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-started)*1000)))
                return value
        def request(w,b,index):
            return rt.send(w,'actor',f'{phase}/{arm}/{tid}/{index}',target/'http'/str(index),b['input_token_upper'],session.remaining)
        episode_start=time.monotonic();locked=None;score={'verdict':'INCOMPLETE','reason':'NOT_COMPLETED'}
        try:
            with Metered(rt.pool,source,target/'container',skill_package=None,
                         run_id=OUT.name,episode_id=f'{phase}/{arm}/{tid}',arm=arm) as session:
                if arm=='B_COMPILED_V2':locked=v2.run(public,session,request,target/'episode')
                else:locked=v2.old.DirectActor(False).run(public,session,request,target/'episode')
            actor_wall=time.monotonic()-episode_start
            score={'verdict':'FAIL','reason':locked.get('reason')}
            if locked['status']=='LOCKED_UNSCORED':
                if arm=='B_COMPILED_V2':
                    assert locked.get('execution_decision')=='SUBMIT' and locked.get('exit_code')==0 and locked.get('fresh_output') is True,'OFFICIAL_SUBMIT_BOUNDARY_VIOLATION'
                assert digest(record['golden_path'])==record['golden_sha256']
                key=rt.budget.tool(job_id=tid,capability='scoring',request_id=f'{phase}/{arm}/{tid}/score',request_hash=locked['output_sha256'])
                start=time.monotonic()
                score=score_output(rt.pool,record['golden_path'],locked['output_path'],public,target/'.private/score',W0/'upstream/evaluation.py')
                rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-start)*1000)))
            elif locked['status']=='INCOMPLETE':score={'verdict':'INCOMPLETE','reason':locked.get('reason')}
            save(target/'.private/Result.json',{'task_id':tid,'arm':arm,**locked,'score':score,
                 'actor_wall_seconds':actor_wall,'including_scoring_wall_seconds':time.monotonic()-episode_start})
        except Exception as e:
            save(target/'.private/Result.json',{'task_id':tid,'arm':arm,'status':'INCOMPLETE',
                 'reason':type(e).__name__+':'+str(e),'score':{'verdict':'INCOMPLETE'},
                 'actor_wall_seconds':time.monotonic()-episode_start})
            if not (rt.live/'Interruption.json').exists():
                save(rt.live/'Interruption.json',{'phase':phase,'episode':f'{arm}/{tid}',
                    'exception':type(e).__name__,'detail':str(e),'no_automatic_retry':True})
            summarize(phase)
            raise
        print(canonical({'phase':phase,'processed':i+1,'planned':len(schedule),'task':tid,'arm':arm,
                         'state':score['verdict'],'requests':locked.get('requests'),
                         'all_miss_usd_upper':rt.budget.snapshot()['charged_or_reserved_cost_microusd']/1e6}),flush=True)
        summarize(phase)
        if locked['status']=='INCOMPLETE' or score['verdict']=='UNVERIFIED':
            save(root/'Stop.json',{'reason':'INCOMPLETE_OR_UNVERIFIED','index':i});break
    result=summarize(phase)
    save(root/'Budget_Snapshot.json',rt.budget.snapshot())
    if phase=='stage2':
        rows=result['rows'];rejections=sum(x['delivery_rejections'] for x in rows)
        affected=sum(x['delivery_rejections']>0 for x in rows)
        passed=sum(x['state']=='PASS' for x in rows);resolved=all(x['state'] in ('PASS','FAIL','FAIL_NO_SUBMIT','FAIL_NO_FINISH') for x in rows)
        violations=sum(x['submit_boundary_violations'] for x in rows)
        gate={'continue_stage3':resolved and passed>=13 and rejections<=2 and affected<=1 and violations==0,
              'PASS':passed,'planned':20,'all_resolved':resolved,'rejected_requests':rejections,
              'rejection_episodes':affected,'submit_boundary_violations':violations,
              'result_sha256':digest(root/'Result.json'),'automatic_revisions_allowed':False}
        save(root/'Gate.json',gate);print(canonical({'stage2_gate':gate}),flush=True)
        return gate['continue_stage3']
    return True


def main():
    p=argparse.ArgumentParser();p.add_argument('stage',choices=['verify','stage2','stage3','all']);p.add_argument('--authorization')
    a=p.parse_args()
    if a.stage=='verify':print(prep.verify());return
    if not a.authorization:p.error('--authorization required')
    rt=Runtime(a.authorization)
    if a.stage in ('stage2','all'):
        ok=run_phase(rt,'stage2')
        if not ok:return
    if a.stage in ('stage3','all'):run_phase(rt,'stage3')


if __name__=='__main__':main()
