"""W2 paid entry: explicit matching authorization, existing transport/budget.

Commands are stages, not automatic retries. A partial request is never resent.
Gate feedback requires an auditable public projection; heldout14 is excluded.
No request is made by imports, prepare, verify, or local candidate validation.
"""
import argparse
import hashlib
import json
import math
import shutil
import sys
import time
from datetime import datetime
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.workflow_skill_package import WorkflowSkillPackage,WorkflowActor,export_packages,parse_delivery
from failure_evo.spreadsheet_domain import DockerPool,EpisodeLimit,score_output,canonical,digest
from failure_evo.spreadsheet_domain_v22 import PreservingEpisode
from failure_evo.spreadsheet_budget_v2 import UsageUpperBudget
from failure_evo.deadline_transport import post_with_deadline,LIMITS
from failure_evo.network_transport import DEFAULT_POLICY
from failure_evo.model_api import configured_api_key
from failure_evo.runtime import BudgetExhausted
from prepare_spreadsheet_w2_execution import OUT,OLD,W0,capacity,revision_wire,verify,check_boundary
from spreadsheet_w2_fixtures import validate_candidate,read,save,FORMULA,BINDING
from prepare_spreadsheet_w2_selection import public_response,public_feedback

IMAGE='sha256:d6bb8e1179f65b1eacf577fdc4a0b87c603c1f1df1d475a5c7d40cd561ef548b'


