#!/usr/bin/env python3
"""Bounded host-only inventory and independent auxiliary references; never an Actor tool."""
import collections
import hashlib
import itertools
import json
import math
import random
import re
import sys
from fractions import Fraction
from pathlib import Path
import artifact_transfer_v2_support as v
sys.path.append(str(v.REPO/'runs/taco_function_acquisition_20261120/preparation/python_deps'))
from prepare_math_long_stream200 import reference
from failure_evo.math_scalar_protocol import scalar

def norm(s):return re.sub(r'\s+',' ',s).strip().lower()
def mask(s):return re.sub(r'\d+','N',norm(s))
def bytes_sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def walk(value,seen,ids):
    if isinstance(value,dict):
        for k,x in value.items():
            if k in {'problem','prompt','question','problem_text','task_prompt'} and isinstance(x,str) and 20<=len(x)<=24000:
                seen.add(norm(x))
            elif k in {'task_id','original_problem_id','source_original_id'} and isinstance(x,str):ids.add(x)
            elif k=='content' and isinstance(x,str):
                try:walk(json.loads(x),seen,ids)
                except (ValueError,TypeError):pass
            elif isinstance(x,(dict,list)):walk(x,seen,ids)
    elif isinstance(value,list):
        for x in value:walk(x,seen,ids)

