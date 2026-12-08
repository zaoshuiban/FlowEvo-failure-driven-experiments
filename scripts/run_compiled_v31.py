"""Authorized 40-task router run. Reuses frozen transport, ledger and scorer."""
import argparse
import hashlib
import math
import shutil
import time
from datetime import datetime
from pathlib import Path
import prepare_compiled_v31 as prep
from prepare_compiled_v31 import ROOT,OUT,IMAGE,W0,read,save,digest,canonical,v3
import run_spreadsheet_w2_execution as transport
from failure_evo.spreadsheet_domain import DockerPool,score_output
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.runtime import BudgetExhausted


class Runtime:
    def __init__(self,authorization):
        sha=prep.verify();p=read(OUT/'Protocol.json');a=read(authorization)
        assert a.get('approved') is True and a.get('user_approval_reference'),'MATCHING_NEW_AUTHORIZATION_REQUIRED'
        for k in ['run_id','endpoint','teacher_max','actor_max','episode_max','usd_cap','online_wall_seconds','deadline']:
            assert a.get(k)==p[k],('AUTHORIZATION_MISMATCH',k)
        assert a.get('protocol_sha256')==sha and a.get('future_authorized') is False
        self.deadline=datetime.fromisoformat(p['deadline']).timestamp();assert time.time()<self.deadline,'EXPIRED'
        self.live=OUT/'live';self.live.mkdir(exist_ok=True)
        import fcntl
        self.lock=(self.live/'runner.lock').open('a');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (self.live/'Started.json').exists():raise RuntimeError('ALREADY_STARTED_NO_AUTOMATIC_RESEND_OR_REPLAY')
        self.budget=UsageUpperBudget(self.live/'budget.jsonl',run_id=OUT.name,protocol_hash=sha,
            max_calls=800,max_tokens=40*232000,max_tools=40*129,max_cost_microusd=4000000,
            token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},
            tool_cost_upper_microusd=0,max_tool_milliseconds=40*129*120000,
            tool_milliseconds_upper=120000,wall_seconds=43200)
        self.pool=DockerPool(IMAGE,OUT/'live_slots',1)
        save(self.live/'Execution_Authorization.json',a)

    def send(self,wire,role,rid,folder,bound,remaining):
        assert role=='actor' and wire['model']=='deepseek-flash' and wire['thinking']=={'type':'disabled'}
        assert wire['temperature']==0 and wire['stream'] is False
        return transport.Runtime.send(self,wire,role,rid,folder,bound,remaining)


def run(rt):
    from summarize_compiled_v31 import summarize
    panel=read(OUT/'Panels.private.json');save(rt.live/'Started.json',{'time':time.time(),'ids':panel['ids']})
    for index,tid in enumerate(panel['ids']):
        prep.verify();record=panel['tasks'][tid];folder=rt.live/'episodes'/tid;source=folder/'public';source.mkdir(parents=True)
        assert digest(record['input_path'])==record['input_sha256']
        shutil.copyfile(record['input_path'],source/'input.xlsx')
        public={k:record[k] for k in v3.PUBLIC_KEYS};save(folder/'Public_Task.json',public)
        began=time.monotonic();local=[]
        def meter(capability,identity,execute):
            rid=f'{tid}/local/{len(local)}'
            key=rt.budget.tool(job_id=tid,capability=capability,request_id=rid,request_hash=hashlib.sha256(identity.encode()).hexdigest())
            entry={'request_id':rid,'capability':capability,'status':'RESERVED'};local.append(entry);save(folder/'Local_Dispatches.json',local)
            start=time.monotonic()
            value=execute();elapsed=time.monotonic()-start
            rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(elapsed*1000)))
            entry.update(status='SETTLED',elapsed_seconds=elapsed,execution_status=value.get('status'))
            save(folder/'Local_Dispatches.json',local);return value
        def request(w,b,i,stage):
            return rt.send(w,'actor',f'{tid}/{i}',folder/'http'/str(i),b['input_token_upper'],1200-(time.monotonic()-began))
        try:
            locked=v3.run_router(public,source,rt.pool,request,folder/'router',meter)
            actor_wall=time.monotonic()-began
            score={'verdict':'FAIL','reason':locked.get('reason')}
            if locked['status']=='LOCKED_UNSCORED':
                assert digest(locked['output_path'])==locked['output_sha256']
                checked=read(Path(locked['guard_evidence'])/'Result.json')
                assert checked['status']=='PASS' and checked['candidate_sha256']==locked['output_sha256']
                assert digest(record['golden_path'])==record['golden_sha256']
                score=meter('official_scoring',locked['output_sha256'],lambda:score_output(rt.pool,record['golden_path'],locked['output_path'],public,folder/'.private/score',W0/'upstream/evaluation.py'))
            elif locked['status']=='INCOMPLETE':score={'verdict':'INCOMPLETE','reason':locked.get('reason')}
            save(folder/'.private/Result.json',{'task_id':tid,**locked,'score':score,'actor_wall_seconds':actor_wall,
                'including_scoring_wall_seconds':time.monotonic()-began})
            print(canonical({'completed':index+1,'planned':40,'task_id':tid,'score':score['verdict'],
                'requests':locked['requests'],'fallback':locked['fallback_started'],
                'charged_or_reserved_usd':rt.budget.snapshot()['charged_or_reserved_cost_microusd']/1e6}),flush=True)
            summarize()
            if score['verdict'] in ('INCOMPLETE','UNVERIFIED'):
                save(rt.live/'Stop.json',{'task':tid,'reason':score});break
        except Exception as e:
            save(folder/'.private/Result.json',{'task_id':tid,'status':'INCOMPLETE','score':{'verdict':'INCOMPLETE'},
                'reason':type(e).__name__+':'+str(e),'actor_wall_seconds':time.monotonic()-began})
            if not (rt.live/'Interruption.json').exists():save(rt.live/'Interruption.json',{'task':tid,'error':str(e),'no_retry':True})
            summarize();raise
    summarize();save(rt.live/'Budget_Snapshot.json',rt.budget.snapshot())


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['verify','run']);p.add_argument('--authorization');a=p.parse_args()
    if a.command=='verify':print(prep.verify())
    else:
        if not a.authorization:p.error('--authorization is required for a new paid run')
        run(Runtime(a.authorization))
