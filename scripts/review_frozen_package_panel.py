"""Private host panel review: independent references, never an Actor adapter."""
import collections
import itertools
import math
from fractions import Fraction
import prepare_frozen_package_transfer as p
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable

def prime(x):return x>=2 and all(x%d for d in range(2,math.isqrt(x)+1))
def factors(n):
    # Independent divisor enumeration, not import/execution of any candidate.
    ds={d for i in range(1,math.isqrt(n)+1) if n%i==0 for d in (i,n//i)}
    ps=sorted(x for x in ds if prime(x));result=[]
    for x in ps:
        k=0;power=x
        while n%power==0:k+=1;power*=x
        result.append([x,k])
    assert math.prod(x**k for x,k in result)==n
    return result
def tau(n):return math.prod(e+1 for _,e in factors(n))
def grid(n):return sum(math.comb(n-k,k) for k in range(n//2+1))

def review():
    p.verify_initial()
    rows=p.read(p.RUN/'selection/Public_Candidates.json')
    byid={x['task_id']:x for x in rows};q=p.read(p.RUN/'selection/Review_Queues.json')
    refs=p.read(p.RUN/'selection/private/References.json')
    cards=p.enhanced()[2:];op={c['helper_name']:c['primitive_id'] for c in cards}
    facts={
        7:([10],48,'TRIVIAL','Factor the required divisor count 10 into 2*5; exponent patterns are 9 or (4,1). Compare 2^9 and 2^4*3. This tiny factorization may not merit a call.'),
        17:([12],496,'TRIVIAL','Choose exponent n=15. For bases <=15 compare prime powers with two-prime bases; base12 has exponents(2,1), giving(30+1)(15+1)=496. Tool only checks the selected base; optimization remains.'),
        25:([729],27,'AUXILIARY','Divisor product is n^(tau(n)/2)=729=3^6. Hence n=3^a and a(a+1)=12, so a=3 and n=27.'),
        27:([159137],14,'KEY_COMPUTATION','159137=11*17*23*37. Sort distinct primes and subtract 37-23=14.'),
        29:([15],8,'TRIVIAL','15=3*5 is square-free. 15n square iff n=15k^2. floor(sqrt(1000/15))=8.'),
        42:([43,45],3,'TRIVIAL','Odd sum87 implies odd positive difference. Difference1 requires43 and44, but43 is prime. Difference3 gives42 and45, both composite; factor43 and45 if needed,42 is visibly even.'),
        47:([101101101101],9901,'KEY_COMPUTATION','Divisor enumeration and independent primality checks yield7*11*13*101^2*9901. Largest prime is9901.'),
        53:([4],18,'TRIVIAL','Area=perimeter gives(a-2)(b-2)=4. Positive distinct dimensions imply offsets1,4, dimensions3,6, perimeter18. Factor4 only supports enumeration.'),
        60:([42,72],7,'TRIVIAL','Prime exponents give gcd(42,72)=6. Distinct side multiples differ by at least6, so third side>=7. Witness210,216,7 attains7.'),
        61:([150280],37,'KEY_COMPUTATION','150280=2^3*5*13*17^2. Sum distinct bases2+5+13+17=37.'),
        69:([9],43,'TRIVIAL','For n=3^a*m with3 not dividingm, lcm(n,9)=3^max(a,2)*m. Need m square and a even or1. Count31 squares plus18-6=12 numbers3k^2 with3 not dividingk; total43.')
    }
    selected={};reference_checks=[]
    def accept(tid,stratum,answer,derivation,applicable=None):
        assert Fraction(str(answer))==Fraction(refs[tid]['gold_answer']),('REFERENCE_MISMATCH',tid,answer)
        labels={c['primitive_id']:dict(status='NOT_APPLICABLE',reason='No required prime-exponent decomposition, unweighted2xn perfect matching, or <=12-vertex visit-each-once ordering in this independent solution. Incidental arithmetic is not a relevance label.') for c in cards}
        if applicable:
            for entry,data in applicable.items():labels[op[entry]]=dict(status='APPLICABLE',**data)
        selected[tid]=dict(task_id=tid,decision='include',primary_stratum=stratum,
            material_complete=True,unique_exact_scalar=True,reference_consistent=True,
            independent_solution=derivation,independent_answer=str(answer),
            reference_scope='Private pre-run exact derivation; no learned module, Actor trial or future feedback to acquisition.',
            lineage_review='Versioned natural dataset row; old IDs/text/number-mask/near families excluded. Original contest/year/item not fully recoverable; no claim of pretraining absence or proven absolute independence.',
            operation_applicability=labels,reason='Independent exact reference and contract mapping reviewed.')
        reference_checks.append(dict(task_id=tid,computed=str(answer),dataset_reference=refs[tid]['gold_answer'],passed=True))
    for i,(inputs,answer,level,proof) in facts.items():
        tid=q['factor'][i];values=[factors(n) for n in inputs]
        assert all(1<=n<=10**32-1 and all(x<=1000000 for x,_ in v) for n,v in zip(inputs,values))
        accept(tid,'bounded_prime_factorization',answer,proof,{'factorize':dict(
            reason=proof,importance=level,required_intermediate='Prime bases and exponents of the listed integer(s).',
            private_example_arguments=[dict(n=n,bound=1000000) for n in inputs],
            independent_expected_values=values,remaining_reasoning=proof,within_contract=True,
            workload='All actual factors <=9901; trial division stops after complete factorization, within existing bounded resources. No arbitrary-large-prime guarantee.')})
    # Independent final-answer computations; no candidate invocation.
    assert next(n for n in range(1,49) if tau(n)==10)==48
    assert max(math.prod(15*e+1 for _,e in factors(b)) for b in range(1,16))==496
    assert math.prod([1,3,9,27])==729
    assert sum(math.isqrt(15*n)**2==15*n for n in range(1,1001))==8
    assert min(abs(a-(87-a)) for a in range(1,87) if not prime(a) and a>1 and 87-a>1 and not prime(87-a) and a!=87-a)==3
    assert sum(math.isqrt(math.lcm(n,9))**2==math.lcm(n,9) for n in range(1,1001))==43
    # Equivalent recurrence is proved, not guessed from a tiling keyword.
    accept('math-train-intermediate_algebra-920','grid_2xn_perfect_matching_count',grid(15),
        'Modulo x^2-x-1, x^k=F_k*x+F_(k-1). Domino matchings D_n have D0=D1=1 and Dn=Dn-1+Dn-2, hence D15=F16=987 and D16=F17=1597. Coefficient equations1597a+987b=0 and987a+610b=-1 givea=987,b=-1597; coefficient determinant=1597*610-987^2=1 by Cassini. No graph solver for arbitrary polynomials is claimed.',
        {'count_perfect_matchings_2xn':dict(reason='Explicit recurrence identity converts the coefficient computation into valid2xn counts.',
            importance='AUXILIARY',required_intermediate='F16 and optionally F17.',
            private_example_arguments=[dict(n=15),dict(n=16)],independent_expected_values=[grid(15),grid(16)],
            remaining_reasoning='Actor must derive the quotient recurrence and coefficient equations; no adapter supplied.',within_contract=True)})
    accept('omni-row-754','grid_2xn_perfect_matching_count',grid(10)**2,
        'Each row is a length10 word of tiles of lengths1 or2, with count sum_k C(10-k,k)=89. Bijection: monomer -> vertical domino column; horizontal1x2 -> pair of horizontal dominoes in2xn. Rows in the original2x10 board are independent, so89^2=7921.',
        {'count_perfect_matchings_2xn':dict(reason='Auditable length1/2 composition to2xn domino bijection, followed by independent-row product.',
            importance='AUXILIARY',required_intermediate='Number of one-row monomer/horizontal-domino tilings.',
            private_example_arguments=[dict(n=10)],independent_expected_values=[grid(10)],
            remaining_reasoning='Establish the bijection and square one returned count for two independent rows.',within_contract=True)})
    control={
        0:(3,'Substitute x=3-3y and solve the four sign cases of |x|=|y| +/-1. Unique pairs are(0,1),(-3,2),(3/2,1/2).'),
        1:(84,'Enumerate the C(10,5) binary words with five ups and five rights; exclude words containing000 or111. This uses history and a fixed balance, not ordinary Hamilton paths or unrestricted1/2 compositions.'),
        2:(6,'Let BC=t, AB=3-t, CD=4-t, AD=7-t. (3-t)(4-t)=t(7-t) gives t=1 or6; interval0<t<3 selects1, soAD=6.'),
        3:(568,'Enumerate ordered positive side quadruples summing32 with each side<16, and quotient cyclic rotations only. Each nondegenerate side sequence determines a convex cyclic quadrilateral; reflections are distinct unless a rotation coincides.'),
        4:(5,'Denominator has no real zero iff b^2<32; greatest integer is5.'),
        5:(sum(2012//d for d in range(1,2013)),'Independent exact sum of floor(2012/d), d1..2012. Dataset prose only approximates, but the independent exact calculation confirms15612. No single bounded factorization computes this aggregate.'),
        6:(-14,'Use the public binary operation definition: (-2)*(3+1)+(-2)*3=-14.'),
        7:(28,'Identical independent dice imply p1=1/5,p6=1/10. Remaining mass7/10 concentrated equally on a complementary pair gives max2*(1/50+49/400)=57/200. floor100p=28.'),
        8:(Fraction(1,668),'Cancel adjacent numerator/denominator factors in product1/2*2/3*...*667/668.'),
        9:(13,'Squared distance is5^2+12^2=169, positive distance13 units.'),
        10:(Fraction(13,17),'After first card,39 of51 remaining cards have a different suit;39/51=13/17.'),
        11:(7,'2n-7=3 or-3 givesn5 or2, sum7.'),
        13:(3,'1/x=5/6-1/2=1/3, sox=3, nonzero.'),
        14:(315,'Enumerate a,b,c,d in1..8 with sum16; equivalently C(15,3)-4*C(7,3)=315.'),
        15:(13,'Exact integer sum of factorials1..100 modulo100 is13. Terms n>=10 vanish modulo100 by two factors5 and at least two factors2.'),
        18:(Fraction(1,9),'Let(a,b,c)=(P1,Pa,Pb). Equating requiresc=-b, b=a^3+ab+c, b^2(a+1)=0. Solutions(0,0,0),(-1,-1/3,1/3) give P(c)=0 or1/9.'),
        19:(-3,'Subtract equations to geta+b=1; first gives4b=8, soa=-1,b=2 and a-b=-3.'),
        22:(Fraction(7,5),'Denominator5x-7=0 at7/5, numerator nonzero there; vertical asymptote.'),
        23:(8,'Enumerate integers-11..11 and check strict product<0; solutions-11,-10,-9,-3,-2,-1,0,1.'),
        24:(3,'The two log(x-2) terms cancel. 2log5(x^3-2)=4, sox^3=27 andx=3 satisfiesx>2.'),
        25:(2,'Pressure*volume is constant. 5*2.28/5.7=2 kPa, requested unit fixed.'),
        26:(math.comb(14,6),'Choose6 distinct people from14; binomial coefficient3003. No <=12 vertex Hamilton encoding or2xn matching correspondence supplied by the task.'),
        28:(4,'Expansion coefficients1,6,15,20,15,6,1; odd bases leave parity unchanged; four odd coefficients.'),
        29:(69,'xy=6 and(xy+1)(x+y)=63 givex+y=9. Squared sum81-12=69.')}
    assert len(control)==24
    assert sum('000' not in ''.join(w) and '111' not in ''.join(w) for w in itertools.product('01',repeat=10) if w.count('1')==5)==84
    quads=set()
    for a,b,c in itertools.product(range(1,16),repeat=3):
        d=32-a-b-c
        if 1<=d<16:
            s=(a,b,c,d);quads.add(min(s[i:]+s[:i] for i in range(4)))
    assert len(quads)==568
    assert sum(sum(t)==16 for t in itertools.product(range(1,9),repeat=4))==315
    assert sum(math.factorial(n) for n in range(1,101))%100==13
    assert sum((n-2)*(n+4)*(n+8)<0 for n in range(-11,12))==8
    for i,(answer,proof) in control.items():accept(q['control'][i],'control',answer,proof)
    # Every screen decision is retained; exclusion is not a claim of algorithm failure.
    excluded_factor={
        0:'Symbolic unspecified n; factorization interface needs a concrete integer.',
        1:'Infinite digit-length argument and witness construction; no fixed bounded factorization covers the required universal step.',
        2:'Prime factors are already specified; geometric-series evaluation is the missing operation.',
        3:'Aggregate square-free count over49 inputs; no demonstrated useful <=2-call factorization reduction.',
        4:'Polynomial divisibility, not integer factorization; same new-pool polynomial family as920, only920 retained.',
        5:'Algebraic conjugates and Vieta; no required prime-exponent input.',
        6:'Global LCM optimization; no established useful <=2-call intermediate, applicability uncertain.',
        8:'Conservative near-family exclusion: exposed problem counting integers<100 coprime to200. Original relation unresolved; no claim these are the same contest item.',
        9:'Residue-pair counts, not a prime decomposition problem.',
        10:'Inverse divisor-sum search; no fixed directly useful <=2-call reduction established.',
        11:'Polynomial roots and coefficient test, not integer factorization.',
        12:'Last-three-digit modular enumeration, not decomposition.',
        13:'Dataset derivation contains an algebra error and unsupported uniqueness assertion; no trusted complete proof.',
        14:'Aggregate pair gcd enumeration, no needed concrete prime-exponent call established.',
        15:'9x9 overlapping subgrid constraints; neither2xn matchings nor Hamilton paths.',
        18:'Conservative whole-question-template proximity to exposed GCD questions; original-contest relation unresolved.',
        19:'Completing a polynomial square, not integer factorization.',
        20:'Interval and divisibility calculation; no prime decomposition needed.',
        21:'Linear Euclidean combination bounds the GCD; no concrete factoring step needed.',
        22:'Count square/cube powers by roots and inclusion-exclusion, not decomposition.',
        23:'Conservative near-parameter-family exclusion: exposed identical distinct-positive-factor-count template for1100.',
        24:'Expected-value recurrence; rational arithmetic alone not factorization demand.',
        26:'Cycle-cover and residue-class constraints, not supported2xn matching or Hamilton path.',
        28:'Full prime factorization is already given; tool would only repeat supplied information.',
        30:'Digit modular constraints; decomposition not a missing operation.',
        31:'Multiple prime-prefix checks; no established complete useful <=2-call plan.',
        32:'Square dihedral orbits; not2xn matching or a visit-each-once path.',
        33:'Palindrome digit search and congruence, no new factorization intermediate.',
        34:'Aggregate iterated divisor counts over50 inputs; no demonstrated useful <=2-call reduction.',
        35:'Aggregate prime/prime-square classification over2..50; no demonstrated <=2-call factoring reduction.',
        36:'Conservative near-family exclusion: exposed positive-divisor-sum question for1184.',
        37:'LCM55 and small interval enumeration; factors5 and11 already specified.',
        38:'Polynomial perfect-square identity.',
        39:'Power-tower/factorial comparison lies outside actual bounded factoring resources.',
        40:'Asymptotic polynomial divisibility; not bounded integer factoring.',
        41:'Coin distribution convolution; rational arithmetic is not standalone prime-exponent demand.',
        43:'Divisibility-poset permutations on25 items, outside Hamilton and not grid matching.',
        44:'Residue-class subset counts, not prime decomposition.',
        46:'Conservative near-family exclusion: exposed perfect-square-divisor template for2^5*3^6.',
        48:'Line/parabola geometry; no supported count or factoring intermediate.',
        49:'Prime digits are just2,3,5,7; no nontrivial factorization input.',
        50:'Universal polynomial compositeness identity, not bounded numerical factoring.',
        51:'Conservative near-family exclusion: exposed positive-divisor-sum template for1184; same reviewed family as714.',
        52:'CRT of already specified prime squares; factoring does not solve CRT.',
        54:'All prime exponents already supplied.',
        55:'Nearest integer multiple via division, not prime decomposition.',
        56:'Same new-pool divisor-sum-of24 problem as732, also conservative old-family exclusion.',
        57:'Conservative exposed divisor-count parameter-template family.',
        58:'Infinite-series residue transformation, not bounded integer factorization.',
        59:'Universal additive coprime representations; no proven small-call reduction.',
        62:'Square-free monomials correspond to matchings of K8 of varying sizes, not2xn perfect matching.',
        63:'Squared coordinate distance; no decomposition intermediate.',
        64:'Prime factorization already supplied.',
        65:'Hamilton cycle count would require endpoint restriction/edge-removal reasoning and additional verification; existing path counter not assumed to count cycles.',
        66:'Shortest-path distances on16 vertices, outside Hamilton range and different quantity.',
        67:'Polynomial coefficient matching, not integer factoring.',
        68:'Hypergeometric allocation, not2xn graph matching; no required prime-exponent step.',
        70:'Tournament meeting probability, not grid matching or bounded Hamilton paths.',
        71:'Polynomial square identity.',
        72:'Conservative near-family exclusion with exposed coprime-count panel and reviewed count-probability8; no independently recovered original-item lineage.',
        73:'Digit modular equation, not factoring.',
        74:'Global minimum of cycle-adjacent gcd assignments; no demonstrated bounded-call mapping.',
        75:'Public question refers to a missing displayed magic square.',
        76:'Symbolic gcd constraints; concrete useful factoring mapping not established.',
        77:'Modular exponent residue count; listed primes already given.',
        78:'Quadratic integer-root count; consecutive-product enumeration, not numerical factoring.',
        79:'Abstract sets of unspecified prime factors; no concrete factorization input.'}
    exclusions={q['factor'][i]:v for i,v in excluded_factor.items()}
    for tid in q['grid']:
        if tid not in selected:
            exclusions.setdefault(tid,'Public expression/room/shape keyword does not define a2xn perfect matching; no independently justified conversion. Not admitted to a related stratum.')
    for i,reason in {
        12:'Hamilton K4 counts labeled orders, followed by division by2!*2!; cannot assert no increment use.',
        16:'Concrete gcd(55,260) can use factorization; outside predeclared related hint queue and not a clean control.',
        17:'Hamilton K6 returns720; subtract identity permutation. Not an inapplicable control.',
        20:'Public problem allows k8,10,12,14 but scalar reference is12 only; missing options, not reliable single-reference scoring.',
        21:'Supplied derivation asserts60 without a proof; independent exact minimality reference unavailable.',
        27:'Fano table is undefined in public text; necessary prior context missing.'
    }.items():exclusions[q['control'][i]]=reason
    reviews=[]
    for row in rows:
        tid=row['task_id']
        reviews.append(selected.get(tid,dict(task_id=tid,decision='exclude',
            review_state='PUBLIC_REVIEWED' if tid in exclusions else 'NOT_ASSESSED',
            reason=exclusions.get(tid,'Outside bounded full-review queues or control quota already filled; no applicability claim.'))))
    assert len(selected)==37 and len(reviews)==600
    immutable(p.RUN/'selection/private/Host_Panel_Review.json',reviews)
    immutable(p.RUN/'selection/private/Independent_Reference_Checks.json',dict(
        references=reference_checks,host_script_sha256=p.sha(__file__),new_candidate_executions=0,
        no_answers_or_mappings_to_actor=True))
    print(dict(selected=len(selected),strata=dict(collections.Counter(x['primary_stratum'] for x in selected.values())),
        publicly_reviewed=len(set(exclusions)|set(selected)),original_contest_identity_fully_confirmed=0))

if __name__=='__main__':review()
