"""Compiled-first + bounded clean Direct fallback; no model client/scorer.

Pinned old runtime is reused. Public-check source and locked constants live on
the host; each check runs in a separate worker with only input/output snapshots.
"""
import copy
import json
import shutil
import time
from pathlib import Path
import shlex
from . import compiled_v2 as v2
from . import compiled_v3_checks as checks
from .compiled_v31_provenance import VerifiedCheckLock,input_snapshot
from .spreadsheet_domain import canonical,digest,EpisodeLimit,DockerPool
from .runtime import BudgetExhausted

VERSION='compiled-v3.1-router-1'
MAX_FALLBACK_REQUESTS=16
MAX_INPUT=200000
MAX_OUTPUT=32000
MAX_LOCAL=128
PUBLIC_KEYS=('id','instruction','instruction_type','answer_position','group_id','input_sha256')
RULES='''Compiled-v3.1: deliver a complete business transformation script and separate
public_checks JSON value checks. Each check has id, sheet, cell, expected (finite
scalar), atol=0, source. Source is {"kind":"input_cell","sheet":"...","cell":"..."}
for preserving that SAME cell's explicit original literal, or {"kind":"task_quote",
"quote":"exact public text"}. Do not invent expected values or rely on computed
invariants. [] is legal. Hypothetical changed-input examples are not automatically
valid checks on the current workbook.
PRE-LOCK TWO TIERS: the host reads only original input literals before locking.
A task quote must deterministically bind a single explicit target/ref to a single
scalar, e.g. "T15 should automatically update to 32". Coordinates' digits are not
values. Ambiguous multi-number/coordinate text, inferred results, unsupported
quotes, formula/date source cells or unverified tolerance are SOFT_DIAGNOSTIC:
not locked and NEVER block Direct finish. Correct a soft entry later and it can
be verified without tampering. Already HARD_LOCKED entries cannot be removed,
replaced or relaxed; newly verified entries may be added. Reuse the locked list
shown in the controller state. Public provenance is a conservative syntax subset,
not an understanding of every natural-language constraint. Do not add speculative
format-string assertions or incidental style checks to your solution.
Host checks run in a separate container: fresh valid output, semantic change from
original (including genuine style-only edits), new Excel errors and missing caches,
and only verified hard checks. OOXML typed empty strings are valid caches. A
public-check PASS is not official task correctness. A valid no-op may be rejected.
Write /workspace/output.xlsx; each compiled attempt archives and clears the prior
output. WF_PREVIOUS_OUTPUT is available for repair. Copy/resave with no substantive
change is rejected. Exit0 and all host checks are required for Compiled SUBMIT.
Compiled permits initial optional probe+workflow+two repairs (at most4 requests).
One clean Direct fallback permits at most16 further requests; SAME total200k input,
32k output,1200s and128 local dispatches. Direct uses bash/finish, not deliver_workflow.
An ordinary rejected finish returns diagnostics and leaves remaining requests usable;
unknown network sends or checker infrastructure failures stop. No private scoring
feedback, Teacher, or skill package.''' 


def build_compiled_request(public,history,index,probe,repairs,remaining_input,remaining_output,locked):
    wire,bound=v2.build_request(public,history,index,probe,repairs,remaining_input,remaining_output)
    # Replace the old self-check policy, which mixed verifier code into solution.
    wire['messages'][0]['content']=('Solve the public spreadsheet task using deliver_workflow. '
        'Python/openpyxl/LibreOffice are available; network disabled. /input/input.xlsx is immutable. '
        'Output must be /workspace/output.xlsx. Each attempt archives and clears the current output; '
        'WF_PREVIOUS_OUTPUT is an optional old copy. solution must exit0 and freshly save output. '+RULES+
        f'\nrequest_index={index}; repairs_used={repairs}; allowed_kind={"probe or workflow" if index==0 else "workflow"}; '
        'locked_public_checks='+canonical(locked))
    params=wire['tools'][0]['function']['parameters']
    params['properties']['public_checks']={'type':'array','maxItems':32,'items':{'type':'object',
        'properties':{'id':{'type':'string'},'sheet':{'type':'string'},'cell':{'type':'string'},
            'expected':{'type':['string','number','boolean','null']},'atol':{'type':'number','enum':[0]},
            'source':{'oneOf':[
                {'type':'object','properties':{'kind':{'enum':['task_quote']},'quote':{'type':'string'}},
                 'required':['kind','quote'],'additionalProperties':False},
                {'type':'object','properties':{'kind':{'enum':['input_cell']},'sheet':{'type':'string'},'cell':{'type':'string'}},
                 'required':['kind','sheet','cell'],'additionalProperties':False}]}},
        'required':sorted(checks.CHECK_KEYS),'additionalProperties':False}}
    params['required']=['kind','plan','script','public_checks']
    wire['messages'][0]['content']+='\nExample structure (use real task coordinates): '+canonical({
        'kind':'workflow','plan':{'output_file':'/workspace/output.xlsx'},
        'script':'Complete Python solution that saves the output workbook', 'public_checks':[]})
    upper=len(canonical(wire).encode())+256
    if upper>min(remaining_input,96000):raise EpisodeLimit('INPUT_BUDGET')
    bound['input_token_upper']=upper;bound['controller']=VERSION
    return wire,bound


