"""One explicitly authorized NOT_SENT continuation; no acquisition or new protocol.

Parent artifacts remain immutable, except its append-only shared budget journal.
The partial episode is reconstructed from durable responses/feedback and a saved
workspace, without re-executing its previous commands. No automatic second run.
"""
import argparse, copy, fcntl, hashlib, inspect, json, math, shutil, subprocess, sys, tarfile, time
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'scripts'),str(ROOT/'FlowEvo/src')]
import prepare_spreadsheet_w2_formula_v5 as prep
import run_spreadsheet_w2_formula_v5 as frozen
import run_spreadsheet_w2_execution as base
from failure_evo import spreadsheet_domain_v22 as common
from failure_evo.spreadsheet_domain import canonical,digest,DockerPool
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.workflow_skill_package import WorkflowSkillPackage,WorkflowActor
from spreadsheet_w2_fixtures import read,save,FORMULA

P=prep.OUT; OLD=P/'live'; OUT=P/'continuation_not_sent_02'
LABEL='single_'+FORMULA
PART=OLD/'gate'/LABEL/'50486'
OLD_RID=f'gate/{LABEL}/50486/2'
NEW_RID=OLD_RID+'/not_sent_continuation_02'
AUTH=P/'Authorization_User_Terminal.json'

def rows():return [json.loads(s) for s in (OLD/'budget.jsonl').read_text().splitlines()]

def restore_state():
    blocks=[];ins=outs=external=0;monitor=common.LoopMonitor()
    for i in range(2):
        raw=read(PART/'episode'/f'response_{i}.json')
        message,calls=common.parse_calls(raw);block=[message]
        assert len(calls)==1 and calls[0][1]=='bash'
        call_id,_,command=calls[0];external+=1
        folder=PART/'container'/f'tool_{external:03}'
        feedback=read(folder/'Public_Feedback.json')
        assert feedback['command']==command and not feedback.get('terminal')
        block.append({'role':'tool','tool_call_id':call_id,'content':canonical(feedback)})
        blocks.append(block);ins+=raw['usage']['prompt_tokens'];outs+=raw['usage']['completion_tokens']
        assert monitor.before(command,read(folder/'Workspace_Before.json')) is None
        monitor.observe(command,feedback,read(folder/'Workspace_After.json'))
    return dict(blocks=blocks,ins=ins,outs=outs,requests=2,external=external,correction=None),monitor

def state_from_wire(wire):
    return json.loads(next(m['content'][len('[Workspace State] '):] for m in wire['messages'] if m.get('content','').startswith('[Workspace State] ')))['workspace']

def check_tar(path):
    with tarfile.open(path) as tar:
        members=tar.getmembers()
        for m in members:
            p=Path(m.name)
            assert not p.is_absolute() and '..' not in p.parts
            assert m.isfile() or m.isdir(), 'NO_ARCHIVED_LINKS_OR_DEVICES'
        assert sum(m.size for m in members)<256*1024*1024
    return members

def restored_runner(actor,state):
    # Only the initial state and loop start change. The actual frozen controller
    # body, formatter, accounting, tool parsing and stop conditions are reused.
    source=inspect.getsource(common.run_episode)
    old='archive=Path(archive);archive.mkdir(parents=True,exist_ok=True);blocks=[];correction=None;ins=outs=requests=external=0'
    new="archive=Path(archive);archive.mkdir(parents=True,exist_ok=True);blocks=copy.deepcopy(INITIAL['blocks']);correction=INITIAL['correction'];ins=INITIAL['ins'];outs=INITIAL['outs'];requests=INITIAL['requests'];external=INITIAL['external']"
    assert source.count(old)==1 and source.count('for i in range(32):')==1
    source=source.replace(old,new).replace('for i in range(32):',"for i in range(INITIAL['requests'],32):")
    env=dict(common.run_episode.__globals__);env.update(INITIAL=state,build_request=actor.build_request)
    exec(compile(source,'<frozen-controller-state-restoration>','exec'),env)
    return env['run_episode']

