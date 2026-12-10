"""Exact, no-follow reads; discovery grants are separate from content grants.
This boundary covers preparation reads, not arbitrary code in the host process.
Untrusted guards run in separate containers without repository mounts.
"""
import hashlib
import json
import os
import stat
import time
import unicodedata
from pathlib import Path
from urllib.parse import unquote

DENIED = ('triage', 'private', 'gold', 'reference', 'answer', 'diff', 'dev40', 'd20', 'future')
VERSION = 'public-read-v11-1'

def sha(data): return hashlib.sha256(data).hexdigest()
def canonical(obj): return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)
def save(path, obj):
    path = Path(path)
    tmp = path.with_name(path.name + '.writing')
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False)+'\n')
    os.replace(tmp, path)

class ReadBoundaryError(RuntimeError): pass

class PublicReader:
    def __init__(self, root, out):
        self.root, self.out = Path(root).absolute(), Path(out).absolute()
        self.out.mkdir(parents=True, exist_ok=True)
        self.registry, self.events, self.discoveries, self.listed = {}, [], [], set()
        if (self.out/'Corpus_Read_Audit.json').exists():
            self.events=json.loads((self.out/'Corpus_Read_Audit.json').read_text())['events']
            self.registry=json.loads((self.out/'Public_Path_Registry.json').read_text())['files']
            self.discoveries=json.loads((self.out/'Path_Discovery_Audit.json').read_text())['events']
            self.listed={e['path'] for e in self.discoveries}
        self.flush()

    def flush(self):
        save(self.out/'Corpus_Read_Audit.json', {'version': VERSION, 'events': self.events,
             'model_requests': 0, 'future_content_reads': 0,
             'scope': 'Explicit preparation reads only; not a global OS syscall monitor'})
        save(self.out/'Public_Path_Registry.json', {'version': VERSION, 'files': self.registry})
        save(self.out/'Path_Discovery_Audit.json', {'version': VERSION, 'events': self.discoveries})

    def normalize(self, rel):
        p = Path(rel)
        s = unicodedata.normalize('NFKC', unquote(str(rel))).lower()
        if p.is_absolute() or '..' in p.parts or s != unicodedata.normalize('NFKC', str(rel)).lower():
            raise ReadBoundaryError('PATH_ALIAS')
        return p.as_posix()

    def _fd(self, rel, directory=False):
        """Walk from root using directory descriptors, rejecting every symlink."""
        parts = Path(rel).parts
        fd = os.open(self.root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        try:
            for i, part in enumerate(parts):
                flags = os.O_RDONLY | os.O_NOFOLLOW
                if i < len(parts)-1 or directory: flags |= os.O_DIRECTORY
                child = os.open(part, flags, dir_fd=fd)
                os.close(fd); fd = child
            st = os.fstat(fd)
            if not directory and (not stat.S_ISREG(st.st_mode) or st.st_nlink != 1):
                raise ReadBoundaryError('NOT_SINGLE_LINK_REGULAR_FILE')
            return fd
        except BaseException:
            os.close(fd); raise

    def register(self, rel, role, purpose, task_id=None, group_id=None, expected_sha=None, exception=None):
        rel = self.normalize(rel)
        hits = [s for s in DENIED if s in rel.lower()]
        if hits and not (exception and expected_sha and role == 'actor_final_artifact' and hits == ['answer']):
            self.events.append({'path':rel, 'allowed':False, 'reason':'DENIED_PATH', 'hits':hits});self.flush()
            raise ReadBoundaryError('DENIED_PATH')
        if role not in ('bootstrap_code','split_identity','learn_index','learn_labels','public_trace',
                        'public_input','public_instruction','actor_final_artifact','public_archive','new_artifact'):
            raise ReadBoundaryError('ROLE')
        fd = self._fd(rel)
        try: st = os.fstat(fd)
        finally: os.close(fd)
        self.registry[rel] = dict(role=role,purpose=purpose,task_id=task_id,source_group_id=group_id,
            size=st.st_size,device=st.st_dev,inode=st.st_ino,mtime_ns=st.st_mtime_ns,
            expected_sha=expected_sha,exception=exception)
        self.flush()

    def read(self, rel, project=None, max_bytes=32*1024*1024):
        try:
            rel = self.normalize(rel)
            if rel not in self.registry: raise ReadBoundaryError('UNREGISTERED')
            grant = self.registry[rel]; fd = self._fd(rel)
            try:
                st = os.fstat(fd)
                if (st.st_dev,st.st_ino,st.st_mtime_ns,st.st_size) != tuple(grant[k] for k in ('device','inode','mtime_ns','size')):
                    raise ReadBoundaryError('IDENTITY_CHANGED')
                if st.st_size > max_bytes: raise ReadBoundaryError('SIZE_LIMIT')
                with os.fdopen(fd,'rb',closefd=False) as f: data=f.read(max_bytes+1)
                after=os.fstat(fd)
                if len(data)>max_bytes or (after.st_mtime_ns,after.st_size)!=(st.st_mtime_ns,st.st_size):
                    raise ReadBoundaryError('READ_CHANGED')
            finally: os.close(fd)
            digest=sha(data)
            if grant['expected_sha'] and grant['expected_sha']!=digest: raise ReadBoundaryError('SHA_MISMATCH')
            value = project(data) if project else data
            projected = value if isinstance(value,bytes) else canonical(value).encode()
            self.events.append(dict(path=rel,role=grant['role'],purpose=grant['purpose'],allowed=True,
                sha256=digest,projection_sha256=sha(projected),timestamp=time.time(),rule_version=VERSION))
            self.flush();return value
        except (OSError,ReadBoundaryError,ValueError) as e:
            self.events.append(dict(path=str(rel),allowed=False,reason=str(e),timestamp=time.time()))
            self.flush();raise

    def list_once(self, rel, purpose, parent_evidence):
        rel=self.normalize(rel)
        if any(x in rel.lower() for x in DENIED): raise ReadBoundaryError('DENIED_DIRECTORY')
        allowed_root='runs/spreadsheet_learn96_v22_20261202'
        if not (rel==allowed_root or rel.startswith(allowed_root+'/') or rel=='runs/spreadsheet_workflow_w0_20261201'):
            raise ReadBoundaryError('DISCOVERY_ROOT')
        if rel in self.listed: raise ReadBoundaryError('ALREADY_LISTED')
        fd=self._fd(rel,True)
        try:
            result=[]
            for name in sorted(os.listdir(fd)):
                st=os.stat(name,dir_fd=fd,follow_symlinks=False)
                result.append(dict(name=name,size=st.st_size,type='symlink' if stat.S_ISLNK(st.st_mode) else 'directory' if stat.S_ISDIR(st.st_mode) else 'file' if stat.S_ISREG(st.st_mode) else 'other'))
        finally:os.close(fd)
        self.listed.add(rel)
        self.discoveries.append(dict(path=rel,purpose=purpose,parent_evidence=parent_evidence,entries=result))
        self.flush();return result
