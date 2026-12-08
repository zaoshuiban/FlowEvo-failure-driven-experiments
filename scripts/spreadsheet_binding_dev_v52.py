"""Binding acquisition (<=2 Teacher) then ONE fixed Dev40 B/R panel.

Preparation sees split metadata only. No old result edits, Gate retries, model
scorers or Future sends. Future196 remains sealed pending the fixed Dev exit
gate and a separately bounded authorization; no candidate changes after Dev.
"""
import argparse,collections,copy,hashlib,json,math,mmap,random,re,shutil,sys,tarfile,time,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path[:0]=[str(ROOT/'FlowEvo/src'),str(ROOT/'scripts')]
import run_spreadsheet_w2_execution as base
import run_spreadsheet_w2_recovery as recovery
import run_spreadsheet_w2_formula_v5 as transport_runner
import prepare_spreadsheet_w2_formula_sse as projection
from failure_evo import workflow_interface_v52 as policy
from failure_evo import spreadsheet_domain_v23 as common
from failure_evo.spreadsheet_domain import canonical,digest,EpisodeLimit
from failure_evo.workflow_delivery_v4 import parse_delivery,error_feedback,return_faults,skeleton,closed_schema_instruction
from spreadsheet_w2_validation_v4 import validate_candidate
from spreadsheet_w2_fixtures import read,save,FORMULA,BINDING
OUT=ROOT/'runs/spreadsheet_binding_dev_v52_20261205'
REPORT=ROOT/'reports/spreadsheet_binding_dev_v52_20261205'
PREVIOUS=ROOT/'runs/spreadsheet_w2_recovery_v2_20261203'
FORMULA_PARENT=ROOT/'runs/spreadsheet_w2_formula_v5_20261204'
W0=base.W0
capacity=projection.capacity
check_boundary=projection.check_boundary

def formula_candidate():return read(OUT/'Formula_Candidate.json')
def dev_record_index(path,ids):
    """Index metadata/byte offsets only; never decode other split task bodies.

    The original pinned manifest has json.dumps(indent=2) layout. Fail closed
    on layout changes. Formal Dev then seeks only the selected record spans.
    """
    selected={};id_re=re.compile(rb'^      "id": "([A-Za-z0-9_-]+)"',re.M)
    with Path(path).open('rb') as source,mmap.mmap(source.fileno(),0,access=mmap.ACCESS_READ) as buf:
        begin=buf.find(b'  "records": [\n');assert begin>=0
        end=buf.find(b'\n  ],',begin);assert end>begin
        for start in re.compile(rb'^    \{\n',re.M).finditer(buf,begin,end):
            stop=buf.find(b'\n    }',start.start(),end)+6;assert stop>start.start()
            match=id_re.search(buf,start.start(),stop);assert match
            tid=match[1].decode('ascii')
            if tid in ids:
                assert tid not in selected
                selected[tid]={'offset':start.start(),'length':stop-start.start(),
                    'sha256':hashlib.sha256(buf[start.start():stop]).hexdigest()}
    assert set(selected)==set(ids)
    return {'method':'metadata IDs and byte offsets only; no task body JSON decoded',
        'manifest_sha256':digest(path),'records':selected}
def revision_wire(initial,content,feedback):
    check_boundary(feedback);wire=copy.deepcopy(initial);payload=json.loads(wire['messages'][1]['content'])
    payload['revision']={'previous_formal_content':content,'public_validation_feedback':feedback,
        'instruction':'Correct actual observed defects. NOT_EXECUTED is not numerical failure. Return a complete replacement.'}
    payload['zz_final_delivery_rule']=closed_schema_instruction(BINDING)
    wire['messages'][1]['content']=canonical(payload);capacity(wire);return wire

