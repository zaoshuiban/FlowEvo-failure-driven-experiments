"""Neutral state rules; no imported historical strategy or network client."""
import hashlib,json,os,time
from pathlib import Path
H0={'mode':'direct','guards':[],'enable_fallback':False,'learned_rules':[],'official_grade_visible_to_actor':False}
EVENTS={'WORKLOAD_ERROR','NO_OUTPUT','GUARD_REJECT','STAGE_EXHAUSTED'}
def transition(event,*,safe=True,global_available=True,repair_available=False,fallback_available=False,fallback_on=()):
    if not safe or not global_available: return 'STOP'
    if event in {'ERROR','TIMEOUT','OOM','INVALID'}: return 'GUARD_EXECUTION_FAILURE'
    if event=='PASS': return 'SUBMIT'
    if event not in EVENTS: return 'STOP'
    if repair_available: return 'REPAIR'
    if fallback_available and (event in fallback_on or 'STAGE_EXHAUSTED' in fallback_on): return 'FALLBACK'
    return 'GUARD_BLOCKED' if event=='GUARD_REJECT' else 'FAILED'
def handoff0(reason,feedback):
    if reason not in EVENTS or not isinstance(feedback,str): raise ValueError('HANDOFF_SCHEMA')
    raw=feedback.encode(); obj={'version':'handoff_0_v1','reason_code':reason,'public_feedback':raw[:2048].decode('utf-8','ignore'),'truncated':len(raw)>2048}
    if len(json.dumps(obj,ensure_ascii=False).encode())>4096: raise ValueError('HANDOFF_SIZE')
    return obj
def clear_output(output,archive):
    p=Path(output); a=Path(archive)
    if p.is_symlink(): raise ValueError('OUTPUT_SYMLINK')
    if not p.exists(): return None
    raw=p.read_bytes();sha=hashlib.sha256(raw).hexdigest();a.mkdir(parents=True,exist_ok=True)
    dest=a/sha
    if dest.exists() and dest.read_bytes()!=raw: raise ValueError('ARCHIVE_CONFLICT')
    if not dest.exists():dest.write_bytes(raw)
    p.unlink();return sha

def direct_batch(calls,bash,finish,remaining_calls):
    if not isinstance(calls,list) or any(not isinstance(c,dict) or set(c)-{'name','arguments'} or c.get('name') not in ('bash','finish') for c in calls): raise ValueError('TOOLS_SCHEMA')
    if sum(c['name']=='finish' for c in calls)>1 or sum(c['name']=='bash' for c in calls)>remaining_calls: raise ValueError('TOOLS_LIMIT')
    receipts=[]
    for c in calls:
        if c['name']=='bash':
            r=bash(c.get('arguments'));receipts.append(r)
            if r.get('exit_code')!=0 or r.get('terminal'): return {'state':'WORKLOAD_ERROR','receipts':receipts}
    for c in calls:
        if c['name']=='finish': return finish(c.get('arguments'))
    return {'state':'CONTINUE','receipts':receipts}
class EpisodeBudget:
    def __init__(self,clock=time.monotonic):self.clock=clock;self.deadline=clock()+1800;self.requests=self.inputs=self.outputs=self.bash=self.guards=0
    def request(self,inputs,outputs,phase_remaining,authorization_remaining):
        if any(type(x)!=int or x<0 for x in (inputs,outputs)):raise ValueError('TOKEN_TYPE')
        if min(self.deadline-self.clock(),phase_remaining,authorization_remaining)<640 or self.requests>=32 or self.inputs+inputs>200000 or self.outputs+outputs>32000 or outputs>8192:raise ValueError('EPISODE_BUDGET')
        self.requests+=1;self.inputs+=inputs;self.outputs+=outputs

