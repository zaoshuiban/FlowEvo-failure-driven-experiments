"""Opt-in WF-SB-2.1 delivery and bounded compile policy on existing runtime.

No network or paid runner here. Requests are supplied by the caller, using the
existing authorized transport and persistent budget. W0 uses mocks only.
"""
import ast
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
import time
import types
from datetime import datetime, timezone
from . import spreadsheet_domain_v23 as common
from . import workflow_interface_v52 as previous
from .spreadsheet_domain import canonical, digest, EpisodeLimit, DockerEpisode

VERSION = 'wf-sb-2.1-policy-1'
SHORT_L2 = '''Optional learned library: from skills_lib import profile_workbook, recalc_and_read, guarded_write.
profile_workbook(path, header_rows=..., max_bytes=6000) observes structure; it does not infer bindings.
recalc_and_read(path, [{"sheet":...,"ref":...}], output_path=..., preserved_ranges=None, reference_path=None) recalculates a copy and returns caches, arrays, templates and errors. Optional preservation needs a distinct reference.
guarded_write(path, write_spec=..., output_path=...) checks explicit keys/anchors/protected regions before copying writes. Bind fields from the public task, not guesses. See /opt/flowevo_skills/Guide.md for full arguments.
Inspect enough structure, bind the target, transform/write, recalculate formulas when needed, then check remaining requirements and finish. Preserve required formulas and unrelated regions. Local ok is not task correctness. On refusal inspect diagnostics, correct inputs or use native Python within the same budget. No automatic profile; all three functions are optional.'''
SELF_CHECK = ('At the end of the main script, execute checks for the public requirements you declared. '
              'For required targets with disallowed errors, required nonblank outputs that are blank, '
              'missing outputs, violated required preservation or other confirmed public-condition violations, '
              'print a short location and sys.exit(1). If a required check cannot be completed, report incomplete '
              'and exit nonzero. Otherwise exit 0. Legal blanks, permitted #N/A, non-target preexisting errors, '
              'ordinary array metadata, optional warnings/truncation are not automatically task failure. '
              'Library status ok never proves the whole task. Never use private scoring for self-checks.')


class DirectActor:
    def __init__(self, enhanced=False):
        self.enhanced = enhanced

    def build_request(self, public, blocks, state, **kwargs):
        retained = list(blocks)
        while True:
            wire, bound = common.build_request(public, retained, state, **kwargs)
            wire['messages'][0]['content'] += previous.SHARED
            if self.enhanced:
                wire['messages'][0]['content'] += '\n' + SHORT_L2
            size = len(canonical(wire).encode()) + 256
            if size <= min(kwargs.get('remaining_input', 200000), 96000):
                bound.update(input_token_upper=size, workflow_runtime=VERSION, auto_profile=False)
                return wire, bound
            if not retained:
                raise EpisodeLimit('INPUT_BUDGET')
            retained.pop(0)

    def run(self, public, session, request, archive):
        old = common.old.run_episode
        env = dict(old.__globals__, build_request=self.build_request)
        return types.FunctionType(old.__code__, env)(public, session, request, archive)


COLLECT = r'''import pathlib,json
p=pathlib.Path('/tmp/wf_sb_audit')
out={'sink_exists':p.is_dir(),'failure_marker':(p/'AUDIT_FAILURE').exists(),'events':[],'pending':[]}
if p.is_dir():
 for f in sorted(p.iterdir()):
  if f.suffix=='.pending':out['pending'].append(f.name)
  elif f.suffix=='.json':
   if f.stat().st_size>16384:raise ValueError('OVERSIZE_EVENT')
   out['events'].append({'file':f.name,'raw':f.read_text()})
print(json.dumps(out))
'''


