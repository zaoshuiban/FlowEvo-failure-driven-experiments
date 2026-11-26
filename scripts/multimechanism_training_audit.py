"""Bounded host-only audit of exposed training data and one exposed opportunity.

Reference computations below are scoring-side audit code, never acquired skills,
Actor tools, Teacher input, or future-task parameter constructors.
"""
import argparse
import copy
import datetime as dt
import itertools as it
import json
import math
import time
from fractions import Fraction
from functools import lru_cache
from pathlib import Path

import prepare_natural_failure_acquisition as prior
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable
from failure_evo.math_actor_tools import FrozenOperationRuntime
from run_natural_failure_acquisition import copy_library

REPO = prior.REPO
RUN = REPO / 'runs/natural_multimechanism_acquisition_transfer_20261123'
OUT = REPO / 'reports' / RUN.name
NORMAL = REPO / 'runs/natural_contract_normalization_20261123'
PREVIOUS = REPO / 'runs/natural_hamilton_future_eval_20261123'
read, sha = prior.read, prior.sha


def initialize():
    if (RUN / 'Parent_Archives.json').exists():
        return preserve()
    import prepare_natural_hamilton_evaluation as h
    h.verify()
    protected = {}
    for root in (prior.RUN, prior.OUT, NORMAL, REPO/'reports'/NORMAL.name,
                 PREVIOUS, REPO/'reports'/PREVIOUS.name):
        protected.update({str(p.relative_to(REPO)): sha(p) for p in root.rglob('*') if p.is_file()})
    immutable(RUN/'Preservation.json', dict(files=protected))
    immutable(RUN/'Parent_Archives.json', dict(
        created_utc=dt.datetime.now(dt.timezone.utc).isoformat(),
        parent_runs=[prior.RUN.name, NORMAL.name, PREVIOUS.name],
        old_results_immutable=True, previous_future_pool_exposed=True,
        previous_authorizations_reusable=False, training_reruns=0,
        experiment='Fixed failure-learning package increment on independent natural tasks'))
    base=copy_library(prior.l0(), RUN/'L0')
    hamilton=read(NORMAL/'Draft_Manifest.json')['cards']
    immutable(RUN/'L0/Cards.json',base)
    immutable(RUN/'Hamilton/Cards.json',copy_library(hamilton,RUN/'Hamilton'))
    immutable(RUN/'Baseline_Manifest.json',dict(
        definition='Actual callable L0 when the archived 200 training episodes ran',
        parent_manifest_ref=str(prior.RUN/'Baseline_Manifest.json'),
        parent_manifest_sha256=sha(prior.RUN/'Baseline_Manifest.json'),
        catalog=prior.catalog(base), Hamilton_is_postbaseline_increment=True,
        no_baseline_deletion=True, cumulative_success_learning=False))
    for name in ('Train_Public_Tasks.json','Train_Metadata.json'):
        dst=RUN/name;dst.parent.mkdir(parents=True,exist_ok=True)
        dst.write_bytes((prior.RUN/name).read_bytes())
    return preserve()


def preserve():
    files=read(RUN/'Preservation.json')['files']
    for rel,digest in files.items():
        if sha(REPO/rel)!=digest:raise ValueError('CLOSED_ARCHIVE_DRIFT:'+rel)
    return dict(protected_files=len(files),unchanged=True)


def original_rows(ids):
    """Load only specified EXPOSED records, binding full originals to metadata."""
    meta={r['task_id']:r for name in ('Train_Metadata.json','FutureEval_Metadata.json')
          for r in read(prior.RUN/name)}
    result={};cache={}
    for tid in ids:
        m=meta[tid];path=Path(m['source_path'])
        if sha(path)!=m['source_sha256']:raise ValueError('DATA_VERSION_DRIFT')
        if path not in cache:
            if path.suffix=='.parquet':
                import pyarrow.parquet as pq
                cache[path]=pq.read_table(path).to_pylist()
            else:cache[path]=[json.loads(l) for l in path.read_text().splitlines()]
        row=cache[path][m['row']]
        if fingerprint(row['problem'])!=m['problem_text_hash']:raise ValueError('PUBLIC_SOURCE_DRIFT')
        result[tid]=dict(row=row,metadata=m)
    return result


