"""Bounded provenance classification for the nonattacking transfer preparation.

Reads existing request/review/reservation evidence only. It does not read the new
candidate queue, call models, execute skills, or treat a data/index file as usage.
"""
import collections
import hashlib
import json
import re
import subprocess
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
RUN=REPO/'runs/nonattacking_natural_transfer_v1_20261127'
ID_RE=re.compile(r'(?:hard140-)?(?:math-train-[a-z_]+-\d+|omni-row-\d+)')
TEXT_KEYS={'problem','prompt','question','problem_text','task_prompt','public_problem'}
IDENTITY_KEYS={'task_id','problem_id','original_problem_id','source_original_id'}


def read(p):return json.loads(Path(p).read_text())
def sha(p):return hashlib.sha256(Path(p).read_bytes()).hexdigest()
def norm(s):
 import unicodedata
 s=unicodedata.normalize('NFKC',s).lower().replace('\\dfrac','\\frac').replace('\\tfrac','\\frac')
 return re.sub(r'\s+',' ',s).strip()
def save(p,x):
 p.parent.mkdir(parents=True,exist_ok=True)
 b=json.dumps(x,ensure_ascii=False,sort_keys=True,indent=2)+'\n'
 if p.exists() and p.read_text()!=b:raise ValueError('IMMUTABLE:'+str(p))
 if not p.exists():p.write_text(b)

def extract(value):
 ids=set();texts=set()
 def walk(x):
  if isinstance(x,list):
   for y in x:walk(y)
  elif isinstance(x,dict):
   for k,v in x.items():
    if ID_RE.fullmatch(k):ids.add(k)
    if k in IDENTITY_KEYS and isinstance(v,str):ids.add(v)
    elif k in TEXT_KEYS and isinstance(v,str) and 10<=len(v)<=24000:texts.add(norm(v))
    elif k=='content' and isinstance(v,str):
     try:walk(json.loads(v))
     except (ValueError,TypeError):pass
    elif isinstance(v,(dict,list)):walk(v)
    elif isinstance(v,str):
     # Identity strings embedded in actual request IDs and support lists.
     for tid in ID_RE.findall(v):ids.add(tid)
  elif isinstance(x,str):
   if ID_RE.fullmatch(x):ids.add(x)
 walk(value)
 return ids,texts