def prepare():
    prep.verify();assert not OUT.exists()
    a=read(AUTH);p=read(P/'Protocol.json')
    assert a['approved'] and a['protocol_sha256']==read(P/'Freeze.json')['sha256']
    assert a['usd_cap']==p['usd_cap']==7 and time.time()<datetime.fromisoformat(a['deadline']).timestamp()
    r=rows();states,_=UsageUpperBudget._state(r);s=states[OLD_RID]
    assert s['status']=='not_sent' and s['not_sent']['model_http_started'] is False
    assert s['not_sent']['retry_allowed'] is False and not s.get('network_send_started')
    assert read(OLD/'Interruption.json')['request_id']==OLD_RID
    ids=read(P/'Gate_Metadata_Freeze.json')['gate24_order'];assert ids[11]=='50486'
    assert all((OLD/'gate'/LABEL/t/'.private/Result.json').exists() for t in ids[:11])
    assert all(not (OLD/'gate'/LABEL/t).exists() for t in ids[12:])
    assert not (PART/'.private/Result.json').exists()
    assert read(PART/'http/2/Executor_Cleanup.json')['stopped'] is True
    assert not (PART/'episode/response_2.json').exists()
    state,_=restore_state();q=read(OLD/'Qualified_Local_Drafts.json')[0]
    pkg=WorkflowSkillPackage(read(q['candidate']),P.name)
    assert pkg.sha256==q['package_sha256']
    expected=read(PART/'episode/request_2.json');ws=state_from_wire(expected)
    wire,bound=WorkflowActor([pkg]).build_request(read(PART/'Public_Task.json'),state['blocks'],ws,
        used_requests=2,remaining_input=200000-state['ins'],remaining_output=32000-state['outs'])
    assert wire==expected and bound==read(PART/'episode/projection_2.json')
    assert hashlib.sha256(canonical(wire).encode()).hexdigest()==read(PART/'http/2/Request_Identity.json')['wire_sha256']
    archive=PART/'container/workspace.final.tar';check_tar(archive)
    assert digest(archive)==read(PART/'container/Artifact_Preservation.json')['sha256']
    # Conservatively charge the old active episode duration, including DNS
    # attempts, from container creation through preservation; no episode reset.
    elapsed=(PART/'container/Artifact_Preservation.json').stat().st_mtime-(PART/'container/Container.json').stat().st_mtime
    assert 0<elapsed<1200
    old_files={str(f.relative_to(ROOT)):digest(f) for f in OLD.rglob('*') if f.is_file() and f.name not in ('budget.jsonl','runner.lock','budget.jsonl.lock')}
    OUT.mkdir();save(OUT/'Old_Artifacts.json',old_files);save(OUT/'Restored_Episode_State.json',state)
    raw=(OLD/'budget.jsonl').read_bytes()
    save(OUT/'Supplement.json',dict(parent_run=P.name,parent_protocol_sha256=read(P/'Freeze.json')['sha256'],
        role='EXPOSED_GATE24_SINGLE_NOT_SENT_CONTINUATION',original_not_sent=OLD_RID,new_physical_request=NEW_RID,
        completed_R_skipped=ids[:11],remaining_R_order=ids[11:],Teacher=0,B_episodes=0,new_actor_max=414,
        new_tool_max=1662,new_scores_max=13,shared_parent_usd_cap=7,new_independent_budget=0,
        parent_clock_reset=False,episode_seconds_used=elapsed,episode_clock_basis='original container receipt to artifact preservation wall timestamps',
        episode_input_used=state['ins'],episode_output_used=state['outs'],episode_requests_used=2,episode_tools_used=2,
        old_budget_prefix_bytes=len(raw),old_budget_prefix_sha256=hashlib.sha256(raw).hexdigest(),
        interruption_policy='Any further interruption stops; no automatic retry; parent interruption remains immutable.',
        gate14='NOT_AUTHORIZED_BY_THIS_SUPPLEMENT',v51='NOT_APPLIED',workspace_restore='Same bytes restored inside fresh offline container; prior commands never re-executed.'))
    print('PREPARED; no API or Worker calls')

def verify():
    prep.verify();f=read(OUT/'Freeze.json')
    for p,h in f['files'].items():assert digest(ROOT/p)==h,p
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for p,h in read(OUT/'Old_Artifacts.json').items():assert digest(ROOT/p)==h,p
    s=read(OUT/'Supplement.json');raw=(OLD/'budget.jsonl').read_bytes()
    assert hashlib.sha256(raw[:s['old_budget_prefix_bytes']]).hexdigest()==s['old_budget_prefix_sha256']
    st,_=UsageUpperBudget._state(rows());assert st[OLD_RID]['status']=='not_sent'
    return f['sha256']

