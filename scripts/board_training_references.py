"""Independent host TRAIN references, never compiled or presented as learned code."""
from collections import Counter
from fractions import Fraction
from itertools import combinations, permutations, product
from math import comb, factorial
import subprocess
import time

import prepare_board_counting_transfer as p
from failure_evo.contracts import canonical, fingerprint
from failure_evo.math_acquisition import immutable


def binary_margins(rows, cols, row_weight, col_weight):
    choices=list(combinations(range(cols),row_weight));states={(0,)*cols:1}
    for _ in range(rows):
        nxt=Counter()
        for counts,n in states.items():
            for selected in choices:
                v=tuple(x+(j in selected) for j,x in enumerate(counts))
                if max(v)<=col_weight:nxt[v]+=n
        states=nxt
    return states.get((col_weight,)*cols,0)


def magic_mod_count():
    # Enumerate all residue assignments; each nonzero residue has 2 representatives in1..9.
    total=0;patterns=0
    for v in product(range(5),repeat=8):
        a,b,c,d,e,f,g,h=v
        if all(x%5==0 for x in (a+b+c,d+e,f+g+h,a+d+f,b+g,c+e+h,a+h,c+f)):
            total+=2**sum(x!=0 for x in v);patterns+=1
    return total,patterns


def shape_orbits(rows,cols,cells):
    orbits=set()
    for chosen in combinations(range(rows*cols),cells):
        S={(x//cols,x%cols) for x in chosen}
        if {r for r,c in S}!=set(range(rows)) or {c for r,c in S}!=set(range(cols)):continue
        visited={next(iter(S))}
        while True:
            expanded=visited|{(r+dr,c+dc) for r,c in visited for dr,dc in [(1,0),(-1,0),(0,1),(0,-1)] if (r+dr,c+dc) in S}
            if expanded==visited:break
            visited=expanded
        if visited!=S:continue
        transforms=[]
        for swap in (False,True):
            for xsign,ysign in product([-1,1],repeat=2):
                T={(xsign*(c if swap else r),ysign*(r if swap else c)) for r,c in S}
                minr=min(r for r,c in T);minc=min(c for r,c in T)
                transforms.append(tuple(sorted((r-minr,c-minc) for r,c in T)))
        orbits.add(min(transforms))
    return len(orbits)


def placement_count(rows,cols,k,moves):
    n=rows*cols;adj=[set() for _ in range(n)]
    for i in range(n):
        r,c=divmod(i,cols)
        for dr,dc in moves:
            rr,cc=r+dr,c+dc
            if 0<=rr<rows and 0<=cc<cols:adj[i].add(rr*cols+cc)
    unseen=set(range(n));components=[];poly=[1]
    while unseen:
        component={next(iter(unseen))}
        while True:
            extended=component|set().union(*(adj[i] for i in component))
            if extended==component:break
            component=extended
        unseen-=component;v=sorted(component);components.append(len(v))
        if len(v)>24:raise ValueError('HOST_ENUMERATION_TOO_LARGE')
        counts=[0]*(len(v)+1)
        for mask in range(1<<len(v)):
            S={x for j,x in enumerate(v) if mask>>j&1}
            if all(not(adj[x]&S) for x in S):counts[len(S)]+=1
        nxt=[0]*min(len(poly)+len(counts)-1,k+1)
        for i,a in enumerate(poly):
            for j,b in enumerate(counts):
                if i+j<len(nxt):nxt[i+j]+=a*b
        poly=nxt
    return (poly[k] if k<len(poly) else 0),sorted(components)


def knight_source():
    """Exact row-profile enumeration of64 labeled cells; independent of any candidate."""
    folder=p.RUN/'private/reference_execution';folder.mkdir(parents=True,exist_ok=True)
    src=p.REPO/'scripts/board_knight_reference.cpp';binary=folder/'knight_reference'
    started=time.monotonic()
    build=subprocess.run(['clang++','-std=c++17','-O2',str(src),'-o',str(binary)],capture_output=True,text=True,timeout=60)
    if build.returncode:raise RuntimeError(build.stderr)
    run=subprocess.run([str(binary)],capture_output=True,text=True,timeout=120)
    if run.returncode:raise RuntimeError(run.stderr)
    value=int(run.stdout.strip())
    immutable(folder/'Receipt.json',dict(source_sha256=p.sha(src),binary_sha256=p.sha(binary),
        command=[str(binary)],returncode=run.returncode,stdout=run.stdout,stderr=run.stderr,
        elapsed_seconds=time.monotonic()-started,reference_only=True,model_calls=0,worker_calls=0,
        algorithm='Exact DP: previous two8-bit row masks and selected-cell count; iterate every allowed next mask, respecting (1,2)/(2,1) knight moves. No inferred maximum independent-set structure.'))
    return value


def occupied_row_or_column(rows,cols):
    # Empty cells are exactly the Cartesian product of non-full row/column sets, or empty.
    configs=set()
    for rm in range(1<<rows):
        for cm in range(1<<cols):
            mask=sum(1<<(r*cols+c) for r in range(rows) for c in range(cols) if rm>>r&1 or cm>>c&1)
            assert all(not(mask>>(r*cols+c)&1) or all(mask>>(r*cols+j)&1 for j in range(cols)) or all(mask>>(i*cols+c)&1 for i in range(rows)) for r in range(rows) for c in range(cols))
            configs.add(mask)
    return len(configs)


def switch_count(rows,cols):
    return len({sum(1<<(r*cols+c) for r in range(rows) for c in range(cols) if rm>>r&1 and cm>>c&1)
                for rm in range(1<<rows) for cm in range(1<<cols)})


def attacking_queens(rows,cols,k=3):
    def attack(a,b,S):
        ar,ac=divmod(a,cols);br,bc=divmod(b,cols)
        if not(ar==br or ac==bc or abs(ar-br)==abs(ac-bc)):return False
        dr=(br>ar)-(br<ar);dc=(bc>ac)-(bc<ac);ar+=dr;ac+=dc
        while (ar,ac)!=(br,bc):
            if ar*cols+ac in S:return False
            ar+=dr;ac+=dc
        return True
    return sum(all(attack(a,b,S) for a,b in combinations(S,2)) for S in combinations(range(rows*cols),k))


def pattern_count(rows,cols):
    return sum(all(len({mask>>(r*cols+c)&1,mask>>(r*cols+c+1)&1,
                       mask>>((r+1)*cols+c)&1,mask>>((r+1)*cols+c+1)&1})==2
                   for r in range(rows-1) for c in range(cols-1)) for mask in range(1<<(rows*cols)))


def prepare():
    dest=p.RUN/'private/Training_References.json'
    if dest.exists():return p.read(dest)
    begun=time.monotonic();source=p.originals(p.read(p.RUN/'Train_Records.json'))
    counts=binary_margins(5,5,3,3);prob=Fraction(counts,16**5);b=prob.denominator.bit_length()-1
    assert prob.denominator==1<<b
    magic,patterns=magic_mod_count()
    quaggas={(a*s,b*t) for a,b in [(6,5),(5,6)] for s,t in product([-1,1],repeat=2)}
    q,components=placement_count(8,8,51,quaggas)
    independent,_=placement_count(3,3,3,[(1,0),(-1,0),(0,1),(0,-1)])
    values=[100*prob.numerator+b,magic%100,shape_orbits(3,3,5),Fraction(9*factorial(2)**2,factorial(5)),
            comb(7,3),q,occupied_row_or_column(5,5),independent,switch_count(6,6),attacking_queens(8,8),pattern_count(2,5),knight_source()]
    explanations=[
        f'Conditioning on each column majority leaves16 equally likely column patterns. Row weight3 forces every column weight3. Exact row-mask DP counts{counts} valid binary matrices, so P={prob}; requested100a+b.',
        f'Independent enumeration of all5^8 residue assignments with center0 gives{patterns} valid patterns, weighted by1 for residue0 and2 for each nonzero residue. Total{magic}; last two digits.',
        'Enumerate all126 five-cell subsets of3x3, test edge connectivity and full bounding box, quotient by the eight dihedral transformations.',
        'Ties have probability0 and at most one saddle exists. Each specified entry must exceed its two row peers and be below its two column peers: probability2!2!/5!; nine entries.',
        'Eight covered cells connect endpoints at Manhattan distance7, forcing three right and four down steps. Every monotone path is uniquely paired into four adjacent dominoes: binomial(7,3). Diagram text/code contains the complete rectangular dimensions and corner positions.',
        f'Build the actual(6,5)/(5,6) attack graph. Component vertex sizes={components}; enumerate independent subsets within each component and convolve their size polynomials to coefficient51.',
        'Every occupied cell lies in a full row or full column. Empty cells therefore form a Cartesian rectangle of non-full rows and columns, or are absent. Enumerate the row/column choices and deduplicate configurations.',
        'Enumerate all84 size3 subsets; reject any shared horizontal/vertical edge.',
        'Enumerate all4096 row/column switch settings; deduplicate the actual AND-product light matrices.',
        'Enumerate all41664 three-cell subsets; each pair must align along a queen line and the third queen must not block it. Collinear triples do not count.',
        'Enumerate all1024 binary colorings; reject every monochromatic consecutive2x2 block.',
        'Independent compiled host row-profile DP enumerates nonattacking knight placements at count31, preserving previous two rows; not based on a claimed list of near-maximal configurations.'
    ]
    result={}
    from prepare_math_long_stream200 import reference
    from failure_evo.math_scalar_protocol import scalar
    for tid,value,explanation in zip(p.TRAIN_IDS,values,explanations):
        row=source[tid]
        ref=reference(row['solution']) if tid.startswith('math-') else reference('\\boxed{'+row['answer']+'}')
        assert ref and scalar(ref['canonical_answer'])==scalar(str(value)), (tid,value,ref)
        result[tid]=dict(task_id=tid,gold_answer=str(value),dataset_answer=ref['canonical_answer'],
            independent_check=explanation,reference_agrees=True,complete_scalar_answer=True,
            original_solution=row['solution'],original_answer=row.get('answer'),source_record_sha256=fingerprint(row),
            reference_code_sha256=p.sha(__file__),candidate_output_used=False,
            permitted_teacher_projection=['gold_answer','independent_check','original_solution'],
            reference_implementation_to_teacher=False)
    immutable(dest,result)
    immutable(p.RUN/'Training_Reference_Receipt.json',dict(tasks=len(result),passed=True,host_seconds=time.monotonic()-begun,
        methods='independent enumeration, exact combinatorial derivation; pinned dataset cross-check',model_calls=0,worker_calls=0,
        scorer='existing exact scalar; no new answer format',private_code_not_a_learned_skill=True))
    return dict(tasks=len(result),gold={k:v['gold_answer'] for k,v in result.items()})


if __name__=='__main__':print(canonical(prepare()))
