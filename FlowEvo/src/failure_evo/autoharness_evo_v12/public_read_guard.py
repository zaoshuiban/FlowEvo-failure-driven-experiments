"""Exact registered reads; no raw-byte return capability."""
import os,stat,json,time,unicodedata
from pathlib import Path
from urllib.parse import unquote
from projection import project,digest,canonical,ProjectionError
DENIED=('triage','private','gold','reference','answer','diff','dev40','d20','future')
class PublicCorpusReader:
    def __init__(self,root,out):
        self.root=Path(root).absolute();self.out=Path(out);self.registry={};self.events=[];self.exceptions={}
        reg=self.out/'Public_Path_Registry.json'
        if reg.exists():self.registry=json.loads(reg.read_text())
        p=self.out/'Corpus_Read_Audit.json'
        if p.exists():self.events=json.loads(p.read_text()).get('events',[])
        self.approved=set(self.registry)
        bound=self.out/'Bound_Public_Path_Registry.json'
        if bound.exists():
            for name in json.loads(bound.read_text()):
                try:self.approved.add(str(Path(name).relative_to(self.root)))
                except ValueError:pass
    def flush(self):
        (self.out/'Corpus_Read_Audit.json').write_text(json.dumps({'events':self.events,'teacher_requests':0,'actor_requests':0,'official_scoring':0,'future_content_reads':0},indent=2))
        (self.out/'Public_Path_Registry.json').write_text(json.dumps(self.registry,indent=2))
    def fd(self,rel):
        p=Path(rel);s=unicodedata.normalize('NFKC',str(rel));decoded=unquote(s)
        if p.is_absolute() or '..' in p.parts or decoded!=str(rel) or (any(x in s.lower() for x in DENIED) and not (str(rel) in self.exceptions and [x for x in DENIED if x in s.lower()]==['answer'])):raise ProjectionError('PATH_DENIED')
        fd=os.open(self.root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
        try:
            for i,part in enumerate(p.parts):
                child=os.open(part,os.O_RDONLY|os.O_NOFOLLOW|(os.O_DIRECTORY if i<len(p.parts)-1 else 0),dir_fd=fd);os.close(fd);fd=child
            st=os.fstat(fd)
            if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1:raise ProjectionError('FILE_TYPE')
            return fd
        except BaseException:os.close(fd);raise
    def register(self,rel,role,task_id=None,source_group_id=None):
        if role not in ('public_json','public_index','public_labels','actor_final_artifact'):raise ProjectionError('ROLE')
        if rel not in self.approved:raise ProjectionError('UNAUTHORIZED_EXACT_PATH')
        fd=self.fd(rel)
        try:s=os.fstat(fd)
        finally:os.close(fd)
        self.registry[rel]={'role':role,'task_id':task_id,'source_group_id':source_group_id,'identity':[s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns]};self.flush()
    def read(self,rel,*,probe=False):
        try:
            grant=self.registry[rel];fd=self.fd(rel)
            try:
                s=os.fstat(fd)
                if [s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns]!=grant['identity'] or s.st_size>8388608:raise ProjectionError('IDENTITY_OR_SIZE')
                chunks=[];total=0
                while True:
                    b=os.read(fd,65536)
                    if not b:break
                    total+=len(b)
                    if total>8388608:raise ProjectionError('SIZE')
                    chunks.append(b)
                after=os.fstat(fd)
                if (s.st_mtime_ns,s.st_size)!=(after.st_mtime_ns,after.st_size):raise ProjectionError('CHANGED')
            finally:os.close(fd)
            raw=b''.join(chunks)
            if grant['role']=='actor_final_artifact':
                if digest(raw)!=self.exceptions.get(rel):raise ProjectionError('EXCEPTION_SHA_DRIFT')
                value={'role':'actor_final_artifact','filename':'output.xlsx','sha256':digest(raw)}
                result={'projection':value,'raw_file_sha256':digest(raw),'projected_sha256':digest(canonical(value)),'dropped_non_allowlist_count':0}
            elif grant['role']=='public_json':result=project(raw,probe)
            elif grant['role']=='public_index':
                from corpus_builder import index_projection
                result=index_projection(raw,probe)
            else:
                import re
                identities=json.loads((self.out/'Dataset_Identity_Audit.json').read_text())['partitions']['Learn96']
                labels={};dropped=0
                for line in raw.decode('utf-8').splitlines():
                    ids=[r['task_id'] for r in identities if re.search(r'(?<![A-Za-z0-9_])'+re.escape(r['task_id'])+r'(?![A-Za-z0-9_])',line)]
                    states=re.findall(r'\b(PASS|FAIL)\b',line)
                    if len(ids)==1 and len(states)==1:
                        if ids[0] in labels and labels[ids[0]]!=states[0]:raise ProjectionError('LABEL_CONFLICT')
                        labels[ids[0]]=states[0]
                    else:dropped+=1
                result={'projection':labels,'raw_file_sha256':digest(raw),'projected_sha256':digest(canonical(labels)),'dropped_non_allowlist_count':dropped}
            self.events.append({'path':rel,'role':grant['role'],'allowed':True,**{k:v for k,v in result.items() if k!='projection'}});self.flush()
            return result['projection']
        except Exception as e:
            self.events.append({'path':rel,'allowed':False,'reason':type(e).__name__});self.flush();raise ProjectionError('READ_REJECTED') from None

    def register_actor_final_exception(self,rel,expected_sha,terminal_sha):
        if expected_sha!=terminal_sha or len(expected_sha)!=64:raise ProjectionError('TERMINAL_BINDING_REQUIRED')
        self.exceptions[rel]=expected_sha;self.approved.add(rel)
        self.register(rel,'actor_final_artifact')

class BootstrapCodeReader:
    def __init__(self,root,allowed):self.root=Path(root);self.allowed=frozenset(allowed)
    def read(self,rel):
        if rel not in self.allowed or not rel.endswith('.py') or any(x in rel.lower() for x in DENIED):raise ProjectionError('BOOTSTRAP_DENIED')
        reader=object.__new__(PublicCorpusReader);reader.root=self.root;reader.exceptions={}
        fd=reader.fd(rel)
        try:
            raw=os.read(fd,4*1024*1024+1)
            if len(raw)>4*1024*1024:raise ProjectionError('CODE_SIZE')
            return {'code':raw.decode(),'raw_file_sha256':digest(raw),'projected_sha256':digest(raw),'dropped_non_allowlist_count':0}
        finally:os.close(fd)
