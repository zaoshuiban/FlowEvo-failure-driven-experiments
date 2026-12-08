"""Bounded local reconstruction on copies; never recovers historical intermediates."""
import sys,json,tarfile,time,shutil,subprocess,zipfile,hashlib
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'FlowEvo/src'))
from failure_evo.spreadsheet_domain import DockerPool,DockerEpisode,digest
from failure_evo.spreadsheet_semantic_v22 import workbook_hash
OLD=ROOT/'runs/spreadsheet_common_v21_20261202';O=ROOT/'runs/spreadsheet_common_v22_20261202/offline/zip_probe_v2'
def main():
 O.mkdir(exist_ok=False);pool=DockerPool(json.loads((OLD/'Protocol.json').read_text())['image'],O/'slots',1);results=[]
 for tid in ('48257','42930','15380','34033','51556'):
  old=OLD/'pilot_result'/tid;archive=old/'container/workspace.final.tar';before=digest(archive);d=O/tid;inp=d/'input';inp.mkdir(parents=True)
  with tarfile.open(archive) as tf:
   for m in tf:
    parts=Path(m.name).parts
    if m.isfile() and '..' not in parts and not Path(m.name).is_absolute():
     assert m.size<33554432;p=inp/Path(m.name);p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(tf.extractfile(m).read())
  fbs=[json.loads(p.read_text()) for p in sorted(old.glob('container/tool_*/Public_Feedback.json'))];pairs=[i for i in range(1,len(fbs)) if fbs[i]['command']==fbs[i-1]['command'] and fbs[i]['stdout_sha256']==fbs[i-1]['stdout_sha256']];assert pairs
  command=fbs[pairs[-1]]['command'];checks=[]
  with DockerEpisode(pool,inp,d/'container') as s:
   s.bash('cp -a /input/. /workspace/')
   for i in (1,2):
    r=s.bash(command);snap=d/f'snapshot_{i}';snap.mkdir();export=d/f'snapshot_{i}.tar'
    with export.open('wb') as f:subprocess.run(['docker','exec',s.name,'tar','-C','/workspace','-cf','-','.'],stdout=f,stderr=subprocess.PIPE,check=True,timeout=20)
    with tarfile.open(export) as tf:
     for m in tf:
      if m.isfile() and not Path(m.name).is_absolute() and '..' not in Path(m.name).parts:
       assert m.size<33554432;t=snap/m.name;t.parent.mkdir(parents=True,exist_ok=True);t.write_bytes(tf.extractfile(m).read())
    checks.append(r)
    if i==1:time.sleep(2.1)
  compared=[]
  for a in sorted((d/'snapshot_1').glob('*.xlsx')):
   b=d/'snapshot_2'/a.name
   if not b.exists():continue
   with zipfile.ZipFile(a) as za,zipfile.ZipFile(b) as zb:
    names=sorted(set(za.namelist())|set(zb.namelist()));changed=[n for n in names if n not in za.namelist() or n not in zb.namelist() or za.read(n)!=zb.read(n)];ziptime=[n for n in set(za.namelist())&set(zb.namelist()) if za.getinfo(n).date_time!=zb.getinfo(n).date_time]
   compared.append({'file':a.name,'raw_equal':digest(a)==digest(b),'cell_semantic_equal':workbook_hash(a)==workbook_hash(b),'changed_members':changed,'zip_datetime_changed_members':sorted(ziptime)})
  assert digest(archive)==before
  row={'id':tid,'evidence_kind':'LOCAL_REPRODUCTION_FROM_FINAL_STATE_NOT_HISTORICAL_PAIR','original_command_steps':[pairs[-1],pairs[-1]+1],'command':command,'statuses':[x['status'] for x in checks],'stdout_equal':checks[0]['stdout']==checks[1]['stdout'],'workbooks':compared,'tar_unchanged':before};results.append(row);print(tid,compared,flush=True)
 (O/'Result.json').write_text(json.dumps(results,indent=2));(O/'Accounting.json').write_text(json.dumps({'model_requests':0,'api_cost_usd':0,'containers':5,'bash_calls':15,'local_compute_nonzero':True},indent=2))
if __name__=='__main__':main()
