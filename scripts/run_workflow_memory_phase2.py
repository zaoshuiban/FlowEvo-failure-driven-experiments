"""Authorized external B/R driver; frozen v3.1 remains byte-identical."""
import argparse,collections,hashlib,math,shutil,time,json
from datetime import datetime
from pathlib import Path
import prepare_compiled_v31 as base
from prepare_compiled_v31 import ROOT,IMAGE,W0,read,save,digest,canonical,v3
import run_spreadsheet_w2_execution as transport
from failure_evo.workflow_memory_v1 import Memory,metadata
from failure_evo.spreadsheet_domain import DockerPool,score_output
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
OUT=ROOT/'runs/flowevo_memory_v1_phase2_20261208'
REPORT=ROOT/'reports/flowevo_memory_v1_phase2_20261208'
P1=ROOT/'runs/flowevo_memory_v1_phase1_20261208'

def inherited_verify():
    base.verify()
    f=read(P1/'Phase1_Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for n,h in f['files'].items():assert digest(ROOT/n)==h,('PHASE1_CHANGED',n)
    s=read(P1/'Selection_Freeze.json')
    assert hashlib.sha256(canonical(s['files']).encode()).hexdigest()==s['sha256']
    for n,h in (s['files']|s['core_pins']).items():assert digest(ROOT/n)==h,('SELECTION_CHANGED',n)
    seal=read(ROOT/'runs/wf_sb_2_1_preparation_20261207/Future_Seal.json')
    assert digest(W0/'splits.json')==seal['split_manifest_sha256']
    assert seal['count']==196 and not seal['task_bodies_workbooks_answers_read']
    return f['sha256'],s['sha256'],seal

def verify():
    inherited_verify();f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for n,h in f['files'].items():assert digest(ROOT/n)==h,('PHASE2_CHANGED',n)
    a=read(OUT/'User_Authorization.json');assert a['approved'] and a['protocol_sha256']==f['sha256'] and not a['future_authorized']
    return f['sha256']

def prepare():
    assert not (OUT/'Freeze.json').exists(),'ALREADY_FROZEN'
    psha,ssha,seal=inherited_verify();OUT.mkdir(parents=True,exist_ok=True);REPORT.mkdir(parents=True,exist_ok=True)
    schedule=read(P1/'Phase2_Schedule_Draft.json')['episodes'];assert len(schedule)==80
    assert len({x['episode_id'] for x in schedule})==80
    panel=read(base.OUT/'Panels.private.json');assert set(panel['ids'])=={x['task_id'] for x in schedule}
    cards=read(P1/'Cards.json');mem=Memory(P1/'Cards.json',ROOT/cards['tokenizer_path'])
    selections={}
    for tid in panel['ids']:
        r=panel['tasks'][tid];assert digest(r['input_path'])==r['input_sha256']
        pub=read(base.OUT/'live/episodes'/tid/'Public_Task.json');assert pub=={k:r[k] for k in v3.PUBLIC_KEYS}
        sel=mem.select(pub['instruction'],metadata(r['input_path']))
        assert sel==read(P1/'dev_static'/tid/'Retrieval_Audit.json')
        selections[tid]=sel
    save(OUT/'Selections.json',selections);save(OUT/'Schedule.json',schedule);save(OUT/'Panels.private.json',panel)
    save(OUT/'Future_Seal_Audit.json',{'seal':seal,'split_manifest_sha256_verified':True,'future_body_reads':0,'future_workbook_reads':0,'future_answer_reads':0,'future_authorized':False})
    p={'run_id':OUT.name,'endpoint':'https://api.deepseek.com/chat/completions','phase1_sha256':psha,'selection_sha256':ssha,
       'teacher_max':0,'actor_max':1600,'episode_max':80,'usd_cap':8.0,'online_wall_seconds':43200,
       'deadline':'2026-12-10T23:59:59+08:00','local_execution_max':10240,'official_scoring_max':80,'local_total_max':10320,
       'send_remaining_min_seconds':640,'future_authorized':False,'gate':{'net_success_min':2,'baseline_retention_min':.95,'usd_per_pass_ratio_max':1.1,'all_resolved_no_leakage_no_memory_attributed_loss':True},
       'source_protocol':str((ROOT/'reports/flowevo_memory_v1_phase1_20261208/FlowEvo_Memory_v1_Protocol.md').relative_to(ROOT)),
       'stop':'SEND_UNKNOWN stops without retry; all 80 then stop; no rule update or Future access'}
    save(OUT/'Protocol.json',p)
    doc=(ROOT/p['source_protocol']).read_text()
    doc='# 已授权 Phase 2 正式协议\n\n用户2026-12-08正式批准原草案全部内容；本段替代下文草案的待批准标记。独立$8，80局，连续12小时，绝对截止2026-12-10 23:59:59 +08:00。旧草案字节保留。所有4项门槛同时满足才通过；启动代码与完整资产另由Freeze.json绑定。\n\n'+doc
    (REPORT/'FlowEvo_Memory_v1_Protocol.md').write_text(doc)
    save(OUT/'Preparation_Acceptance.json',{'passed':True,'phase1_identity_verified':True,'selection_identity_verified':True,'all_40_retrievals_equal_frozen_preview':True,'future_seal_verified':True,'models':0,'workers':0,'official_scores':0})
    files={str(f.relative_to(ROOT)):digest(f) for f in OUT.rglob('*') if f.is_file()}
    for f in [Path(__file__),REPORT/'FlowEvo_Memory_v1_Protocol.md']:files[str(f.relative_to(ROOT))]=digest(f)
    freeze={'files':files,'sha256':hashlib.sha256(canonical(files).encode()).hexdigest()};save(OUT/'Freeze.json',freeze)
    save(OUT/'User_Authorization.json',{'approved':True,'protocol_sha256':freeze['sha256'],**p,'user_approval_reference':'2026-12-08 user explicitly approves Phase2 Dev40 B/R 80 episodes, frozen cards/controller, $8, 10320 local, 12h, deadline Dec10; all4 gates; Future prohibited.'})
    print(canonical({'freeze_sha256':verify(),'authorized':True,'new_model_requests':0,'new_workers':0}),flush=True)

class Runtime:
    def __init__(self):
        sha=verify();p=read(OUT/'Protocol.json');self.deadline=datetime.fromisoformat(p['deadline']).timestamp();assert time.time()<self.deadline
        self.live=OUT/'live';self.live.mkdir(exist_ok=True)
        import fcntl
        self.lock=(self.live/'runner.lock').open('a');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (self.live/'Started.json').exists():raise RuntimeError('ALREADY_STARTED_NO_AUTOMATIC_RESEND')
        self.budget=UsageUpperBudget(self.live/'budget.jsonl',run_id=OUT.name,protocol_hash=sha,
            max_calls=1600,max_tokens=80*232000,max_tools=10320,max_cost_microusd=8000000,
            token_rate_microusd_per_million=1200000,model_rates={'actor':[300000,1200000]},tool_cost_upper_microusd=0,
            max_tool_milliseconds=10320*120000,tool_milliseconds_upper=120000,wall_seconds=43200)
        self.pool=DockerPool(IMAGE,OUT/'live_slots',1);self.execution_count=0;self.score_count=0
        save(self.live/'Started.json',{'time':time.time(),'protocol_sha256':sha,'deadline':p['deadline'],'continuous_seconds':43200})
    def send(self,wire,role,rid,folder,bound,remaining):
        assert role=='actor' and wire['model']=='deepseek-flash' and wire['thinking']=={'type':'disabled'}
        assert wire['temperature']==0 and wire['stream'] is False
        print(canonical({'event':'REQUEST_START','request_id':rid,'remaining_run_seconds':round(self.budget.remaining_seconds),'input_upper':bound}),flush=True)
        return transport.Runtime.send(self,wire,role,rid,folder,bound,remaining)

def summarize():
    rows=[];selection=read(OUT/'Selections.json')
    for e in read(OUT/'Schedule.json'):
        folder=OUT/'live/episodes'/e['episode_id'];f=folder/'.private/Result.json';r=read(f) if f.exists() else None
        state=('NOT_STARTED' if not folder.exists() else 'INCOMPLETE') if not r else (r['score']['verdict'] if r['status']=='LOCKED_UNSCORED' or r['score']['verdict'] in ('INCOMPLETE','UNVERIFIED') else 'FAIL_NO_SUBMIT')
        usage=collections.Counter();cost=cache=0
        for response in (folder/'router').glob('*/response_*.json'):
            u=read(response)['usage'];i,o=u['prompt_tokens'],u['completion_tokens'];hit=u.get('prompt_cache_hit_tokens',0)
            usage.update(requests=1,input_tokens=i,output_tokens=o,cache_hit_tokens=hit,cache_miss_tokens=i-hit)
            cost+=i*.3/1e6+o*1.2/1e6;cache+=hit*.006/1e6+(i-hit)*.3/1e6+o*1.2/1e6
        local=read(folder/'Local_Dispatches.json') if (folder/'Local_Dispatches.json').exists() else []
        sel=selection[e['task_id']]
        rows.append({**e,'state':state,'cards':sel['card_ids'],'dual':sel['dual'],'zero_injection':not sel['text'],'all_miss_usd':cost,'cache_peak_usd':cache,**dict(usage),'local_dispatches':len(local),'local_seconds':sum(x.get('elapsed_seconds',0) for x in local),'wall_seconds':r.get('including_scoring_wall_seconds',0) if r else 0,'fallback':r.get('fallback_started',False) if r else False,'reason':r.get('reason') if r else None})
    arms={a:{'states':dict(collections.Counter(r['state'] for r in rows if r['arm']==a)),**{k:sum(r.get(k,0) for r in rows if r['arm']==a) for k in ['all_miss_usd','cache_peak_usd','requests','input_tokens','output_tokens','local_dispatches','local_seconds','wall_seconds']}} for a in ['B','R']}
    pairs=[]
    for tid in read(OUT/'Panels.private.json')['ids']:
        b,r=[next(x for x in rows if x['task_id']==tid and x['arm']==a) for a in ['B','R']]
        pairs.append({'task_id':tid,'B':b['state'],'R':r['state'],'cards':r['cards'],'dual':r['dual'],'zero_injection':r['zero_injection']})
    resolved={'PASS','FAIL','FAIL_NO_SUBMIT'};unresolved=sum(x['state'] not in resolved for x in rows)
    bp=arms['B']['states'].get('PASS',0);rp=arms['R']['states'].get('PASS',0)
    retained=sum(x['B']==x['R']=='PASS' for x in pairs)
    gains=sum(x['R']=='PASS' and x['B'] in resolved-{'PASS'} for x in pairs);losses=sum(x['B']=='PASS' and x['R'] in resolved-{'PASS'} for x in pairs)
    g={'net_success':rp-bp>=2,'retention':bp>0 and retained>=math.ceil(.95*bp),'cost_per_pass':bp>0 and rp>0 and arms['R']['all_miss_usd']/rp<=1.1*arms['B']['all_miss_usd']/bp,'completion_and_audit':'PENDING_OFFLINE_AUDIT'}
    result={'planned_episodes':80,'resolved':80-unresolved,'arms':arms,'pairs':pairs,'rows':rows,'gains':gains,'losses':losses,'retained':retained,'gate':g,'decision':'RUNNING_OR_INTERRUPTED' if unresolved else 'AWAITING_OFFLINE_AUDIT','teacher':0,'future_reads':0}
    save(OUT/'live/Result.json',result);return result

def run(rt):
    panel=read(OUT/'Panels.private.json');selections=read(OUT/'Selections.json');cards=read(P1/'Cards.json');mem=Memory(P1/'Cards.json',ROOT/cards['tokenizer_path'])
    for index,e in enumerate(read(OUT/'Schedule.json')):
        verify();tid=e['task_id'];eid=e['episode_id'];record=panel['tasks'][tid];folder=rt.live/'episodes'/eid;source=folder/'public';source.mkdir(parents=True)
        assert digest(record['input_path'])==record['input_sha256'];shutil.copyfile(record['input_path'],source/'input.xlsx')
        public={k:record[k] for k in v3.PUBLIC_KEYS};save(folder/'Public_Task.json',public)
        began=time.monotonic();local=[]
        def meter(capability,identity,execute):
            scoring=capability=='official_scoring'
            if scoring:
                assert rt.score_count<80 and not any(x['capability']=='official_scoring' for x in local);rt.score_count+=1
            else:
                assert rt.execution_count<10240 and sum(x['capability']!='official_scoring' for x in local)<128;rt.execution_count+=1
            rid=f'{eid}/local/{len(local)}';key=rt.budget.tool(job_id=eid,capability=capability,request_id=rid,request_hash=hashlib.sha256(identity.encode()).hexdigest())
            entry={'request_id':rid,'capability':capability,'status':'RESERVED'};local.append(entry);save(folder/'Local_Dispatches.json',local)
            start=time.monotonic();value=execute();elapsed=time.monotonic()-start
            rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(elapsed*1000)))
            entry.update(status='SETTLED',elapsed_seconds=elapsed,execution_status=value.get('status'));save(folder/'Local_Dispatches.json',local);return value
        def request(w,b,i,stage):return rt.send(w,'actor',f'{eid}/{i}',folder/'http'/str(i),b['input_token_upper'],1200-(time.monotonic()-began))
        try:
            print(canonical({'event':'EPISODE_START',**e,'index':index+1}),flush=True)
            locked=v3.run_router(public,source,rt.pool,mem.bind(request,selections[tid],e['arm'],folder/'actual_wire'),folder/'router',meter)
            actor_wall=time.monotonic()-began;score={'verdict':'FAIL','reason':locked.get('reason')}
            if locked['status']=='LOCKED_UNSCORED':
                assert digest(locked['output_path'])==locked['output_sha256'];checked=read(Path(locked['guard_evidence'])/'Result.json')
                assert checked['status']=='PASS' and checked['candidate_sha256']==locked['output_sha256']
                assert digest(record['golden_path'])==record['golden_sha256']
                score=meter('official_scoring',locked['output_sha256'],lambda:score_output(rt.pool,record['golden_path'],locked['output_path'],public,folder/'.private/score',W0/'upstream/evaluation.py'))
            elif locked['status']=='INCOMPLETE':score={'verdict':'INCOMPLETE','reason':locked.get('reason')}
            save(folder/'.private/Result.json',{**e,**locked,'score':score,'actor_wall_seconds':actor_wall,'including_scoring_wall_seconds':time.monotonic()-began})
            result=summarize();save(rt.live/'Budget_Snapshot.json',rt.budget.snapshot())
            print(canonical({'event':'EPISODE_END','completed':index+1,'planned':80,**e,'score':score['verdict'],'requests':locked['requests'],'budget_usd':rt.budget.snapshot()['charged_or_reserved_cost_microusd']/1e6,'arms':{a:result['arms'][a]['states'] for a in ['B','R']}}),flush=True)
            if score['verdict'] in ('INCOMPLETE','UNVERIFIED'):
                save(rt.live/'Stop.json',{'episode':eid,'reason':score});break
        except BaseException as ex:
            save(folder/'.private/Result.json',{**e,'status':'INCOMPLETE','score':{'verdict':'INCOMPLETE'},'reason':type(ex).__name__+':'+str(ex),'including_scoring_wall_seconds':time.monotonic()-began})
            save(rt.live/'Stop.json',{'episode':eid,'error':type(ex).__name__+':'+str(ex),'no_retry':True});summarize();save(rt.live/'Budget_Snapshot.json',rt.budget.snapshot());raise
    result=summarize();save(rt.live/'Execution_Completion.json',{'resolved':result['resolved'],'all80':result['resolved']==80,'stopped':True,'time':time.time(),'audit_required':True});save(rt.live/'Budget_Snapshot.json',rt.budget.snapshot())

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','verify','run','summary']);a=p.parse_args()
    if a.command=='prepare':prepare()
    elif a.command=='verify':print(verify())
    elif a.command=='summary':print(canonical({k:v for k,v in summarize().items() if k not in ['rows','pairs']}))
    else:run(Runtime())
