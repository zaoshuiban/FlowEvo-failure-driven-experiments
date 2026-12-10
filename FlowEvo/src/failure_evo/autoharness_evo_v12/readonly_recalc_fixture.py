"""Diagnostic-only LO capability; active content is unsupported, never REJECT."""
import shutil,subprocess,time,zipfile
from pathlib import Path

def recalc_copy(candidate,deadline):
    candidate=Path(candidate)
    with zipfile.ZipFile(candidate) as z:
        members=z.infolist()
        if len(members)>10000 or sum(m.file_size for m in members)>64*1024*1024:return {'status':'UNSUPPORTED','reason':'ZIP_LIMIT'}
        for m in members:
            n=m.filename.lower()
            if n.startswith('/') or '..' in Path(n).parts or any(s in n for s in ('vbaproject','externallinks/','embeddings/','activex/','connections.xml','querytables/')):return {'status':'UNSUPPORTED','reason':'ACTIVE_OR_EXTERNAL_CONTENT'}
            if n.endswith(('.xml','.rels')):
                b=z.read(m).lower()
                if any(s in b for s in (b'targetmode="external"',b'<ddelink',b'webservice(',b'<!doctype',b'<!entity')):return {'status':'UNSUPPORTED','reason':'ACTIVE_OR_EXTERNAL_CONTENT'}
    base=Path('/tmp/recalc');base.mkdir(exist_ok=False);src=base/'in';dst=base/'out';src.mkdir();dst.mkdir();profile=base/'profile';(profile/'user').mkdir(parents=True)
    (profile/'user'/'registrymodifications.xcu').write_text('''<?xml version="1.0"?><oor:items xmlns:oor="http://openoffice.org/2001/registry"><item oor:path="/org.openoffice.Office.Common/Security/Scripting"><prop oor:name="MacroSecurityLevel" oor:op="fuse"><value>3</value></prop></item></oor:items>''')
    tmp=src/'diagnostic.xlsx';shutil.copyfile(candidate,tmp)
    remaining=deadline-time.monotonic()
    if remaining<=0:return {'status':'TIMEOUT'}
    try:p=subprocess.run(['soffice','-env:UserInstallation='+profile.as_uri(),'--headless','--convert-to','xlsx','--outdir',str(dst),str(tmp)],capture_output=True,timeout=remaining)
    except subprocess.TimeoutExpired:return {'status':'TIMEOUT'}
    if p.returncode or not (dst/'diagnostic.xlsx').is_file():return {'status':'ERROR'}
    return {'status':'RECALCULATED','diagnostic_path':str(dst/'diagnostic.xlsx'),'business_rejection':False}

import openpyxl,json,hashlib
p=Path('/candidate/output.xlsx');before=hashlib.sha256(p.read_bytes()).hexdigest()
assert openpyxl.load_workbook(p,data_only=True).active['A3'].value is None
r=recalc_copy(p,time.monotonic()+27)
assert r['status']=='RECALCULATED'
assert openpyxl.load_workbook(r['diagnostic_path'],data_only=True).active['A3'].value==5
assert before==hashlib.sha256(p.read_bytes()).hexdigest()
print(json.dumps({'status':'PASS','code':'SYNTHETIC_READONLY_RECALC','feedback':'','evidence':[],'coverage':{'checked':['copy_recalculation','original_unchanged'],'not_checked':[]}}))