class Runtime:
    def __init__(self,authorization):
        verify();a=read(authorization);f=read(OUT/'Freeze.json');p=read(OUT/'Protocol.json')
        if a.get('approved') is not True or not a.get('user_approval_reference'):
            raise PermissionError('EXPLICIT_NEW_RUN_AUTHORIZATION_REQUIRED')
        # Authority is the immutable protocol, never an editable convenience template.
        expected={'run_id':p['run_id'],'protocol_sha256':f['sha256'],
            'endpoint':'https://api.deepseek.com/chat/completions','teacher_max':p['teacher_max'],
            'actor_max':p['gate_actor_requests_max'],'local_probes_max':p['local_probe_total_max'],
            'gate_episodes_max':p['gate_episodes_max'],'usd_cap':p['usd_cap'],
            'online_wall_seconds':p['online_wall_seconds'],'deadline':p['deadline']}
        for k,v in expected.items():
            if k not in ('approved','user_approval_reference') and a.get(k)!=v:
                raise PermissionError('AUTHORIZATION_MISMATCH_'+k)
        if time.time()>=datetime.fromisoformat(p['deadline']).timestamp():
            raise PermissionError('AUTHORIZATION_EXPIRED')
        live=OUT/'live';live.mkdir(exist_ok=True)
        import fcntl
        self.lock=(live/'runner.lock').open('a+');fcntl.flock(self.lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if (live/'Interruption.json').exists():
            raise RuntimeError('INTERRUPTION_REQUIRES_SEPARATE_EVIDENCE_NO_AUTOMATIC_RETRY')
        self.budget=UsageUpperBudget(live/'budget.jsonl',run_id=OUT.name,protocol_hash=f['sha256'],
            max_calls=5512,max_tokens=8*(524288+32768)+172*232000,max_tools=135+172*129,
            max_cost_microusd=24000000,token_rate_microusd_per_million=3960000,
            model_rates={'teacher':[1320000,3960000],'actor':[300000,1200000]},
            tool_cost_upper_microusd=0,max_tool_milliseconds=(135+172*129)*120000,
            tool_milliseconds_upper=120000,wall_seconds=86400)
        self.pool=DockerPool(IMAGE,OUT/'global_slots',1);self.live=live;self.deadline=datetime.fromisoformat(p['deadline']).timestamp()
        self.local_used=read(OUT/'zero_api/Acceptance.json')['local_probe_accounting_units_used']
        ledger=live/'Local_Dispatches.json'
        self.local_records=read(ledger) if ledger.exists() else []
        self.teacher_records=read(live/'Teacher_Dispatches.json') if (live/'Teacher_Dispatches.json').exists() else []

    def send(self,wire,role,rid,folder,bound,episode_remaining=None):
        remaining=min(self.deadline-time.time(),self.budget.remaining_seconds)
        if episode_remaining is not None:remaining=min(remaining,episode_remaining)
        if remaining<640:
            save(Path(folder).parent/'Not_Sent.json',{'request_id':rid,'status':'NOT_SENT_TIME_BUDGET','remaining':remaining})
            raise BudgetExhausted('NOT_SENT_TIME_BUDGET')
        if Path(folder).exists():raise RuntimeError('PHYSICAL_REQUEST_EXISTS_NO_RESEND')
        sha=hashlib.sha256(canonical(wire).encode()).hexdigest()
        self.budget.reserve_network(bound,wire['max_tokens'],job_id=rid,capability=role,request_id=rid,
            request_hash=sha,wire_hash=sha,policy=DEFAULT_POLICY)
        def emit(kind,payload):
            with (self.live/'Network.jsonl').open('a') as f:f.write(canonical({'kind':kind,'request_id':rid,**payload})+'\n')
            if kind=='REQUEST_PROGRESS':print(canonical({'kind':kind,'request_id':rid,**payload}),flush=True)
        try:
            receipt,body=post_with_deadline(wire,configured_api_key(),budget=self.budget,request_id=rid,
                policy=DEFAULT_POLICY,folder=folder,emit=emit,limits=LIMITS)
            raw=json.loads(body)
            allowed={'teacher':['deepseek-v4-pro','DeepSeek-V4-Pro-0813'],
                     'actor':['deepseek-flash','DeepSeek-V4.1-Flash-1017']}[role]
            if receipt['http_status']!=200 or raw.get('model') not in allowed:
                raise RuntimeError('HTTP_OR_MODEL_IDENTITY_STOP')
            self.budget.reconcile_usage(rid,raw['usage'],response_sha256=hashlib.sha256(body).hexdigest())
            return raw
        except BaseException as e:
            save(self.live/'Interruption.json',{'request_id':rid,'type':type(e).__name__,'no_automatic_retry':True})
            raise

    def local(self,label):
        if self.local_used+len(self.local_records)>=135:raise BudgetExhausted('LOCAL_PROBE_LIMIT')
        key=self.budget.tool(job_id='local',capability='local_validation',request_id=label,request_hash=hashlib.sha256(label.encode()).hexdigest())
        self.local_records.append({'id':label,'status':'RESERVED','budget_key':key})
        save(self.live/'Local_Dispatches.json',self.local_records)
        # Exact receipts are reconciled after the candidate validation. An
        # interrupted probe keeps its full 120s reservation and counts once.
        return key

    def settle_local(self,prefix,out):
        for record in self.local_records:
            if record['id'].startswith(prefix+'/') and record['status']=='RESERVED':
                label=record['id'][len(prefix)+1:];receipt=Path(out)/'workers'/label/'Receipt.json'
                if receipt.exists():
                    r=read(receipt);self.budget.settle(record['budget_key'],cost_microusd=0,
                        tool_milliseconds=min(120000,math.ceil(r['elapsed_seconds']*1000)))
                    record.update(status='SETTLED',receipt=str(receipt),receipt_sha256=digest(receipt))
        save(self.live/'Local_Dispatches.json',self.local_records)


def compile_probe(rt,candidate,folder):
    """Real deployed binding call, with the unchanged model code and a public positive fixture."""
    package=WorkflowSkillPackage(candidate,OUT.name);root=folder/'deployment';export_packages([package],root)
    sid=candidate['skill_id']
    fixture=OUT/'fixtures'/sid/('normal_scalar_formula/base' if sid==FORMULA else 'keyed_write_positive/base')
    staged=folder/'binding_input';staged.mkdir()
    for name in ('input.xlsx','Request.json'):shutil.copyfile(fixture/name,staged/name)
    command=f'cp /input/input.xlsx /workspace/input.xlsx; cp /input/Request.json /workspace/call.json; python /skills/invoke.py {sid} /workspace/call.json'
    key=rt.local(str(folder.relative_to(rt.live))+'/compiled_binding');receipt=rt.pool.run(staged,command,folder/'compiled_binding',skill_package=root)
    rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(receipt['elapsed_seconds']*1000)))
    rt.local_records[-1].update(status='SETTLED',receipt=str(folder/'compiled_binding/Receipt.json'),
                               receipt_sha256=digest(folder/'compiled_binding/Receipt.json'))
    save(rt.live/'Local_Dispatches.json',rt.local_records)
    invocation_paths=list((folder/'compiled_binding/.workflow_skill_calls').glob('*.json'))
    ok=receipt['status']=='COMPLETED' and len(invocation_paths)==1
    if ok:
        record=read(invocation_paths[0]);ok=(record['source_sha256']==package.source_sha256 and
            record['result']['status']=='OK' and record['executed'] and record['semantic_guard'] is True)
    # Validate the actual artifact as well; binding is not merely import/registration.
    from spreadsheet_w2_fixtures import cells
    artifact=folder/'compiled_binding/checked.xlsx'
    if artifact.exists():
        observed=cells(artifact,sid==FORMULA)
        if sid==FORMULA:ok=ok and observed.get('Data',{}).get('D2',{}).get('value')==11
        else:ok=ok and observed.get('Target',{}).get('B2',{}).get('value')==20 and observed.get('Target',{}).get('B3',{}).get('value')==10
    else:ok=False
    catalog={'status':'NOT_EVALUATED'};input_upper=None
    try:
        preview,bound=WorkflowActor([package]).build_request({'id':'fixture','instruction':'Use the public workbook.',
            'instruction_type':'Cell-Level Manipulation','answer_position':'A1','group_id':'fixture','input_sha256':digest(fixture/'input.xlsx')},[],{'files':[]})
        save(folder/'Compiled_Request_Preview.json',preview);input_upper=bound['input_token_upper'];catalog={'status':'PASS'}
    except EpisodeLimit as e:
        ok=False;catalog={'status':'CAPACITY_REJECTED','error_type':type(e).__name__,'message':str(e),
                          'compiled_worker_execution':'ALREADY_EXECUTED; see receipt'}
    result={'passed':bool(ok),'source_sha256':package.source_sha256,'package_sha256':package.sha256,
            'receipt':str(folder/'compiled_binding/Receipt.json'),'input_upper':input_upper,'catalog':catalog}
    save(folder/'Compiled_Binding.json',result);return result


