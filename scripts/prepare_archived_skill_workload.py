"""Zero-model metadata indexing under a pre-frozen source/query/selection plan.

No solver, model client, Worker, scorer or candidate imports. The index command
never prints new problem/solution text. Only the explicit read command exposes
frozen review records, with a write-ahead curator-access log and a 120-item cap.
"""
import argparse
import collections
import datetime as dt
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import sys
import unicodedata

REPO=Path(__file__).resolve().parents[1]
RUN=REPO/'runs/archived_skill_workload_value_20261129'
VERSION='archived-workload-zero-api-index-v1'
SOURCE_ID=re.compile(r'(?:hard140-)?((?:math-train-[a-z_]+-\d+|omni-row-\d+))(?:-(?:FC|F|T))?')
TEXT_KEYS={'problem','question','problem_text','task_prompt','public_problem'}
ID_KEYS={'task_id','problem_id','original_problem_id','source_original_id'}
NORMALIZATION={'version':'nfkc-tex-whitespace-lower-v1','steps':['Unicode NFKC','lowercase','replace \\dfrac and \\tfrac with \\frac','collapse whitespace to one space and strip'], 'text_hash':'SHA256(normalized_text UTF-8)','legacy_hash_also_retained':'SHA256(canonical JSON string of normalized_text)','near_duplicate':'replace decimal/integer digit strings by N; tokenize [a-z]+|N|[^\\w\\s]; unique token5grams; Jaccard>=0.88; flag only'}