def diagnostic():
    initialize();folder=RUN/'diagnostic';path=folder/'Result.json'
    if path.exists():return read(path)
    tid='omni-row-1291';original=original_rows([tid])[tid]
    immutable(folder/'private/Original_Record.json',original)
    # Direct sample space: four red positions among twelve indexed circular slots.
    start=time.monotonic();masks=list(it.combinations(range(12),4))
    good=[x for x in masks if all((v+1)%12 not in x for v in x)]
    direct=Fraction(len(good),len(masks))
    reference=dict(method='Enumerate all 495 red-position subsets; test circular neighbors including 11->0.',
        favorable=len(good),total=len(masks),probability=str(direct),
        elapsed_seconds=time.monotonic()-start,code_sha256=sha(Path(__file__)),
        independent_of_graph_conversion=True)
    immutable(folder/'Direct_Marble_Reference.json',reference)
    card=read(RUN/'Hamilton/Cards.json')[0]
    grant=prior.permission([card],[tid],8,'development_diagnostic',RUN.name)
    plan=dict(task_id=tid,kind='HOST_INTERVENED_DEVELOPMENT_DIAGNOSTIC',max_worker_calls=8,
        calls_planned=2,new_actor_requests=0,new_teacher_requests=0,
        original_record_sha256=sha(folder/'private/Original_Record.json'),
        source_sha256=card['source_sha256'],contract_sha256=fingerprint(card['operation_contracts'][card['helper_name']]),
        mapping='Distinguish physical marbles. Fix one blue anchor; remaining vertices 0..3 red, 4..10 blue. Forbid only red-red edges.',
        postprocessing='favorable ordered paths / unrestricted ordered paths; anchor is blue so both boundary edges always allowed.',
        conventions=dict(same_color='Labels are computational; each indexed color pattern has the same 4!*8! multiplicity.',
            rotation='Fixing one labeled blue gives exactly one representative per labeled circular rotation.',
            reflection='Both directions counted; identifying reflections divides both labeled counts by two and cancels.',
            uniformity='Uniform random physical placement, consistent with archived solution; NOT uniform sampling of unweighted color-necklace orbits.'))
    immutable(folder/'Plan.json',plan)
    budget=prior.old.account(folder/'budget.jsonl',RUN.name+':offline-diagnostic',fingerprint(plan),calls=0,tools=8,cost=0,seconds=7200)
    runtime=FrozenOperationRuntime([card],permission=grant,run_id=RUN.name,task_id=tid,
        backend=prior.old.backend(),journal=folder/'tools.jsonl',budget=budget)
    values=[]
    for label,restricted in [('favorable',True),('total',False)]:
        adj=[[i!=j and not(restricted and i<4 and j<4) for j in range(11)] for i in range(11)]
        action=dict(action='call',operation_id=card['primitive_id'],arguments=dict(n=11,adj=adj))
        immutable(folder/(label+'_arguments.json'),action)
        values.append(runtime.invoke(action,call_id='diagnostic/'+label))
    executed=all(x.get('status')=='OK' for x in values)
    ratio=Fraction(values[0]['value'],values[1]['value']) if executed and values[1].get('value') else None
    ok=ratio==direct==Fraction(7,33)
    result=dict(classification=1 if ok else 4,conclusion=('映射成立，原程序返回确实参与得到正确答案。' if ok else '映射成立，但执行或返回语义出现真实错误。'),
        role='宿主介入的开发诊断；不是 Agent 自主复用，不进入新独立评价',task_id=tid,
        values=values,final_answer=str(ratio) if ratio is not None else None,direct_reference=reference,
        return_dependency='Both numerator and denominator are Worker returns. Missing either return makes the ratio unavailable.',
        source_unchanged=sha(card['code_path'])==card['source_sha256'],contract_unchanged=True,
        vertices=11,allowed_vertex_range=[2,12],anchor_closes_both_ends=True,
        worker_calls=budget.tool_calls,new_model_requests=0,additional_variants_allowed=False)
    immutable(path,result);preserve()
    OUT.mkdir(parents=True,exist_ok=True)
    (OUT/'Single_Opportunity_Diagnostic.md').write_text(
        '# 单例机会诊断\n\n'+result['conclusion']+'\n\n'
        '这是宿主介入的开发诊断，不是 Agent 自主复用。读取了完整归档题面、解答及计数约定。\n\n'
        f'固定一颗有标签的蓝珠，余下 4 红、7 蓝对应 11 个顶点。禁止红红相邻；固定蓝珠与两端均可连接，因此首尾条件完整保留。原程序返回 {values[0].get("value")} 和 {values[1].get("value")}，比值为 {ratio}。\n\n'
        '独立验证直接枚举圆上 12 个位置中 4 个红位置：105/495 = 7/33，含首尾邻接检查；没有重复实现图转换。\n\n'
        '同色标签的固定重数相消。固定有标签蓝珠消除旋转倍数；原函数分别计算正反向，若把反射视为同一物理环，两侧同除 2，概率不变。不能把这个随机模型换成对不同颜色项链轨道均匀抽样。归档参考采用的正是随机放置模型。\n\n'
        f'原源码、契约、目录未改；真实 Worker {budget.tool_calls}/8 次，模型请求 0。该单例按预算结案。\n')
    return result


