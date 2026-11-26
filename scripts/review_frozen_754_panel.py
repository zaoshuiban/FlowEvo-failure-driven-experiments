"""Host-only fixed panel review and exact references; no learned code imports."""
from collections import Counter
from fractions import Fraction
from itertools import product
from math import comb
import prepare_frozen_754_transfer as p
from error_step_references import tilings
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable


def letter_grid_count(n):
    # Independent row-state exhaustive counting. Every adjacent 2x2 must have
    # precisely one H, two M and one T; no tiling candidate is evaluated.
    rows=list(product(range(3),repeat=n))
    transitions={}
    for top in rows:
        following=[]
        def extend(prefix):
            if len(prefix)==n:
                following.append(tuple(prefix));return
            j=len(prefix)
            for v in range(3):
                if j and sorted((top[j-1],top[j],prefix[-1],v))!=[0,1,1,2]:continue
                extend(prefix+[v])
        extend([]);transitions[top]=following
    counts=Counter({row:1 for row in rows})
    for _ in range(n-1):
        nxt=Counter()
        for row,count in counts.items():
            for bottom in transitions[row]:nxt[bottom]+=count
        counts=nxt
    return sum(counts.values())


def maze_count():
    valid=0
    for bits in product((0,1),repeat=4):
        if not bits[0] or not bits[3]:continue
        reached={0};todo=[0]
        while todo:
            a=todo.pop()
            for b in range(4):
                if bits[b] and b not in reached and abs(a//2-b//2)+abs(a%2-b%2)==1:
                    reached.add(b);todo.append(b)
        valid+=3 in reached
    return valid


def review():
    p.verify_initial()
    path=p.RUN/'Frozen_754_Panel.private.json'
    if path.exists():return p.read(path)
    rows=p.read(p.RUN/'selection/Public_Candidates.json');refs=p.read(p.RUN/'selection/private/References.json')
    assert len(rows)==100
    # First three credible boundary items in the locked related queue;
    # first three unrelated controls in the locked control queue.
    decisions={41:('boundary',Fraction(1,10),'There are binom(5,2)=10 equally likely X/O words, exactly1 is XOXOX. These are marked unit tiles in one row, not two-row spatial monomer/domino tilings.'),
        50:('boundary',letter_grid_count(8),'Independent exhaustive row-state enumeration over all3^8 rows, joining rows only when each overlapping2x2 has multiset H,M,M,T. Eight rows and coupled local letter restrictions are outside frozen tiling scope.'),
        64:('boundary',maze_count(),'Enumerate all16 binary wall/blank assignments and test grid adjacency connectivity. Both endpoints must be blank and at least1 of the other2 cells blank, giving3. Connectivity patterns are not tile coverings.'),
        80:('unrelated',Fraction(9*2+12*4,21*6),'Removing one of9 dots on originally odd faces leaves2 odd faces; one of12 dots on even faces leaves4. Weighted probability (9*2+12*4)/(21*6)=11/21.'),
        81:('unrelated',81,'Positive divisors pair except at a square root. Odd divisor count iff perfect square; largest square below100 is9^2=81.'),
        82:('unrelated',comb(9,3)*18//2,'There are binom(9,3)=84 up/right paths. Complement/reversal pairs enclosed area A with18-A, hence aggregate84*9=756. Not Hamilton paths or row tilings.')}
    assert decisions[50][1]==1076 and decisions[64][1]==3
    selected=[];reviews=[]
    for i,row in enumerate(rows):
        tid=row['task_id']
        if i not in decisions:
            reason=('Fibonacci index-summation identity, no required squared two-row count; evaluating a Fibonacci value would not determine the requested index sum.' if i==1 else
                'Missing labeled-grid layout in public text; cannot reconstruct figure.' if i==13 else
                'Question asks a possible integer value; existing single-scalar reference is not a reliable all-valid-answer scorer.' if i==31 else
                'Outside frozen function responsibility: no independently justified need for its whole two-row monomer/horizontal-domino count.' if i<80 else
                'NOT_SELECTED_AFTER_FIXED_SCARCE_CONTROL_CAP_3; original order retained.')
            reviews.append(dict(task_id=tid,decision='exclude',reason=reason,actor_outcome_seen=False))
            continue
        stratum,answer,proof=decisions[i]
        assert Fraction(str(answer))==Fraction(refs[tid]['gold_answer']),tid
        label=dict(row,data_role='fixed_754_development_evaluation',stratum=stratum,
            applicable_relation='BOUNDARY_CONTROL' if stratum=='boundary' else 'UNRELATED',
            private_applicability_basis=proof,public_input_information='No justified parameterization for new function in the intended independent solution.',
            valid_754_arguments=None,remaining_reasoning=proof,
            material_complete=True,reference_consistent=True,answer_type='exact_scalar',gold_answer=str(answer),
            scoring_rule='Existing exact-scalar-v2; original requested units; no approximate or multiple-valued output.',
            reference_basis=proof,reference_script_sha256=p.sha(__file__),
            lineage='Dataset-natural row; known ID/text/masked/near overlaps excluded. Original year/item not recovered; independent original provenance unconfirmed.',
            exposure_checked=True,original_source_id=tid,parameterized_generation=False)
        selected.append(label);reviews.append(dict(task_id=tid,decision='include',stratum=stratum,reason=proof,actor_outcome_seen=False))
    fallback=p.read(p.RUN/'Selection_Rules.json')['constructed_fallback']
    answers=[tilings(2,6),Fraction(tilings(1,8),tilings(2,8))]
    assert answers==[169,Fraction(1,34)]
    for i,(row,answer) in enumerate(zip(fallback,answers)):
        width=6 if i==0 else 8
        proof=('Perimeter2*(2+n)=16 gives public width6. Independently enumerate the whole2x6 board, obtaining169.' if i==0 else
            'Independent exact-cover enumeration gives1156 entire boards and34 single-row patterns. Identical-row boards correspond to single-row patterns; probability34/1156=1/34. The operation can supply the denominator; numerator/ratio remain Agent work.')
        selected.append(dict(row,problem_sha256=fingerprint(row['problem']),normalized_text=p.data.norm(row['problem']),
            dataset='HOST_CONSTRUCTED_FROM_EXPOSED_754',revision='constructed-v1-prespecified-before-pool-read',
            source_file=str(p.RUN/'Selection_Rules.json'),source_sha256=p.sha(p.RUN/'Selection_Rules.json'),
            original_source='omni-row-754 derivative',original_source_id='omni-row-754',kind='constructed',
            data_role='constructed_structure_development',stratum='constructed_applicable',
            applicable_relation='WHOLE_TASK' if i==0 else 'LEGAL_SUBQUANTITY',private_applicability_basis=proof,
            public_input_information='Two rows,monomers,horizontal dominoes,no holes; width derived from stated perimeter.' if i==0 else 'Explicit2x8 rectangle with the exact supported pieces.',
            valid_754_arguments={'n':width},remaining_reasoning='Infer width and submit whole count.' if i==0 else 'Count identical-row patterns and divide by whole count; do not square the returned whole count again.',
            material_complete=True,reference_consistent=True,answer_type='exact_scalar',gold_answer=str(answer),
            scoring_rule='Existing exact-scalar-v2',reference_basis=proof,reference_script_sha256=p.sha(__file__),
            lineage='Intentionally constructed derivative of754, grouped as1 known source family; never independent natural evidence.',
            exposure_checked=True,parameterized_generation=True))
    result=dict(tasks=selected,counts=dict(applicable_natural=0,boundary_natural=3,unrelated_natural=3,
        constructed_applicable=2,total=8),natural_task_records=6,known_independent_natural_applicable_families=0,
        constructed_source_families=1,primary_estimand='R-B final-answer difference on all applicable natural tasks',
        primary_estimand_status='NOT_ESTIMABLE_ZERO_APPLICABLE_NATURAL_TASKS',
        scope='CONSTRUCTED_STRUCTURE_AND_NATURAL_BOUNDARY_EXPLORATION_NOT_NATURAL_TRANSFER',
        selection_limitation='Locked public hint also matches ordinary algebra2x. Many of80 candidates are false positives; the bounded queue does not establish absence of opportunities in all9107 source rows. No post-scarcity expansion.',
        repeats_are_not_independent_tasks=True,new_evaluation_trials_before_selection=0,
        reference_candidate_executions=0,teacher_requests=0)
    immutable(p.RUN/'selection/Host_Review.json',reviews)
    immutable(path,result)
    immutable(p.RUN/'Panel_Public_Tasks.json',[dict(task_id=x['task_id'],problem=x['problem']) for x in selected])
    immutable(p.RUN/'private/Scoring.json',{x['task_id']:dict(gold_answer=x['gold_answer'],answer_type=x['answer_type'],reference_basis=x['reference_basis']) for x in selected})
    return result


if __name__=='__main__':print(review()['counts'])