def inventory():
    rules=v.read(v.RUN/'Rules_Freeze.json')
    if (v.RUN/'data_inventory/Review_Candidates.json').exists():raise RuntimeError('BOUNDED_INVENTORY_ALREADY_FIXED')
    seen=set();ids=set();files=[]
    for root in [v.REPO/'runs',v.REPO/'reports',v.REPO/'datasets',v.REPO/'experiments',v.REPO.parent/'experiments']:
        if not root.exists():continue
        for p in sorted(root.rglob('*')):
            if not p.is_file() or p.suffix not in {'.json','.jsonl'} or v.RUN in p.parents or v.OUT in p.parents:continue
            low=str(p.relative_to(root)).lower()
            if any(x in p.parts for x in ['private','frozen_source','prior_source_snapshot','node_modules','__pycache__','.git']):continue
            if any(x in p.name.lower() for x in ['private','sealed','gold','solution','score','response_cache','budget','provider']):continue
            if not any(x in p.name.lower() for x in ['task','prompt','role','bundle','evidence','public','case','manifest','failure','request','freeze','lineage','metadata']):continue
            size=p.stat().st_size
            if size>25_000_000:files.append(dict(path=str(p),status='SIZE_LIMIT',bytes=size));continue
            before=len(seen)
            try:
                raw=p.read_text();objects=[json.loads(l) for l in raw.splitlines() if l.strip()] if p.suffix=='.jsonl' else [json.loads(raw)]
                for obj in objects:walk(obj,seen,ids)
                files.append(dict(path=str(p),sha256=bytes_sha(p),status='SCANNED',new_texts=len(seen)-before))
            except (ValueError,UnicodeError):files.append(dict(path=str(p),status='PARSE_ERROR'))
    v.save(v.RUN/'data_inventory/Exposure_Inventory.json',files)
    v.save(v.RUN/'private/Exposure_Texts.json',sorted(seen))
    v.save(v.RUN/'private/Exposure_Ids.json',sorted(ids))
    masks={mask(t) for t in seen};candidates={k:[] for k in ('count','first_hit','other')};funnel=[];private={}
    for source in rules['data_sources']:
        p=Path(source['path']);assert bytes_sha(p)==source['sha256']
        if p.suffix=='.parquet':
            import pyarrow.parquet as pq
            rows=pq.read_table(p).to_pylist();subject=p.stem
        else:rows=[json.loads(l) for l in p.read_text().splitlines()];subject='all'
        for i,x in enumerate(rows):
            problem=x['problem'];low=norm(problem);tid=('math-train-'+subject+'-'+str(i)) if p.suffix=='.parquet' else 'omni-row-'+str(i)
            primary='count' if re.search(rules['selection']['public_filters']['count'],problem) else 'first_hit' if re.search(rules['selection']['public_filters']['first_hit'],problem) else 'other'
            rec=dict(task_id=tid,dataset_name=source['dataset'],dataset_revision=source['revision'],original_source_id=source['dataset']+'/'+subject,
                original_problem_id=None,dataset_record_id=f'{subject}/{i}',source_file=str(p),source_sha256=source['sha256'],row=i,
                canonical_problem_hash=v.fingerprint(norm(problem)),family_id=None,exposure_status='PENDING_REVIEW',panel='exploratory_natural',
                mechanism_stratum=primary,direct_or_compositional='PENDING_REVIEW',answer_type='exact_scalar',private_gold_reference='private/Natural_References.json#'+tid,
                source_family=x.get('source',subject),problem=problem,inclusion_or_exclusion_reason='PENDING_PUBLIC_SEMANTIC_REVIEW')
            reason=None
            if norm(problem) in seen:reason='EXPOSED_EXACT'
            elif mask(problem) in masks:reason='EXPOSED_NUMBER_MASK_TEMPLATE'
            elif tid in ids or ('hard140-'+tid) in ids:reason='EXPOSED_OR_RESERVED_ID'
            elif re.search(r'(?i)\[asy\]|<img|!\[|\b(diagram|figure shown|shown below|pictured|shaded region|prove|show that|nearest|approximate|round(?:ed|ing)?)\b',problem):reason='VISUAL_PROOF_OR_APPROXIMATION_EXCLUDED'
            elif len(problem.encode())>9000:reason='INPUT_TOO_LONG'
            else:
                ref=reference(x['solution']) if p.suffix=='.parquet' else reference('\\boxed{'+x['answer']+'}')
                if not ref:reason='NON_SCALAR_OR_UNRELIABLE_REFERENCE'
                else:
                    try:scalar(ref['canonical_answer'])
                    except ValueError:reason='REFERENCE_OUTSIDE_FROZEN_SCALAR_GRAMMAR'
            if reason:
                funnel.append(dict(task_id=tid,source_file=str(p),row=i,decision=reason,mechanism_filter=primary));continue
            private[tid]=dict(gold_answer=ref['canonical_answer'],raw_reference=ref['raw_box'],solution_sha256=v.fingerprint(x['solution']),source_sha256=source['sha256'],row=i)
            rec['order_key']=v.fingerprint([rules['selection']['seed'],source['revision'],tid]);candidates[primary].append(rec)
    selected=[]
    for mechanism,pool in candidates.items():
        pool.sort(key=lambda x:x['order_key']);selected+=pool[:300]
        funnel.extend(dict(task_id=r['task_id'],decision='BOUNDED_REVIEW_CANDIDATE' if j<300 else 'BEYOND_FIXED_300_REVIEW_CAP',mechanism_filter=mechanism) for j,r in enumerate(pool))
    v.save(v.RUN/'data_inventory/Review_Candidates.json',selected)
    v.save(v.RUN/'data_inventory/Funnel.json',funnel)
    v.save(v.RUN/'private/Natural_References.json',{x['task_id']:private[x['task_id']] for x in selected})
    print(v.canonical(dict(exposure_texts=len(seen),files=len(files),eligible_pools={k:len(x) for k,x in candidates.items()},review_records=len(selected))))

def expression_values(nums,ops):
    """Independent reference: reduce every adjacent operator order, then deduplicate."""
    if not ops:return {nums[0]}
    values=set()
    for i,op in enumerate(ops):
        a,b=nums[i:i+2];z=a+b if op=='+' else a-b if op=='-' else a*b
        values.update(expression_values(nums[:i]+[z]+nums[i+2:],ops[:i]+ops[i+1:]))
    return values

def path_probability(steps,target,n,*,event='hit'):
    """Full fixed-length path enumeration; not the candidate's absorbing recurrence."""
    success=0
    for path in itertools.product(steps,repeat=n):
        x=y=0;hit=False
        for dx,dy in path:
            x+=dx;y+=dy;hit|=(x,y)==target
        success+=hit if event=='hit' else (x,y)==target
    return Fraction(success,len(steps)**n)