class AuditCollector:
    def __init__(self, path, expected):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.expected = expected
        self.seen = {}
        self.rows = []
        self.faults = []

    def ingest(self, payload, tool_call_id):
        if not payload.get('sink_exists') or payload.get('failure_marker') or payload.get('pending'):
            self.faults.append({'tool_call_id':tool_call_id,'reason':'sink_missing_failure_or_pending'})
        current = set()
        for item in payload.get('events', []):
            name, raw = item['file'], item['raw']
            current.add(name)
            h = hashlib.sha256(raw.encode()).hexdigest()
            if name in self.seen:
                if self.seen[name] != h:
                    self.faults.append({'reason':'event_replaced','file':name})
                continue
            try:
                row = json.loads(raw)
                assert len(raw.encode()) <= 16384
                assert all(row.get(k)==v for k,v in self.expected.items())
                assert row['event'] in ('call_enter','call_return','call_error')
                assert all(k in row for k in ('call_id','parent_call_id','function_name','input_artifact_hashes','output_artifact_hashes','elapsed_ms'))
            except Exception:
                self.faults.append({'reason':'invalid_event','file':name})
                continue
            self.seen[name] = h
            row.update(received_at=datetime.now(timezone.utc).isoformat(),
                       receive_sequence=len(self.rows)+1, tool_call_id=tool_call_id, raw_sha256=h)
            self.rows.append(row)
            with self.path.open('a') as f:
                f.write(canonical(row)+'\n')
        if set(self.seen)-current:
            self.faults.append({'reason':'previously_collected_files_missing'})

    def summary(self):
        entered = {r['call_id']:r for r in self.rows if r['event']=='call_enter'}
        done = {r['call_id'] for r in self.rows if r['event'] in ('call_return','call_error')}
        incomplete = sorted(set(entered)-done)
        complete = not self.faults and not incomplete
        return {'audit_complete':complete, 'faults':self.faults, 'incomplete_call_ids':incomplete,
                'top_level_enter_observed':sum(r.get('parent_call_id') is None for r in entered.values()),
                'internal_enter_observed':sum(r.get('parent_call_id') is not None for r in entered.values()),
                'actual_usage': 'known' if complete else 'unknown',
                'limitations':'same UID can forge/delete uncollected records; not tamper-proof', 'events':len(self.rows)}


class LibraryEpisode(common.PreservingEpisode):
    """Same pinned Docker/limits; add ro library + independent event tmpfs only."""
    def __init__(self, *args, run_id, episode_id, arm, **kwargs):
        super().__init__(*args, **kwargs)
        self.audit_identity = {'run_id':run_id, 'episode_id':episode_id, 'arm':arm}

    def __enter__(self):
        # Reuse original sandbox initializer with a locally scoped subprocess
        # facade; no mutation of its global module or archived source.
        session = self
        class Launch:
            @staticmethod
            def run(args, **kwargs):
                if args[:2] == ['docker','run'] and session.skills:
                    args = [a.replace('dst=/skills,readonly','dst=/opt/flowevo_skills,readonly') for a in args]
                    idx = args.index(session.pool.image)
                    extra = ['--tmpfs','/tmp/wf_sb_audit:rw,nosuid,nodev,size=16m,mode=1777',
                             '--env','PYTHONPATH=/opt/flowevo_skills', '--env','WF_SB_AUDIT_DIR=/tmp/wf_sb_audit']
                    for k,v in session.audit_identity.items():
                        extra += ['--env','WF_SB_'+k.upper()+'='+v]
                    args = args[:idx] + extra + args[idx:]
                return subprocess.run(args, **kwargs)
            check_output = staticmethod(subprocess.check_output)
        fn = DockerEpisode.__enter__
        env = dict(fn.__globals__, subprocess=Launch)
        types.FunctionType(fn.__code__, env)(self)
        expected = dict(self.audit_identity)
        if self.skills:
            manifest=json.loads((Path(self.skills)/'Manifest.json').read_text())
            expected.update(package_hash=manifest['package_hash'],deployed_module_hash=digest(Path(self.skills)/'skills_lib.py'))
        self.collector = AuditCollector(self.archive/'skill_calls.jsonl',expected)
        return self

    def collect(self):
        if not self.skills:
            return
        started=time.monotonic()
        try:
            p = subprocess.run(['docker','exec','--user','0',self.name,'python','-c',COLLECT],capture_output=True,timeout=5)
            if p.returncode:
                raise RuntimeError('AUDIT_COLLECTOR_EXEC')
            payload = json.loads(p.stdout)
            (self.archive/f'audit_recovery_{self.calls:03}.json').write_text(canonical(payload))
            self.collector.ingest(payload,f'tool_{self.calls:03}')
        except Exception as exc:
            self.collector.faults.append({'reason':'collection_failed','type':type(exc).__name__})
        (self.archive/'Audit_Summary.json').write_text(canonical(self.collector.summary()))
        with (self.archive/'Audit_Collection_Cost.jsonl').open('a') as f:
            f.write(canonical({'tool_call_id':f'tool_{self.calls:03}',
                'wall_seconds':time.monotonic()-started,'counts_in_episode_and_run_wallclock':True})+'\n')

    def bash(self, command):
        try:
            return super().bash(command)
        finally:
            self.collect()

    def __exit__(self, *exc):
        try:
            self.collect()
        finally:
            super().__exit__(*exc)


