"""Host-only natural split preparation. Never imports a model sender or solves a task."""
import collections
import copy
import hashlib
import json
import re
import subprocess
import sys
import unicodedata
from pathlib import Path

REPO=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(REPO/'FlowEvo/src'),str(REPO/'runs/taco_function_acquisition_20261120/preparation/python_deps')]
from failure_evo.contracts import canonical,fingerprint
from failure_evo.math_bounded_protocol import capacity_check,embedded_bytes
from failure_evo.math_scalar_protocol import scalar
from failure_evo.workflow_protocol_v2 import PreflightRejected
from code_math.no_gold import PublicMathTask
from prepare_math_long_stream200 import reference

RUN=REPO/'runs/natural_failure_acquisition_and_transfer_v1'
OLD=REPO/'runs/common_interface_diagnostic_20261122'
SEED='natural-failure-v1-20261122'
NEW_OPERATIONS=4
NEW_CATALOG_ENTRY_BYTES=2048
SUBJECTS={'algebra':'algebra','intermediate_algebra':'algebra',
          'number_theory':'number_theory','counting_and_probability':'counting_and_probability'}
QUOTAS={'algebra':35,'number_theory':35,'counting_and_probability':30}  # Per dataset, per role.

def read(path):return json.loads(Path(path).read_text())
def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def save(path,value):
    path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
    raw=canonical(value)+'\n'
    if path.exists() and path.read_text()!=raw:raise ValueError('IMMUTABLE_PREPARATION:'+str(path))
    path.write_text(raw)
def norm(text):
    text=unicodedata.normalize('NFKC',text).lower().replace('\\dfrac','\\frac').replace('\\tfrac','\\frac')
    return re.sub(r'\s+',' ',text).strip()
def mask(text):return re.sub(r'\d+(?:\.\d+)?','N',norm(text))
def grams(text):
    words=re.findall(r'[a-z]+|N|[^\w\s]',mask(text))
    return set(tuple(words[i:i+4]) for i in range(max(0,len(words)-3)))

def walk(value,seen,ids):
    if isinstance(value,list):
        for x in value:walk(x,seen,ids)
    elif isinstance(value,dict):
        for k,x in value.items():
            if k in {'problem','prompt','question','problem_text','task_prompt'} and isinstance(x,str) and 10<=len(x)<=24000:seen.add(norm(x))
            elif k in {'task_id','original_problem_id','source_original_id','problem_id'} and isinstance(x,str):ids.add(x)
            elif k=='content' and isinstance(x,str):
                try:walk(json.loads(x),seen,ids)
                except (ValueError,TypeError):pass
            elif isinstance(x,(dict,list)):walk(x,seen,ids)

def exposure():
    """Reuse the last full inventory, then add subsequent public records/manifests."""
    prior=REPO/'runs/artifact_transfer_v2_20261121'
    seen={norm(x) for x in read(prior/'private/Exposure_Texts.json')}
    ids=set(read(prior/'private/Exposure_Ids.json'))
    prior_files={x['path']:x for x in read(prior/'data_inventory/Exposure_Inventory.json')}
    evidence=[dict(path=str(prior/'private'/name),sha256=sha(prior/'private'/name)) for name in ['Exposure_Texts.json','Exposure_Ids.json']]
    paths=subprocess.check_output(['rg','--files','--hidden','--no-ignore','-g','*.json','-g','*.jsonl',
        'runs','reports','datasets','experiments'],cwd=REPO,text=True).splitlines()
    for rel in sorted(paths):
        p=REPO/rel
        if RUN in p.parents or 'natural_failure_acquisition_and_transfer_v1' in p.parts:continue
        if any(x in p.parts for x in ('private','frozen_source','prior_source_snapshot','node_modules','__pycache__','.git')):continue
        name=p.name.lower()
        if any(x in name for x in ('private','gold','solution','score','response_cache','budget','provider')):continue
        if not any(x in name for x in ('task','prompt','role','bundle','evidence','public','case','manifest','failure','request','freeze','lineage','metadata','sealed')):continue
        old=prior_files.get(str(p))
        if old and old.get('status')=='SCANNED' and sha(p)==old.get('sha256'):continue
        if 'sealed' in name:
            # The sealed task bodies are not learning/exposure text. Read only identity fields.
            raw=p.read_text()
            for key,value in re.findall(r'"(task_id|problem_id|original_problem_id|source_original_id|problem_sha256|problem_text_hash|normalized_problem_hash)"\s*:\s*"([^"\\]*)"',raw):
                ids.add(('hash:' if 'hash' in key or 'sha256' in key else '')+value)
            evidence.append(dict(path=rel,sha256=sha(p),projection='RESERVED_IDENTITIES_ONLY'))
            continue
        if p.stat().st_size>25_000_000:raise ValueError('EXPOSURE_INVENTORY_SIZE_REQUIRES_REVIEW:'+rel)
        try:
            raw=p.read_text();rows=[json.loads(l) for l in raw.splitlines() if l.strip()] if p.suffix=='.jsonl' else [json.loads(raw)]
            for row in rows:walk(row,seen,ids)
        except (ValueError,UnicodeError) as exc:raise ValueError('EXPOSURE_INVENTORY_PARSE:'+rel) from exc
        evidence.append(dict(path=rel,sha256=sha(p)))
    save(RUN/'data/Exposure_Inventory.json',dict(inherited_inventory_sha256=sha(prior/'data_inventory/Exposure_Inventory.json'),
        added_files=evidence,text_count=len(seen),id_count=len(ids),sealed_policy='Exclude exposed/reserved IDs and hashes; do not execute or reassign sealed material.'))
    return seen,ids

