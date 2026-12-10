"""Exact writer-derived public layout. No raw values are printed."""
import os,stat,json,hashlib,tarfile,io,re,zipfile
from pathlib import Path
from projection import project,decode,canonical,digest,ProjectionError
ROOT=Path(__file__).resolve().parents[4];OUT=ROOT/'runs/autoharness_evo_v12_phase0_20261208'
DENY=('triage','private','gold','reference','answer','diff')
def save(n,x):(OUT/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
class Boundary:
 def __init__(self):
  self.events=json.loads((OUT/'Corpus_Read_Audit.json').read_text()).get('events',[]);self.paths=json.loads((OUT/'Bound_Public_Path_Registry.json').read_text()) if (OUT/'Bound_Public_Path_Registry.json').exists() else {};self.input_sources={};self.learn_ids={r['task_id'] for r in json.loads((OUT/'Dataset_Identity_Audit.json').read_text())['partitions']['Learn96']}
 def consume(self,path,role,tid,parser,limit=32*1024*1024):
  p=Path(path).absolute()
  base=ROOT/'runs/spreadsheet_learn96_v22_20261202'
  if role=='public_labels':
   if p!=base/'Learn96_Result.md':raise ProjectionError('LABEL_PATH')
  else:
   if tid not in self.learn_ids:raise ProjectionError('LEARN_ID_REQUIRED')
   task=base/'learn_result'/tid
   exact={'terminal_receipt':task/'episode/Locked.json','terminal_artifact':task/'container/output.xlsx','public_input_mount_identity':task/'container/Container.json','diagnostic_archive':task/'container/workspace.final.tar','public_task_request':task/'episode/request_0.json'}
   if role in exact and p!=exact[role]:raise ProjectionError('EXACT_ROLE_PATH')
   elif role=='public_input' and p!=self.input_sources.get(tid):raise ProjectionError('INPUT_SOURCE_UNBOUND')
   elif role in ('public_request','public_response') and (p.parent!=task/'episode' or not re.fullmatch(role.removeprefix('public_')+r'_(?:[0-9]|[12][0-9]|3[01])\.json',p.name)):raise ProjectionError('TRACE_LAYOUT')
   elif role not in set(exact)|{'public_input','public_request','public_response'}:raise ProjectionError('UNKNOWN_ROLE')
  if any(w in str(p).lower() for w in DENY) or '..' in p.parts:raise ProjectionError('PATH_DENIED')
  fd=os.open('/',os.O_RDONLY|os.O_DIRECTORY)
  try:
   for i,s in enumerate(p.parts[1:]):
    ch=os.open(s,os.O_RDONLY|os.O_NOFOLLOW|(os.O_DIRECTORY if i<len(p.parts)-2 else 0),dir_fd=fd);os.close(fd);fd=ch
   st=os.fstat(fd)
   if not stat.S_ISREG(st.st_mode) or st.st_nlink!=1 or st.st_size>limit:raise ProjectionError('FILE_BOUNDARY')
   chunks=[];n=0
   while True:
    b=os.read(fd,65536)
    if not b:break
    n+=len(b)
    if n>limit:raise ProjectionError('SIZE')
    chunks.append(b)
   after=os.fstat(fd)
   if (st.st_size,st.st_mtime_ns,st.st_ino)!=(after.st_size,after.st_mtime_ns,after.st_ino):raise ProjectionError('RACE')
   raw=b''.join(chunks);value,dropped=parser(raw)
   if role=='public_input_mount_identity':self.input_sources[tid]=Path(value['source'])/'input.xlsx'
   event={'path':str(p),'role':role,'task_id':tid,'raw_file_sha256':digest(raw),'projected_sha256':digest(canonical(value)),'dropped_non_allowlist_count':dropped,'allowed':True}
   self.events.append(event);self.paths[str(p)]={'role':role,'task_id':tid,'sha256':digest(raw),'size':n}
   return value,event
  except Exception as e:
   self.events.append({'path':str(p),'role':role,'task_id':tid,'allowed':False,'reason':type(e).__name__});raise ProjectionError('BOUNDARY_REJECTED') from None
  finally:os.close(fd)
 def flush(self):
  save('Corpus_Read_Audit.json',{'events':self.events,'model_api':0,'teacher':0,'official_scoring':0,'future_content_reads':0});save('Bound_Public_Path_Registry.json',self.paths)
def allow_json(keys):
 def parse(raw):
  obj=decode(raw)
  if not isinstance(obj,dict):raise ProjectionError('SCHEMA')
  out={k:obj[k] for k in keys if k in obj and isinstance(obj[k],(str,int,float,bool,type(None)))}
  return out,len(set(obj)-set(out))
 return parse
def workbook(raw,dest):
 with zipfile.ZipFile(io.BytesIO(raw)) as z:
  info=z.infolist()
  if len(info)>10000 or sum(i.file_size for i in info)>128*1024*1024 or any(i.filename.startswith('/') or '..' in Path(i.filename).parts for i in info):raise ProjectionError('ZIP_BOUNDARY')
  if 'xl/workbook.xml' not in z.namelist():raise ProjectionError('NOT_XLSX')
 # Never return cell values. Actual openpyxl usability is checked in a container later.
 dest.parent.mkdir(parents=True,exist_ok=True)
 if dest.exists() and dest.read_bytes()!=raw:raise ProjectionError('IMMUTABLE_COPY_CONFLICT')
 if not dest.exists():dest.write_bytes(raw);dest.chmod(0o444)
 return {'sha256':digest(raw),'bytes':len(raw),'ooxml':True,'copy':str(dest.relative_to(OUT))},0

def main():
 b=Boundary();ident=json.loads((OUT/'Dataset_Identity_Audit.json').read_text())['partitions']['Learn96'];ids={r['task_id'] for r in ident};root=ROOT/'runs/spreadsheet_learn96_v22_20261202'
 def labels(raw):
  out={};drop=0
  for line in raw.decode().splitlines():
   matches=[t for t in ids if re.search(r'(?<![\w])'+re.escape(t)+r'(?![\w])',line)];state=re.findall(r'\b(PASS|FAIL_NO_FINISH|FAIL)\b',line)
   if len(matches)==len(state)==1:
    if matches[0] in out and out[matches[0]]!=state[0]:raise ProjectionError('LABEL_CONFLICT')
    out[matches[0]]=state[0]
   else:drop+=1
  return out,drop
 labs,_=b.consume(root/'Learn96_Result.md','public_labels',None,labels)
 schema={'version':'v12-layout-1','source':'spreadsheet_domain_v22.PreservingEpisode.preserve/run_episode and spreadsheet_domain.DockerEpisode.artifact/__enter__','task_root':'learn_result/{verified_learn_id}','request':'episode/request_{integer}.json','response':'episode/response_{integer}.json','terminal_receipt':'episode/Locked.json','terminal_export':'container/output.xlsx','archive':'container/workspace.final.tar','mount_receipt':'container/Container.json','terminal_binding':'Locked.status == LOCKED_UNSCORED and Locked.output_sha256 == actual candidate SHA','nofinish':'saved candidate diagnostic only; never formal FAIL pool','public_meta':'positive instruction and common output contract only'}
 save('Learn96_Public_Layout_Schema.json',schema)
 records=[];projections=[]
 for row in sorted(ident,key=lambda r:r['task_id']):
  tid=row['task_id'];base=root/'learn_result'/tid;dest=OUT/'bound_corpus'/tid;r={**row,'official_outcome':labs.get(tid,'UNVERIFIED'),'guard_eligible':False,'issues':[]}
  try:
   locked,ev=b.consume(base/'episode/Locked.json','terminal_receipt',tid,allow_json(('status','output_sha256','output_path','reason','requests','input_tokens','output_tokens')));r['terminal_receipt_sha']=ev['raw_file_sha256'];r['execution_status']=locked.get('status')
   if locked.get('status')=='LOCKED_UNSCORED' and re.fullmatch('[0-9a-f]{64}',locked.get('output_sha256','')):
    def final(raw):
     if digest(raw)!=locked['output_sha256']:raise ProjectionError('TERMINAL_SHA_MISMATCH')
     return workbook(raw,dest/'output.xlsx')
    r['candidate'],_=b.consume(base/'container/output.xlsx','terminal_artifact',tid,final);r['terminal_bound']=True
   else:r['terminal_bound']=False
  except Exception:r['issues'].append('TERMINAL_UNAVAILABLE_OR_UNBOUND')
  # Exact /input mount established by public container writer; discard env/config.
  def mount(raw):
   o=decode(raw);matches=[x for x in o.get('mounts',[]) if isinstance(x,dict) and x.get('Destination')=='/input' and x.get('RW') is False and isinstance(x.get('Source'),str)]
   if len(matches)!=1:raise ProjectionError('INPUT_MOUNT_BINDING')
   return {'source':matches[0]['Source']},len(o)-1
  try:
   mounted,_=b.consume(base/'container/Container.json','public_input_mount_identity',tid,mount)
   r['input'],_=b.consume(Path(mounted['source'])/'input.xlsx','public_input',tid,lambda raw:workbook(raw,dest/'input.xlsx'))
  except Exception:r['issues'].append('ORIGINAL_INPUT_PATH_UNAVAILABLE')
  # No arbitrary tar extraction: only one exact regular output member for diagnostic no-finish cases.
  if r['official_outcome']=='FAIL_NO_FINISH':
   def archive(raw):
    with tarfile.open(fileobj=io.BytesIO(raw)) as t:
     members=t.getmembers()
     if len(members)>10000 or sum(m.size for m in members)>128*1024*1024:raise ProjectionError('TAR_LIMIT')
     norm={}
     for m in members:
      p=Path(m.name)
      if p.is_absolute() or '..' in p.parts or m.issym() or m.islnk() or m.isdev():raise ProjectionError('TAR_UNSAFE')
      k=p.as_posix()
      if k in norm:raise ProjectionError('TAR_COLLISION')
      norm[k]=m
     member=norm.get('output.xlsx')
     if member is None or not member.isfile():return {'saved_candidate':None},len(members)
     data=t.extractfile(member).read(32*1024*1024+1)
     if len(data)>32*1024*1024:raise ProjectionError('MEMBER_SIZE')
     val,_=workbook(data,dest/'diagnostic_output.xlsx')
     return {'saved_candidate':val,'member_name':member.name,'member_sha256':digest(data)},len(members)-1
   try:r['preserved'],_=b.consume(base/'container/workspace.final.tar','diagnostic_archive',tid,archive,128*1024*1024)
   except Exception:r['issues'].append('PRESERVED_CANDIDATE_UNAVAILABLE')
  # Request zero holds original public task. Later workspace summaries never promoted as instruction.
  try:
   def request(raw):
    val=project(raw);return val['projection'],val['dropped_non_allowlist_count']
   public,ev=b.consume(base/'episode/request_0.json','public_task_request',tid,request)
   r['public_instruction_sha']=ev['projected_sha256'];projections.append({'task_id':tid,'source_group_id':row['source_group_id'],'public':public,'source':ev})
  except Exception:r['issues'].append('PUBLIC_TASK_PROJECTION_UNAVAILABLE')
  r['guard_eligible']=bool(r.get('terminal_bound') and r.get('input') and r['official_outcome'] in ('PASS','FAIL'))
  records.append(r);b.flush()
 counts={s:sum(r['official_outcome']==s for r in records) for s in ('PASS','FAIL','FAIL_NO_FINISH','UNVERIFIED')}
 counts.update(N_pass_artifact=sum(r.get('terminal_bound',False) and r['official_outcome']=='PASS' for r in records),N_fail_artifact=sum(r.get('terminal_bound',False) and r['official_outcome']=='FAIL' for r in records),N_fail_no_finish_saved=sum(bool(r.get('preserved',{}).get('saved_candidate')) for r in records),N_input_available=sum('input'in r for r in records),N_guard_eligible=sum(r['guard_eligible'] for r in records))
 save('Learn96_Public_Corpus_Manifest.json',{'status':'BOUND_PENDING_CONTAINER_READABILITY','records':records,'counts':counts,'historical_policy':'HISTORICAL_OFF_POLICY_CORPUS'})
 save('Projected_Public_Tasks.json',projections);b.flush();print(json.dumps({'counts':counts,'evidence':str(OUT/'Learn96_Public_Corpus_Manifest.json')}))
if __name__=='__main__':main()
