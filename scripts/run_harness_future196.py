"""One-shot authorized Future run. Preparation/verify never unseal tasks."""
import argparse
import collections
import hashlib
import json
import math
import os
import shutil
import statistics
import time
from datetime import datetime
from pathlib import Path
import prepare_harness_future196 as prep
from prepare_harness_future196 import ROOT,OUT,REPORT,W0,IMAGE,read,save,digest,canonical,v3
import run_spreadsheet_w2_execution as transport
from failure_evo.spreadsheet_domain import DockerPool,score_output
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.persistent_budget import fingerprint
from failure_evo.compiled_v31_provenance import input_snapshot,verify_check
from harness_future196_stats import compare,RESOLVED


def authorize(a,p,sha):
    if a.get('approved') is not True or a.get('future_authorized') is not True or not a.get('user_approval_reference'):
        raise PermissionError('NEW_EXPLICIT_FUTURE_AUTHORIZATION_REQUIRED')
    for k in ['run_id','endpoint','actor_max','episode_max','usd_cap','online_wall_seconds','deadline',
              'teacher_max','local_total_max','variant','scale','rescue_rule']:
        if a.get(k)!=p[k]:raise PermissionError('AUTHORIZATION_MISMATCH_'+k)
    if a.get('protocol_sha256')!=sha:raise PermissionError('PROTOCOL_SHA_MISMATCH')
    if time.time()>=datetime.fromisoformat(p['deadline']).timestamp():raise PermissionError('EXPIRED')


def claim_once(path,record):
    """O_EXCL and fsync before any Future body access; never delete this claim."""
    with Path(path).open('x') as f:
        f.write(canonical(record)+'\n');f.flush();os.fsync(f.fileno())
    fd=os.open(str(Path(path).parent),os.O_RDONLY)
    try:os.fsync(fd)
    finally:os.close(fd)


def load_authorized_records(rt):
    assert rt.authorized and read(prep.CLAIM)['protocol_sha256']==rt.sha
    assert digest(prep.MANIFEST)==rt.protocol['manifest_sha256'],'PRIVATE_MANIFEST_CHANGED'
    from spreadsheet_binding_dev_v52 import dev_record_index
    ids=[x['id'] for x in read(OUT/'Future_Metadata.json')]
    index=dev_record_index(prep.MANIFEST,ids);records={}
    with prep.MANIFEST.open('rb') as f:
        for m in read(OUT/'Future_Metadata.json'):
            loc=index['records'][m['id']];f.seek(loc['offset']);raw=f.read(loc['length'])
            assert hashlib.sha256(raw).hexdigest()==loc['sha256']
            r=json.loads(raw);assert r['id']==m['id'] and r['group_id']==m['group_id'] and r['split']=='Future'
            r['golden_sha256']=digest(r['golden_path']);records[r['id']]=r
    save(rt.live/'.private/Future_Record_Index.json',index)
    save(rt.live/'.private/Records.json',records)
    save(rt.live/'Exposure.json',dict(protocol_sha256=rt.sha,task_records_read=len(records),
        source='Original pinned private manifest after explicit authorization',
        golden_identity_read_only_on_host=True,no_teacher=True,never_retest=True))
    return records