def normalize_delivery(value,index,lock):
    if not isinstance(value,dict) or set(value)!={'kind','plan','script','public_checks'}:
        raise v2.DeliveryError('DELIVERY_FIELDS','/','exact kind, plan, script, public_checks')
    rest={k:v for k,v in value.items() if k!='public_checks'}
    normalized,changes=v2.normalize_delivery(rest,index)
    if normalized['kind']=='workflow':
        if normalized['plan']['output_file']!='/workspace/output.xlsx':
            raise v2.DeliveryError('OUTPUT_PATH','/plan/output_file','must be /workspace/output.xlsx')
        normalized['public_checks']=lock.accept(value['public_checks'])
    else:
        if value['public_checks']!=[]:raise v2.DeliveryError('PROBE_CHECKS','/public_checks','[] until first workflow')
        normalized['public_checks']=[]
    return normalized,changes


class GuardService:
    def __init__(self,image,root,original,public,meter=None):
        self.root=Path(root);self.root.mkdir(parents=True,exist_ok=True)
        self.original=Path(original);self.public=public;self.meter=meter;self.calls=0
        self.pool=DockerPool(image,self.root/'slots',1)

    def check(self,candidate,public_checks):
        i=self.calls;self.calls+=1;folder=self.root/f'check_{i:03}';source=folder/'input';source.mkdir(parents=True)
        for src,name in [(self.original,'original.xlsx'),(candidate,'candidate.xlsx'),(Path(checks.__file__),'checks.py')]:
            shutil.copyfile(src,source/name)
        spec={'instruction':self.public['instruction'],'checks':public_checks}
        (source/'spec.json').write_text(canonical(spec))
        identity={'original_sha256':digest(source/'original.xlsx'),'candidate_sha256':digest(source/'candidate.xlsx'),
                  'checker_sha256':digest(source/'checks.py'),'spec_sha256':digest(source/'spec.json')}
        (folder/'Identity.json').write_text(canonical(identity))
        def execute():return self.pool.run(source,'python /input/checks.py',folder/'worker',seconds=120)
        receipt=self.meter('universal_check',digest(source/'spec.json')+identity['candidate_sha256'],execute) if self.meter else execute()
        path=folder/'worker/Check_Result.json'
        result=json.loads(path.read_text()) if receipt['status']=='COMPLETED' and path.exists() else {
            'status':'CHECKER_NOT_EVALUABLE','reason':receipt['status']}
        result.update(evidence_path=str(folder),candidate_sha256=identity['candidate_sha256'])
        (folder/'Result.json').write_text(canonical(result))
        return result


def public_feedback(value):
    # Keep detailed host diagnostics within a declared bound; never drop the
    # reason in the shared old stdout-only projector.
    raw=canonical(value)
    return {'status':value['status'],'exit_code':0 if value['status']=='PASS' else 1,
            'stdout':raw[:5500]+ ('\n[Host diagnostics truncated; full record archived]' if len(raw)>5500 else ''),
            'stdout_bytes':len(raw.encode()),'stderr':''}