def prepare():
    if OUT.exists():raise RuntimeError('PREPARATION_EXISTS_NO_OVERWRITE')
    OUT.mkdir();REPORT.mkdir();provenance={}
    def pin(p):provenance[str(p.relative_to(ROOT))]=digest(p)
    old=read(FORMULA_PARENT/'live/Qualified_Local_Drafts.json')[0];p=Path(old['candidate']);candidate=read(p)
    assert hashlib.sha256(candidate['code'].encode()).hexdigest()==old['source_sha256']=='a651876273afeaa08d6c6c92df6e8d9bc207b29e9620ccac8a755b4abe5c3138'
    save(OUT/'Formula_Candidate.json',candidate);pin(p);pin(p.parent/'Validation.json')
    for section in ['fixtures','source_checks']:
        matrix=read(PREVIOUS/section/'Matrix.json');specs=[s for s in matrix['specifications'] if s['skill_id']==BINDING]
        for s in specs:
            src=PREVIOUS/section/s['fixture'];dest=OUT/section/s['fixture']
            shutil.copytree(src,dest)
            for name,key in [('input.xlsx','input_sha256'),('Request.json','request_sha256')]:
                assert digest(dest/name)==s[key];pin(src/name)
        save(OUT/section/'Matrix.json',{'specifications':specs,'private_scoring_used':False})
        pin(PREVIOUS/section/'Matrix.json')
    wire=read(PREVIOUS/'teacher_previews'/f'{BINDING}.json');pin(PREVIOUS/'teacher_previews'/f'{BINDING}.json')
    payload=json.loads(wire['messages'][1]['content'])
    payload['source_materials'],audit=projection.compact_sources(payload['source_materials'])
    payload['projection_instruction']='Exact text references refer to earlier public records. Only explicitly logged repeated/large read-only stdout is excerpted; source archives retain the original bytes. No Dev/Gate/Future material.'
    payload['delivery_schema']=skeleton(BINDING)
    payload['new_run_instruction']='Only acquire explicit_binding_layout_guard from the same four Learn sources. Implement profile_workbook (compact <=2048 UTF8 bytes) and guarded_write. No formula operation. Include compact legal public fixture invocation examples in l2_workflow. Run the invoker directly and inspect JSON stdout; do not redirect reusable check_diagnostics.json. Do not infer private task semantics or silently fuzzy-match keys.'
    payload['zz_final_delivery_rule']=closed_schema_instruction(BINDING)
    wire['messages'][0]['content']+=closed_schema_instruction(BINDING)
    wire['messages'][1]['content']=canonical(payload)
    wire.update(stream=True,stream_options={'include_usage':True})
    check_boundary(wire);save(OUT/'teacher_previews'/f'{BINDING}.json',wire)
    save(OUT/'Teacher_Capacity.json',capacity(wire));save(OUT/'Public_Projection_Audit.json',audit)
    splits=read(W0/'splits.json');exposure=read(W0/'exposure_manifest.json');pin(W0/'splits.json');pin(W0/'exposure_manifest.json')
    dev=[x for x in splits['membership'] if x['split']=='Dev'];future=[x for x in splits['membership'] if x['split']=='Future']
    assert len(dev)==40 and len(future)==196
    known=set(exposure['spreadsheetbench_prior_ids']);exposed=[x['id'] for x in dev if x['id'] in known]
    order=sorted(x['id'] for x in dev);random.Random(20261205).shuffle(order)
    save(OUT/'Dev_Metadata.json',{'selection':'Original full Dev split, no task/score-based selection','membership':dev,
        'known_exposed_ids':exposed,'not_known_exposed_count':40-len(exposed),'source_lineage':'not fully verified',
        'Future_count':len(future),'Future_body_read':False,'Dev_body_read_in_preparation':False})
    save(OUT/'Schedule.json',{'ids':order,'episodes':[{'task_id':tid,'group':g} for i,tid in enumerate(order) for g in (['B','R'] if i%2==0 else ['R','B'])]})
    save(OUT/'Dev_Record_Index.json',dev_record_index(W0/'.private/dataset_manifest.private.json',order))
    save(OUT/'Exit_Gate.json',{'user_agreed':True,'denominator':40,'min_R_minus_B_PASS':2,
        'requires_all_80_resolved_and_no_UNVERIFIED_or_infrastructure_missing':True,
        'requires_actual_skill_execution_on_at_least_one_R_PASS':True,
        'requires_no_confirmed_skill_misuse_caused_loss':True,
        'manual_attribution_review':'Evidence review only, no score changes or selection of candidate/task. Unknown attribution blocks advance.',
        'exposure_reporting':'Show original40 and known-exposed3 / not-known-exposed37 separately; do not call all40 untouched.',
        'failure':'Close design; no prompt/candidate revisions, no repeats, no Future.',
        'success':'Freeze identical package for Future196; requires its separately bounded paid authorization. Do not read Future before gate.'})
    protocol={'run_id':OUT.name,'stage':'Binding acquisition + fixed Dev40 whole-package value',
        'teacher_max':2,'gate_actor_requests_max':2560,'gate_episodes_max':80,'local_probe_total_max':48,
        'usd_cap':10,'online_wall_seconds':43200,'deadline':'2026-12-12T23:59:59+08:00',
        'episode_limits':{'requests':32,'tools':128,'input_tokens':200000,'output_tokens':32000,'seconds':1200},
        'teacher':{'model':'deepseek-v4-pro','thinking':{'type':'enabled'},'reasoning_effort':'high','max_tokens':32768,
                   'stream':True,'stream_options':{'include_usage':True},'wire_input_upper':393216},
        'actor':{'model':'deepseek-flash','thinking':{'type':'disabled'},'temperature':0,'stream':False},
        'provider':'https://api.deepseek.com/chat/completions',
        'price_source':'https://api-docs.deepseek.com/quick_start/pricing/','price_checked':'2026-12-05',
        'peak_prices_per_million':{'teacher':[1.32,3.96],'actor':[.3,1.2]},
        'all_miss_full_token_upper_usd':80*.0984+2*(393216*1.32+32768*3.96)/1e6,
        'preparation_worker_max':12,'candidate_validation_worker_max':36,'formal_worker_max':10240,'score_max':80,
        'validation':'8 binding tests/13 dispatches +4 scoped Learn probes +1 real compiled binding per candidate; <=2 candidates',
        'formula_model_requests':0,'model_retrieval_scoring_compilation':0,
        'B':'Original common native bash/finish tool baseline, plus shared v2.3 bounded feedback/Python-body loop detection and identical provenance reminder',
        'R':'Same B + unchanged formula learned Python with v5.2 host overlay + newly qualified binding package',
        'acquisition_failure':'Stop without Dev if binding fails; do not substitute another package or run formula-only Dev',
        'no_changes_after_Dev_start':True,'Future':'SEALED_NOT_AUTHORIZED_IN_THIS_RUN',
        'scope':'Joint fixed package + disclosed host policies, not isolated code effect or independent learning-selection superiority',
        'send_rule':'Remaining >=640 seconds, existing total600/read120/cleanup10; SEND_UNKNOWN/NOT_SENT stops, no retry or clock reset',
        'old_unknown_reserves':'Retain in old independent ledgers. No credits, repairs or old request recovery.'}
    save(OUT/'Protocol.json',protocol)
    pin(W0/'.private/dataset_manifest.private.json');pin(W0/'upstream/evaluation.py')
    # Only hash private manifest; never parse task bodies in this preparation.
    save(OUT/'Provenance.json',provenance)
    public={'id':'old_fixture','instruction':'Inspect the public synthetic workbook and finish the specified operation.',
        'instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'fixture','input_sha256':'fixture'}
    pkg=policy.Package(candidate,OUT.name)
    for g,ps in [('B',[]),('R_formula_only_preview',[pkg])]:
        w,b=policy.Actor(ps).build_request(public,[],{'files':[]});save(OUT/f'{g}_Wire_Preview.json',w)
    print(canonical({'prepared':True,'Teacher':0,'Dev_body_read':False,'known_exposed_dev':exposed,'capacity':capacity(wire)}))

def verify():
    f=read(OUT/'Freeze.json');assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for p,h in f['files'].items():assert digest(ROOT/p)==h,p
    return f['sha256']

def freeze():
    assert not (OUT/'Freeze.json').exists() and read(OUT/'zero_api/Acceptance.json')['status']=='PASS'
    files=dict(read(OUT/'Provenance.json'))
    paths=[p for p in OUT.rglob('*') if p.is_file() and p.suffix!='.lock']
    paths += [Path(__file__),Path(policy.__file__),Path(common.__file__),ROOT/'scripts/test_spreadsheet_binding_dev_v52.py']
    paths.append(REPORT/'Preparation_Result.md')
    # Bind the actual imported repository dependency graph, including scoped
    # old-engine function globals and the tokenizer capacity helpers.
    for module in tuple(sys.modules.values()):
        source=getattr(module,'__file__',None)
        if source:
            path=Path(source).resolve()
            if path.suffix=='.py' and path.is_relative_to(ROOT) and path.is_file():paths.append(path)
    paths.extend(p for p in (ROOT/'runs/spreadsheet_w2_execution_20261203/tokenizer').rglob('*') if p.is_file())
    # Relevant existing executable dependencies only, not all history.
    for name in ['spreadsheet_w2_validation_v4.py','spreadsheet_w2_validation_v3.py','spreadsheet_w2_fixtures.py','run_spreadsheet_w2_execution.py','run_spreadsheet_w2_recovery.py','run_spreadsheet_w2_formula_v5.py','prepare_spreadsheet_w2_formula_sse.py','prepare_spreadsheet_w2_execution.py']:
        paths.append(ROOT/'scripts'/name)
    for name in ['workflow_delivery_v2.py','workflow_delivery_v4.py','workflow_delivery_v3.py','workflow_delivery_v5.py','workflow_skill_package.py','workflow_interface_v51.py','spreadsheet_semantic_v22.py','spreadsheet_domain_v22.py','spreadsheet_domain.py','spreadsheet_budget_v2.py','persistent_budget.py','teacher_sse_transport_v2.py','deadline_transport.py','network_transport.py','runtime.py']:
        paths.append(ROOT/'FlowEvo/src/failure_evo'/name)
    files.update({str(p.relative_to(ROOT)):digest(p) for p in paths});sha=hashlib.sha256(canonical(files).encode()).hexdigest()
    save(OUT/'Freeze.json',{'sha256':sha,'files':files});p=read(OUT/'Protocol.json')
    save(OUT/'Authorization_Template.json',{'approved':False,'run_id':OUT.name,'protocol_sha256':sha,
        'endpoint':p['provider'],'teacher_max':2,'actor_max':2560,'local_probes_max':48,'gate_episodes_max':80,
        'usd_cap':10,'online_wall_seconds':p['online_wall_seconds'],'deadline':p['deadline'],'user_approval_reference':None})
    print(verify())

def engine():
    env=dict(base.__dict__);env.update(OUT=OUT,WorkflowSkillPackage=policy.Package,WorkflowActor=policy.Actor,export_packages=policy.export)
    fn=base.compile_probe;compiled=types.FunctionType(fn.__code__,env,fn.__name__,fn.__defaults__)
    def checked(rt,candidate,folder):
        parse_delivery(canonical(candidate),BINDING);result=compiled(rt,candidate,folder)
        faults=[]
        for p in (folder/'compiled_binding/.workflow_skill_calls').glob('*.json'):faults.extend(return_faults(read(p).get('result',{})))
        result['return_exception_findings']=faults;result['passed']=result['passed'] and not faults
        save(folder/'Compiled_Binding.json',result);return result
    return {'compile_probe':checked}

_env=dict(recovery.__dict__);_env.update(OUT=OUT,verify=verify,capacity=capacity,revision_wire=revision_wire,
    check_boundary=check_boundary,parse_delivery=parse_delivery,error_feedback=error_feedback,validate_candidate=validate_candidate,engine=engine)
def clone(fn):return types.FunctionType(fn.__code__,_env,fn.__name__,fn.__defaults__,fn.__closure__)
class Runtime(recovery.Runtime):
    __init__=clone(recovery.Runtime.__init__)
    send=transport_runner.Runtime.send
    _send=transport_runner.Runtime._send
_env['validate']=clone(recovery.validate)
_teacher=clone(recovery.teacher)

def acquire(rt):
    if rt.teacher_records or (rt.live/'Acquisition_Complete.json').exists():raise RuntimeError('ALREADY_STARTED_NO_RESEND')
    initial=read(OUT/'teacher_previews'/f'{BINDING}.json');wire=initial;qualified=[]
    for attempt in range(2):
        result,content,folder=_teacher(rt,BINDING,f'learn_{attempt}',wire)
        if result['qualified_local']:
            qualified.append({'candidate':str(folder/'validation/Candidate.json'),'skill_id':BINDING,
                'source_sha256':result['compiled_binding']['source_sha256']});break
        if attempt==0:wire=revision_wire(initial,content,result)
    save(rt.live/'Qualified_Local_Drafts.json',qualified)
    save(rt.live/'Acquisition_Complete.json',{'qualified':len(qualified),'teacher_requests':len(rt.teacher_records)})
    return qualified

def dev_tasks(ids):
    # Called only after acquisition has finished, never in prepare or Teacher.
    path=W0/'.private/dataset_manifest.private.json';index=read(OUT/'Dev_Record_Index.json');selected=[]
    assert digest(path)==index['manifest_sha256'] and set(ids)==set(index['records'])
    with path.open('rb') as f:
        for tid in ids:
            loc=index['records'][tid];f.seek(loc['offset']);raw=f.read(loc['length'])
            assert hashlib.sha256(raw).hexdigest()==loc['sha256']
            r=json.loads(raw);assert r['split']=='Dev' and r['id']==tid
            public={k:r[k] for k in ('id','instruction','instruction_type','answer_position','group_id','input_sha256')}
            selected.append((public,r))
    return selected

def run(authorization):
    rt=Runtime(authorization)
    if (rt.live/'Started.json').exists():raise RuntimeError('ALREADY_STARTED_NO_REPLAY')
    save(rt.live/'Started.json',{'at':time.time(),'clock_never_reset':True})
    qualified=acquire(rt)
    if not qualified:
        save(rt.live/'Complete.json',{'status':'ACQUISITION_NOT_QUALIFIED','Dev_episodes':0,'Future_started':False});return
    packages=[policy.Package(formula_candidate(),OUT.name),policy.Package(read(qualified[0]['candidate']),OUT.name)]
    policy.export(packages,OUT/'deployment')
    identities={str(p.relative_to(ROOT)):digest(p) for p in (OUT/'deployment').rglob('*') if p.is_file()}
    save(rt.live/'Frozen_Evaluation_Package.json',{'files':identities,'before_first_Dev_request':True})
    schedule=read(OUT/'Schedule.json');taskmap={p['id']:(p,v) for p,v in dev_tasks(schedule['ids'])}
    # Full catalog capacity and fairness before ANY Dev network request; no model smoke.
    first=next(iter(taskmap.values()))[0]
    for g,ps in [('B',[]),('R',packages)]:
        wire,bound=policy.Actor(ps).build_request(first,[],{'files':[]})
        save(rt.live/f'{g}_Actual_Catalog_Preview.json',wire)
    results=[]
    for item in schedule['episodes']:
        for p,h in identities.items():assert digest(ROOT/p)==h
        tid=item['task_id'];g=item['group'];public,private=taskmap[tid]
        target=rt.live/'dev'/g/tid;target.mkdir(parents=True,exist_ok=False);source=target/'public';source.mkdir()
        assert digest(private['input_path'])==public['input_sha256'];shutil.copyfile(private['input_path'],source/'input.xlsx');save(target/'Public_Task.json',public)
        class Metered(common.PreservingEpisode):
            def bash(self,command):
                key=rt.budget.tool(job_id=tid,capability='actor_tool',request_id=f'{g}/{tid}/tool/{self.calls}',request_hash=hashlib.sha256(command.encode()).hexdigest())
                value=super().bash(command);rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(value['elapsed_seconds']*1000)));return value
        def request(w,b,i):return rt.send(w,'actor',f'{g}/{tid}/{i}',target/'http'/str(i),b['input_token_upper'],session.remaining)
        with Metered(rt.pool,source,target/'container',skill_package=OUT/'deployment' if g=='R' else None) as session:
            locked=policy.Actor(packages if g=='R' else []).run(public,session,request,target/'episode')
        folder=target/'.private';folder.mkdir(mode=0o700);score={'verdict':'FAIL','reason':locked.get('reason')}
        if locked['status']=='LOCKED_UNSCORED':
            assert digest(private['golden_path'])==private['golden_sha256']
            key=rt.budget.tool(job_id=tid,capability='scoring',request_id=f'{g}/{tid}/score',request_hash=locked['output_sha256'])
            start=time.monotonic();score=base.score_output(rt.pool,private['golden_path'],locked['output_path'],public,folder/'score',W0/'upstream/evaluation.py')
            rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-start)*1000)))
        save(folder/'Result.json',{'id':tid,**locked,'score':score});results.append({'id':tid,'group':g,'path':str(folder/'Result.json')})
        save(rt.live/'Progress.json',{'processed':len(results),'planned':80});print(canonical({'processed':len(results),'planned':80}),flush=True)
        if locked['status']=='INCOMPLETE':raise RuntimeError('INCOMPLETE_STOP')
    save(rt.live/'Complete.json',{'results':results,'Dev40_only':True,'Future_started':False,'status':'READY_FOR_LOCKED_RESULT_AND_ATTRIBUTION_REVIEW'})