def build():
 if (RUN/'Exposure_Audit.json').exists():return read(RUN/'Exposure_Audit.json')['summary']
 rows={};texts=set();files=[];errors=[]
 def add_value(value,p,kind,exclude=True):
  ids,ts=extract(value)
  if exclude:texts.update(ts)
  for tid in ids:
   item=rows.setdefault(tid,dict(task_id=tid,classes=set(),references=set(),exclude=False))
   item['classes'].add(kind);item['references'].add(str(p.relative_to(REPO)) if REPO in p.parents else str(p));item['exclude']|=exclude
  return ids,ts
 def consume(p,kind,exclude=True,identities_only=False):
  try:
   if p.stat().st_size>25_000_000:raise ValueError('FILE_SIZE_LIMIT')
   if identities_only:
    raw=p.read_text()
    value=[v for _,v in re.findall(r'"(task_id|problem_id|original_problem_id|source_original_id)"\s*:\s*"([^"\\]*)"',raw)]
    ids,_=add_value(value,p,kind,exclude)
    for _,v in re.findall(r'"(problem_sha256|problem_text_hash|normalized_problem_hash)"\s*:\s*"([^"\\]*)"',raw):
     tid='hash:'+v;item=rows.setdefault(tid,dict(task_id=tid,classes=set(),references=set(),exclude=False));item['classes'].add(kind);item['references'].add(str(p));item['exclude']|=exclude
   else:
    raw=p.read_text();value=[json.loads(s) for s in raw.splitlines() if s.strip()] if p.suffix=='.jsonl' else json.loads(raw)
    ids,_=add_value(value,p,kind,exclude)
   files.append(dict(path=str(p),sha256=sha(p),classification=kind,exclude=exclude,identity_count=len(ids)))
  except (ValueError,UnicodeError,OSError) as e:errors.append(dict(path=str(p),error=str(e)))

 # Existing tracked inventory gives legacy external experiment paths. No source
 # dataset row is loaded by this script.
 paths=set()
 for f in [REPO/'runs/artifact_transfer_v2_20261121/data_inventory/Exposure_Inventory.json',REPO/'runs/natural_training_demand_transfer_20261125/Exposure_Inventory.json']:
  x=read(f);old=x.get('files',[]) if isinstance(x,dict) else x
  for q in old:
   p=Path(q['path']);paths.add(p if p.is_absolute() else REPO/p)
 for s in subprocess.check_output(['rg','--files','--hidden','--no-ignore','-g','*.json','-g','*.jsonl','runs','reports','experiments'],cwd=REPO,text=True).splitlines():paths.add(REPO/s)
 request_names={'request.json','requests.jsonl','requests.json','solve_requests.json','learning_requests.json','request_payload.json','request.private.json'}
 task_names={'tasks.json','tasks.jsonl','stream_tasks.json','pilot_tasks.json','development_tasks.json','observation_tasks.json','reserve_tasks.json','task_plan.json','public_tasks.json','public_task.json','task_public_frozen.json','task_public.json','task_manifest.json','future_task_manifest.json'}
 index_names={'lexical_index.json','source_candidate_index.json','public_candidates.json','review_candidates.json'}
 for p in sorted(paths):
  if not p.exists() or RUN in p.parents or any(s in p.parts for s in ('frozen_source','prior_source_snapshot','node_modules','__pycache__','.git')):continue
  low=p.name.lower();parts=[s.lower() for s in p.parts]
  # Only identities of sealed data; never use hidden text/answers for review.
  if 'sealed' in low and any(t in low for t in ('task','case','manifest')):consume(p,'RESERVED_IDENTITY',identities_only=True);continue
  if low in request_names and not any(t in str(p).lower() for t in ('mock','fixture','preparation','smoke','selftest','unit_test')):
   consume(p,'RECORDED_REQUEST_INPUT');continue
  # Explicit root run schedules/task lists are committed roles, not raw pools.
  at_root=p.parent.parent==REPO/'runs'
  if at_root and (low in task_names or low.endswith('_public_tasks.json')):
   consume(p,'FROZEN_TRAIN_DEVELOPMENT_OR_RESERVED_PANEL');continue
  if low in index_names:consume(p,'AUTOMATIC_INDEX_OR_QUEUE_NOT_PROOF_OF_REVIEW',False)

 # Explicit human-review ledgers. Candidate arrays supply texts ONLY for rows
 # that have actual review evidence; NOT_ASSESSED/NOT_REVIEWED are not excluded.
 review_specs=[
 ('artifact_transfer_v2_20261121/data_inventory/Semantic_Review.json','artifact_transfer_v2_20261121/data_inventory/Review_Candidates.json'),
 ('demand_aligned_reuse_diagnostic_20261126/selection/private/Demand_Reviews.json','demand_aligned_reuse_diagnostic_20261126/selection/Public_Review_Records.json'),
 ('natural_frozen_package_transfer_20261123/selection/private/Host_Panel_Review.json','natural_frozen_package_transfer_20261123/selection/Public_Candidates.json'),
 ('natural_training_demand_transfer_20261125/selection/private/Host_Reviews.json','natural_training_demand_transfer_20261125/selection/Public_Candidates.json'),
 ('board_counting_failure_transfer_20261126/selection/private/Host_Reviews.json','board_counting_failure_transfer_20261126/selection/Public_Candidates.json'),
 ('frozen_zero_free_transfer_20261125/selection/Host_Review.json','frozen_zero_free_transfer_20261125/selection/Public_Candidates.json'),
 ('frozen_absorption_transfer_20261125/selection/Host_Review.json','frozen_absorption_transfer_20261125/selection/Public_Candidates.json'),
 ]
 reviews=[]
 for rf,cf in review_specs:
  p=REPO/'runs'/rf;c=REPO/'runs'/cf
  if not p.exists():continue
  x=read(p);rr=x.get('rows',[]) if isinstance(x,dict) else x;cc={v['task_id']:v for v in read(c)}
  accepted=[v for v in rr if v.get('review_state') not in ('NOT_ASSESSED','NOT_REVIEWED') and not str(v.get('status','')).startswith('NOT_REVIEWED')]
  for row in accepted:
   add_value(row,p,'HUMAN_FULL_REVIEW')
   if row.get('task_id') in cc:add_value(cc[row['task_id']],p,'HUMAN_FULL_REVIEW')
  reviews.append(dict(path=str(p),sha256=sha(p),text_lookup=str(c),text_lookup_sha256=sha(c),reviewed=len(accepted),unreviewed=len(rr)-len(accepted)))
 # Inherited opaque union is an uncertainty flag, never an automatic exclusion.
 old=REPO/'runs/board_counting_failure_transfer_20261126/private/Exposure_Ids.json'
 for tid in read(old):
  item=rows.setdefault(tid,dict(task_id=tid,classes=set(),references=set(),exclude=False));item['classes'].add('INHERITED_UNCLASSIFIED_UNION');item['references'].add(str(old.relative_to(REPO)))
 excluded_ids=sorted(k for k,v in rows.items() if v['exclude'])
 result=[dict(v,classes=sorted(v['classes']),references=sorted(v['references'])) for k,v in sorted(rows.items())]
 summary=dict(total_identity_records=len(rows),excluded_identity_count=len(excluded_ids),excluded_normalized_texts=len(texts),ambiguous_only_ids=sum(not v['exclude'] and 'INHERITED_UNCLASSIFIED_UNION' in v['classes'] for v in rows.values()),automatic_queue_only_ids=sum(not v['exclude'] and 'AUTOMATIC_INDEX_OR_QUEUE_NOT_PROOF_OF_REVIEW' in v['classes'] for v in rows.values()),classified_files=len(files),manual_review_records=sum(v['reviewed'] for v in reviews),errors=len(errors),model_calls=0,worker_calls=0,new_candidate_content_read=False)
 save(RUN/'private/Exposure_Records.json',result)
 save(RUN/'private/Exposure_Ids.json',excluded_ids)
 save(RUN/'private/Exposure_Texts.json',sorted(texts))
 save(RUN/'private/Ambiguous_Exposure_Ids.json',[v['task_id'] for v in result if not v['exclude'] and 'INHERITED_UNCLASSIFIED_UNION' in v['classes']])
 save(RUN/'Exposure_Audit.json',dict(version='nonattacking-exposure-classification-v1',summary=summary,files=files,human_review_evidence=reviews,errors=errors,policy={
  'request_input':'Recorded request payload is input/preparation evidence; this classification does not claim every network attempt was sent or completed.',
  'reserved':'Explicit frozen run task roles and sealed identities are excluded without calling unrun tasks scored/exposed.',
  'queues':'Automatic lexical/index/public candidate queues alone do not exclude. Human review text is joined only for actual review rows.',
  'ambiguous':'Inherited union without classified evidence is flagged, not silently excluded; any selected hit needs specific provenance reconciliation before independent status.',
  'lineage':'Known IDs, normalized text and numeric mask remain exclusion tests. Same mechanism is not an identity match. Original contest genealogy remains uncertain unless separately documented.',
  'not_complete_universal_proof':'Legacy non-JSON/manual prose may omit exact identities; matched future records require ordinary near-duplicate and source review.'}))
 return summary

if __name__=='__main__':print(json.dumps(build(),ensure_ascii=False))