def validate(rt,raw,skill,folder):
    folder.mkdir(parents=True,exist_ok=False)
    choice=raw.get('choices',[{}])[0];content=choice.get('message',{}).get('content')
    if isinstance(content,str):(folder/'formal_content.txt').write_bytes(content.encode())
    try:
        if choice.get('finish_reason')!='stop' or not isinstance(content,str):raise ValueError('INCOMPLETE_FINAL_DELIVERY')
        candidate=parse_delivery(content,skill)
    except (ValueError,TypeError,KeyError,SyntaxError) as e:
        error={'type':type(e).__name__,'message':str(e),'position':getattr(e,'pos',None),
            'line':getattr(e,'lineno',None),'column':getattr(e,'colno',None)}
        result={'parse':'REJECTED','root_error':error,'matrix':'NOT_EVALUATED','source':'NOT_EVALUATED',
            'compiled_binding':'NOT_EVALUATED','execution':'NOT_EXECUTED','qualified_local':False}
        save(folder/'Validation.json',result);return result,content or ''
    save(folder/'Candidate.json',candidate)
    summaries={}
    for name,fixtures in [('counterfactual',OUT/'fixtures'),('source',OUT/'source_checks')]:
        prefix=str(folder.relative_to(rt.live))+'/'+name
        summaries[name]=validate_candidate(folder/'Candidate.json',fixtures,folder/name,rt.pool,lambda label:rt.local(prefix+'/'+label))
        rt.settle_local(prefix,folder/name)
    if all(s['all_matrix_passed'] for s in summaries.values()):binding=compile_probe(rt,candidate,folder)
    else:binding={'passed':False,'status':'NOT_EXECUTED_PRIOR_CHECK_FAILED'}
    result={'parse':'PASS','execution':'EXECUTED','checks':summaries,'compiled_binding':binding,
        'qualified_local':all(s['all_matrix_passed'] for s in summaries.values()) and binding['passed'],
        'claim':'Local operation checks and binding only; full-task value awaits Gate.'}
    # Actual compact public feedback carries every case, raw return/error and
    # independent oracle defects. It never imports private spreadsheet scoring.
    result['public_case_feedback']={name:read(folder/name/'Validation.json') for name in summaries}
    save(folder/'Validation.json',result);return result,content