class NearIndex:
    def __init__(self):self.rows=[];self.index=collections.defaultdict(set)
    def add(self,text,label):
        g=grams(text);idx=len(self.rows);self.rows.append((g,label))
        for token in g:self.index[token].add(idx)
    def match(self,text):
        g=grams(text)
        if len(g)<5:return None
        counts=collections.Counter(i for t in g for i in self.index.get(t,()))
        for idx,n in sorted(counts.items()):
            other,label=self.rows[idx]
            if n/(len(g)+len(other)-n)>=.85:return label
        return None

def subject(row):
    primary=(row.get('domain') or [''])[0].lower()
    if 'number theory' in primary:return 'number_theory'
    if 'combinatorics' in primary or 'probability' in primary:return 'counting_and_probability'
    if 'algebra' in primary:return 'algebra'
    return None

def reserve_capacity(task,catalog):
    base=capacity_check(task,catalog)
    upper=base['full_schedule_input_proxy_upper']+NEW_OPERATIONS*(NEW_CATALOG_ENTRY_BYTES+1)
    if upper>32768:raise ValueError('AUGMENTED_DIRECTORY_INPUT_CAPACITY')
    return dict(base,maximum_new_operations=NEW_OPERATIONS,new_entry_wire_bytes=NEW_CATALOG_ENTRY_BYTES,
                augmented_schedule_input_proxy_upper=upper)