def freeze():
    assert read(OUT/'Acceptance.json')['status']=='PASS' and not (OUT/'Freeze.json').exists()
    files=[OUT/'Supplement.json',OUT/'Old_Artifacts.json',OUT/'Restored_Episode_State.json',OUT/'Acceptance.json',Path(__file__),ROOT/'scripts/test_spreadsheet_w2_formula_v5_continuation_02.py']
    hashes={str(p.relative_to(ROOT)):digest(p) for p in files};sha=hashlib.sha256(canonical(hashes).encode()).hexdigest()
    save(OUT/'Freeze.json',dict(files=hashes,sha256=sha))
    save(OUT/'Authorization.json',dict(approved=True,supplement_sha256=sha,parent_authorization_sha256=digest(AUTH),
        shared_usd_cap=7,user_approval_reference='2026-12-04 user explicitly directs a NOT_SENT supplement to finish only 50486 plus remaining 12 R tasks; same USD7 cap; no acquire/B/11 completed R rerun.'))
    print(verify())

class Runtime:
    def __init__(self):
        sha=verify();s=read(OUT/'Authorization.json');a=read(AUTH);p=read(P/'Protocol.json')
        assert s['approved'] is True and s['supplement_sha256']==sha and s['parent_authorization_sha256']==digest(AUTH)
        expected={'run_id':p['run_id'],'protocol_sha256':read(P/'Freeze.json')['sha256'],'endpoint':'https://api.deepseek.com/chat/completions',
            'teacher_max':p['teacher_max'],'actor_max':p['gate_actor_requests_max'],'local_probes_max':p['local_probe_total_max'],
            'gate_episodes_max':p['gate_episodes_max'],'usd_cap':p['usd_cap'],'online_wall_seconds':p['online_wall_seconds'],'deadline':p['deadline']}
        assert a['approved'] and a['user_approval_reference'] and all(a[k]==v for k,v in expected.items())
        self.deadline=datetime.fromisoformat(a['deadline']).timestamp();assert time.time()<self.deadline
        self.lock=(OLD/'runner.lock').open('a+');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (OUT/'Started.json').exists():raise RuntimeError('CONTINUATION_ALREADY_STARTED_NO_AUTOMATIC_RETRY')
        c=dict(rows()[0]['payload']['config']);c.pop('currency');c.pop('cost_unit')
        assert c['max_cost_microusd']==7000000 and c['protocol_hash']==expected['protocol_sha256']
        self.budget=UsageUpperBudget(OLD/'budget.jsonl',**c)
        self.live=OUT/'live';self.live.mkdir();self.pool=DockerPool(base.IMAGE,P/'global_slots',1)
        self.new_sent=0;self.new_tools=0;self.scores=0
        save(OUT/'Started.json',{'at':time.time(),'parent_clock_not_reset':True})
    def send(self,wire,role,rid,folder,bound,episode_remaining=None):
        assert role=='actor' and self.new_sent<414
        self.new_sent+=1
        return frozen.Runtime._send(self,wire,role,rid,folder,bound,episode_remaining)

def restore_workspace(session):
    archive=PART/'container/workspace.final.tar';members=check_tar(archive)
    names=[m.name for m in members if m.isfile()]
    with archive.open('rb') as source:
        subprocess.run(['docker','exec','-i',session.name,'tar','--no-same-owner','--no-same-permissions','--no-overwrite-dir','-C','/workspace','-xf','-',*names],stdin=source,capture_output=True,check=True,timeout=20)
    state,monitor=restore_state()
    session.calls=state['external'];session.loop_monitor=monitor
    assert session.workspace_state()==state_from_wire(read(PART/'episode/request_2.json'))
    session.started-=read(OUT/'Supplement.json')['episode_seconds_used']
    save(session.archive/'Restoration.json',{'archive':str(archive),'sha256':digest(archive),'semantic_state_verified':True,
        'prior_commands_reexecuted':0,'prior_requests_resent':0,'requests_used':2,'tools_used':2})