def auxiliary():
    rng=random.Random(2026112103);public=[];meta=[];gold={};templates={}
    def add(family,index,problem,answer,mechanism,mode,parameters):
        tid=f'aux-{family}-{index:02d}';scalar(str(answer));public.append(dict(task_id=tid,problem=problem))
        # Parameter regimes are not independent templates: cluster identical wording together.
        shared=family
        if family in {'count-0','count-1','count-6','count-7'}:shared='count-direct-expression'
        if family in {'first-hit-0','first-hit-1','first-hit-2','first-hit-3','first-hit-4','first-hit-7'}:shared='first-hit-direct-or-translated'
        meta.append(dict(task_id=tid,dataset_name='host-controlled-transfer-v2',dataset_revision='2026112103',original_source_id='frozen-template:'+family,
            original_problem_id=None,canonical_problem_hash=v.fingerprint(norm(problem)),family_id='template:'+shared,exposure_status='NEW_PARAMETERIZED_TEMPLATE',panel='auxiliary',
            mechanism_stratum=mechanism,direct_or_compositional=mode,answer_type='exact_scalar',private_gold_reference='private/Auxiliary_References.json#'+tid,
            inclusion_or_exclusion_reason='PREDECLARED_CONTROLLED_AUXILIARY_NOT_NATURAL',template_id=family))
        gold[tid]=dict(gold_answer=str(answer),parameters=parameters,reference='independent adjacent-reduction or full-path enumeration/elementary derivation')
    for f in range(8):
        family=f'count-{f}';templates[family]='ordered expression target count, direct or composition; variant '+str(f)
        for i in range(5):
            n=2 if f==7 else 3+(i+f)%5;nums=[rng.randint(1,25) for _ in range(n)];ops=[rng.choice(['+','-','*']) for _ in range(n-1)]
            expr=' '.join(str(z) if j%2==0 else z for j,z in enumerate(sum(([nums[k],ops[k]] for k in range(n-1)),[])+[nums[-1]]))
            values=expression_values(nums,ops);count=len(values);params=dict(nums=nums,ops=ops)
            base=f'For the expression {expr}, keep the operands and operators in their displayed order and insert full binary parentheses.'
            if f in (0,1,6,7):problem=base+' How many distinct numerical results can occur?';answer=count;mode='direct'
            elif f==2:problem=f'A calculator receives numbers {nums} in that order and the intervening operators {ops} in that order. Only full binary parenthesization is free. How many different final integer values can it produce?';answer=count;mode='direct'
            elif f==3:problem=base+' Let C be the number of different resulting values. A fee is 3C+7 credits. Find the fee.';answer=3*count+7;mode='compositional'
            elif f==4:problem=base+' A ticket is printed for each different resulting value and each of 4 colors. Find the number of tickets.';answer=count*4;mode='compositional'
            else:
                ns=[rng.randint(1,18) for _ in range(4)];os=['-','*','+'];e2=f'{ns[0]} - {ns[1]} * {ns[2]} + {ns[3]}'
                problem=base+f' Independently do the same for {e2}. Sum the numbers of distinct results in the two experiments.';answer=count+len(expression_values(ns,os));mode='compositional';params['second']=dict(nums=ns,ops=os)
            add(family,i,problem,answer,'count',mode,params)
    for f in range(8):
        family=f'first-hit-{f}';templates[family]='cumulative first-hit reduced fraction sum, independent uniform steps; variant '+str(f)
        for i in range(5):
            steps=([[1,0],[-1,0]] if f==1 else [[1,0],[-1,0],[0,1]] if f==4 else [[1,0],[-1,0],[0,1],[0,-1]])
            n=3+i;target=(1+i%3,(-1 if f==3 else 1)*(1+i%2)) if f!=1 else (1+i%3,0)
            if f==7:target=(n+1,0)
            p=path_probability(steps,target,n);s=p.numerator+p.denominator;params=dict(target_x=target[0],target_y=target[1],max_steps=n,step_set=steps)
            start=(5+i,-3) if f==2 else (0,0);goal=(target[0]+start[0],target[1]+start[1])
            base=f'A point starts at {start}. At each of {n} steps it independently chooses one of the displacement vectors {steps}, uniformly. Let p be the probability that it visits {goal} at least once during steps 1 through {n}. Write p=m/n in lowest terms with n positive (use 0/1 if p=0). '
            if f in (0,1,3,4,7):problem=base+'Find m+n.';answer=s;mode='direct'
            elif f==2:problem=base+'Find m+n.';answer=s;mode='compositional'
            elif f==5:problem=base+'A score equals 2(m+n)-1. Find the score.';answer=2*s-1;mode='compositional'
            else:
                n2=2+i;target2=(1,0);steps2=[[1,0],[-1,0]];q=path_probability(steps2,target2,n2)
                problem=base+f' In a separate walk from (0,0), each of {n2} steps is independently (1,0) or (-1,0), uniformly. Let its chance of visiting (1,0) during those steps be reduced a/b. Find (m+n)+(a+b).';answer=s+q.numerator+q.denominator;mode='compositional';params['second']=dict(target_x=1,target_y=0,max_steps=n2,step_set=steps2)
            add(family,i,problem,answer,'first_hit',mode,params)
    for f in range(4):
        family=f'control-count-{f}';templates[family]=['maximum','minimum','parenthesis forms','attainability indicator'][f]
        for i in range(4):
            nums=[rng.randint(1,20) for _ in range(4+i%2)];ops=[rng.choice(['+','-','*']) for _ in range(len(nums)-1)]
            expr=' '.join(str(z) for z in sum(([nums[k],ops[k]] for k in range(len(ops))),[])+[nums[-1]])
            vals=expression_values(nums,ops);base=f'For {expr}, preserve operand and operator order and insert full binary parentheses. '
            if f==0:problem=base+'Find the largest attainable value.';ans=max(vals)
            elif f==1:problem=base+'Find the smallest attainable value.';ans=min(vals)
            elif f==2:problem=base+'How many full binary parenthesization forms are there, counting forms with equal values separately?';k=len(nums)-1;ans=math.comb(2*k,k)//(k+1)
            else:
                target=sorted(vals)[0] if i%2==0 else max(vals)+1;problem=base+f'Output 1 if {target} is attainable, and 0 otherwise.';ans=int(target in vals)
            add(family,i,problem,ans,'control_count','control',dict(nums=nums,ops=ops))
    for f in range(4):
        family=f'control-first-hit-{f}';templates[family]=['probability','numerator','denominator','position exactly at N'][f]
        for i in range(4):
            n=3+i;steps=[[1,0],[-1,0]];target=(1+i%2,0);q=path_probability(steps,target,n,event='position' if f==3 else 'hit')
            base=f'A point starts at (0,0), and each of {n} independent steps is equally likely to be (1,0) or (-1,0). '
            if f==3:problem=base+f'Find the probability that its position after exactly {n} steps is {target}, regardless of earlier visits.';ans=q
            else:
                base+=f'Let p be the probability it visits {target} at least once during steps 1 through {n}. '
                if f==0:problem=base+'Find p as a reduced fraction.';ans=q
                elif f==1:problem=base+'Write p=m/n in lowest terms, n>0. Find m only.';ans=q.numerator
                else:problem=base+'Write p=m/n in lowest terms, n>0. Find n only.';ans=q.denominator
            add(family,i,problem,ans,'control_first_hit','control',dict(target_x=target[0],target_y=0,max_steps=n,step_set=steps))
    for f in range(2):
        family=f'control-other-{f}';templates[family]=['arithmetic progression','modular exponent'][f]
        for i in range(4):
            if f==0:n=12+i*3;a=3+i;d=2+i;problem=f'An arithmetic progression has first term {a}, common difference {d}, and {n} terms. Find its sum.';ans=n*(2*a+(n-1)*d)//2
            else:a=3+i;n=17+i;m=23+2*i;problem=f'Find the least nonnegative remainder of {a}^{n} when divided by {m}.';ans=pow(a,n,m)
            add(family,i,problem,ans,'control_other','control',{})
    assert len(public)==120 and len({x['problem'] for x in public})==120
    return public,meta,gold,templates

if __name__=='__main__':inventory()
