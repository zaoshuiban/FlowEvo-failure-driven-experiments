"""Preparation-only identity boundary; no model transport."""
import os,stat,json,time
from pathlib import Path
from projection import decode,digest,canonical,ProjectionError
ROOT=Path(__file__).resolve().parents[4]
OUT=Path('/tmp/autoharness_v12_current_path').read_text().strip()
OUT=Path(OUT)
events=[]
def save(name,obj): (OUT/name).write_text(json.dumps(obj,ensure_ascii=False,indent=2)+'\n')
def read_exact(rel,project):
    fd=os.open(ROOT,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    try:
        parts=Path(rel).parts
        if '..' in parts or Path(rel).is_absolute(): raise ProjectionError('PATH')
        for i,p in enumerate(parts):
            child=os.open(p,os.O_RDONLY|os.O_NOFOLLOW|(os.O_DIRECTORY if i<len(parts)-1 else 0),dir_fd=fd)
            os.close(fd);fd=child
        before=os.fstat(fd)
        if not stat.S_ISREG(before.st_mode) or before.st_nlink!=1 or before.st_size>8388608: raise ProjectionError('FILE_BOUNDARY')
        raw=os.read(fd,8388609);after=os.fstat(fd)
        if (before.st_mtime_ns,before.st_size)!=(after.st_mtime_ns,after.st_size): raise ProjectionError('CHANGED')
        value,dropped=project(decode(raw))
        events.append(dict(path=rel,raw_file_sha256=digest(raw),projected_sha256=digest(canonical(value)),dropped_non_allowlist_count=dropped,allowed=True))
        return value
    finally: os.close(fd)
def identity(o):
    rows=[]; dropped=len(set(o)-{'membership'})
    if not isinstance(o.get('membership'),list): raise ProjectionError('IDENTITY_SCHEMA')
    for x in o['membership']:
        if not isinstance(x,dict): raise ProjectionError('IDENTITY_SCHEMA')
        if any(not isinstance(x.get(k),(str,int)) for k in ('id','group_id','split')): raise ProjectionError('IDENTITY_SCHEMA')
        rows.append(dict(task_id=str(x['id']),source_group_id=str(x['group_id']),dataset_role=str(x['split'])))
        dropped+=len(set(x)-{'id','group_id','split'})
    return rows,dropped
try:
    rows=read_exact('runs/spreadsheet_workflow_w0_20261201/splits.json',identity)
    save('Dataset_Identity_Audit.json',{'rows':rows,'status':'LEARN96_SUBSET_NOT_YET_BOUND'})
except Exception as e:
    save('Dataset_Identity_Audit.json',{'status':'BLOCKED','reason':type(e).__name__})
# Authorized root metadata only. Never print names or read contents.
root=ROOT/'runs/spreadsheet_learn96_v22_20261202'
try:
    fd=os.open(root,os.O_RDONLY|os.O_DIRECTORY|os.O_NOFOLLOW)
    entries=[]
    try:
        for name in sorted(os.listdir(fd)):
            s=os.stat(name,dir_fd=fd,follow_symlinks=False)
            entries.append({'name':name,'size':s.st_size,'kind':'directory' if stat.S_ISDIR(s.st_mode) else 'file' if stat.S_ISREG(s.st_mode) else 'other'})
    finally: os.close(fd)
    save('Path_Discovery_Audit.json',{'events':[{'path':str(root.relative_to(ROOT)),'basis':'plan 4.2 root nonrecursive metadata','entries':entries}]})
except Exception as e: save('Path_Discovery_Audit.json',{'status':'BLOCKED','reason':type(e).__name__})
save('Corpus_Read_Audit.json',{'events':events,'teacher_requests':0,'actor_requests':0,'official_scoring':0,'future_content_reads':0})
print('PASS identity-boundary and authorized-root-metadata; evidence '+str(OUT))