def read_json(path):return json.loads(Path(path).read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def digest(text):return hashlib.sha256(text.encode('utf-8')).hexdigest()
def canonical(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'))
def fingerprint(value):return digest(canonical(value))
def now():return dt.datetime.now(dt.timezone.utc).isoformat()
def normalized(text):
 text=unicodedata.normalize('NFKC',text).lower().replace('\\dfrac','\\frac').replace('\\tfrac','\\frac')
 return re.sub(r'\s+',' ',text).strip()
def masked(text):return re.sub(r'\d+(?:\.\d+)?','N',normalized(text))
def token_grams(text):
 words=re.findall(r'[a-z]+|N|[^\w\s]',masked(text))
 return {tuple(words[i:i+5]) for i in range(max(0,len(words)-4))}
def canonical_id(value):
 m=SOURCE_ID.fullmatch(value)
 return m.group(1) if m else value

def immutable(path,value):
 path=Path(path);raw=json.dumps(value,ensure_ascii=False,indent=2)+'\n';path.parent.mkdir(parents=True,exist_ok=True)
 if path.exists():
  if path.read_text()!=raw:raise ValueError('IMMUTABLE_INDEX_CONFLICT:'+str(path))
 else:
  with path.open('x') as f:f.write(raw);f.flush();os.fsync(f.fileno())

def verify_rules():
 rules=read_json(RUN/'Search_Rules.json');selection=read_json(RUN/'Selection_Freeze.json')
 if sha(RUN/'Selection_Freeze.json')!=rules['selection_freeze_sha256']:raise ValueError('SELECTION_FREEZE_DRIFT')
 for f,h in selection['files'].items():
  if sha(RUN/f)!=h:raise ValueError('SELECTION_FILE_DRIFT:'+f)
 assert rules['full_review_cap_total']==120 and rules['full_review_allocations']=={'polynomial_queue':100,'ordinary_queue':20}
 assert rules['seed']=='archived-E-signed-integral-polynomial-20261129-v1'
 assert rules['sort']=='tier then SHA256(seed + "|" + stable task id); ordinary SHA256 same seed/id'
 return rules


def exposure_union():
 rules=verify_rules();ids=collections.defaultdict(set);hashes=collections.defaultdict(set);textrefs=collections.defaultdict(set);receipts=[]
 def add_id(tid,ref):
  if isinstance(tid,str):
   if tid.startswith('hash:'):hashes[tid[5:]].add(ref)
   else:ids[canonical_id(tid)].add(ref)
 def add_text(text,ref):
  if not isinstance(text,str) or len(text)<10:return
  norm=normalized(text);textrefs[norm].add(ref)
  for h in (digest(text),fingerprint(text),digest(norm),fingerprint(norm)):hashes[h].add(ref)
 def walk(value,ref):
  if isinstance(value,list):
   for x in value:walk(x,ref)
  elif isinstance(value,str):
   if SOURCE_ID.fullmatch(value):add_id(value,ref)
  elif isinstance(value,dict):
   for k,v in value.items():
    if SOURCE_ID.fullmatch(str(k)):add_id(k,ref)
    if k in ID_KEYS:add_id(v,ref)
    elif k in TEXT_KEYS:add_text(v,ref)
    elif k in {'problem_sha256','problem_text_hash','normalized_problem_hash'} and isinstance(v,str):hashes[v].add(ref)
    elif isinstance(v,(list,dict)):walk(v,ref)
    elif k=='content' and isinstance(v,str):
     try:walk(json.loads(v),ref)
     except (ValueError,TypeError):pass
 def consume(rel,role,mode='json'):
  p=REPO/rel
  if not p.exists():raise FileNotFoundError('REQUIRED_EXPOSURE_SOURCE:'+str(p))
  ref=str(p.relative_to(REPO));d=read_json(p)
  receipts.append(dict(path=str(p),sha256=sha(p),role=role))
  if mode=='ids':
   for tid in d:add_id(tid,ref)
  elif mode=='texts':
   for text in d:add_text(text,ref)
  else:walk(d,ref)
  return d
 base=rules['exposure']
 classified=consume(base['base'],'CLASSIFIED_IDENTITY_REFERENCE_INDEX')
 # Classification records alone contain queue-only and ambiguous IDs. Restore
 # only explicitly excluded records; consume above did not add records' task_ids
 # selectively, so rebuild IDs from authoritative confirmed list below.
 ids.clear()
 for row in classified:
  if row.get('exclude'):
   for ref in row.get('references',[]) or [base['base']]:add_id(row['task_id'],ref)
 consume(base['confirmed_ids'],'CONFIRMED_IDS','ids')
 consume(base['confirmed_texts'],'CONFIRMED_NORMALIZED_TEXTS','texts')
 supplements=[
 ('runs/natural_training_demand_transfer_20261125/postrun/Future_Exposure_Record.json','OLD80_EXPOSED_IDENTITIES'),
 ('runs/natural_training_demand_transfer_20261125/Future_Metadata.json','OLD80_EXPOSED_TEXT_HASH_FAMILY'),
 ('runs/demand_aligned_reuse_diagnostic_20261126/Development_Exposure_Record.json','OLD144_REVIEWED_IDENTITIES'),
 ('runs/demand_aligned_reuse_diagnostic_20261126/selection/Public_Review_Records.json','OLD144_REVIEWED_TEXTS'),
 ('runs/board_counting_failure_transfer_20261126/Train_Public_Tasks.json','BOARD12_EXPOSED_TRAIN'),
 ('runs/board_counting_failure_transfer_20261126/Future_Task_Manifest.json','BOARD24_RESERVED_EXCLUDED_NOT_CLAIMED_EXECUTED'),
 ('runs/nonattacking_natural_transfer_v1_20261127/Reviewed_Public_Tasks.json','LATER112_REVIEWED_NATURAL_RECORDS'),
 ('runs/nonattacking_natural_transfer_v1_20261127/Exposure_Large_Reserved_Reconciliation.json','RESERVED_IDENTITIES_RECONCILED'),
 ('runs/fixed_skill_value_20261127/Public_Tasks.json','ACTUAL_OLD12_FIXED_PANEL_IDENTITY'),
 ('runs/fixed_skill_value_20261127/Task_Manifest.json','ACTUAL_OLD12_FIXED_PANEL_FAMILIES'),
 ('runs/shared_workflow_skill_value_20261129/development/Public_Tasks.json','SAME12_SHARED_DEVELOPMENT'),
 ('runs/shared_workflow_skill_value_20261129/evaluation/Public_Tasks.json','LATEST24_EXPOSED_CONTROLLED_TASKS'),
 ('runs/shared_workflow_skill_value_20261129/evaluation/Task_Manifest.json','LATEST24_EXPOSED_CONTROLLED_FAMILIES'),
 ('runs/natural_failure_acquisition_and_transfer_v1/Train_Public_Tasks.json','ORIGINAL200_EXPOSED_TRAIN'),
 ]
 for rel,role in supplements:consume(rel,role)
 selected=read_json(RUN/'Selected_Artifacts.json')
 for artifact in selected['selected']:
  add_id(artifact['artifact_id'],'Selected_Artifacts.json')
  for key,ref in artifact['references'].items():
   p=REPO/ref['path'];assert sha(p)==ref['sha256']
   if key in {'analysis_input.json','code_input.json','analysis.json','spec.json','result.json'}:consume(ref['path'],'SELECTED_ARTIFACT_'+key)
 consume(str((RUN/'Missing_Checks_Freeze.json').relative_to(REPO)),'PREDECLARED_SOURCE_DERIVED_CHECKS')
 ambiguous=[dict(task_id=canonical_id(r['task_id']),classes=r['classes'],references=r['references']) for r in classified if not r.get('exclude')]
 record=dict(version=VERSION,normalization=NORMALIZATION,search_rules_sha256=sha(RUN/'Search_Rules.json'),selection_freeze_sha256=sha(RUN/'Selection_Freeze.json'),
  confirmed_ids=sorted(ids),confirmed_id_references={k:sorted(v) for k,v in sorted(ids.items())},
  normalized_text_hashes=sorted(digest(t) for t in textrefs),
  normalized_text_hash_references={digest(t):sorted(v) for t,v in textrefs.items()},
  exact_and_legacy_text_hashes=sorted(hashes),exact_and_legacy_text_hash_references={k:sorted(v) for k,v in sorted(hashes.items())},
  source_references=receipts,ambiguous_records=ambiguous,
  ambiguous_original_paths=[str(REPO/base['base']),str(REPO/'runs/nonattacking_natural_transfer_v1_20261127/private/Ambiguous_Exposure_Ids.json')],
  prior_name_reconciliation='User old frozen_artifact_value_20261128 located as actual fixed_skill_value_20261127 original12; shared development repeats same12. Both actual identities retained.',
  new_evaluation_statements_viewed=0,automatic_index_membership_is_not_curator_review=True,
  no_new_model_or_worker=True)
 return record,textrefs


def scan_sources(rules):
 """Read original fields mechanically. No statement or reference is printed."""
 sys.path.insert(0,str(REPO/'runs/taco_function_acquisition_20261120/preparation/python_deps'))
 import pyarrow.parquet as pq
 for source in rules['sources']:
  p=Path(source['path'])
  if sha(p)!=source['sha256']:raise ValueError('PINNED_POOL_DRIFT:'+str(p))
  rows=pq.read_table(p).to_pylist() if p.suffix=='.parquet' else [json.loads(line) for line in p.read_text().splitlines() if line.strip()]
  if len(rows)!=source['record_count']:raise ValueError('POOL_RECORD_COUNT_DRIFT')
  for i,row in enumerate(rows):
   tid=f'math-train-{p.stem}-{i}' if p.suffix=='.parquet' else f'omni-row-{i}'
   problem=row.get('problem')
   if not isinstance(problem,str):raise ValueError('MISSING_ORIGINAL_PROBLEM:'+tid)
   yield source,i,tid,row,problem


class NearIndex:
 def __init__(self,textrefs):
  self.grams=[];self.refs=[];self.inverse=collections.defaultdict(set)
  for text,refs in sorted(textrefs.items()):
   grams=token_grams(text);i=len(self.grams);self.grams.append(grams);self.refs.append(dict(normalized_text_sha256=digest(text),references=sorted(refs)))
   for gram in grams:self.inverse[gram].add(i)
 def match(self,text):
  grams=token_grams(text)
  if not grams:return []
  counts=collections.Counter(i for g in grams for i in self.inverse.get(g,()))
  found=[]
  for i,n in counts.items():
   similarity=n/(len(grams)+len(self.grams[i])-n)
   if similarity>=.88:found.append(dict(self.refs[i],similarity=similarity))
  return sorted(found,key=lambda x:(-x['similarity'],x['normalized_text_sha256']))


def index():
 rules=verify_rules();out=RUN/'Index_Freeze.json'
 if out.exists():
  frozen=read_json(out)
  if frozen['search_rules_sha256']!=sha(RUN/'Search_Rules.json') or frozen['script_sha256']!=sha(__file__):raise ValueError('FROZEN_INDEX_IMPLEMENTATION_DRIFT')
  for f,h in frozen['files'].items():
   if sha(RUN/f)!=h:raise ValueError('FROZEN_INDEX_FILE_DRIFT')
  return read_json(RUN/'Index_Summary.json')
 union,textrefs=exposure_union();known_ids=set(union['confirmed_ids']);known_hashes=set(union['exact_and_legacy_text_hashes'])
 queries={k:re.compile(rules['query'][k],re.I) for k in ('polynomial','integer','coefficient')}
 excluded=[];eligible=[];scanned=0
 for source,i,tid,row,problem in scan_sources(rules):
  scanned+=1;norm=normalized(problem);kind='polynomial_queue' if queries['polynomial'].search(problem) else 'ordinary_queue'
  tier=(0 if queries['integer'].search(problem) and queries['coefficient'].search(problem) else 1 if queries['integer'].search(problem) else 2) if kind=='polynomial_queue' else 3
  meta=dict(task_id=tid,queue=kind,tier=tier,order_key=digest(rules['seed']+'|'+tid),problem_sha256=digest(problem),normalized_problem_sha256=digest(norm),
   canonical_problem_sha256=fingerprint(problem),dataset=source['dataset'],revision=source['revision'],source_path=source['path'],source_sha256=source['sha256'],row_index=i,
   dataset_metadata={k:row[k] for k in ('id','source','url','level','type','domain','difficulty','contest','year') if k in row},natural_original_record=True,
   original_contest_lineage='NOT_YET_AUDITED',curator_viewed=False,review_status='NOT_REVIEWED')
  hits=sorted({h for h in (digest(problem),fingerprint(problem),digest(norm),fingerprint(norm)) if h in known_hashes})
  reason='CONFIRMED_EXPOSED_OR_RESERVED_ID' if canonical_id(tid) in known_ids else 'CONFIRMED_EXPOSED_EXACT_TEXT' if hits else None
  if reason:excluded.append(dict(task_id=tid,reason=reason,hash_matches=hits,problem_sha256=meta['problem_sha256']));continue
  eligible.append(dict(meta,problem=problem,original_solution=row.get('solution'),original_answer=row.get('answer')))
 # The frozen tier/SHA order defines the first retained exact duplicate.
 eligible.sort(key=lambda x:(x['tier'],x['order_key'],x['task_id']))
 unique=[];seen={}
 for row in eligible:
  key=row['normalized_problem_sha256']
  if key in seen:excluded.append(dict(task_id=row['task_id'],reason='EXACT_POOL_DUPLICATE',retained_task_id=seen[key],normalized_problem_sha256=key));continue
  seen[key]=row['task_id'];unique.append(row)
 queues={q:[r for r in unique if r['queue']==q] for q in rules['full_review_allocations']}
 chosen=[]
 for q,cap in rules['full_review_allocations'].items():
  part=queues[q][:cap]
  for rank,row in enumerate(part,1):chosen.append(dict(row,queue_rank=rank,review_sequence=len(chosen)+1))
 assert len(chosen)<=120 and len({r['task_id'] for r in chosen})==len(chosen)
 near=NearIndex(textrefs);ambiguous=collections.defaultdict(list)
 for row in union['ambiguous_records']:ambiguous[row['task_id']].append(row)
 for row in chosen:
  row['ambiguous_identity_references']=ambiguous.get(canonical_id(row['task_id']),[])
  row['near_prior_exposure_flags']=near.match(row['problem'])
  row['near_flag_is_automatic_rejection']=False
  row['text_family_proxy']='numeric-mask-sha256:'+digest(masked(row['problem']))
  row['text_family_proxy_is_original_lineage']=False
 metadata=[{k:v for k,v in row.items() if k not in ('problem','original_solution','original_answer')} for row in chosen]
 summary=dict(version=VERSION,search_rules_sha256=sha(RUN/'Search_Rules.json'),selection_freeze_sha256=sha(RUN/'Selection_Freeze.json'),
  scanned_source_records=scanned,excluded_counts=dict(collections.Counter(r['reason'] for r in excluded)),
  eligible_unique_queue_sizes={k:len(v) for k,v in queues.items()},selected_queue_sizes={k:sum(r['queue']==k for r in chosen) for k in queues},
  selected_polynomial_tiers=dict(collections.Counter(str(r['tier']) for r in chosen if r['queue']=='polynomial_queue')),review_candidates=len(chosen),
  full_texts_viewed_by_curator=0,full_text_cap=120,automatic_lexical_index_not_full_review=True,
  confirmed_ids=len(known_ids),confirmed_normalized_texts=len(textrefs),ambiguous_selected=sum(bool(r['ambiguous_identity_references']) for r in chosen),
  near_flagged_selected=sum(bool(r['near_prior_exposure_flags']) for r in chosen),new_model_requests=0,new_worker_calls=0,new_scores=0)
 immutable(RUN/'private/Exposure_Union.json',union)
 immutable(RUN/'private/Index_Exclusions.json',excluded)
 immutable(RUN/'private/Review_Items.json',chosen)
 immutable(RUN/'Review_Queue_Metadata.json',metadata)
 immutable(RUN/'Index_Summary.json',summary)
 files=['private/Exposure_Union.json','private/Index_Exclusions.json','private/Review_Items.json','Review_Queue_Metadata.json','Index_Summary.json']
 immutable(out,dict(version=VERSION,search_rules_sha256=sha(RUN/'Search_Rules.json'),selection_freeze_sha256=sha(RUN/'Selection_Freeze.json'),script_sha256=sha(__file__),files={f:sha(RUN/f) for f in files},curator_full_texts_viewed_before_index=0))
 return summary


def read_items(start,count,reviewer,reference=False):
 index() # Pure immutable identity verification when existing; never model/Worker.
 if not isinstance(reviewer,str) or not reviewer.strip():raise ValueError('NAMED_CURATOR_REQUIRED')
 items=read_json(RUN/'private/Review_Items.json')
 if start<1 or count<1 or start+count-1>len(items):raise ValueError('READ_RANGE_OUTSIDE_FROZEN_QUEUE')
 chosen=items[start-1:start-1+count];journal=RUN/'private/Full_Review_Access.jsonl'
 journal.parent.mkdir(parents=True,exist_ok=True)
 with journal.open('a+') as f:
  fcntl.flock(f,fcntl.LOCK_EX);f.seek(0);raw=f.read()
  if raw and not raw.endswith('\n'):raise ValueError('PARTIAL_CURATOR_ACCESS_JOURNAL')
  previous=[json.loads(line) for line in raw.splitlines() if line.strip()]
  seen={r['task_id'] for r in previous}
  if len(seen|{r['task_id'] for r in chosen})>120:raise ValueError('FULL_REVIEW_CAP_EXCEEDED')
  for row in chosen:
   event=dict(at_utc=now(),reviewer=reviewer,task_id=row['task_id'],review_sequence=row['review_sequence'],problem_sha256=row['problem_sha256'],
    source='FROZEN_PRIVATE_REVIEW_QUEUE',access_purpose='HOST_CURATOR_REVIEW_NOT_ACTOR_OR_TEACHER',curator_viewed=True,
    first_full_access=row['task_id'] not in seen,index_freeze_sha256=sha(RUN/'Index_Freeze.json'))
   f.write(canonical(event)+'\n');seen.add(row['task_id'])
  f.flush();os.fsync(f.fileno())
 for row in chosen:
  projection={k:v for k,v in row.items() if reference or k not in ('original_solution','original_answer')}
  print(json.dumps(projection,ensure_ascii=False),flush=True)


if __name__=='__main__':
 parser=argparse.ArgumentParser();sub=parser.add_subparsers(dest='phase',required=True)
 sub.add_parser('index');r=sub.add_parser('read');r.add_argument('--start',type=int,required=True);r.add_argument('--count',type=int,required=True);r.add_argument('--reviewer',required=True);r.add_argument('--reference',action='store_true')
 args=parser.parse_args()
 if args.phase=='index':print(json.dumps(index(),ensure_ascii=False,indent=2))
 else:read_items(args.start,args.count,args.reviewer,args.reference)
