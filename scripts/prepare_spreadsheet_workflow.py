#!/usr/bin/env python3
"""WF-SB-1.1 private data preparation. No model client or network execution.
Only counts, digests and opaque groups leave the private preparation process.
"""
import argparse, collections, difflib, hashlib, json, os, random, re, shutil, tarfile
from pathlib import Path
import openpyxl
ROOT=Path(__file__).resolve().parents[1]
RUN=ROOT/'runs/spreadsheet_workflow_w0_20261201'
ARCHIVE_SHA='10ef893dd29cb13ab97143ea787e68cdc9574a13873ab9a54e50b31dc03fc949'
SEED=20261201
EXPOSED={'13-1','17-35','22-47'}
def sha(x): return hashlib.sha256(x).hexdigest()
def dump(p,x):
 p.parent.mkdir(parents=True,exist_ok=True); p.write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n')
def norm(s): return re.sub(r'\s+',' ',s.casefold()).strip()
def prepare():
 if (RUN/'splits.json').exists(): raise RuntimeError('FROZEN_SPLIT_EXISTS: verify instead of regenerate')
 arc=RUN/'upstream/spreadsheetbench_verified_400.tar.gz'
 assert sha(arc.read_bytes())==ARCHIVE_SHA
 private=RUN/'.private';private.mkdir(mode=0o700,exist_ok=True);private.chmod(0o700)
 with tarfile.open(arc) as t:
  for m in t.getmembers():
   if m.issym() or m.islnk() or not (private/m.name).resolve().is_relative_to(private.resolve()): raise ValueError('UNSAFE_ARCHIVE')
  t.extractall(private)
 base=private/'spreadsheetbench_verified_400'; meta=base/'dataset.json';rows=json.loads(meta.read_text());seen=set();good=[];excluded=[];signatures={}
 for r in rows:
  ident=str(r['id']); assert ident not in seen;seen.add(ident)
  folder=base/'spreadsheet'/ident
  ip=list(folder.glob('*init*.xlsx'));gp=list(folder.glob('*golden*.xlsx'))
  reason=r.get('exclude')
  if len(ip)!=1 or len(gp)!=1: reason=reason or 'FILE_MAPPING_CONFLICT'
  if reason:
   excluded.append({'id':ident,'reason':reason});continue
  try:
   wb=openpyxl.load_workbook(ip[0],data_only=False)
   golden=openpyxl.load_workbook(gp[0],data_only=True)
   # Validate official scoring addresses without disclosing their values.
   for area in r['answer_position'].split(','):
    if '!' in area: sheet,cells=area.split('!');sheet=sheet.strip("'")
    else: sheet,cells=golden.sheetnames[0],area
    _=golden[sheet][cells.strip("'")]
   structure=[(w.title,w.max_row,w.max_column,sorted(map(str,w.merged_cells.ranges))) for w in wb]
   data=[(w.title,c.coordinate,str(c.value)) for w in wb for row in w for c in row if c.value is not None]
   signatures[ident]={'structure':sha(json.dumps(structure).encode()),'data':sha(json.dumps(data).encode())}
   wb.close();golden.close()
  except Exception as e:
   excluded.append({'id':ident,'reason':'WORKBOOK_OR_TARGET_INVALID','exception_type':type(e).__name__});continue
  good.append(dict(r,id=ident,input_path=str(ip[0]),golden_path=str(gp[0]),input_sha256=sha(ip[0].read_bytes()),golden_sha256=sha(gp[0].read_bytes()),instruction_sha256=sha(r['instruction'].encode()),dataset_sha256=sha(meta.read_bytes()),source_lineage='unknown'))
 parent={r['id']:r['id'] for r in good};edges=[]
 def find(x):
  while parent[x]!=x: x=parent[x]
  return x
 def union(a,b,reason):
  x,y=find(a),find(b)
  if x!=y:parent[y]=x
  edges.append({'a':a,'b':b,'reason':reason})
 texts={r['id']:norm(r['instruction']) for r in good}
 for i,a in enumerate(good):
  for b in good[:i]:
   x,y=a['id'],b['id'];s,t=signatures[x],signatures[y]
   if a['input_sha256']==b['input_sha256'] or s['data']==t['data']:union(x,y,'same_input_or_nonempty_cells')
   elif texts[x]==texts[y]:union(x,y,'exact_normalized_instruction')
   elif s['structure']==t['structure'] and difflib.SequenceMatcher(None,texts[x],texts[y],autojunk=False).ratio()>=.90:union(x,y,'near_instruction_090_and_same_structure')
 groups=collections.defaultdict(list)
 for r in good:groups[find(r['id'])].append(r)
 targets={'Learn':120,'Gate':38,'Dev':40,'Future':200};counts=collections.Counter();classes={k:collections.Counter() for k in targets};pop=collections.Counter(r['instruction_type'] for r in good)
 rng=random.Random(SEED);ordered=list(groups.values());rng.shuffle(ordered);ordered.sort(key=lambda g:(not any(r['id'] in EXPOSED for r in g),-len(g)))
 for g in ordered:
  gid='g_'+sha('\n'.join(sorted(r['id'] for r in g)).encode())[:20]
  eligible=['Learn','Dev'] if any(r['id'] in EXPOSED for r in g) else list(targets)
  # Assign complete groups with native-class deficit; no score or mechanism input.
  def loss(k):
   trial=counts.copy();trial[k]+=len(g)
   size=sum(((trial[z]-targets[z])/targets[z])**2 for z in targets)
   balance=sum(((classes[k][c]+sum(r['instruction_type']==c for r in g)-targets[k]*pop[c]/len(good))/targets[k])**2 for c in pop)
   overflow=max(0,trial[k]-targets[k])*10
   return size+balance+overflow
  split=min(eligible,key=loss);counts[split]+=len(g);classes[split].update(r['instruction_type'] for r in g)
  for r in g:r.update(group_id=gid,split=split,exposure='researcher_previously_exposed' if any(x['id'] in EXPOSED for x in g) else 'not_known_exposed')
 # Data are physically separated; private targets never enter the Actor workspace.
 for r in good:
  dest=private/r['split']/r['id'];dest.mkdir(parents=True)
  for key in ('input_path','golden_path'):
   src=Path(r[key]);out=dest/src.name;shutil.move(src,out);r[key]=str(out)
 dump(private/'dataset_manifest.private.json',{'archive_sha256':ARCHIVE_SHA,'records':good,'excluded':excluded,'duplicate_edges':edges,'signatures':signatures})
 # Remaining extraction contains excluded material only; it stays private.
 dump(RUN/'splits.json',{'seed':SEED,'targets':targets,'actual':dict(counts),'native_classes':{k:dict(v) for k,v in classes.items()},'groups':[{'group_id':g[0]['group_id'],'split':g[0]['split'],'count':len(g)} for g in ordered], 'membership':[{'id':r['id'],'group_id':r['group_id'],'split':r['split']} for r in good], 'gate24':{'status':'DEFERRED_UNTIL_LEARN_MECHANISM_NOMINATION','rule':'one shared panel; relevance by public tasks and nominated duties, no B score/candidate result selection; distinct source groups preferred; never Future/Dev'}})
 learn=[r for r in good if r['split']=='Learn'];rng=random.Random(SEED+1);rng.shuffle(learn)
 pilot=[]
 for c in sorted(pop):
  n=round(24*sum(r['instruction_type']==c for r in learn)/len(learn))
  pilot.extend([r for r in learn if r['instruction_type']==c][:n])
 pilot=pilot[:24]
 for r in learn:
  if len(pilot)==24:break
  if r not in pilot:pilot.append(r)
 public=[]
 for r in pilot:
  dest=RUN/'pilot_public'/r['id'];dest.mkdir(parents=True)
  shutil.copyfile(r['input_path'],dest/'input.xlsx')
  public.append({k:r[k] for k in ('id','instruction','instruction_type','answer_position','group_id','input_sha256')})
 dump(RUN/'Pilot24.json',public)
 dump(RUN/'exposure_manifest.json',{'spreadsheetbench_prior_ids':sorted(EXPOSED),'related_groups_excluded_from_future':True,'skillsbench':{'registry_active_instructions':87,'excluded_instructions':14,'verifiers_read':['pddl-airport-planning','lean4-proof','paratransit-routing','pdf-excel-diff'],'reference_oracle_read':['paratransit-routing'],'skills_read':['pddl-airport-planning/pddl-skills','travel-planning/search-flights','pddl-tpp-planning/same_hash'],'oracle_solve_read':False,'no_experiment_started':True},'unknown_source_lineage':True,'pretraining_nonexposure_not_asserted':True})
 summary={'records':len(rows),'usable':len(good),'groups':len(groups),'excluded':excluded,'splits':dict(counts),'pilot':len(pilot),'future_content_disclosed':False,'model_requests':0,'rule_version':'group-split-v1','near_duplicate_rule':'normalized sequence ratio >=0.90 AND exact workbook structure; exact instructions or same workbook cell data also link; no mechanism grouping'}
 dump(RUN/'Data_Preparation_Summary.json',summary);print(json.dumps(summary))
if __name__=='__main__':prepare()