def run_compiled(public,session,request,archive,guard,state,lock):
    archive=Path(archive);archive.mkdir(parents=True,exist_ok=False)
    history=[];events=[];probe=repairs=attempt=0;outcome={'status':'FAIL','reason':'COMPILED_EXHAUSTED'}
    for index in range(4):
        if index>=3+probe:break
        try:w,b=build_compiled_request(public,history,index,probe,repairs,MAX_INPUT-state['input'],MAX_OUTPUT-state['output'],lock.value)
        except EpisodeLimit as e:outcome={'status':'FAIL','reason':str(e)};break
        raw=request(w,b,'compiled',index,archive);message=raw['choices'][0]['message'];call_id=None
        try:
            calls=message.get('tool_calls',[])
            if raw['choices'][0].get('finish_reason') not in ('stop','tool_calls') or len(calls)!=1 or calls[0]['function']['name']!='deliver_workflow':
                raise v2.DeliveryError('CALL_SHAPE','/tool_calls','one complete deliver_workflow')
            call_id=calls[0]['id'];value,changes=normalize_delivery(v2.old.common.old.strict_json(calls[0]['function']['arguments']),index,lock)
            (archive/'public_checks.locked.json').write_text(canonical(lock.value))
            (archive/f'prelock_{index}.json').write_text(canonical({'verified_locked_checks':lock.value,'soft_diagnostics':lock.soft}))
            (archive/f'solution_{index}.py').write_text(value['script'])
            if value['kind']=='probe':
                probe=1;before=session.workspace_state()
                command='python -c '+shlex.quote(value['script'])
                feedback=session.bash(command);after=session.workspace_state()
                if before.get('status')!='COMPLETE' or after.get('status')!='COMPLETE' or before['fingerprint']!=after['fingerprint']:
                    outcome={'status':'FAIL','reason':'PROBE_READONLY_CONTRACT'};break
                events.append({'request':index,'stage':'probe','feedback':feedback})
                if feedback.get('terminal'):outcome={'status':'INCOMPLETE','reason':'EXECUTOR_TERMINAL'};break
                history.extend([message,{'role':'tool','tool_call_id':call_id,'content':canonical(feedback)}]);continue
            feedback,receipt=session.execute_workflow(value['script'],'/workspace/output.xlsx',attempt);attempt+=1
            artifact=session.artifact('/workspace/output.xlsx') if receipt.get('fresh') else None
            if artifact:
                saved=archive/f'attempt_{attempt-1:03}.xlsx';shutil.copyfile(artifact,saved);artifact=saved
            event={'request':index,'stage':'workflow','receipt':receipt,'execution':feedback,'changes':changes,'prelock':{'verified_locked_checks':lock.value,'soft_diagnostics':lock.soft}}
            if feedback.get('terminal'):outcome={'status':'INCOMPLETE','reason':'EXECUTOR_TERMINAL'};events.append(event);break
            if artifact:
                result=guard.check(artifact,lock.value or []);event['guard']=result
                if result['status']=='CHECKER_NOT_EVALUABLE':
                    outcome={'status':'INCOMPLETE','reason':'CHECKER_NOT_EVALUABLE'};events.append(event);break
            else:result={'status':'NO_FRESH_OUTPUT','detail':'This attempt did not produce a fresh readable /workspace/output.xlsx.'}
            events.append(event)
            if feedback.get('exit_code')==0 and receipt.get('script_exit_code')==0 and receipt.get('cleared_before_execution') and artifact and result['status']=='PASS':
                outcome={'status':'LOCKED_UNSCORED','execution_decision':'SUBMIT','route':'compiled',
                    'output_path':str(artifact),'output_sha256':digest(artifact),'guard_evidence':result['evidence_path']};break
            feedback=public_feedback({'status':'ATTEMPT_REJECTED','execution':feedback,'host_check':result,'soft_diagnostics':lock.soft})
        except (v2.DeliveryError,checks.CheckContractError,ValueError,KeyError,TypeError) as e:
            detail=getattr(e,'detail',{'status':'DELIVERY_CONTRACT_ERROR','detail':str(e)})
            events.append({'request':index,'stage':'rejection','detail':detail})
            feedback=public_feedback({'status':detail.get('status',detail.get('error_code','DELIVERY_CONTRACT_ERROR')),'diagnostic':detail})
            if isinstance(e,checks.CheckContractError) and e.detail['status']=='CHECK_TAMPERING':
                outcome={'status':'FAIL','reason':'CHECK_TAMPERING'};break
        repairs+=1
        if call_id:history.extend([message,{'role':'tool','tool_call_id':call_id,'content':canonical(feedback)}])
        else:history.append({'role':'user','content':canonical(feedback)})
        if repairs>2:break
    outcome.update(compiled_requests=len(list(archive.glob('response_*.json'))),probe_used=probe,repairs_used=min(repairs,2))
    (archive/'Events.json').write_text(canonical(events));(archive/'Locked.json').write_text(canonical(outcome))
    return outcome,events


