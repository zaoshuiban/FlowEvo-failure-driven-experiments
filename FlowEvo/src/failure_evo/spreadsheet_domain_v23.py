"""Opt-in shared v2.3: bounded feedback and identical Python-body loop evidence.

No new solving policy, extra request, model, scorer or transport. Old v2.2 stays
byte-identical. Script recognition is deliberately narrow; unknown shell syntax
falls back to the original byte-command rule, never a guessed shell execution.
"""
import copy
import hashlib
import json
import re
import shlex
import types
from pathlib import PurePosixPath
from . import spreadsheet_domain_v22 as old
from .spreadsheet_domain import canonical

VERSION = 'wf-sb-common-v2.3'
TOOL_FEEDBACK_WIRE_CAP = 6144

def bounded_feedback(value):
    result = {k: copy.deepcopy(value[k]) for k in (
        'status','executed','exit_code','terminal','elapsed_seconds','system_notice',
        'stdout','stderr','stdout_bytes','stderr_bytes','stdout_sha256','stderr_sha256',
        'stdout_lines','stderr_lines','stdout_truncated','stderr_truncated') if k in value}
    result['feedback_policy'] = VERSION
    result['command_in_assistant_history'] = True
    for key in ('stdout','stderr','system_notice'):
        if key in result and not isinstance(result[key],str):
            result[key] = canonical(result[key])
    def size(): return len(canonical(result).encode('utf-8'))
    while size() > TOOL_FEEDBACK_WIRE_CAP:
        key=max(('stdout','stderr','system_notice'),key=lambda k:len(result.get(k,'')))
        text=result.get(key,'')
        if len(text)<80: raise ValueError('FEEDBACK_METADATA_EXCEEDS_CAP')
        keep=len(text)//4
        result[key]=text[:keep]+'\n[TRUNCATED PUBLIC OUTPUT; full bytes archived]\n'+text[-keep:]
        result[key+'_truncated']=True
    return result

def build_request(public,blocks,state,**kwargs):
    projected=copy.deepcopy(blocks)
    for block in projected:
        for message in block:
            if message['role']=='tool':
                message['content']=canonical(bounded_feedback(json.loads(message['content'])))
    wire,bound=old.build_request(public,projected,state,**kwargs)
    bound.update(shared_runtime=VERSION,tool_feedback_wire_cap=TOOL_FEEDBACK_WIRE_CAP)
    return wire,bound

def python_identity(command,workspace):
    """Recognize one direct script, optionally preceded by an exact heredoc write."""
    text=command.strip()
    text=re.sub(r'^cd /workspace\s*(?:&&|;)\s*','',text,count=1)
    body=None
    match=re.fullmatch(r"cat > ([\w./-]+\.py) <<'([A-Za-z_][A-Za-z_0-9]*)'\n([\s\S]*?)\n\2\n(python(?:3)? [^\n]+)",text)
    if match:
        filename,_,body,text=match.groups();body+='\n'
    try: args=shlex.split(text)
    except ValueError:return None
    if len(args)<2 or args[0] not in ('python','python3') or not args[1].endswith('.py'):return None
    if re.search(r'[;&|<>`$\n]',text):return None
    path=PurePosixPath(args[1]);path=path if path.is_absolute() else PurePosixPath('/workspace')/path
    if '..' in path.parts or not path.is_relative_to('/workspace'):return None
    files=workspace.get('files',[])
    if body is not None:
        written=PurePosixPath(filename);written=written if written.is_absolute() else PurePosixPath('/workspace')/written
        if written!=path:return None
        # These scripts may intentionally depend on their own filename.
        if any(s in body for s in ('__file__','sys.argv','inspect.')):return None
        sha=hashlib.sha256(body.encode()).hexdigest()
    else:
        entry=next((f for f in files if f['path']==str(path)),None)
        if not entry or entry.get('scheme')!='raw-bytes':return None
        sha=entry['content_sha256']
    # Ignore only identical copies of this script; keep every workbook and all
    # other dependencies. Changes to inputs/outputs still break a repeat streak.
    retained=[{k:f[k] for k in ('path','scheme','content_sha256')} for f in files
              if not (f['path'].endswith('.py') and f.get('content_sha256')==sha)]
    return canonical({'python_body_sha256':sha,'interpreter':args[0],'argv':args[2:]}),{
        **workspace,'fingerprint':hashlib.sha256(canonical(retained).encode()).hexdigest()}

class LoopMonitor(old.LoopMonitor):
    def identity(self,command,workspace):
        return python_identity(command,workspace) or (command,workspace)
    def before(self,command,workspace):
        key,state=self.identity(command,workspace)
        notice=super().before(key,state)
        return notice.replace('Identical command','Identical command or Python script body') if notice else None
    def observe(self,command,result,workspace):
        key,state=self.identity(command,workspace)
        notice=super().observe(key,result,state)
        return notice.replace('Identical command','Identical command or Python script body') if notice else None

_env=dict(old.PreservingEpisode.bash.__globals__)
_env['LoopMonitor']=LoopMonitor
_bash=types.FunctionType(old.PreservingEpisode.bash.__code__,_env)
class PreservingEpisode(old.PreservingEpisode):
    def bash(self,command):
        raw=_bash(self,command)
        folder=self.archive/f'tool_{self.calls:03}'
        (folder/'Full_Public_Feedback.json').write_text(canonical(raw))
        result=bounded_feedback(raw)
        (folder/'Public_Feedback.json').write_text(canonical(result))
        return result