class CompiledEpisode(LibraryEpisode):
    """Recoverable single-script timeout; same resources for B and R.

    GNU timeout bounds the script below the existing outer 120s watchdog.
    Host cleanup kills workload descendants, retaining the original workspace.
    An outer watchdog/cleanup failure remains terminal, never a free repair.
    """
    script_seconds = 110

    def bash(self, command):
        limit = min(self.script_seconds, max(1, self.remaining-10))
        wrapped = f'timeout --signal=TERM --kill-after=2 {limit} bash -lc '+shlex.quote(command)
        result = super().bash(wrapped)
        if result.get('exit_code') in (124,137):
            cleanup = "import os,signal; [(os.kill(int(p),signal.SIGKILL)) for p in os.listdir('/proc') if p.isdigit() and int(p)>1 and os.stat('/proc/'+p).st_uid==65534]"
            p = subprocess.run(['docker','exec','--user','0',self.name,'python','-c',cleanup],capture_output=True,timeout=5)
            result.update(status='TIMEOUT',terminal=p.returncode!=0,cleanup_completed=p.returncode==0)
            (self.archive/f'tool_{self.calls:03}'/'Compiled_Timeout.json').write_text(canonical(result))
            self.collect()
        return result


def repair_decision(*, exit_code, readable, timeout=False, tool_error=False,
                    repairs=0, requests=1, probe_used=0, budget_ok=True, global_unknown=False):
    if global_unknown:
        return 'STOP_GLOBAL'
    fault = timeout or tool_error or exit_code != 0 or not readable
    if not fault:
        return 'SUBMIT'
    if not budget_ok:
        return 'STOP_BUDGET'
    if repairs >= 2 or requests >= 3+probe_used:
        return 'REPAIR_EXHAUSTED'
    return 'REPAIR'


COMPILE_TOOL = {'type':'function','function':{'name':'deliver_workflow','description':'Deliver a read-only probe (only as the first action) OR the full main workflow. No other model calls.',
    'parameters':{'type':'object','properties':{'kind':{'type':'string','enum':['probe','workflow']},
        'plan':{'type':'object'},'script':{'type':'string'}},'required':['kind','plan','script'],'additionalProperties':False}}}


def compiled_request(public, enhanced, history, *, remaining_input=200000, remaining_output=32000):
    wire,bound=DirectActor(enhanced).build_request(public,[],{'files':[]},remaining_input=remaining_input,remaining_output=remaining_output)
    wire['tools']=[COMPILE_TOOL]
    wire['messages'][0]['content'] = ('Solve the public spreadsheet task. Python, Bash, openpyxl, pandas, NumPy and LibreOffice '
        'remain available to your script. Network is disabled. Copy /input files into /workspace for edits. '
        'No private scoring feedback. 128 external tools, 200000 input tokens, 32000 output tokens, 1200 seconds. '
        +previous.SHARED+ ('\n'+SHORT_L2 if enhanced else '') + '\nCOMPILED POLICY: return deliver_workflow. First action may be one read-only Python probe '
        'for unknown input structure. Otherwise generate a complete plan and main Python script. Plan must declare one '
        'absolute /workspace/*.xlsx output_file and verification. Main script runs without further LLM calls. '
        'At most initial workflow plus two repairs; an actual probe allows four total requests, otherwise three. '
        'No finish request. Use independent original inputs; no hidden tests. '+SELF_CHECK)
    wire['messages'] = wire['messages'][:2]  # no stale Direct 0/32 workspace reminder
    wire['messages'] += history
    size=len(canonical(wire).encode())+256
    if size>min(remaining_input,96000) or remaining_output<=0:
        raise EpisodeLimit('INPUT_OR_OUTPUT_BUDGET')
    bound['input_token_upper']=size
    return wire,bound


