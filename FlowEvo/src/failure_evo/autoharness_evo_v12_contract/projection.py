"""Fail-closed bounded JSON projection. No raw objects escape."""
import hashlib
import json
MAX_BYTES=8*1024*1024
MAX_DEPTH=24
SAFE=frozenset(('instruction','prompt','task','input_file','output_file'))
class ProjectionError(ValueError): pass
def canonical(x): return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def digest(b): return hashlib.sha256(b).hexdigest()
def pairs(items):
    out={}
    for k,v in items:
        if k in out: raise ProjectionError('DUPLICATE_KEY')
        out[k]=v
    return out
def decode(s):
    try: return json.loads(s,object_pairs_hook=pairs,parse_constant=lambda _: (_ for _ in ()).throw(ProjectionError('NONFINITE')))
    except ProjectionError: raise
    except (ValueError,RecursionError): raise ProjectionError('INVALID_JSON') from None
def project(raw,probe=False):
    if len(raw)>MAX_BYTES: raise ProjectionError('SIZE_LIMIT')
    try: root=decode(raw.decode('utf-8'))
    except UnicodeError: raise ProjectionError('ENCODING') from None
    dropped=0; found={}; nodes=0
    def walk(x,depth,leaf=None):
        nonlocal dropped,nodes
        nodes+=1
        if depth>MAX_DEPTH or nodes>100000: raise ProjectionError('COMPLEXITY_LIMIT')
        if isinstance(x,str):
            s=x.strip()
            if s.startswith(('{','[','"')):
                try: decoded=decode(s)
                except ProjectionError as exc:
                    if str(exc)=='INVALID_JSON' and leaf is None:
                        dropped+=1;return
                    raise
                walk(decoded,depth+1,leaf);return
            if leaf in SAFE:
                if leaf in found and found[leaf]!=x: raise ProjectionError('AMBIGUOUS_PUBLIC_FIELD')
                found[leaf]=x
            else: dropped+=1
        elif isinstance(x,dict):
            for k,v in x.items():
                if k in SAFE: walk(v,depth+1,k)
                elif k=='messages' and isinstance(v,list):
                    for msg in v:
                        if not isinstance(msg,dict): raise ProjectionError('MESSAGE_SCHEMA')
                        dropped+=len(set(msg)-{'role','content'})
                        if msg.get('role')=='user' and 'content' in msg: walk(msg['content'],depth+1)
                        else: dropped+=1
                elif k=='user' and isinstance(v,dict):
                    dropped+=len(set(v)-{'content'})
                    if 'content' in v: walk(v['content'],depth+1)
                else: dropped+=1
        elif isinstance(x,list):
            for v in x: walk(v,depth+1,leaf)
        else: dropped+=1
    walk(root,0)
    public={'matched_safe_keys':sorted(found),'dropped_non_allowlist_count':dropped} if probe else dict(sorted(found.items()))
    return {'projection':public,'raw_file_sha256':digest(raw),'projected_sha256':digest(canonical(public)),'dropped_non_allowlist_count':dropped}
