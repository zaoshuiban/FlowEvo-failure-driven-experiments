"""Frozen container dispatch. No model, scoring, repository, or credential mount."""
import hashlib,json,subprocess,time,uuid
from .local_dispatch import run as dispatch
from pathlib import Path

def run_guard(image,script,input_file,candidate_file,meta_file,remaining_seconds=30):
    paths=[Path(p).resolve(strict=True) for p in (script,input_file,candidate_file,meta_file)]
    if not image.startswith('sha256:') or remaining_seconds<=0:raise ValueError('RUNTIME_IDENTITY')
    hashes=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    name='autoharness-v12-'+uuid.uuid4().hex
    cmd=['docker','run','--name',name,'--rm','--pull','never','--network','none','--memory','384m','--memory-swap','384m','--cpus','1','--pids-limit','128','--read-only','--cap-drop','ALL','--security-opt','no-new-privileges','--user','65534:65534','--tmpfs','/tmp:rw,nosuid,nodev,size=128m','--ulimit','fsize=8388608:8388608']
    for path,target in zip(paths,('/guard.py','/public/input.xlsx','/candidate/output.xlsx','/public/task_meta.json')):cmd+=['-v',str(path)+':'+target+':ro']
    cmd += [image,'sh','-c','python /guard.py >/tmp/guard.stdout 2>/tmp/guard.stderr; code=$?; head -c 65537 /tmp/guard.stdout; head -c 65537 /tmp/guard.stderr >&2; exit $code']
    started=time.monotonic()
    try:
        p=dispatch(cmd,capture_output=True,timeout=max(.01,min(30,remaining_seconds)-5),kind="guard_container")
        if p.returncode!=0:result={'execution_status':'ERROR'}
        elif len(p.stdout)>65536:result={'execution_status':'INVALID'}
        else:
            try:
                obj=json.loads(p.stdout)
                if not isinstance(obj,dict) or set(obj)!={'status','code','feedback','evidence','coverage'} or obj.get('status') not in ('PASS','REJECT'):raise ValueError()
                if not isinstance(obj['code'],str) or not isinstance(obj['feedback'],str) or not isinstance(obj['evidence'],list) or not isinstance(obj['coverage'],dict):raise ValueError()
                if set(obj['coverage'])-{'checked','not_checked'} or any(not isinstance(v,list) for v in obj['coverage'].values()):raise ValueError()
                result={'execution_status':'RETURNED','business_status':obj['status'],'public_feedback':obj['feedback'].encode()[:2048].decode('utf-8','ignore'),'code':obj['code']}
            except (ValueError,TypeError):result={'execution_status':'INVALID'}
    except subprocess.TimeoutExpired:result={'execution_status':'TIMEOUT'}
    finally:
        clean=dispatch(['docker','rm','-f',name],capture_output=True,timeout=3,kind='container_cleanup')
        absent=dispatch(['docker','container','ls','-a','--filter','name=^/'+name+'$','--format','{{.ID}}'],capture_output=True,timeout=2,kind='isolation_confirmation')
        if absent.returncode or absent.stdout.strip():raise RuntimeError('GUARD_ISOLATION_UNCONFIRMED')
    after=[hashlib.sha256(p.read_bytes()).hexdigest() for p in paths]
    if hashes!=after:raise RuntimeError('ORIGINAL_MUTATION_STOP')
    result.update(elapsed_seconds=time.monotonic()-started,input_sha=hashes[1],candidate_sha=hashes[2],original_sha_unchanged=True)
    return result

class GuardCache:
    """Cache only explicitly frozen deterministic environments; never free invocations."""
    def __init__(self):self.entries={}
    def key(self,guard_sha,input_sha,candidate_sha,meta_sha,runtime,deterministic=False):
        if not deterministic:return None
        required={'image','lo_version','launcher_sha','macro_policy','external_policy','locale','timezone','profile_sha'}
        if set(runtime)!=required:raise ValueError('CACHE_RUNTIME_BINDING')
        return hashlib.sha256(json.dumps([guard_sha,input_sha,candidate_sha,meta_sha,runtime],sort_keys=True).encode()).hexdigest()
    def get(self,key):return None if key is None else self.entries.get(key)
    def put(self,key,result):
        if key is not None and result.get('execution_status')=='RETURNED':self.entries[key]=dict(result)

def run_candidate(image,source,input_file,candidate_file,public_task_meta,workdir,remaining_seconds=30):
    """Trusted wrapper invokes exactly the declared Guard interface in the sandbox."""
    from .operator_schema import validate_guard_source
    validate_guard_source(source)
    if set(public_task_meta)-{'public_instruction','public_input_roles','public_output_contract'}:raise ValueError('PUBLIC_META_FIELDS')
    directory=Path(workdir);directory.mkdir(parents=True,exist_ok=True)
    meta=directory/'task_meta.json';meta.write_text(json.dumps(public_task_meta,ensure_ascii=False))
    runtime=(Path(__file__).parent/'recalc_runtime.py').read_text()
    wrapper=runtime+'''\nimport time as _time
_deadline=_time.monotonic()+25
_runtime_recalc=recalc_copy
def recalc_copy(path):
 if path not in ('/public/input.xlsx','/candidate/output.xlsx'):raise ValueError('RECALC_PATH')
 return _runtime_recalc(path,_deadline)
'''+'''\n# Candidate code receives only its imports and the declared recalculation capability.
_candidate_namespace={'recalc_copy':recalc_copy}
exec(compile('''+repr(source)+''', '<candidate_guard>', 'exec'),_candidate_namespace)
import json as _json
with open('/public/task_meta.json') as _f:_meta=_json.load(_f)
_result=_candidate_namespace['check_artifact']('/public/input.xlsx','/candidate/output.xlsx',_meta)
print(_json.dumps(_result,ensure_ascii=False))
'''
    script=directory/'guard_wrapper.py';script.write_text(wrapper)
    return run_guard(image,script,input_file,candidate_file,meta,remaining_seconds)

class GuardChain:
    def __init__(self,image,sources,input_file,meta,workdir):
        if len(sources)>3:raise ValueError('ACTIVE_GUARD_LIMIT')
        self.image=image;self.sources=tuple(sources);self.input_file=input_file;self.meta=meta;self.workdir=Path(workdir);self.dispatch_index=0
    def run_with_budget(self,snapshot,remaining_calls,remaining_seconds=30):
        calls=0;chain_deadline=time.monotonic()+remaining_seconds
        for source in self.sources:
            if calls>=remaining_calls or chain_deadline-time.monotonic()<=5:return {'status':'BUDGET_EXHAUSTED','new_guard_calls':calls}
            self.dispatch_index+=1;calls+=1
            result=run_candidate(self.image,source,self.input_file,snapshot['path'],self.meta,self.workdir/str(self.dispatch_index),remaining_seconds=min(30,chain_deadline-time.monotonic()))
            if result['execution_status']!='RETURNED':return {'status':result['execution_status'],'new_guard_calls':calls}
            if result['business_status']=='REJECT':return {'status':'REJECT','new_guard_calls':calls,'public_feedback':result['public_feedback'],'code':result['code']}
        return {'status':'PASS','new_guard_calls':calls}