def run_episode(config,session,actor,guard,scorer,clock=time.monotonic,handoff=None,public_task_meta=None):
    """Injection points admit local synthetic actors/scorers during Phase 0 only."""
    from operator_schema import validate_topology
    validate_topology(config)
    budget=EpisodeBudget(clock);events=[];fallback_used=False;scored=False;mode=config['mode'];limit=config['max_script_turns'];repairs=0;phase_calls=0;stage_bash_start=session.calls
    public_task_meta={} if public_task_meta is None else public_task_meta
    if set(public_task_meta)-{'public_instruction','public_input_roles','public_output_contract'}:raise ValueError('PUBLIC_META_FIELDS')
    def invoke(mode):
        context={'mode':mode,'public_task_meta':public_task_meta,'events':list(events),'remaining_requests':32-budget.requests}
        upper=len(json.dumps(context,ensure_ascii=False).encode())+4096
        reserve=min(8192,32000-budget.outputs)
        if reserve<=0:raise ValueError('OUTPUT_BUDGET')
        budget.request(upper,reserve,43200,43200)
        action=actor(context)
        # Local synthetic callback uses conservative byte accounting. A paid adapter must reconcile real usage.
        observed=len(json.dumps(action,ensure_ascii=False).encode())
        if observed>reserve:raise ValueError('RESPONSE_OUTSIDE_RESERVATION')
        budget.outputs-=reserve-observed
        return action
    if config['mode']=='compiled' and config['max_probe_turns']:
        action=invoke('probe')
        if set(action)!={'script'} or not isinstance(action['script'],str):raise ValueError('PROBE_SCHEMA')
        probe_receipt=session.probe(action['script']);events.append({'probe_receipt':probe_receipt})
        if probe_receipt.get('terminal'):return {'state':'PROBE_FAILURE','events':events}
    while True:
        if phase_calls>=limit:return {'state':'STAGE_EXHAUSTED','events':events}
        if min(budget.deadline-clock(),session.deadline-clock())<640:return {'state':'BUDGET_EXHAUSTED','events':events}
        action=invoke(mode)
        phase_calls+=1
        failure=None;snapshot=None
        if mode=='compiled':
            if set(action)!={'script'} or not isinstance(action['script'],str):raise ValueError('COMPILED_SCHEMA')
            session.clear_output();receipt=session.bash(action['script'])
            if receipt.get('terminal'):session.recovery();return {'state':'WORKLOAD_TIMEOUT','events':events}
            if receipt['exit_code']!=0:failure='WORKLOAD_ERROR'
            else:
                try:snapshot=session.snapshot()
                except FileNotFoundError:failure='NO_OUTPUT'
        else:
            def finish(_):return session.snapshot()
            result=direct_batch(action['calls'],lambda x:session.bash(x['command']),finish,min(32-session.calls,limit-(session.calls-stage_bash_start)))
            if result.get('state')=='WORKLOAD_ERROR':
                if any(r.get('terminal') for r in result['receipts']):session.recovery();return {'state':'WORKLOAD_TIMEOUT','events':events}
                failure='WORKLOAD_ERROR'
            elif 'candidate_sha' in result:snapshot=result
            else:continue
        if snapshot:
            if budget.guards>=12:return {'state':'BUDGET_EXHAUSTED','events':events}
            verdict=(guard.run_with_budget(snapshot,12-budget.guards) if hasattr(guard,'run_with_budget') else guard(snapshot)) if guard else {'status':'PASS'}
            if guard:budget.guards+=verdict.get('new_guard_calls',1)
            if budget.guards>12:raise RuntimeError('GUARD_CALL_BUDGET')
            if verdict.get('status') not in ('PASS','REJECT'):return {'state':'GUARD_EXECUTION_FAILURE','events':events}
            if verdict['status']=='REJECT':failure='GUARD_REJECT'
            else:
                raw=Path(snapshot['path']).read_bytes()
                if hashlib.sha256(raw).hexdigest()!=snapshot['candidate_sha']:raise RuntimeError('SCORING_IDENTITY_DRIFT')
                if scored:raise RuntimeError('DUPLICATE_SCORE')
                scored=True;score_result=scorer(snapshot)
                return {'state':'SUBMITTED','candidate_sha':snapshot['candidate_sha'],'scoring':score_result,'events':events,'requests':budget.requests,'bash_calls':session.calls}
        can_repair=phase_calls<limit and (mode=='direct' or repairs<config['max_repairs']) and (mode!='direct' or session.calls-stage_bash_start<limit)
        step=transition(failure,global_available=budget.requests<32 and clock()<budget.deadline,repair_available=can_repair,fallback_available=config['enable_fallback'] and not fallback_used,fallback_on=config['fallback_on'])
        events.append({'event':failure,'action':step})
        if step=='REPAIR':repairs+=1;continue
        if step=='FALLBACK':
            fallback_used=True;mode=config['fallback_mode'];limit=config['max_fallback_turns'];phase_calls=0;repairs=0;stage_bash_start=session.calls
            if config['reset_workspace_on_fallback']:
                # Reset requires rebuilding this task's workspace, not budget reset.
                p=session.exec(['bash','-lc','find /workspace -mindepth 1 -maxdepth 1 -exec rm -rf -- {} +'])
                if p.returncode:raise RuntimeError('WORKSPACE_RESET_FAILED')
            if handoff:
                from operator_schema import project_handoff
                events.append(project_handoff(handoff,failure,'',reset=config['reset_workspace_on_fallback']))
            else:events.append(handoff0(failure,''))
            continue
        return {'state':step,'events':events}