def run():
    rt=Runtime();s=read(OUT/'Supplement.json');q=read(OLD/'Qualified_Local_Drafts.json')[0]
    pkg=WorkflowSkillPackage(read(q['candidate']),P.name);assert pkg.sha256==q['package_sha256']
    actor=WorkflowActor([pkg]);package_dir=OLD/'gate'/LABEL/'skills'
    results=[]
    for public,private in base.gate_tasks(s['remaining_R_order']):
        tid=public['id'];target=rt.live/'gate'/LABEL/tid;target.mkdir(parents=True,exist_ok=False)
        source=target/'public';source.mkdir();assert digest(private['input_path'])==public['input_sha256']
        shutil.copyfile(private['input_path'],source/'input.xlsx');save(target/'Public_Task.json',public)
        class Metered(common.PreservingEpisode):
            def bash(self,command):
                if rt.new_tools>=1662:raise base.BudgetExhausted('SUPPLEMENT_TOOL_CAP')
                rt.new_tools+=1;rid=f'continuation_02/gate/{LABEL}/{tid}/tool/{self.calls}'
                key=rt.budget.tool(job_id=tid,capability='actor_tool',request_id=rid,request_hash=hashlib.sha256(command.encode()).hexdigest())
                value=super().bash(command);rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(value['elapsed_seconds']*1000)))
                return value
        def request(wire,bound,index):
            rid=f'gate/{LABEL}/{tid}/{index}'
            if tid=='50486' and index==2:
                assert wire==read(PART/'episode/request_2.json');rid=NEW_RID
            else:assert rid not in UsageUpperBudget._state(rows())[0]
            save(target/'episode'/f'identity_{index}.json',{'logical_id':f'gate/{LABEL}/{tid}/{index}','physical_id':rid,'supplement_sha256':read(OUT/'Freeze.json')['sha256']})
            return rt.send(wire,'actor',rid,target/'http'/str(index),bound['input_token_upper'],session.remaining)
        print(canonical({'phase':'R24_CONTINUATION','task':tid,'completed':len(results),'planned':13}),flush=True)
        with Metered(rt.pool,source,target/'container',skill_package=package_dir) as session:
            if tid=='50486':
                restore_workspace(session)
                locked=restored_runner(actor,read(OUT/'Restored_Episode_State.json'))(public,session,request,target/'episode')
                locked['executed_bash_calls']+=2
                save(target/'episode/Locked.json',locked)
            else:locked=actor.run(public,session,request,target/'episode')
        score={'verdict':'FAIL','reason':locked.get('reason')};private_folder=target/'.private';private_folder.mkdir(mode=0o700)
        if locked['status']=='LOCKED_UNSCORED':
            assert rt.scores<13;rt.scores+=1;assert digest(private['golden_path'])==private['golden_sha256']
            key=rt.budget.tool(job_id=tid,capability='scoring',request_id=f'continuation_02/gate/{LABEL}/{tid}/score',request_hash=locked['output_sha256'])
            started=time.monotonic();score=base.score_output(rt.pool,private['golden_path'],locked['output_path'],public,private_folder/'score',base.W0/'upstream/evaluation.py')
            rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-started)*1000)))
        save(private_folder/'Result.json',{'id':tid,**locked,'score':score})
        results.append({'id':tid,'result_path':str(private_folder/'Result.json')})
        save(rt.live/'Progress.json',{'completed':len(results),'planned':13,'results':results})
        print(canonical({'completed':len(results),'planned':13,'task':tid,'verdict':score['verdict'],'new_requests':rt.new_sent}),flush=True)
        if locked['status']=='INCOMPLETE':raise RuntimeError('GATE_INCOMPLETE_STOP')
    verify()
    save(rt.live/'Complete.json',{'ids':s['remaining_R_order'],'results':results,'new_requests':rt.new_sent,'new_tools':rt.new_tools,
        'new_scores':rt.scores,'parent_interruption_preserved':True,'old_records_unchanged':True,'Gate14':'NOT_STARTED'})

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['prepare','freeze','verify','run']);args=ap.parse_args()
    if args.command=='run':
        try:run()
        except BaseException as e:
            if (OUT/'Started.json').exists():save(OUT/'Stopped.json',{'type':type(e).__name__,'message':str(e),'no_automatic_retry':True})
            raise
    else:print(globals()[args.command]())