class Runtime:
    def __init__(self,authpath):
        self.sha=prep.verify();self.protocol=p=read(OUT/'Protocol.json');a=read(authpath)
        authorize(a,p,self.sha)
        import fcntl,subprocess
        self.live=OUT/'live';self.live.mkdir(exist_ok=True)
        self.lock=(self.live/'runner.lock').open('a');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        assert not (self.live/'Started.json').exists() and not prep.CLAIM.exists(),'ONE_TIME_ONLY'
        # Read-only Docker availability before consuming the one-time claim.
        image=subprocess.check_output(['docker','image','inspect','--format','{{.Id}}',IMAGE],timeout=20,text=True).strip()
        assert image==IMAGE
        began=time.time();self.deadline=min(began+43200,datetime.fromisoformat(p['deadline']).timestamp())
        assert self.deadline-began>=640,'NOT_SENT_TIME_BUDGET'
        save(self.live/'Execution_Authorization.json',a)
        claim_once(prep.CLAIM,dict(run_id=OUT.name,protocol_sha256=self.sha,start_epoch=began,
            continuous_deadline_epoch=self.deadline,membership_sha256=p['membership_sha256'],no_second_run=True))
        self.authorized=True
        save(self.live/'Started.json',read(prep.CLAIM))
        self.budget=UsageUpperBudget(self.live/'budget.jsonl',run_id=OUT.name,protocol_hash=self.sha,
            max_calls=p['actor_max'],max_tokens=392*232000,max_tools=p['local_total_max'],
            max_cost_microusd=40000000,token_rate_microusd_per_million=1200000,
            model_rates={'actor':[300000,1200000]},tool_cost_upper_microusd=0,
            max_tool_milliseconds=p['local_total_max']*120000,tool_milliseconds_upper=120000,wall_seconds=43200)
        self.pool=DockerPool(IMAGE,OUT/'live_slots',1)
        self.executions=self.scores=0

    def send(self,w,rid,folder,bound,remaining):
        assert w['model']=='deepseek-flash' and w['thinking']=={'type':'disabled'}
        assert w['temperature']==0 and w['stream'] is False and 0<w['max_tokens']<=8192
        assert bound>=len(canonical(w).encode()),'ACTUAL_WIRE_NOT_RESERVED'
        print(canonical(dict(event='REQUEST_START',request_id=rid,remaining_run_seconds=round(min(self.deadline-time.time(),self.budget.remaining_seconds)),input_upper=bound)),flush=True)
        return transport.Runtime.send(self,w,'actor',rid,folder,bound,remaining)


def execute_episode(rt,e,record):
    folder=rt.live/'episodes'/e['episode_id'];source=folder/'public';source.mkdir(parents=True,exist_ok=False)
    assert digest(record['input_path'])==record['input_sha256']
    shutil.copyfile(record['input_path'],source/'input.xlsx')
    public={k:record[k] for k in v3.PUBLIC_KEYS};save(folder/'Public_Task.json',public)
    began=time.monotonic();local=[]
    def meter(capability,identity,execute):
        scoring=capability=='official_scoring'
        if scoring:
            assert rt.scores<392 and not any(x['capability']==capability for x in local);rt.scores+=1
        else:
            assert rt.executions<50176 and sum(x['capability']!='official_scoring' for x in local)<128;rt.executions+=1
        rid=f"{e['episode_id']}/local/{len(local)}"
        key=rt.budget.tool(job_id=e['episode_id'],capability=capability,request_id=rid,request_hash=hashlib.sha256(identity.encode()).hexdigest())
        entry=dict(request_id=rid,capability=capability,status='RESERVED');local.append(entry);save(folder/'Local_Dispatches.json',local)
        start=time.monotonic();value=execute();elapsed=time.monotonic()-start
        rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(elapsed*1000)))
        entry.update(status='SETTLED',elapsed_seconds=elapsed,execution_status=value.get('status'));save(folder/'Local_Dispatches.json',local)
        return value
    def request(w,b,i,stage=None):
        save(folder/'wire'/f'{i}.json',dict(wire=w,bound=b,stage=stage))
        return rt.send(w,f"{e['episode_id']}/{i}",folder/'http'/str(i),b['input_token_upper'],1200-(time.monotonic()-began))
    try:
        if e['arm']=='C':
            locked=v3.run_router(public,source,rt.pool,request,folder/'router',meter)
        else:
            class DirectSession(v3.v2.old.LibraryEpisode):
                def bash(self,cmd):
                    return meter('actor_tool',cmd,lambda:super(DirectSession,self).bash(cmd))
            with DirectSession(rt.pool,source,folder/'container',skill_package=None,run_id=OUT.name,
                               episode_id=e['episode_id'],arm='D') as session:
                locked=v3.v2.old.DirectActor(False).run(public,session,request,folder/'episode')
        actor_wall=time.monotonic()-began
        score={'verdict':'FAIL','reason':locked.get('reason')}
        if locked['status']=='LOCKED_UNSCORED':
            assert digest(locked['output_path'])==locked['output_sha256']
            if e['arm']=='C':
                checked=read(Path(locked['guard_evidence'])/'Result.json')
                assert checked['status']=='PASS' and checked['candidate_sha256']==locked['output_sha256']
            assert digest(record['golden_path'])==record['golden_sha256']
            score=meter('official_scoring',locked['output_sha256'],lambda:score_output(rt.pool,record['golden_path'],locked['output_path'],public,folder/'.private/score',W0/'upstream/evaluation.py'))
        elif locked['status']=='INCOMPLETE':score={'verdict':'INCOMPLETE','reason':locked.get('reason')}
        result=dict(**e,**locked,score=score,actor_wall_seconds=actor_wall,including_scoring_wall_seconds=time.monotonic()-began)
        save(folder/'.private/Result.json',result);return result
    except BaseException as exc:
        save(folder/'.private/Result.json',{**e,'status':'INCOMPLETE','score':{'verdict':'INCOMPLETE'},
            'reason':type(exc).__name__+':'+str(exc),'actor_wall_seconds':time.monotonic()-began})
        raise