def teacher(rt,skill,round_id,wire,phase):
    if len(rt.teacher_records)>=8:raise BudgetExhausted('TEACHER_TOTAL')
    learn_count=sum(r['skill']==skill and r['phase']=='learn' for r in rt.teacher_records)
    gate_count=sum(r['phase']=='gate' for r in rt.teacher_records)
    if (phase=='learn' and learn_count>=3) or (phase=='gate' and gate_count>=2):raise BudgetExhausted('TEACHER_PHASE')
    folder=rt.live/'teacher'/skill/round_id
    if folder.exists():raise RuntimeError('TEACHER_ROUND_EXISTS_NO_RESEND')
    folder.mkdir(parents=True)
    b=capacity(wire);check_boundary(wire);save(folder/'request.json',wire)
    save(folder/'Capacity.json',b)
    rid='teacher/'+skill+'/'+round_id
    rt.teacher_records.append({'request_id':rid,'skill':skill,'phase':phase,'folder':str(folder),'status':'RESERVED'})
    save(rt.live/'Teacher_Dispatches.json',rt.teacher_records)
    raw=rt.send(wire,'teacher',rid,folder/'http',b['wire_bytes_plus_256'])
    save(folder/'response.json',raw)
    result,content=validate(rt,raw,skill,folder/'validation')
    rt.teacher_records[-1]['status']='COMPLETE';save(rt.live/'Teacher_Dispatches.json',rt.teacher_records)
    return result,content,folder


def acquire(rt):
    if (rt.live/'Acquisition_Complete.json').exists():raise RuntimeError('ACQUISITION_ALREADY_CLOSED')
    if rt.teacher_records:raise RuntimeError('PARTIAL_ACQUISITION_NO_AUTOMATIC_RESTART')
    qualified=[];outcomes=[]
    for sid in (FORMULA,BINDING):
        initial=read(OUT/'teacher_previews'/f'{sid}.json');wire=initial
        for attempt in range(3):
            result,content,folder=teacher(rt,sid,f'learn_{attempt}',wire,'learn')
            outcomes.append({'skill_id':sid,'round':attempt,'result':str(folder/'validation/Validation.json')})
            if result['qualified_local']:
                qualified.append({'skill_id':sid,'eligible':True,'candidate':str(folder/'validation/Candidate.json'),
                    'source_sha256':result['compiled_binding']['source_sha256'],'package_sha256':result['compiled_binding']['package_sha256']});break
            if attempt<2:
                # No full reasoning or scorer internals. Raw model content is unchanged.
                wire=revision_wire(initial,content,result)
    save(rt.live/'Qualified_Local_Drafts.json',qualified)
    save(rt.live/'Acquisition_Complete.json',{'outcomes':outcomes,'qualified':len(qualified),
        'new_teacher_requests':len(rt.teacher_records),'no_future_started':True,'local_draft_not_global_active':True})


def gate_tasks(ids):
    # Called ONLY after new-run paid authorization and qualified local artifact.
    # Only selected IDs are projected; all hidden answers remain scorer-side.
    records={r['id']:r for r in read(W0/'.private/dataset_manifest.private.json')['records'] if r['id'] in ids}
    tasks=[]
    for tid in ids:
        row=records[tid];assert row['split']=='Gate'
        public={k:row[k] for k in ('id','instruction','instruction_type','answer_position','group_id','input_sha256')}
        tasks.append((public,{'input_path':row['input_path'],'golden_path':row['golden_path'],
                              'golden_sha256':row['golden_sha256']}))
    return tasks


