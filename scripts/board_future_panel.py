"""Private, pre-outcome natural-panel review and exact references; never Teacher input."""
from collections import Counter
from fractions import Fraction
from functools import lru_cache
from itertools import combinations, permutations, product
from math import comb, factorial
import time

import prepare_board_counting_transfer as p
from failure_evo.contracts import fingerprint, canonical
from failure_evo.math_acquisition import immutable
from failure_evo.math_scalar_protocol import scalar

RELATED={2,4,5,7,26,29,30,33,36,37,41,44,45,46,52,56}
CONTROLS={1,2,4,5,8,11,12,13}
EXCLUDE={
 1:'Linear word automaton; row is a lexical phrase, not a rectangular board configuration.',
 3:'One-dimensional seating, outside the board/array workload; not excluded for difficulty.',
 6:'A modular population equation, not a board configuration count.',
 8:'Triangular peg geometry outside the predeclared rectangular workload.',
 9:'Minimum number of operations plus proof, not configuration count.',
 10:'Missing figure/attachment rule and not a rectangular configuration count.',
 11:'Sudoku problem explicitly needs two shown givens and question location; image absent.',
 12:'Determine feasible dimensions/existence, not a configuration count.',
 13:'Triangular lattice, outside the frozen rectangular workload.',
 14:'Six yes/no or existence parts; not a full scalar answer.',
 15:'Symbolic adversarial optimization.',16:'Geometric border-size arithmetic on a hexagonal figure, outside rectangular configuration counting.',
 17:'Infinite fractal limit, not finite board configuration count.',18:'Translation-vector maximum, not configuration count.',
 19:'Coupon collecting; phrase twice in a row is not a board.',20:'Blackboard subtraction sequences, not spatial board configurations.',
 21:'Infinite strip expectation outside finite-board workload.',22:'Triangular circle stacking outside rectangular board geometry.',
 23:'Arithmetic count of rows of cans, not configuration enumeration.',24:'Card-shuffle expectation, not rectangular board configurations.',
 25:'Infinite coin-pattern stopping; lexical row match only.',27:'Bus on board; lexical match only.',28:'Linear seating of frogs, not rectangular board.',
 31:'Card-shuffle probability, not rectangular board configurations.',32:'Three-dimensional extremum, not 2D configuration count.',
 34:'Symbolic m,n equivalence count; existing scalar answer cannot represent full answer.',35:'Concatenated integer strings, not spatial grid.',
 38:'Pascal coefficient arithmetic, not free configurations of rectangular board.',39:'Pascal row index question, not configuration count.',
 40:'Maximum over colorings, not number of complete configurations.',42:'Symbolic reachability/yes-no, not count.',
 43:'Integer population equation, not configuration count.',47:'Missing prior game rules; incomplete question.',
 48:'Extremal boundary size, not configuration count.',49:'Symbolic maximum with proof.',50:'Maximum number of equal jars, not rectangular configurations.',
 51:'Piecewise function equation; array is LaTeX layout.',53:'Bacteria cells are not board cells.',
 54:'One-dimensional coin sequence, outside spatial board workload.',55:'Phone time digits, outside board workload.'}
CONTROL_EXCLUDE={3:'Public text says positive integers yet explicitly includes0; intended population not unambiguous, excluded before scoring.',
 6:'Exact probability numerator/denominator exceeds existing256-character answer contract; no scoring/cap changes.',
 7:'Symbolic n-dependent expected value, not exact scalar.',9:'Missing town/goon game rules.',10:'The dataset problem is a worked answer, not the original question.'}