def split(catalog):
    if (RUN/'Train_Public_Tasks.json').exists():raise ValueError('SPLIT_ALREADY_PREPARED')
    seen,ids=exposure();masks={mask(x) for x in seen};near=NearIndex()
    for text in sorted(seen):near.add(text,'prior:'+fingerprint(text))
    source_rows=read(REPO/'runs/artifact_transfer_v2_20261121/Rules_Freeze.json')['data_sources']
    sources=[s for s in source_rows if Path(s['path']).stem in SUBJECTS or s['dataset']=='KbsdJames/Omni-MATH']
    candidates=[];funnel=[];private={}
    import pyarrow.parquet as pq
    for source in sources:
        p=Path(source['path'])
        if sha(p)!=source['sha256']:raise ValueError('DATASET_VERSION_DRIFT')
        rows=pq.read_table(p).to_pylist() if p.suffix=='.parquet' else [json.loads(l) for l in p.read_text().splitlines()]
        for i,row in enumerate(rows):
            domain=SUBJECTS[p.stem] if p.suffix=='.parquet' else subject(row)
            tid=f'math-train-{p.stem}-{i}' if p.suffix=='.parquet' else f'omni-row-{i}'
            text=row['problem'];normalized=norm(text);reason=None;match=None
            if domain is None:reason='OUTSIDE_PUBLIC_SUBJECT_SCOPE'
            elif tid in ids or 'hard140-'+tid in ids or normalized in seen or 'hash:'+fingerprint(text) in ids or 'hash:'+fingerprint(normalized) in ids:reason='EXPOSED_OR_RESERVED'
            elif mask(text) in masks:reason='EXPOSED_NUMBER_MASK_FAMILY'
            elif re.search(r'(?i)\[asy\]|<img|!\[|\b(diagram|figure shown|shown below|pictured|shaded region|prove|show that|nearest|approximate|round(?:ed|ing)?)\b',text):reason='VISUAL_PROOF_APPROXIMATION'
            else:
                ref=reference(row['solution']) if p.suffix=='.parquet' else reference('\\boxed{'+row['answer']+'}')
                if not ref:reason='OUTSIDE_EXACT_SCALAR_REFERENCE'
                else:
                    try:scalar(ref['canonical_answer']);cap=reserve_capacity(PublicMathTask(tid,text),catalog)
                    except (ValueError,PreflightRejected) as exc:
                        # All exclusions here precede requests, without solving a task.
                        reason='PUBLIC_FORMAT_OR_CAPACITY:'+str(exc)
            if reason is None:
                match=near.match(text)
                if match:reason='EXPOSED_NEAR_TEXT_FAMILY'
            if reason:
                funnel.append(dict(task_id=tid,decision=reason,matched_family=match));continue
            dataset='MATH' if p.suffix=='.parquet' else 'Omni-MATH'
            difficulty=row.get('level',row.get('difficulty'))
            answer_type='integer' if '/' not in ref['canonical_answer'] else 'rational'
            item=dict(task_id=tid,problem=text,dataset_name=source['dataset'],dataset_revision=source['revision'],
                dataset_record_id=f'{p.stem}/{i}',problem_text_hash=fingerprint(text),normalized_problem_hash=fingerprint(normalized),
                original_source_reference=None,source_collection=row.get('source'),
                lineage_status='ORIGINAL_CONTEST_ITEM_UNCONFIRMED',translation_lineage_status='NO_CONFIRMED_TRANSLATION_MATCH; RESIDUAL_UNCERTAINTY',
                family_id='text-family:'+fingerprint(mask(text)),exposure_status='UNEXPOSED_BY_PROJECT_INVENTORY',
                data_role='UNASSIGNED',answer_type=answer_type,domain=domain,difficulty=difficulty,dataset_stratum=dataset,
                source_path=str(p),source_sha256=source['sha256'],row=i,capacity=cap,
                order_key=fingerprint([SEED,source['revision'],tid]),parameterized_generation=False)
            private[tid]=dict(task_id=tid,problem_sha256=fingerprint(text),gold_answer=ref['canonical_answer'],
                source_sha256=source['sha256'],row=i,reference_kind='fixed_dataset_exact_scalar',solution_sha256=fingerprint(row['solution']))
            candidates.append(item)
    # One representative per confirmed/near text family across the entire split.
    current=NearIndex();unique=[];used_masks=set()
    for item in sorted(candidates,key=lambda t:t['order_key']):
        m=mask(item['problem']);hit=current.match(item['problem'])
        if m in used_masks or hit:
            funnel.append(dict(task_id=item['task_id'],decision='WITHIN_POOL_DUPLICATE_FAMILY',matched_family=hit));continue
        used_masks.add(m);current.add(item['problem'],item['family_id']);unique.append(item)
    selected={'train':[],'future_evaluation':[]};counts={}
    for dataset in ('MATH','Omni-MATH'):
        for domain,quota in QUOTAS.items():
            strata=collections.defaultdict(list)
            for item in unique:
                if item['dataset_stratum']==dataset and item['domain']==domain:strata[(str(item['difficulty']),item['answer_type'])].append(item)
            counts[dataset+'/'+domain]=sum(map(len,strata.values()))
            # Matched two-item blocks stratify by source, subject, difficulty and answer type.
            pairs=[]
            for key,items in sorted(strata.items()):
                for j in range(0,len(items)-1,2):pairs.append((fingerprint([SEED,'block',dataset,domain,key,j]),items[j:j+2]))
            pairs.sort()
            if len(pairs)<quota:raise ValueError('INSUFFICIENT_PREOUTCOME_NATURAL_POOL:'+dataset+'/'+domain)
            for _,pair in pairs[:quota]:
                for role,item in zip(('train','future_evaluation'),pair):
                    item=dict(item,data_role=role)
                    selected[role].append(item)
    for role,items in selected.items():
        items.sort(key=lambda t:fingerprint([SEED,'execution',role,t['task_id']]))
        assert len(items)==200 and len({t['family_id'] for t in items})==200
        name='Train' if role=='train' else 'FutureEval'
        save(RUN/f'{name}_Public_Tasks.json',[dict(task_id=t['task_id'],problem=t['problem']) for t in items])
        save(RUN/f'{name}_Metadata.json',[{k:v for k,v in t.items() if k!='problem'} for t in items])
        save(RUN/f'private/{name}_Scoring.json',{t['task_id']:private[t['task_id']] for t in items})
    all_items=sum(selected.values(),[])
    assert len({t['family_id'] for t in all_items})==400
    chosen={t['task_id'] for t in all_items}
    funnel.extend(dict(task_id=t['task_id'],decision='SELECTED' if t['task_id'] in chosen else 'ELIGIBLE_NOT_SELECTED') for t in unique)
    save(RUN/'data/Selection_Funnel.json',funnel)
    summary=dict(seed=SEED,data_sources=sources,eligible_counts=counts,train=200,future_evaluation=200,
        distinct_text_families=400,selection='Public source/domain quotas; paired difficulty/answer-type strata; fixed SHA order; no solve or outcome filter.',
        per_role_source_domain_quotas=QUOTAS,exclusions=dict(collections.Counter(r['decision'] for r in funnel)),
        original_contest_independence='UNCONFIRMED; stable version/record/text identity and recorded deduplication, not a proof of independence.',
        prior_exposure_texts=len(seen),prior_exposure_ids=len(ids),new_model_requests=0,
        max_augmented_input_proxy=max(t['capacity']['augmented_schedule_input_proxy_upper'] for t in all_items))
    save(RUN/'Data_Split.json',summary)
    return summary