def gate(rt,stage,skill=None):
    qualified=read(rt.live/'Qualified_Local_Drafts.json')
    if not qualified:raise RuntimeError('NO_QUALIFIED_TREATMENT')
    selection=read(OUT/'Gate_Metadata_Freeze.json')
    if stage=='baseline':ids=selection['gate24_order'];packages=[];label='B24'
    elif stage=='heldout_baseline':
        decision=read(rt.live/'Gate_Admission.json')
        frozen=read(rt.live/'Package_Freeze.json')
        if decision.get('status')!='FROZEN' or not decision.get('accepted') or frozen['admission_sha256']!=digest(rt.live/'Gate_Admission.json'):
            raise RuntimeError('PACKAGE_FROZEN_BEFORE_HELDOUT14')
        ids=selection['heldout14_order'];packages=[];label='B14_sealed'
    elif stage=='single':
        if (rt.live/'Package_Freeze.json').exists():raise RuntimeError('SINGLE_SKILL_SELECTION_CLOSED')
        if skill not in (FORMULA,BINDING):raise ValueError('SKILL_REQUIRED')
        q=next(q for q in qualified if q['skill_id']==skill and q.get('eligible',True))
        packages=[WorkflowSkillPackage(read(q['candidate']),OUT.name)];ids=selection['gate24_order'];label='single_'+skill+q.get('gate_version_suffix','')
        if not (rt.live/'gate/B24/Complete.json').exists():raise RuntimeError('B24_REQUIRED')
    elif stage=='package':
        # Offline evidence review is necessary for semantic misuse, not another
        # model judge. Its references and decision are frozen before final R38.
        decision=read(rt.live/'Gate_Admission.json')
        if decision.get('status')!='FROZEN' or not decision.get('accepted'):
            raise RuntimeError('AUDITABLE_GATE_ADMISSION_REQUIRED')
        accepted=decision['accepted']
        packages=[WorkflowSkillPackage(read(q['candidate']),OUT.name) for q in qualified if q['skill_id'] in accepted and q.get('eligible',True)]
        if len(packages)!=len(accepted):raise ValueError('UNQUALIFIED_PACKAGE')
        for q in qualified:
            if q['skill_id'] not in accepted:continue
            stage_dir=rt.live/'gate'/('single_'+q['skill_id']+q.get('gate_version_suffix',''))
            complete=read(stage_dir/'Complete.json')
            if complete['package_sha256']!=[q['package_sha256']]:raise ValueError('ADMISSION_VERSION_MISMATCH')
            audit=decision.get('reviews',{}).get(q['skill_id'],{})
            if not (audit.get('gate_complete_sha256')==digest(stage_dir/'Complete.json') and
                    audit.get('distinct_applicable_call_tasks',0)>=2 and audit.get('complete_pass_after_use',0)>=1 and
                    audit.get('paired_net',-999)>=0 and audit.get('sufficiently_scored') is True and
                    audit.get('public_semantic_misuse_review')=='NO_EVIDENCED_HARM' and audit.get('evidence_paths')):
                raise ValueError('FULL_GATE_EVIDENCE_REVIEW_REQUIRED')
        # The untouched14 are not even run under B until package selection is
        # frozen. They never enter single-skill selection or revision inputs.
        package_freeze={'admission_sha256':digest(rt.live/'Gate_Admission.json'),
            'package_sha256':[p.sha256 for p in packages],'source_sha256':[p.source_sha256 for p in packages],
            'accepted':accepted,'heldout14_order':selection['heldout14_order'],'gate38_order':selection['gate38_order']}
        target_freeze=rt.live/'Package_Freeze.json'
        if target_freeze.exists():
            if read(target_freeze)!=package_freeze:raise ValueError('PACKAGE_IDENTITY_CONFLICT')
        else:save(target_freeze,package_freeze)
        if not (rt.live/'gate/B14_sealed/Complete.json').exists():gate(rt,'heldout_baseline')
        ids=selection['gate38_order'];label='R38_package'
    else:raise ValueError('UNKNOWN_STAGE')
    folder=rt.live/'gate'/label
    if folder.exists():raise RuntimeError('GATE_STAGE_EXISTS_NO_REPLAY')
    folder.mkdir(parents=True)
    package_dir=None
    if packages:package_dir=folder/'skills';export_packages(packages,package_dir)
    actor=WorkflowActor(packages);results=[]
    for public,private in gate_tasks(ids):
        tid=public['id'];target=folder/tid;target.mkdir()
        source=target/'public';source.mkdir();assert digest(private['input_path'])==public['input_sha256']
        shutil.copyfile(private['input_path'],source/'input.xlsx')
        save(target/'Public_Task.json',public)
        class Metered(PreservingEpisode):
            def bash(self,command):
                rid=f'gate/{label}/{tid}/tool/{self.calls}'
                key=rt.budget.tool(job_id=tid,capability='actor_tool',request_id=rid,request_hash=hashlib.sha256(command.encode()).hexdigest())
                result=super().bash(command)
                rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil(result['elapsed_seconds']*1000)))
                return result
        def request(wire,bound,index):
            return rt.send(wire,'actor',f'gate/{label}/{tid}/{index}',target/'http'/str(index),
                           bound['input_token_upper'],session.remaining)
        with Metered(rt.pool,source,target/'container',skill_package=package_dir) as session:
            locked=actor.run(public,session,request,target/'episode')
        private_folder=target/'.private';private_folder.mkdir(mode=0o700)
        score={'verdict':'FAIL','reason':locked.get('reason')}
        if locked['status']=='LOCKED_UNSCORED':
            assert digest(private['golden_path'])==private['golden_sha256']
            key=rt.budget.tool(job_id=tid,capability='scoring',request_id=f'gate/{label}/{tid}/score',request_hash=locked['output_sha256'])
            started=time.monotonic()
            score=score_output(rt.pool,private['golden_path'],locked['output_path'],public,private_folder/'score',W0/'upstream/evaluation.py')
            rt.budget.settle(key,cost_microusd=0,tool_milliseconds=min(120000,math.ceil((time.monotonic()-started)*1000)))
        # Heldout B14 outcomes never enter preparation console/Teacher feedback.
        save(private_folder/'Result.json',{'id':tid,**locked,'score':score})
        results.append({'id':tid,'result_path':str(private_folder/'Result.json')})
        print(canonical({'stage':label,'processed':len(results),'planned':len(ids),'heldout_scores_sealed':True}),flush=True)
        if locked['status']=='INCOMPLETE':raise RuntimeError('GATE_INCOMPLETE_STOP')
    save(folder/'Complete.json',{'ids':ids,'results':results,'label':label,'package_sha256':[p.sha256 for p in packages],
                               'no_math_success_summary_until_stage_closed':True})