def run(rt):
    completed=0;stop=None
    try:
        records=load_authorized_records(rt)
        for e in read(OUT/'Schedule.json'):
            prep.verify()
            print(canonical(dict(event='EPISODE_START',index=completed+1,planned=392,**e)),flush=True)
            r=execute_episode(rt,e,records[e['task_id']]);completed+=1
            save(rt.live/'Progress.json',dict(processed=completed,planned=392))
            save(rt.live/'Budget_Snapshot.json',rt.budget.snapshot())
            print(canonical(dict(event='EPISODE_END',processed=completed,planned=392,
                charged_or_reserved_usd=rt.budget.snapshot()['charged_or_reserved_cost_microusd']/1e6)),flush=True)
            if r['score']['verdict'] in ('UNVERIFIED','INCOMPLETE'):
                stop=dict(reason='UNRESOLVED_INFRASTRUCTURE',episode_id=e['episode_id']);break
    except BaseException as exc:
        stop=dict(reason=type(exc).__name__+':'+str(exc))
        save(rt.live/'Stop.json',stop)
    finally:
        save(rt.live/'Terminal.json',dict(completed=completed,planned=392,stop=stop,
            permanent_close=True,no_resume=True,no_second_future_run=True,time=time.time()))
        save(rt.live/'Budget_Snapshot.json',rt.budget.snapshot())
        summarize()


def summary_values(values):
    if not values:return None
    s=sorted(values)
    return dict(mean=statistics.mean(s),median=statistics.median(s),p90=s[math.ceil(.9*len(s))-1],maximum=max(s))