def make_handoff(source,target,compiled_archive,events,lock):
    """New public mount; original workbook only, never failed workbook copies."""
    target=Path(target);target.mkdir(parents=True,exist_ok=False)
    shutil.copyfile(Path(source)/'input.xlsx',target/'input.xlsx')
    folder=target/'handoff';folder.mkdir()
    for f in Path(compiled_archive).glob('solution_*.py'):shutil.copyfile(f,folder/f.name)
    # Exact deterministic excerpts, not an LLM or host-written solving summary.
    selected=[]
    for e in events:
        item={'stage':e['stage'],'request':e['request']}
        if e['stage']=='probe':item['probe_stdout_excerpt']=e['feedback'].get('stdout','')[:2000]
        for k in ['guard','detail','prelock']: 
            if k in e:item[k]=e[k]
        if 'execution' in e:item['execution']={k:e['execution'].get(k) for k in ['status','exit_code','stdout','stderr']}
        raw=canonical(item)
        selected.append({'record_excerpt':raw[:4000],'truncated':len(raw)>4000})
    handoff={'stage1_evidence':selected,'failed_scripts':'/input/handoff/solution_*.py (read-only, not executed automatically)',
             'locked_public_checks':lock.value or [],'workspace_reset':True,
             'instruction':'Diagnose from public feedback, use clean original input, finish the complete task. No private score was consulted.'}
    (folder/'Handoff.json').write_text(canonical(handoff))
    return handoff


def build_direct_request(public,blocks,workspace,state,handoff,correction=None):
    actor=v2.old.DirectActor(False)
    retained=list(blocks)
    while True:
        w,b=actor.build_request(public,retained,workspace,used_requests=state['requests'],
            remaining_input=MAX_INPUT-state['input'],remaining_output=MAX_OUTPUT-state['output'],correction=correction)
        w['messages'][0]['content']=w['messages'][0]['content'].replace('32 requests','20 total requests including Compiled')
        w['messages'][0]['content']+='\nCLEAN BOUNDED DIRECT FALLBACK: at most 16 requests in this phase; shared counters='+canonical(state)+'. '+RULES+'\nRead-only handoff: /input/handoff/Handoff.json. Stage1 evidence excerpts: '+canonical(handoff)
        # Correct the inherited 32-step progress field, without altering old code.
        for m in w['messages']:
            if m['role']=='user' and m['content'].startswith('[Workspace State] '):
                data=json.loads(m['content'][18:]);data['requests_limit']=20;m['content']='[Workspace State] '+canonical(data)
        upper=len(canonical(w).encode())+256
        if upper<=min(MAX_INPUT-state['input'],96000):b['input_token_upper']=upper;return w,b
        if not retained:raise EpisodeLimit('INPUT_BUDGET')
        retained.pop(0)