def select_connection_tasks():
    selection=read(OLD/'Selection.json');metadata=read(OLD/'Task_Metadata.json')
    tasks={t['task_id']:t for t in read(OLD/'Public_Tasks.json')}
    history=read(REPO/'runs/common_interface_offline_repair_20261122/Offline_Checks.json')['historical_replay']
    alias={x['request_id'].split('/')[0] for x in history['third_slot_final_aliases_accepted']}
    chosen=[];tags=[]
    def take(tag,pool):
        available=sorted(set(pool)-set(chosen),key=lambda t:fingerprint([SEED,'connection',tag,t]))
        if not available:raise ValueError('CONNECTION_CATEGORY_EMPTY:'+tag)
        chosen.append(available[0]);tags.append(dict(task_id=available[0],selection_category=tag))
    take('historical_input_interruption',['omni-row-1094'])
    take('historical_stage_alias',alias)
    take('historical_answer_self_inconsistency',selection['groups']['answer_self_inconsistency'])
    for mechanism in ('count','first_hit'):
        take('old_operation_'+mechanism,[t['task_id'] for t in metadata if t['task_id'] in selection['groups']['normal_applicability'] and t['mechanism_stratum']==mechanism])
    requests=[json.loads(l) for l in (OLD/'preparation/four_slot_continuation/requests.jsonl').read_text().splitlines()]
    body=json.loads(next(r['payload']['wire']['messages'][1]['content'] for r in requests if r['kind']=='NO_GOLD_REQUEST'))
    tid='old-public-fixture';tasks[tid]=dict(task_id=tid,problem=body['problem'])
    take('existing_two_operation_composition',[tid])
    take('empty_catalog_reasoning',selection['groups']['empty_catalog_refusal'])
    take('unrelated_control',[t['task_id'] for t in metadata if t['panel']=='exploratory_natural'])
    save(RUN/'Connection_Public_Tasks.json',[tasks[t] for t in chosen])
    save(RUN/'Connection_Selection.json',dict(seed=SEED,tasks=tags,once_only=True,formal_sample=False,accuracy_gate=False))
    return tags