def summarize():
    """Read locked records only. Never rescore, reopen task data, or start Future."""
    verify();schedule=read(OUT/'Schedule.json');meta=read(OUT/'Dev_Metadata.json');rows=[]
    for item in schedule['episodes']:
        tid=item['task_id'];group=item['group'];folder=OUT/'live/dev'/group/tid
        path=folder/'.private/Result.json';locked=read(path) if path.exists() else None
        state='INCOMPLETE' if folder.exists() else 'NOT_STARTED';finished=False
        if locked:
            finished=locked['status']=='LOCKED_UNSCORED'
            state=(locked['score'].get('verdict','UNVERIFIED') if finished else
                   'INCOMPLETE' if locked['status']=='INCOMPLETE' else 'FAIL_NO_FINISH')
            if state not in ('PASS','FAIL','FAIL_NO_FINISH','INCOMPLETE'):state='UNVERIFIED'
        usage=collections.Counter();calls=[];tools=[]
        for p in (folder/'episode').glob('response_*.json'):
            u=read(p).get('usage',{});usage.update(requests=1,input_tokens=u.get('prompt_tokens',0),output_tokens=u.get('completion_tokens',0),cache_hit_tokens=u.get('prompt_cache_hit_tokens',0))
        for p in (folder/'container').glob('tool_*/Receipt.json'):tools.append(read(p))
        archive=folder/'container/workspace.final.tar'
        if archive.exists():
            with tarfile.open(archive) as t:
                for member in t:
                    if member.isfile() and member.name.startswith('./.workflow_skill_calls/') and member.name.endswith('.json') and member.size<=4194304:
                        c=json.load(t.extractfile(member));calls.append({'skill_id':c.get('skill_id'),'executed':c.get('executed'),
                            'status':c.get('result',{}).get('status'),'archive':str(archive.relative_to(ROOT)),
                            'member':member.name,'record_sha256':hashlib.sha256(canonical(c).encode()).hexdigest()})
        rows.append({**item,'state':state,'finished':finished,'reason':locked.get('reason') if locked else None,
            'result_path':str(path.relative_to(ROOT)) if locked else None,'usage':dict(usage),
            'all_miss_usd':(usage['input_tokens']*.3+usage['output_tokens']*1.2)/1e6,
            'cache_aware_peak_estimate_usd':((usage['input_tokens']-usage['cache_hit_tokens'])*.3+usage['cache_hit_tokens']*.006+usage['output_tokens']*1.2)/1e6,
            'tool_calls':len(tools),'bash_executed':sum(bool(t.get('executed')) for t in tools),
            'worker_elapsed_seconds':sum(t.get('elapsed_seconds',0) for t in tools),'skill_invocations':calls})
    by={(x['task_id'],x['group']):x for x in rows};known=set(meta['known_exposed_ids']);pairs=[]
    resolved={'PASS','FAIL','FAIL_NO_FINISH'}
    for tid in schedule['ids']:
        b=by[tid,'B'];r=by[tid,'R'];category='UNRESOLVED'
        if b['state'] in resolved and r['state'] in resolved:
            category='BOTH_PASS' if b['state']==r['state']=='PASS' else 'R_ONLY_PASS' if r['state']=='PASS' else 'B_ONLY_PASS' if b['state']=='PASS' else 'BOTH_FAIL'
        pairs.append({'id':tid,'B':b['state'],'R':r['state'],'category':category,'known_exposed':tid in known,
            'R_actual_skill_executions':sum(bool(c['executed']) for c in r['skill_invocations'])})
    strata={}
    for label,ps in [('all40',pairs),('not_known_exposed37',[p for p in pairs if not p['known_exposed']]),('known_exposed3',[p for p in pairs if p['known_exposed']])]:
        strata[label]={'tasks':len(ps),'pairs':dict(collections.Counter(p['category'] for p in ps)),
            'B_PASS':sum(p['B']=='PASS' for p in ps),'R_PASS':sum(p['R']=='PASS' for p in ps)}
    net=strata['all40']['R_PASS']-strata['all40']['B_PASS'];missing=sum(x['state'] not in resolved for x in rows)
    called_pass=any(p['R']=='PASS' and p['R_actual_skill_executions']>0 for p in pairs)
    losses=[p['id'] for p in pairs if p['category']=='B_ONLY_PASS']
    review_path=OUT/'postrun/Attribution_Review.json'
    review=read(review_path) if review_path.exists() else None
    reviewed=bool(review and review.get('completed') is True and set(review.get('losses',{}))==set(losses))
    no_misuse=reviewed and all(r.get('decision')=='NO_CONFIRMED_SKILL_MISUSE_CAUSED_LOSS' and r.get('evidence') for r in review['losses'].values())
    for entry in (review or {}).get('losses',{}).values():
        for evidence in entry.get('evidence',[]):
            ref=ROOT/evidence['path']
            if not ref.resolve().is_relative_to((OUT/'live/dev').resolve()) or not ref.is_file() or digest(ref)!=evidence['sha256']:no_misuse=False
    gate='INCOMPLETE_NOT_ADVANCE' if missing else 'FAIL_STOP' if net<2 or not called_pass else 'PASS_ELIGIBLE_FOR_SEPARATE_FUTURE_AUTHORIZATION' if no_misuse else 'AWAITING_ATTRIBUTION_REVIEW'
    by_group={}
    for g in ('B','R'):
        gr=[r for r in rows if r['group']==g];u=collections.Counter()
        for r in gr:u.update(r['usage'])
        by_group[g]={'states':dict(collections.Counter(r['state'] for r in gr)),'usage':dict(u),
            **{k:sum(r[k] for r in gr) for k in ('all_miss_usd','cache_aware_peak_estimate_usd','tool_calls','bash_executed','worker_elapsed_seconds')}}
    missing_b=sum(x['group']=='B' and x['state'] not in resolved for x in rows)
    missing_r=sum(x['group']=='R' and x['state'] not in resolved for x in rows)
    result={'run_id':OUT.name,'planned_tasks':40,'planned_episodes':80,'strata':strata,'paired_net_PASS':net,
        'groups':by_group,'missing_result_net_bounds':[net-missing_b,net+missing_r],
        'cost_limit':'Known complete response usage only; reconcile live budget for unknown reservations and total acquisition cost. Missing requests are not efficiency gains.',
        'unresolved_episodes':missing,'actual_skill_execution_on_R_PASS':called_pass,'exit_gate':gate,
        'loss_ids':losses,'rows':rows,'pairs':pairs,'Future_started':False,'invoice_actual':None,
        'claim':'Joint learned package with disclosed host workflow changes. Calls are evidence, not causal rescue counts.'}
    save(OUT/'postrun/Result.json',result)
    if not review_path.exists():save(OUT/'postrun/Attribution_Review_Template.json',{'completed':False,'losses':{tid:{'decision':'UNKNOWN','evidence':[]} for tid in losses},'rule':'Use immutable actual call/response/locked-answer evidence. Do not edit scores, candidates or tasks.'})
    print(canonical({'Dev_net_PASS':net,'unresolved':missing,'exit_gate':gate,'Future_started':False}))

if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('command',choices=['prepare','freeze','verify','run','summarize']);ap.add_argument('--authorization');a=ap.parse_args()
    if a.command=='run':
        if not a.authorization:ap.error('--authorization required')
        run(a.authorization)
    else:print(globals()[a.command]())