def summarize():
    assert (OUT/'live/Started.json').exists(),'NOT_STARTED_NO_RESULTS'
    rows=[]
    for e in read(OUT/'Schedule.json'):
        folder=OUT/'live/episodes'/e['episode_id'];f=folder/'.private/Result.json';r=read(f) if f.exists() else None
        state='NOT_STARTED' if not folder.exists() else 'INCOMPLETE'
        if r:state=r['score']['verdict'] if r['status']=='LOCKED_UNSCORED' or r['score']['verdict'] in ('UNVERIFIED','INCOMPLETE') else ('FAIL_NO_FINISH' if e['arm']=='D' else 'FAIL_NO_SUBMIT')
        usage=collections.Counter();cost=cache=0.;cache_unknown=0
        response_files=list((folder/'router').glob('*/response_*.json')) if e['arm']=='C' else list((folder/'episode').glob('response_*.json'))
        for response in response_files:
            raw=read(response);u=raw['usage'];i,o=u['prompt_tokens'],u['completion_tokens'];hit=u.get('prompt_cache_hit_tokens')
            usage.update(requests=1,input_tokens=i,output_tokens=o)
            if hit is None:cache_unknown+=1
            else:
                usage.update(cache_hit_tokens=hit,cache_miss_tokens=i-hit);cache+=hit*.006/1e6+(i-hit)*.3/1e6+o*1.2/1e6
            cost+=i*.3/1e6+o*1.2/1e6
        local=read(folder/'Local_Dispatches.json') if (folder/'Local_Dispatches.json').exists() else []
        rows.append({**e,'state':state,**dict(usage),'all_miss_usd':cost,'cache_peak_usd':cache,
            'cache_unknown_responses':cache_unknown,'local_dispatches':len(local),
            'local_capabilities':dict(collections.Counter(x['capability'] for x in local)),
            'local_seconds':sum(x.get('elapsed_seconds',0) for x in local),
            'actor_wall_seconds':r.get('actor_wall_seconds',0) if r else 0,
            'total_wall_seconds':r.get('including_scoring_wall_seconds',0) if r else 0,
            'route':r.get('route') if r else None,'fallback_started':r.get('fallback_started',False) if r else False,
            'reason':r.get('reason') if r else None})
    keys=['requests','input_tokens','output_tokens','cache_hit_tokens','cache_miss_tokens','all_miss_usd',
          'cache_peak_usd','cache_unknown_responses','local_dispatches','local_seconds','actor_wall_seconds','total_wall_seconds']
    arms={}
    for a in ['D','C']:
        sub=[x for x in rows if x['arm']==a]
        arms[a]={'states':dict(collections.Counter(x['state'] for x in sub)),
                 **{k:sum(x.get(k,0) for x in sub) for k in keys},
                 'descriptive_completed_only':{k:summary_values([x.get(k,0) for x in sub if x['state'] in RESOLVED]) for k in keys}}
        arms[a]['usd_per_pass']=arms[a]['all_miss_usd']/arms[a]['states']['PASS'] if arms[a]['states'].get('PASS') else None
    pairs=[dict(task_id=m['id'],group_id=m['group_id'],**{a:next(x['state'] for x in rows if x['task_id']==m['id'] and x['arm']==a) for a in ['D','C']}) for m in read(OUT/'Future_Metadata.json')]
    stats=compare(pairs,{a:arms[a]['all_miss_usd'] for a in arms},{a:arms[a]['actor_wall_seconds'] for a in arms},read(OUT/'Protocol.json')['rescue_rule'])
    result=dict(rows=rows,arms=arms,pairs=pairs,statistics=stats,decision='AWAITING_OFFLINE_AUDIT',teacher=0)
    save(OUT/'postrun/Metrics.json',result);return result


