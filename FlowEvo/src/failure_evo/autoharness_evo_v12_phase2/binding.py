import json,hashlib,os,stat,fcntl
from pathlib import Path
from .state import digest
H0='ab49e193c6f0e928836012265f7829d85167bda49a1cc2ed6e5bccc55b396cdc'
HA='ccaf19463fde194a26de45aee1f447b3143931d42387aa6e38b367b8e651b879'
def effective(h):return digest({k:h.get(k) for k in ('topology','guards','handoff','execution_binding')})
def harnesses(config):
    h0=json.loads(Path(config['h0']).read_text());a=json.loads(Path(config['h_auto']).read_text())['harness']
    if effective(h0)!=H0 or effective(a)!=HA or h0['execution_binding']!=a['execution_binding']:raise ValueError('HARNESS_IDENTITY')
    return {'H0':h0,'H_auto':a}
def validate_queue(queue):
    if len(queue)!=80:raise ValueError('PHASE2_80_REQUIRED')
    ids=set();first={'H0':0,'H_auto':0}
    for i in range(0,80,2):
        a,b=queue[i:i+2]
        if a['task_id']!=b['task_id'] or a['task_id'] in ids or {a['arm'],b['arm']}!={'H0','H_auto'} or a['source_group_id']!=b['source_group_id']:raise ValueError('PHASE2_PAIR_IDENTITY')
        ids.add(a['task_id']);first[a['arm']]+=1
    if first!={'H0':20,'H_auto':20}:raise ValueError('PHASE2_FIRST_ARM_BALANCE')
    return ids
def check_stat(item):
    path=Path(item['path'])
    if path.is_symlink() or any(p.is_symlink() for p in path.parents):raise ValueError('RESOURCE_SYMLINK')
    s=path.stat()
    if not stat.S_ISREG(s.st_mode) or any(getattr(s,'st_'+k)!=item[k] for k in ('size','mtime_ns','ino','dev')):raise ValueError('RESOURCE_IDENTITY_DRIFT')
def resource_metadata(config):
    q=json.loads(Path(config['queue']).read_text())['queue'];ids=validate_queue(q);r=json.loads(Path(config['resources']).read_text())
    if set(r['records'])!=ids:raise ValueError('DEV_RESOURCE_IDENTITIES')
    check_stat(r['manifest'])
    for tid,v in r['records'].items():
        if not tid or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789_-' for c in tid):raise ValueError('DEV_ID')
        for k in ('input','golden'):
            if Path(v[k]['path']).parent.name!=tid or Path(v[k]['path']).parent.parent.name!='Dev':raise ValueError('DEV_PATH_CAPABILITY')
            check_stat(v[k])
        s=v['span']
        if type(s['offset'])!=int or type(s['length'])!=int or not 0<s['length']<=1048576 or s['offset']<0 or s['offset']+s['length']>r['manifest']['size']:raise ValueError('DEV_SPAN')
    return q,r
def read_dev_record(config,task_id,*,live_permit=False):
    if not live_permit:raise PermissionError('DEV_BODY_REQUIRES_LIVE_AUTHORIZATION')
    q,r=resource_metadata(config)
    if task_id not in r['records']:raise PermissionError('DEV_ONLY')
    loc=r['records'][task_id];span=loc['span'];fd=os.open(r['manifest']['path'],os.O_RDONLY|os.O_NOFOLLOW)
    try:
        s=os.fstat(fd)
        if (s.st_ino,s.st_dev,s.st_size,s.st_mtime_ns)!=(r['manifest']['ino'],r['manifest']['dev'],r['manifest']['size'],r['manifest']['mtime_ns']):raise ValueError('MANIFEST_IDENTITY')
        raw=os.pread(fd,span['length'],span['offset'])
    finally:os.close(fd)
    if len(raw)!=span['length'] or hashlib.sha256(raw).hexdigest()!=span['sha256']:raise ValueError('DEV_RECORD_SHA')
    v=json.loads(raw)
    if str(v.get('id'))!=task_id or v.get('split')!='Dev':raise PermissionError('DEV_RECORD_IDENTITY')
    group=next(x['source_group_id'] for x in q if x['task_id']==task_id)
    if str(v.get('group_id'))!=group:raise ValueError('DEV_GROUP_IDENTITY')
    if Path(v['input_path']).resolve()!=Path(loc['input']['path']) or Path(v['golden_path']).resolve()!=Path(loc['golden']['path']):raise ValueError('DEV_RECORD_PATH_BINDING')
    log=Path(config['run_root'])/'Dev_Read_Audit.jsonl'
    with log.open('a') as out:
        fcntl.flock(out,fcntl.LOCK_EX);out.write(json.dumps({'task_id':task_id,'source_group_id':group,'offset':span['offset'],'length':span['length'],'record_sha256':span['sha256'],'dataset_role':'Dev','scope':'single registered span only'})+'\n');out.flush();os.fsync(out.fileno());fcntl.flock(out,fcntl.LOCK_UN)
    return v