def run_compiled(public, session, request, archive, enhanced=False):
    """Bounded plan/script policy. Does not read stdout keywords or private score."""
    archive=Path(archive);archive.mkdir(parents=True,exist_ok=True)
    history=[];requests=repairs=probe=ins=outs=0;events=[];locked={'status':'FAIL','reason':'NO_DELIVERY'}
    while requests < 3+probe:
        try:
            wire,bound=compiled_request(public,enhanced,history,remaining_input=200000-ins,remaining_output=32000-outs)
            (archive/f'request_{requests}.json').write_text(canonical(wire))
            raw=request(wire,bound,requests)
        except EpisodeLimit as exc:
            locked={'status':'FAIL','reason':str(exc)};break
        index=requests;requests+=1
        (archive/f'response_{index}.json').write_text(canonical(raw))
        usage=raw['usage'];ins+=usage['prompt_tokens'];outs+=usage['completion_tokens']
        assert usage['prompt_tokens']<=bound['input_token_upper'] and usage['completion_tokens']<=wire['max_tokens'],'USAGE_EXCEEDS_RESERVE'
        msg=raw['choices'][0]['message'];call_id='invalid';plan={};delivery_error=None;artifact=None
        try:
            assert raw['choices'][0].get('finish_reason') in ('stop','tool_calls'),'INCOMPLETE_DELIVERY'
            calls=msg['tool_calls'];assert len(calls)==1
            call=calls[0];call_id=call['id'];assert call['function']['name']=='deliver_workflow'
            value=common.old.strict_json(call['function']['arguments'])
            assert set(value)=={'kind','plan','script'} and isinstance(value['plan'],dict)
            assert isinstance(value['script'],str) and value['script']
            plan=value['plan'];kind=value['kind'];ast.parse(value['script'])
            if kind=='probe':
                assert index==0 and not probe,'PROBE_ONLY_FIRST'
                # Prompt read-only contract; probe code is still arbitrary Python
                # in the same sandbox. No automatic summary or free inspection.
                probe=1
            else:
                assert kind=='workflow'
                output=Path(plan['output_file']);assert output.is_absolute() and output.is_relative_to('/workspace') and '..' not in output.parts and output.suffix=='.xlsx'
            script_path=f'/workspace/wf_compiled_{index}.py'
            command='python -c '+shlex.quote('import pathlib; pathlib.Path('+repr(script_path)+').write_text('+repr(value['script'])+')')+' && python '+shlex.quote(script_path)
            probe_before=session.workspace_state() if kind=='probe' else None
            feedback=session.bash(command)
            if kind=='probe':
                probe_after=session.workspace_state()
                def books(state):
                    return {x['path']:x.get('content_sha256') for x in state.get('files',[]) if x['path'].endswith('.xlsx')}
                if probe_before.get('status')=='UNAVAILABLE' or probe_after.get('status')=='UNAVAILABLE' or books(probe_before)!=books(probe_after):
                    events.append({'event':'probe_contract_violation','reason':'read_only_workbook_state_not_preserved_or_unavailable'})
                    locked={'status':'FAIL','reason':'PROBE_READONLY_CONTRACT'}
                    break
            events.append({'event':'compile_execute','request':index,'kind':kind,'feedback_status':feedback['status']})
            if kind=='workflow':
                artifact=session.artifact(plan['output_file'])
        except (ValueError,KeyError,TypeError,AssertionError,SyntaxError) as exc:
            delivery_error=type(exc).__name__+':'+str(exc)
            feedback={'status':'DELIVERY_CONTRACT_ERROR','exit_code':1,'stderr':delivery_error}
            events.append({'event':'compile_parse_error','request':index,'error':delivery_error})
            kind='workflow'
        if kind=='probe' and not delivery_error:
            history += [msg,{'role':'tool','tool_call_id':call_id,'content':canonical(feedback)}]
            continue
        decision=repair_decision(exit_code=feedback.get('exit_code'),readable=bool(artifact),
            timeout=feedback.get('status')=='TIMEOUT',tool_error=delivery_error is not None,
            repairs=repairs,requests=requests,probe_used=probe,
            budget_ok=ins<200000 and outs<32000 and session.remaining>=640 and session.calls<128 and not feedback.get('terminal'))
        events.append({'event':'repair_trigger','request':index,'decision':decision,
                       'self_check_declared':bool(plan.get('verification')),'stdout_not_used_to_trigger':True})
        if decision=='REPAIR':
            repairs+=1
            if delivery_error:
                history += [{'role':'user','content':'Previous delivery rejected by the common contract: '+canonical(feedback)}]
            else:
                history += [msg,{'role':'tool','tool_call_id':call_id,'content':canonical(feedback)}]
            continue
        if artifact:
            locked={'status':'LOCKED_UNSCORED','output_path':str(artifact),'output_sha256':digest(artifact),'execution_decision':decision}
        else:
            locked={'status':'FAIL','reason':decision}
        break
    locked.update(requests=requests,repairs=repairs,probe_used=probe,input_tokens=ins,output_tokens=outs,tool_calls=session.calls)
    (archive/'Locked.json').write_text(canonical(locked));(archive/'Controller_Events.json').write_text(canonical(events))
    return locked