def references():
    result={}
    def put(rank,answer,method):result[('related',rank)]=(str(answer),method)
    wins=[set(x) for x in [(0,1,2),(3,4,5),(6,7,8),(0,3,6),(1,4,7),(2,5,8),(0,4,8),(2,4,6)]]
    n=0
    for c in combinations(range(9),3):
        C=set(c)
        if C not in wins:continue
        for a in combinations(set(range(9))-C,3):
            A=set(a);B=set(range(9))-C-A
            n+=A not in wins and B not in wins
    put(2,n,'Enumerate all labeled final boards with3 cells per player; C must form a line and neither A nor B may form one. Thus no earlier winner. Placements, not move-order permutations.')
    lengths=set()
    points=set(product(range(5),repeat=2))
    for x,y in points:
        for u,v in points:
            dx,dy=u-x,v-y
            if not(dx or dy):continue
            if (x-dy,y+dx) in points and (u-dy,v+dx) in points:lengths.add(dx*dx+dy*dy)
    put(4,len(lengths),'Enumerate rotated lattice squares inside0..4 coordinates; congruence classes identified by exact squared side length: '+str(sorted(lengths)))
    put(5,sum(all(bits[a]!=bits[b] for a,b in [(0,1),(0,2),(1,3),(2,3)]) for bits in product([0,1],repeat=4)),
        'Enumerate all16 binary colorings of the complete2x2 diagram and check shared edges.')
    put(7,2**35,'XOR row/column switch map has kernel consisting of all-off and all-on switch sets, exactly two preimages per configuration; 36 switches. Different rule from TRAIN AND switches, not a parameter rewrite.')
    put(26,Fraction(sum(abs(a-c)<4 and abs(b-d)<4 for a,b,c,d in product(range(5),repeat=4)),625),
        'Enumerate625 ordered independent placements of two4x4 squares using top-left positions0..4. Interiors overlap iff both coordinate gaps<4; coincident placements allowed.')
    good=sum(all(not all(mask>>i&1 for i in [3*r+c,3*r+c+1,3*r+c+3,3*r+c+4]) for r,c in product(range(2),repeat=2)) for mask in range(512))
    frac=Fraction(good,512)
    put(29,frac.numerator+frac.denominator,'Enumerate all512 colorings, prohibit only all-red2x2 blocks. Reduced probability='+str(frac)+'. Related to TRAIN local-pattern task, but different forbidden pattern, dimensions and objective; no known same original.')
    put(30,Fraction(2*comb(1002,2),comb(2004,2)),'Count horizontal intervals entirely to either side of the central shaded column; three possible vertical intervals cancel. Full Asymptote and textual center definition retained.')
    shapes=set()
    for mask in range(1,64):
        S={(i//2,i%2) for i in range(6) if mask>>i&1};r=min(x for x,y in S);c=min(y for x,y in S)
        shapes.add(tuple(sorted((x-r,y-c) for x,y in S)))
    put(33,len(shapes),'Enumerate63 nonempty button subsets and normalize translation only. Lit points retain visible up/down and left/right; rotations are not identified. Dataset solution agrees with this observation convention.')
    put(36,11**2,'The11 internal horizontal grid lines cross11 internal vertical grid lines. Retained despite trivial computation; no post-outcome difficulty filter.')
    # Solve the actual adjacent-difference constraints, without the dataset boundary-path derivation.
    @lru_cache(None)
    def fill(prefix):
        i=len(prefix)
        if i==25:return int(prefix[-1]==3)
        r,c=divmod(i,5)
        if i==0:return fill((-3,))
        opts=set(range(-3-(r+c),-3+(r+c)+1))
        if c:opts&={prefix[-1]-1,prefix[-1]+1}
        if r:opts&={prefix[i-5]-1,prefix[i-5]+1}
        remaining=8-r-c
        return sum(fill(prefix+(x,)) for x in opts if abs(x-3)<=remaining and (x-3-remaining)%2==0)
    put(37,fill(()),'Exact DFS over original cell integers constrained by the known two corners, adjacent differences±1 and necessary Manhattan-distance bounds.')
    adj={i:[j for j in range(16) if abs(i//4-j//4)+abs(i%4-j%4)==1] for i in range(16)}
    @lru_cache(None)
    def cycle(v,seen):
        if seen==65535:return int(0 in adj[v])
        return sum(cycle(w,seen|1<<w) for w in adj[v] if not(seen>>w&1))
    put(41,cycle(0,1),'Enumerate Hamilton cycles of the4x4 adjacency graph with fixed corner start and oriented traversal. Existing C5 Hamilton n<=12 does not automatically cover16vertices.')
    put(44,sum((r*(10-r)*c*(10-c))%2==0 for r,c in product(range(1,10),repeat=2)),
        'Each cell belongs to r(10-r)c(10-c) axis-aligned rectangles; check all81 cells.')
    @lru_cache(None)
    def moves(a,b):
        if (a,b)==(5,6):return 1
        ans=0
        for x in (a,b):
            y=b if x==a else a;z=x+2 if x+1==y else x+1
            if z<=6:ans+=moves(*sorted((z,y)))
        return ans
    put(45,moves(1,2),'Enumerate the directed acyclic state graph of two indistinguishable occupied positions, applying the public move/leapfrog rule; count complete sequences.')
    put(46,sum(v[0] not in (0,7) and v[7] not in (0,7) for v in permutations(range(8))),
        'Enumerate8! row-to-column permutations and exclude the four corner squares.')
    put(52,sum(all(sum(v[4*r+c] for r in range(4))==2 for c in range(4)) for rows in product(list(combinations(range(4),2)),repeat=4) for v in [tuple(int(c in rows[r]) for r in range(4) for c in range(4))]),
        'Enumerate6^4 binary row choices with two1s each, retain column weights2, then map0to-1. Shares a counting operation with TRAIN1563, but a distinct full natural task/objective, not an invented numeric variant.')
    @lru_cache(None)
    def tile(mask):
        if mask==(1<<24)-1:return 1
        i=next(i for i in range(24) if not(mask>>i&1));r,c=divmod(i,8);ans=0
        for j in ([i+1] if c<7 else [])+([i+8] if r<2 else []):
            if not(mask>>j&1):ans+=tile(mask|1<<i|1<<j)
        return ans
    put(56,tile(0),'Exact cover recursion: choose first empty cell and place one legal adjacent domino. Counts tilings once; no use of frozen2xn function outside its contract.')
    controls={
     1:(Fraction(sum(comb(5,k)*3**(5-k) for k in range(3,6)),sum(comb(5,k)*3**(5-k) for k in range(2,6))), 'Binomial counts conditioned on at least2As; exactly counted strings.'),
     2:(Fraction(comb(3,2),comb(5,2)),'Unordered pairs of3women among5people.'),
     4:(sum(int(str(x)[1])*int(str(x)[2])>5 for x in range(3000,10000)), 'Enumerate all7000 integers3000..9999; test middle digit product.'),
     5:(Fraction(sum(range(1,7)),6),'Exact uniform mean1..6.'),
     8:(factorial(6)//2,'Pair every schedule with swap of Smith/Jones; exactly half have the required order.'),
     11:(sum(sum(int(d)%2==0 for d in str(x))==1 for x in range(100,1000)), 'Enumerate all900 three-digit integers; zero is even.'),
     12:(59,'Independent letter/digit palindrome events have probabilities1/26 and1/10; union7/52, requested numerator+denominator59.'),
     13:(sum('7' not in str(x) and '9' not in str(x) for x in range(100,1000)), 'Enumerate all900 three-digit integers; forbid digits7and9.')}
    for rank,(value,method) in controls.items():result[('controls',rank)]=(str(value),method)
    return result


def freeze_panel():
    if (p.RUN/'Panel_Freeze.json').exists():return p.read(p.RUN/'Panel_Freeze.json')
    begin=time.monotonic();candidates=p.read(p.RUN/'selection/Public_Candidates.json');refs=references()
    selected=[x for x in candidates if x['review_rank'] in (RELATED if x['review_stratum']=='related' else CONTROLS)]
    originals=p.originals(selected);scoring={};manifest=[];reviews=[]
    from prepare_math_long_stream200 import reference
    for item in candidates:
        s=item['review_stratum'];rank=item['review_rank'];selected_set=RELATED if s=='related' else CONTROLS
        if rank>(65 if s=='related' else 15):continue
        # Ranks57..65 and controls14..15 were read in the final bounded batch, but quota was already filled.
        if rank>(56 if s=='related' else 13):reason='FULL_QUOTA_ALREADY_REACHED_IN_FIXED_ORDER; no outcome used'
        elif rank not in selected_set:reason=(EXCLUDE if s=='related' else CONTROL_EXCLUDE)[rank]
        else:reason='ACCEPT: complete natural question and independently checked full scalar reference'
        reviews.append(dict(task_id=item['task_id'],stratum=s,review_rank=rank,include=rank in selected_set,reason=reason,
            reviewer='Codex host review; zero model requests',outcome_seen=False))
        if rank not in selected_set:continue
        gold,method=refs[(s,rank)];row=originals[item['task_id']]
        raw=reference(row['solution']) if item['task_id'].startswith('math-') else reference('\\boxed{'+row['answer']+'}')
        if item['task_id']=='omni-row-2011':
            assert row['answer']=='2^{35}' and gold==str(2**35)
            canonicalization='Private exact expansion of dataset integer2^35; Actor and scalar scoring format unchanged.'
        else:
            assert raw and scalar(raw['canonical_answer'])==scalar(gold),(item['task_id'],gold,raw)
            canonicalization='Existing balanced-box scalar extraction, cross-checked against independent reference.'
        scalar(gold)
        scoring[item['task_id']]=dict(task_id=item['task_id'],gold_answer=gold,independent_method=method,
            original_answer=row.get('answer'),original_solution=row['solution'],original_record_sha256=fingerprint(row),
            canonicalization=canonicalization,reference_agrees=True,candidate_output_used=False,
            full_answer_verified=True,private_to_actor_and_teacher=True)
        manifest.append(dict(item,role='FUTURE_EVALUATION',stratum=s,
            family_group=item['family_id'],generated=False,parameter_variant=False,
            known_original_rewrite=False,source_lineage_uncertainty='No matching known original/translation/parameter rewrite. Original contest item IDs not fully recovered; dataset-record independence only.',
            reference_ref='private/Future_Scoring.json#'+item['task_id']))
    assert len(manifest)==24 and len(scoring)==24
    immutable(p.RUN/'selection/private/Host_Reviews.json',reviews)
    immutable(p.RUN/'private/Future_Scoring.json',scoring)
    immutable(p.RUN/'Future_Task_Manifest.json',manifest)
    immutable(p.RUN/'Future_Public_Tasks.json',[dict(task_id=x['task_id'],problem=x['problem']) for x in manifest])
    schedule=[]
    for i,item in enumerate(manifest):
        for group in (['B','R'] if i%2==0 else ['R','B']):
            schedule.append(dict(task_id=item['task_id'],group=group,repeat=0,sequence=len(schedule),
                episode_id=p.RUN.name+'/future/'+item['task_id']+'/'+group,stratum=item['stratum'],family_id=item['family_id']))
    immutable(p.RUN/'Future_Schedule.json',schedule)
    result=dict(tasks=24,related=16,controls=8,natural_records=24,generated=0,pure_parameter_tests=0,
        known_distinct_text_families=24,fully_verified_original_contest_families=None,
        full_public_records_reviewed=80,related_reviewed=65,controls_reviewed=15,original_lineage_uncertainty=True,
        accepted_in_fixed_order=True,frozen_before_training=True,teacher_access=False,
        script_sha256=p.sha(__file__),independent_reference_seconds=time.monotonic()-begin,
        sources={name:p.sha(p.RUN/name) for name in ['Future_Search_Rules.json','Future_Task_Manifest.json','Future_Public_Tasks.json','private/Future_Scoring.json','Future_Schedule.json','selection/private/Host_Reviews.json']})
    immutable(p.RUN/'Panel_Freeze.json',result)
    return result


if __name__=='__main__':print(canonical(freeze_panel()))