def audit():
    """Only terminal archives. Never sends, scores, or executes a workbook."""
    assert (OUT/'live/Terminal.json').exists(),'AUDIT_ONLY_AFTER_TERMINAL'
    sha=prep.verify();result=summarize();violations=[];guard_rows=[];rejections=[];wire_count=0
    live=OUT/'live'
    for row in result['rows']:
        root=live/'episodes'/row['episode_id']
        if not root.exists():continue
        # Only public input is mounted into actor containers; scores stay host-side.
        for f in root.glob('**/Container.json'):
            if '/.private/' in str(f):continue
            c=read(f)
            if c['image']!=IMAGE:violations.append([row['episode_id'],'CONTAINER_IMAGE'])
            for m in c['mounts']:
                if m.get('Type')=='bind' and (m.get('Destination')!='/input' or m.get('RW')):
                    violations.append([row['episode_id'],'ACTOR_NONPUBLIC_MOUNT'])
        result_path=root/'.private/Result.json'
        if result_path.exists():
            completed=read(result_path)
            if completed.get('status')=='LOCKED_UNSCORED' and completed['score']['verdict'] in ('PASS','FAIL'):
                scored=completed['score']
                record=read(live/'.private/Records.json')[row['task_id']]
                if scored.get('original_candidate_sha256')!=completed['output_sha256'] or scored.get('golden_sha256')!=record['golden_sha256'] or scored.get('scorer_sha256')!=digest(W0/'upstream/evaluation.py'):
                    violations.append([row['episode_id'],'OFFICIAL_SCORE_IDENTITY'])
        if row['arm']=='C':
            snap=input_snapshot(root/'public/input.xlsx');public=read(root/'Public_Task.json');prior={}
            for f in sorted((root/'router/compiled').glob('prelock_*.json')):
                curr={c['id']:c for c in read(f)['verified_locked_checks']}
                if any(curr.get(k)!=v for k,v in prior.items()):violations.append([row['episode_id'],'LOCK_CHANGED'])
                if any(verify_check(c,public['instruction'],snap)[0]!=c for c in curr.values()):violations.append([row['episode_id'],'UNVERIFIED_LOCK'])
                prior=curr
            for f in (root/'router/checks').glob('check_*/Result.json'):
                g=read(f);identity=read(f.parent/'Identity.json')
                for k,n in [('original_sha256','original.xlsx'),('candidate_sha256','candidate.xlsx'),('checker_sha256','checks.py'),('spec_sha256','spec.json')]:
                    if digest(f.parent/'input'/n)!=identity[k]:violations.append([row['episode_id'],'GUARD_IDENTITY'])
                if identity['original_sha256']!=digest(root/'public/input.xlsx') or identity['checker_sha256']!=digest(Path(v3.checks.__file__)):violations.append([row['episode_id'],'GUARD_SOURCE'])
                for c in read(f.parent/'input/spec.json')['checks']:
                    if verify_check(c,public['instruction'],snap)[0]!=c:violations.append([row['episode_id'],'SOFT_IN_HARD_GATE'])
                guard_rows.append(dict(episode_id=row['episode_id'],status=g['status'],issues=g.get('issues',[])))
            events=root/'router/compiled/Events.json'
            if events.exists():
                rejections.extend(dict(episode_id=row['episode_id'],detail=e['detail']) for e in read(events) if e['stage']=='rejection')
            lock=root/'router/Locked.json'
            if lock.exists():
                l=read(lock)
                if l.get('fallback_started'):
                    h=root/'router/fallback_input'
                    if digest(h/'input.xlsx')!=digest(root/'public/input.xlsx') or len(list(h.rglob('*.xlsx')))!=1:violations.append([row['episode_id'],'DIRTY_HANDOFF'])
                if l['status']=='LOCKED_UNSCORED':
                    g=read(Path(l['guard_evidence'])/'Result.json')
                    if g['status']!='PASS' or g['candidate_sha256']!=l['output_sha256'] or digest(l['output_path'])!=l['output_sha256']:violations.append([row['episode_id'],'INVALID_SUBMIT'])
                    if l['route']=='compiled':
                        e=[x for x in read(events) if x['stage']=='workflow'][-1]
                        if not(e['receipt'].get('fresh') and e['receipt'].get('cleared_before_execution') and e['receipt'].get('script_exit_code')==0 and e['execution'].get('exit_code')==0):violations.append([row['episode_id'],'STALE_OR_NONZERO_SUBMIT'])
        wirefiles=sorted((root/'wire').glob('*.json'),key=lambda f:int(f.stem))
        origins=sorted((root/'episode').glob('request_*.json'),key=lambda f:int(f.stem.split('_')[-1])) if row['arm']=='D' else [f for stage in ['compiled','fallback'] for f in sorted((root/'router'/stage).glob('request_*.json'),key=lambda f:int(f.stem.split('_')[-1]))]
        for j,f in enumerate(wirefiles):
            w=read(f)
            if j>=len(origins) or read(origins[j])!=w['wire']:violations.append([row['episode_id'],'WIRE_MUTATION'])
            if w['bound']['input_token_upper']<len(canonical(w['wire']).encode()):violations.append([row['episode_id'],'WIRE_RESERVE'])
            wire_count+=1
        if row.get('input_tokens',0)>200000 or row.get('output_tokens',0)>32000 or row.get('requests',0)>(32 if row['arm']=='D' else 20):violations.append([row['episode_id'],'EPISODE_CAP'])
    ledger=[json.loads(x) for x in (live/'budget.jsonl').read_text().splitlines()];prev='0'*64
    for r in ledger:
        body={k:v for k,v in r.items() if k!='record_hash'}
        if body['previous_hash']!=prev or fingerprint(body)!=r['record_hash']:violations.append(['LEDGER_CHAIN'])
        prev=r['record_hash']
    reqs,_=UsageUpperBudget._state(ledger);models=[r for r in reqs.values() if r['kind']=='model'];local=[r for r in reqs.values() if r['kind']=='tool']
    pending=[r for r in models if r['status'] not in ('settled','not_sent')]
    charged=sum(r.get('usage_upper',{}).get('cost_upper_microusd',r['cost_upper_microusd']) for r in models if r['status']!='not_sent')/1e6
    for r in models:
        eid,idx=r['request_id'].rsplit('/',1);w=read(live/'episodes'/eid/'wire'/f'{idx}.json')
        if r['request_hash']!=hashlib.sha256(canonical(w['wire']).encode()).hexdigest() or r['input_upper']!=w['bound']['input_token_upper']:violations.append([r['request_id'],'LEDGER_WIRE'])
        if r['capability']!='actor':violations.append([r['request_id'],'UNAUTHORIZED_MODEL'])
    if len(models)>10192 or len(local)>50568 or charged>40:violations.append(['GLOBAL_CAP'])
    for f in live.glob('episodes/*/http/*/Executor_Cleanup.json'):
        if not read(f).get('stopped'):violations.append(['EXECUTOR_NOT_STOPPED',str(f)])
    if pending:violations.append(['PENDING_OR_UNKNOWN_SEND',len(pending)])
    stats=compare(result['pairs'],{a:result['arms'][a]['all_miss_usd'] for a in ['D','C']},
                  {a:result['arms'][a]['actor_wall_seconds'] for a in ['D','C']},'positive_count_descriptive',not violations)
    accounting=dict(protocol_sha256=sha,violations=violations,passed=not violations,wire_count=wire_count,
        model_attempts=len(models),local_dispatches=len(local),unknown_or_pending=len(pending),
        unknown_or_pending_reserve_usd=sum(r['cost_upper_microusd'] for r in pending)/1e6,
        charged_or_reserved_usd=charged,postrun_model_worker_score_calls=0)
    save(OUT/'postrun/Integrity_Accounting_Audit.json',accounting)
    save(OUT/'postrun/Guard_Checks.json',guard_rows);save(OUT/'postrun/Contract_Rejections.json',rejections)
    save(OUT/'postrun/Paired_Statistics.json',stats)
    routes={}
    for route in ('compiled','fallback',None):
        sub=[x for x in result['rows'] if x['arm']=='C' and x['route']==route]
        routes[str(route)]=dict(tasks=len(sub),states=dict(collections.Counter(x['state'] for x in sub)),
            all_miss_usd=sum(x['all_miss_usd'] for x in sub),actor_wall_seconds=sum(x['actor_wall_seconds'] for x in sub))
    save(OUT/'postrun/Route_and_Guard_Summary.json',dict(routes=routes,
        guard_issue_counts=dict(collections.Counter(i.get('code','unknown') for x in guard_rows for i in x['issues'])),
        contract_rejection_counts=dict(collections.Counter(x['detail'].get('error_code','unknown') for x in rejections)),
        scope='Descriptive post-treatment routing strata, not independent randomized comparisons'))
    result.update(statistics=stats,decision=stats['decision']);save(OUT/'postrun/Metrics.json',result)
    save(OUT/'Completion.json',dict(decision=stats['decision'],terminal=True,permanent_close=True,
        complete_pairs=stats['complete_pairs'],planned_pairs=196,accounting=accounting))
    lines=['# Harness-Future196-v1 终测结果','',f"结论：{stats['decision']}。Direct {stats['D_PASS']}/196，Compiled {stats['C_PASS']}/196；新增成功 {stats['gain']}，损失成功 {stats['loss']}。完整配对 {stats['complete_pairs']}/196。",'',
        '此结论只针对固定 harness 与本项目封存任务；不是学习包或失败选题策略的独立优势。缺失不计作数学失败，缺失导致的少花费不计效率收益。','',
        f"四项门槛：{canonical(stats['gates'])}。McNemar双侧p={stats['mcnemar_two_sided']}；组级bootstrap95%={stats['group_bootstrap_95']}。",'',
        f"all-miss：D ${result['arms']['D']['all_miss_usd']:.6f}，C ${result['arms']['C']['all_miss_usd']:.6f}；含预留账本${charged:.6f}。",'',
        '|题目|Direct|Compiled|','|---|---|---|']
    lines.extend(f"|{x['task_id']}|{x['D']}|{x['C']}|" for x in result['pairs'])
    (REPORT/'Final_Result.md').write_text('\n'.join(lines)+'\n')
    print(canonical(dict(decision=stats['decision'],gates=stats['gates'],violations=len(violations))))


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['verify','run','summarize','audit']);ap.add_argument('--authorization');a=ap.parse_args()
    if a.command=='verify':print(prep.verify())
    elif a.command=='summarize':summarize()
    elif a.command=='audit':audit()
    else:
        if not a.authorization:ap.error('--authorization required')
        rt=Runtime(a.authorization);run(rt);audit()