def independent_audit_values():
    """Finite references and proof witnesses for the OLD 23 FAIL records only."""
    out={};began=time.monotonic()
    out['math-train-counting_and_probability-392']=dict(value='738',enumerated=sum('0' not in str(a)+str(1000-a) for a in range(1,1000)),method='Directly inspect each positive ordered pair (a,1000-a).')
    n=6;edges=list(it.combinations(range(n),2));count=0
    for bits in range(1<<len(edges)):
        wins=[0]*n;orient=[]
        for k,(a,b) in enumerate(edges):
            winner,loser=(a,b) if bits>>k&1 else (b,a);wins[winner]+=1;orient.append((winner,loser))
        count+=all(wins[a]>=wins[b] for a,b in orient)
    out['omni-row-1069']=dict(value=str(count),method='Enumerate all 2^15 labeled tournament orientations; compare final win counts with every edge.')
    @lru_cache(None)
    def gaps(n):
        if n<=2:return n
        return gaps((n-1)//2)+gaps(n//2)
    out['omni-row-1248']=dict(value=str(Fraction(1,2012*(gaps(2009)+1))),empty_gap_count=gaps(2009),
        method='Reviewed endpoint necessity (first spot must be 2), midpoint split recurrence, and final uniform distance-one ties; 1/2 also violates the necessary-event bound 1/2012.')
    out['omni-row-2435']=dict(value='32',method='Reference uses two increasing arcs from 1 to 7. Public wording leaves arc endpoints implicit; retained as uncertain, not selected.')
    out['omni-row-2325']=dict(value=str(Fraction(1,math.factorial(7))),method='Uniform choice of labels and end insertion is invariant under every label permutation; all 7! outcomes equally likely. First insertion left/right is not two distinct arrangements.')
    numbers=[int('123456789'[:i]) for i in range(1,10)]
    out['omni-row-2536']=dict(value='0',multiples_of_three=sum(v%3==0 for v in numbers),method='Six multiples of 3 cannot occupy nine positions without an adjacent pair; already source/parameter/compiled-call verified in normalization run.')
    count=0
    for v in it.permutations(range(1,7)):
        d=list(v)
        for _ in range(5):d=[b-a for a,b in zip(d,d[1:])]
        count+=d[0]!=0
    out['omni-row-1326']=dict(value=str(count),method='Enumerate all 720 output permutations and exact fifth finite differences; interpolation uniqueness gives full count.')
    witness=all(sum(map(int,str(n)))%11 for n in range(999981,1000019))
    out['omni-row-1968']=dict(value='38',length_38_witness=witness,
        method='Verify 38 consecutive integers explicitly. Reviewed upper bound: any 39 consecutive integers contain three full decimal blocks; each full block forces its initial digit sum to 1 mod 11, incompatible in adjacent blocks without the neighboring block violating it.')
    divs=[5,7,25,35,175];values=set()
    for p in it.permutations(divs):
        if all(math.gcd(p[i],p[(i+1)%5])>1 for i in range(5)):
            j=p.index(7);values.add(p[j-1]+p[(j+1)%5])
    out['math-train-number_theory-30']=dict(value=str(next(iter(values))),all_neighbor_sums=sorted(values),method='Enumerate cyclic arrangements of exactly the five nonunit divisors.')
    N=64312311692944269609355712372657;residue=N;factors=[];d=2
    while d*d<=residue and d<=300000:
        while residue%d==0:factors.append(d);residue//=d
        d+=1
    if residue>1:factors.append(residue)
    primes=[p for p in range(min(factors),max(factors)+1) if all(p%q for q in range(2,math.isqrt(p)+1))]
    out['omni-row-709']=dict(value=str(sum(factors)),factors=factors,product=math.prod(factors),digits=len(str(N)),
        consecutive_primes=primes==factors,method='Independent bounded trial division; exact multiplication and primality of every integer between extreme factors.')
    pairs=set()
    for a in range(100,1000):
        lo,hi=a**4,(a+1)**4
        for k in range(6,10):
            scale=10**k
            for b in range(max(100,lo//scale),min(999,(hi-1)//scale)+1):
                if max(lo,b*scale)<min(hi,(b+1)*scale):pairs.add((a,b))
    out['omni-row-2418']=dict(value=str(len(pairs)),method='Exact open interval overlap [a^4,(a+1)^4) with [b*10^k,(b+1)*10^k), k=6..9. Every nonempty interval contains scaled integers of arbitrarily large magnitude; no floating logarithms.')
    rows=[x for x in it.product(range(8),repeat=3) if sum(x)==7 and len([v for v in x if v])==len(set(v for v in x if v))]
    count=0
    for grid in it.product(rows,repeat=3):
        cols=list(zip(*grid))
        count+=all(sum(c)==7 and len([v for v in c if v])==len(set(v for v in c if v)) for c in cols)
    out['omni-row-1083']=dict(value=str(count),method='Enumerate every permitted row and every triple of rows; test exact column sums and nonzero uniqueness.')
    verts=list(it.product((0,1),repeat=3));count=0
    constraints=[(i,j,sum(a!=b for a,b in zip(verts[i],verts[j]))) for i,j in it.combinations(range(8),2)]
    for labels in it.permutations(range(8)):
        count+=all(abs(labels[i]-labels[j])>=d for i,j,d in constraints)
    out['omni-row-941']=dict(value=str(count),method='All distances squared are positive Hamming distances, forcing distinct labels; enumerate all 8! bijections and all 28 constraints.')
    out['omni-row-1496']=dict(value='3/2',method='For a fixed side AB, projection lies in segment iff angles at A and B are acute. Three random circle points form an acute triangle with probability 1/4; an obtuse angle lies at D with probability 1/4. Thus probability 1/2 per side, expectation 3/2. Reference prose has a reversed angle statement; independent argument supplies the check.')
    out['omni-row-2363']=dict(value=str(Fraction(2,3)*Fraction(15,31)+Fraction(1,3)*Fraction(30,31)),
        method='Biased nearest-neighbor gambler ruin on difference of counts of +3 and +7, with absorbing differences 0 and +/-5. Exact geometric-series probabilities 15/31 and 30/31 after the first jump; archived provisional answer was already PASS, final regressed.')
    out['math-train-counting_and_probability-650']=dict(value='0',method='A handshake requires both participants; each unequal-height pair contains a shorter participant who refuses that handshake. No pair is mutually allowed.')
    distribution=[1]+[0]*63
    for weight in (1,2,4,8,16,32):
        nxt=[0]*64
        for r,v in enumerate(distribution):
            for a in range(1,101):nxt[(r+weight*a)%64]+=v
        distribution=nxt
    out['omni-row-1176']=dict(value=str(Fraction(sum(i*v for i,v in enumerate(distribution)),100**6)),uniform=len(set(distribution))==1,
        method='Exact integer convolution over all six independent choices modulo 64; returned expectation also must be in [0,63].')
    # Full source assignment count: independent depth-first injective moves, no candidate imported.
    adj=[[j for j in range(16) if abs(i//8-j//8)+abs(i%8-j%8)==1] for i in range(16)]
    @lru_cache(None)
    def assignments(i,used):
        if i==16:return 1
        return sum(assignments(i+1,used|(1<<j)) for j in adj[i] if not used>>j&1)
    out['omni-row-457']=dict(value=str(assignments(0,0)),method='Enumerate injective guest-to-adjacent-room assignments with memoized used destinations; independently agrees with two domino tilings 34^2.')
    ps=[p for p in range(2,102) if all(p%d for d in range(2,math.isqrt(p)+1))]
    valuations={p:sum(101//(p**k) for k in range(1,8)) for p in ps}
    out['omni-row-2481']=dict(value=str(math.comb(sum(e==2 for e in valuations.values()),2)*sum(e==1 for e in valuations.values())),
        valuations=valuations,method='Prime-factor multiplicity conservation forces every prime image to be prime; descending capacity induction forces permutations within equal factorial-valuation classes. Factors 43,47 have exponent 2 and 101 exponent 1; enumerate class sizes 4 and 11.')
    return dict(checks=out,host_elapsed_seconds=time.monotonic()-began,worker_calls=0,model_requests=0,reference_code_sha256=sha(Path(__file__)))


def qualification():
    initialize();events=read(prior.RUN/'real_01/Training_Source_Events.json')
    failed=[e for e in events if e['final_math_verdict']=='FAIL'];assert len(failed)==23
    originals=original_rows([e['problem_id'] for e in failed])
    immutable(RUN/'private/Failed_Original_Records.json',originals)
    reference=independent_audit_values();immutable(RUN/'private/Training_Reference_Audit.json',reference)
    exclusions={
        'omni-row-2419':('MATERIAL_INSUFFICIENT','Public statement says 4 beads but lists six; reference counts adjacent cases despite public prohibition. No silent repair.'),
        'omni-row-2399':('MATERIAL_INSUFFICIENT','Reference assumes 12 children in a circle, absent from public text. Linear one-per-child interpretation gives 126, the Actor answer; circular gives 105. Arrangement and distribution conventions not stated.'),
        'omni-row-3020':('MATERIAL_INSUFFICIENT','Full archived public row itself omits quantities given/eaten; this is not a new public-projection omission. Different initial totals fit; no inferred missing numbers.'),
        'omni-row-1743':('SCORING_MISMATCH','Original task awards graded points for an estimate. Exact-scalar FAIL is not the original score; no conversion to a confirmed mathematical-source failure.'),
        'omni-row-2435':('COVERAGE_UNCERTAIN','Reference interprets arcs as the two routes from 1 to 7; public arc endpoints implicit. Conservative exclusion from acquisition.')}
    refs=read(prior.RUN/'private/Train_Scoring.json');rows=[]
    for e in failed:
        tid=e['problem_id'];entry=reference['checks'].get(tid)
        category,reason=exclusions.get(tid,('TRUSTED_MATHEMATICAL_ERROR',entry['method'] if entry else ''))
        if category=='TRUSTED_MATHEMATICAL_ERROR':
            assert Fraction(entry['value'])==Fraction(refs[tid]['gold_answer']),tid
            assert Fraction(e['public_source']['locked_submission'])!=Fraction(entry['value']),tid
        rows.append(dict(task_id=tid,sequence=e['sequence'],old_final_verdict='FAIL',old_draft_verdict=e['draft_math_verdict'],
            eligibility=category,eligible_for_new_acquisition=category=='TRUSTED_MATHEMATICAL_ERROR',reason=reason,
            earlier_intermediate_pass=e['draft_math_verdict']=='PASS',source_event_sha256=fingerprint(e),
            original_record_sha256=fingerprint(originals[tid]),locked_sha256=e['locked_sha256'],
            old_score_receipt=e['evidence_ref'],reference_receipt=str(RUN/'private/Training_Reference_Audit.json'),
            existing_verified_capability='Hamilton restricted draft; no reacquisition' if tid=='omni-row-2536' else None))
    counts={k:sum(x['eligibility']==k for x in rows) for k in ('TRUSTED_MATHEMATICAL_ERROR','MATERIAL_INSUFFICIENT','SCORING_MISMATCH','OUTPUT_OR_DELIVERY','INFRASTRUCTURE','COVERAGE_UNCERTAIN')}
    result=dict(old_fail_count=23,old_labels_unchanged=True,counts=counts,rows=rows,
        learning_feedback_permission='Public problem/real bounded Actor records + binary original postlock feedback only. Private full references and audit algorithms remain host-side.',
        reviewed_by='Codex host using exposed archive and deterministic references; not an independent human rating or new experimental model request',
        public_projection_check='Archived raw omni-row-3020 has the same incomplete text as the old public task.')
    immutable(RUN/'Training_Source_Qualification.json',result);preserve();return result


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('command',choices=['initialize','diagnostic','qualify','verify']);args=parser.parse_args()
    answer={'initialize':initialize,'diagnostic':diagnostic,'qualify':qualification,'verify':preserve}[args.command]()
    print(canonical(answer))