def gate_feedback(rt,skill,ids):
    """Positive projection only. Never copies private score detail or user prose.

    Selection of up to two already-exposed Gate24 cases must be recorded by the
    operator; heldout14 cannot be selected. Full selected public events are kept.
    An oversized projection stops before sending, not silently truncated.
    """
    allowed=set(read(OUT/'Gate_Metadata_Freeze.json')['gate24_order'])
    if not 1<=len(ids)<=2 or len(set(ids))!=len(ids) or not set(ids)<=allowed:
        raise ValueError('ONLY_UP_TO_TWO_GATE24_CASES')
    q=next(q for q in read(rt.live/'Qualified_Local_Drafts.json') if q['skill_id']==skill)
    folder=rt.live/'gate'/('single_'+skill+q.get('gate_version_suffix',''))
    if not (folder/'Complete.json').exists():raise ValueError('COMPLETE_SINGLE_STAGE_REQUIRED')
    records=[]
    for tid in ids:
        task=folder/tid;public=read(task/'Public_Task.json')
        item={'task':public,'binary_gate_verdict':read(task/'.private/Result.json')['score']['verdict'],
            'responses':[public_response(read(p)) for p in sorted((task/'episode').glob('response_*.json'),
                         key=lambda p:int(p.stem.split('_')[-1]))],
            'tools':[public_feedback(read(p)) for p in sorted((task/'container').glob('tool_*/Public_Feedback.json'))]}
        records.append(item)
    feedback={'kind':'GATE24_PUBLIC_ONLY','skill_id':skill,'case_ids':ids,'records':records,
        'source_stage':str(folder),'source_complete_sha256':digest(folder/'Complete.json'),
        'constraint':'Fix only observed public issues. Binary verdict does not reveal a correct answer. '
        'No heldout14, private expected cells or private scorer execution.'}
    check_boundary(feedback)
    return feedback


def revise_gate(rt,skill,ids):
    if (rt.live/'Package_Freeze.json').exists():raise RuntimeError('PACKAGE_ALREADY_FROZEN_NO_REVISION')
    if skill not in (FORMULA,BINDING):raise ValueError('SKILL_REQUIRED')
    feedback=gate_feedback(rt,skill,ids)
    qualified=read(rt.live/'Qualified_Local_Drafts.json');q=next(q for q in qualified if q['skill_id']==skill)
    old_candidate=read(q['candidate'])
    initial=read(OUT/'teacher_previews'/f'{skill}.json')
    wire=revision_wire(initial,canonical(old_candidate),feedback)
    number=1+sum(r['phase']=='gate' for r in rt.teacher_records)
    folder_feedback=rt.live/'gate_feedback'/f'{number}_{skill}.json';save(folder_feedback,feedback)
    result,content,folder=teacher(rt,skill,f'gate_{number}',wire,'gate')
    save(rt.live/f'Qualified_Before_Gate_Revision_{number}.json',qualified)
    q['eligible']=result['qualified_local']
    if result['qualified_local']:
        q.update(candidate=str(folder/'validation/Candidate.json'),
            source_sha256=result['compiled_binding']['source_sha256'],
            package_sha256=result['compiled_binding']['package_sha256'],gate_version_suffix=f'_revision_{number}')
    else:q['retirement_reason']='GATE_REVISION_FAILED_LOCAL_REGRESSION'
    save(rt.live/'Qualified_Local_Drafts.json',qualified)
    if q['eligible']:gate(rt,'single',skill)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['acquire','baseline','single','revise-gate','package'])
    p.add_argument('--authorization',required=True);p.add_argument('--skill');p.add_argument('--case-ids',nargs='+');a=p.parse_args()
    rt=Runtime(a.authorization)
    if a.command=='acquire':acquire(rt)
    elif a.command=='revise-gate':revise_gate(rt,a.skill,a.case_ids or [])
    else:gate(rt,a.command,a.skill)