def run_direct(public,session,request,archive,guard,state,lock,handoff):
    archive=Path(archive);archive.mkdir(parents=True,exist_ok=False)
    blocks=[];correction=None;result={'status':'FAIL','reason':'FALLBACK_REQUESTS_EXHAUSTED'}
    for i in range(MAX_FALLBACK_REQUESTS):
        try:w,b=build_direct_request(public,blocks,session.workspace_state(),state,handoff,correction)
        except EpisodeLimit as e:result={'status':'FAIL','reason':str(e)};break
        raw=request(w,b,'fallback',i,archive)
        try:message,calls=v2.old.common.old.parse_calls(raw)
        except (ValueError,KeyError,TypeError):correction='Use complete native bash/finish calls within the remaining shared budget.';continue
        correction=None;block=[message];stop=False
        for call_id,name,value in calls:
            if name=='finish':
                artifact=session.artifact(value)
                if artifact:
                    saved=archive/f'finish_{i:02}.xlsx';shutil.copyfile(artifact,saved)
                    checked=guard.check(saved,lock.value or [])
                    if checked['status']=='PASS':
                        result={'status':'LOCKED_UNSCORED','execution_decision':'SUBMIT','route':'fallback',
                            'output_path':str(saved),'output_sha256':digest(saved),'guard_evidence':checked['evidence_path']};stop=True;break
                    if checked['status']=='CHECKER_NOT_EVALUABLE':result={'status':'INCOMPLETE','reason':'CHECKER_NOT_EVALUABLE'};stop=True;break
                    feedback=public_feedback(checked)
                else:feedback={'status':'OUTPUT_MISSING_OR_INVALID_WORKBOOK'}
            else:feedback=session.bash(value)
            block.append({'role':'tool','tool_call_id':call_id,'content':canonical(feedback)})
            if feedback.get('terminal'):result={'status':'INCOMPLETE','reason':'EXECUTOR_TERMINAL'};stop=True;break
        if stop:break
        blocks.append(block)
    (archive/'Locked.json').write_text(canonical(result))
    return result


def run_router(public,source,pool,request,archive,meter=None):
    """request(wire,bound,global_index,stage) supplied by authorized host/mock."""
    root=Path(archive);root.mkdir(parents=True,exist_ok=False);started=time.monotonic()
    state={'requests':0,'input':0,'output':0,'local_dispatches':0};lock=VerifiedCheckLock(public['instruction'],input_snapshot(Path(source)/'input.xlsx'))
    def dispatch(capability,identity,execute):
        if state['local_dispatches']>=MAX_LOCAL:raise EpisodeLimit('TOOL_BUDGET')
        if 1200-(time.monotonic()-started)<130:raise EpisodeLimit('LOCAL_TIME_BUDGET')
        state['local_dispatches']+=1
        return meter(capability,identity,execute) if meter else execute()
    class Session(v2.CompiledEpisode):
        @property
        def remaining(self):return max(0,1200-(time.monotonic()-started))
        def bash(self,command):
            return dispatch('actor_tool',checks.fingerprint(command),lambda:super(Session,self).bash(command))
    guard=GuardService(pool.image,root/'checks',Path(source)/'input.xlsx',public,dispatch)
    def send(w,b,stage,index,target):
        if state['requests']>=20 or 1200-(time.monotonic()-started)<640:raise EpisodeLimit('NOT_SENT_TIME_BUDGET_OR_REQUEST_CAP')
        (target/f'request_{index}.json').write_text(canonical(w))
        raw=request(w,b,state['requests'],stage)
        (target/f'response_{index}.json').write_text(canonical(raw))
        u=raw['usage']
        if not (type(u['prompt_tokens'])==type(u['completion_tokens'])==int and 0<=u['prompt_tokens']<=b['input_token_upper'] and 0<=u['completion_tokens']<=w['max_tokens']):raise ValueError('USAGE_EXCEEDS_RESERVE')
        state['requests']+=1;state['input']+=u['prompt_tokens'];state['output']+=u['completion_tokens']
        if state['input']>MAX_INPUT or state['output']>MAX_OUTPUT:raise ValueError('SHARED_TOKEN_BUDGET')
        return raw
    try:
        with Session(pool,source,root/'compiled_container',skill_package=None,run_id=VERSION,episode_id=public['id'],arm='ROUTER') as session:
            result,events=run_compiled(public,session,send,root/'compiled',guard,state,lock)
        if result['status']=='FAIL':
            handoff=make_handoff(source,root/'fallback_input',root/'compiled',events,lock)
            with Session(pool,root/'fallback_input',root/'fallback_container',skill_package=None,run_id=VERSION,episode_id=public['id'],arm='ROUTER') as session:
                result=run_direct(public,session,send,root/'fallback',guard,state,lock,handoff)
    except EpisodeLimit as e:result={'status':'FAIL','reason':str(e)}
    except BudgetExhausted as e:result={'status':'INCOMPLETE','reason':str(e)}
    result.update(controller=VERSION,**state,public_checks_sha256=checks.fingerprint(lock.value or []),verified_locked_checks=lock.value,soft_diagnostics=lock.soft,
        fallback_started=(root/'fallback').exists(),wall_seconds=time.monotonic()-started)
    (root/'Locked.json').write_text(canonical(result));return result
