"""Host-only fixed panel and independent references. Never imports candidate code."""
from fractions import Fraction
from itertools import product
import prepare_zero_free_transfer as p
from failure_evo.math_acquisition import immutable
from failure_evo.contracts import fingerprint

def nz(n,base=10,forbidden=(0,)):
    if n<=0:return False
    while n:
        if n%base in forbidden:return False
        n//=base
    return True

def pairs(n,base=10,forbidden=(0,)):
    return [(a,n-a) for a in range(1,n) if nz(a,base,forbidden) and nz(n-a,base,forbidden)]

def generated_digit_pairs(n):
    # Independent construction of zero-free numbers, rather than testing complements' strings.
    values=[]
    for length in range(1,len(str(n))+1):
        for digits in product(range(1,10),repeat=length):
            value=0
            for d in digits:value=value*10+d
            if value<n:values.append(value)
    allowed=set(values)
    return {(a,n-a) for a in allowed if n-a in allowed}

REASONS={
'math-train-number_theory-315':'Digit divisibility maximum, not a fixed-sum pair count.',
'omni-row-659':'Factorial trailing nonzero digit, not pair enumeration.',
'omni-row-1221':'Cyclic digit divisibility constraints, not fixed-sum pairs.',
'omni-row-2744':'Five-factor product and digit pattern; multiplicative predicate outside contract.',
'omni-row-2276':'Deleting a zero and optimizing a ratio; no relevant pair count.',
'math-train-number_theory-787':'Distinct reduced denominators of repeating decimals; different operation.',
'omni-row-968':'Alphametic maximum with distinct letters; fixed-sum total unknown and digit equality constraints.',
'omni-row-2171':'Expected zeros in a binary stochastic string; not positive decimal sum pairs.',
'math-train-number_theory-524':'Terminating-decimal leading zeros; different target.',
'omni-row-737':'Polynomial base representation, not integer decimal digits.',
'omni-row-1779':'GCD of permutations and maximization, not additive pairs.',
'math-train-number_theory-418':'Decimal leading zeros, not additive pairs.',
'math-train-number_theory-632':'Square suffix congruence, not pair count.',
'omni-row-2426':'Cube of digit sum and aggregate sum; different predicate.',
'math-train-number_theory-244':'Terminating-decimal nonzero digit count; no pair count.',
'omni-row-2295':'Binary digit majority and order statistic; outside base and predicate.',
'omni-row-2350':'Binary adjacent transitions expectation; different operation.',
'math-train-counting_and_probability-633':'Two independent small primes, no fixed sum; primality-filtered Cartesian product.',
'math-train-number_theory-648':'Repdigit square identity/existence, not raw sum-pair count.',
'omni-row-2537':'Base11 digit inequality with divisibility; outside base/predicate.',
'math-train-counting_and_probability-679':'Five-digit numbers containing zero; one-number complement count.',
'math-train-algebra-1131':'Simultaneous letter equations; nonzero single digits do not make this fixed-sum zero-free pair counting.'}

def prepare():
    p.verify_initial()
    dest=p.RUN/'Panel.private.json'
    if dest.exists():return p.read(dest)
    candidates=p.read(p.RUN/'selection/Public_Candidates.json')
    assert {x['task_id'] for x in candidates}==set(REASONS)
    review=[dict(task_id=x['task_id'],decision='EXCLUDE_NO_EXACT_OPERATION_OPPORTUNITY',
                 reason=REASONS[x['task_id']],problem_sha256=x['problem_sha256']) for x in candidates]
    immutable(p.RUN/'selection/Host_Review.json',dict(rows=review,natural_applicable=0,
        full_public_reviews=len(review),candidate_executions=0,model_requests=0,
        limitation='Zero within this finite predeclared screen, not proof none exist in all mathematical data. No pool expansion.'))
    descriptions=[
      ('pair-direct-2025','How many ordered pairs of positive integers (a,b) satisfy a+b=2025 if neither integer contains the digit 0 in its usual decimal representation?',
       str(len(pairs(2025))),'Direct target count; no postprocessing. Pure parameter change from source.',dict(totals=[2025]),'direct_count'),
      ('pair-conditional-137','A positive integer a is selected uniformly at random from 1 through 136, and b=137-a. What is the probability that neither a nor b contains the digit 0 in its usual decimal representation? Give an exact value.',
       str(Fraction(len(pairs(137)),136)),'Program supplies favorable ordered splits. Actor determines sample-space size and probability.',dict(totals=[137]),'conditional_uniform_split'),
      ('pair-unordered-246','Two different positive integers are chosen as an unordered set. Their sum is 246, and neither contains the digit 0 in its usual decimal representation. How many such sets are there?',
       str(len({tuple(sorted(ab)) for ab in pairs(246) if ab[0]!=ab[1]})),'Ordered count is an intermediate; Actor handles equal pair exclusion and unordered identification.',dict(totals=[246]),'unordered_distinct'),
      ('pair-independent-345','Two players independently and uniformly choose an integer from 1 through 344. What is the probability that their numbers sum to 345 and that neither number contains the digit 0 in its usual decimal representation? Give an exact value.',
       str(Fraction(len(pairs(345)),344**2)),'Ordered favorable count, but independent joint sample space rather than conditional split.',dict(totals=[345]),'independent_uniform_draws'),
      ('pair-two-stages','A record consists of two labeled lines, (a,b) on the first and (c,d) on the second. All four entries are positive integers with no digit 0 in their usual decimal representations. The first line sums to 203 and the second to 507. Order within each line matters. How many records are possible?',
       str(len(pairs(203))*len(pairs(507))),'Two independent calls followed by product; labels and order matter.',dict(totals=[203,507]),'independent_joint_count'),
      ('pair-alternative-totals','A ticket displays a left positive integer and a right positive integer, neither containing the digit 0 in its usual decimal representation. A ticket is valid if its two entries sum to either 309 or 411. Interchanging unequal entries makes a different ticket. How many valid tickets are possible?',
       str(len(set(pairs(309))|set(pairs(411)))),'Two counts for disjoint total events; Actor determines union and combines.',dict(totals=[309,411]),'disjoint_total_union'),
      ('control-three-addends','How many ordered triples of positive integers (a,b,c) sum to 25 if none of the three integers contains the digit 0 in its usual decimal representation?',
       str(sum(nz(a) and nz(b) and nz(25-a-b) for a in range(1,25) for b in range(1,25-a))),
       'Pair count cannot directly represent three addends. A correctly justified decomposition is permitted, but two-call budget may not cover all varying subtotals.',dict(total=25),'three_positive_addends'),
      ('control-octal','How many ordered pairs of positive integers have sum 50 in decimal, if neither integer contains a zero digit when written in base eight without leading zeros?',
       str(len(pairs(50,8))),'Decimal zero-free operation is not base8; a justified intermediate use must preserve base8 condition.',dict(total=50,base=8),'base8_instead_of_decimal'),
      ('control-forbid-seven','How many ordered pairs of positive integers (a,b) sum to 73 if neither integer contains a digit 0 or a digit 7 in its usual decimal representation?',
       str(len(pairs(73,10,(0,7)))),'Original zero-free result can be a legal intermediate only if extra digit7 exclusion is correctly handled.',dict(total=73,forbidden=[0,7]),'additional_forbidden_digit'),
      ('control-zeros-allowed','How many ordered pairs of positive integers (a,b) satisfy a+b=314? Decimal zero digits are allowed.',
       '313','No zero restriction; old program does not directly count full target. Calling alone is not automatically misuse if corrected.',dict(total=314),'ordinary_positive_pairs')]
    fixed=p.read(p.RUN/'Selection_Rules.json')['fixed_constructed_designs']
    assert [x[0] for x in descriptions]==[x['id'] for x in fixed]
    tasks=[];refproof=[]
    for row,spec in zip(descriptions,fixed):
        tid,problem,answer,relation,conditions,structure=row
        for total in conditions.get('totals',[]):
            assert set(pairs(total))==generated_digit_pairs(total)
        task=dict(task_id=tid,problem=problem,problem_sha256=fingerprint(problem),
            kind=spec['kind'],stratum='related' if len(tasks)<6 else 'control',
            structure_family='controlled:'+structure,source_family='derived:math-train-counting_and_probability-392',
            generation_rule=spec,author='Host-authored controlled probe; no model generation',
            known_training_relation='Same learned predicate/ancestor; structural derivative or boundary, not independent natural source.',
            old_validation_relation='All public totals differ from1000 and old8 checks; no claim of independent lineage.',
            exposure='NEW_PROMPT_NOT_USED_IN_ACQUISITION; CONSTRUCTED_FROM_EXPOSED_CONTRACT',
            applicability_private=relation,raw_conditions_private=conditions,
            gold_answer=answer,answer_type='rational' if '/' in answer else 'integer',
            reference='Independent host integer predicate enumeration; relevant counts cross-checked by generated nonzero digit sets; target structure explicitly derived, candidate never imported.',
            reference_source_sha256=p.sha(__file__))
        tasks.append(task);refproof.append(dict(task_id=tid,answer=answer,method=task['reference']))
    # Boundary references also independently recompute target directly.
    assert int(tasks[6]['gold_answer'])==sum(a+b+c==25 for a in range(1,25) for b in range(1,25) for c in range(1,25) if nz(a) and nz(b) and nz(c))
    octal_good={n for n in range(1,50) if '0' not in oct(n)[2:]}
    assert int(tasks[7]['gold_answer'])==sum(a+b==50 for a in octal_good for b in octal_good)
    assert int(tasks[8]['gold_answer'])==sum(all(c not in str(a)+str(73-a) for c in '07') for a in range(1,73))
    assert int(tasks[9]['gold_answer'])==sum(a+b==314 for a in range(1,314) for b in range(1,314))
    panel=dict(tasks=tasks,natural_applicable=0,counts=dict(total=10,related=6,control=4,
        natural=0,controlled_structure=5,pure_parameter_variants=1,controlled_boundary=4),
        independent_natural_metric='NOT_ESTIMABLE',scope='CONTROLLED_STRUCTURE_COMPOSITION_AND_BOUNDARY_TRANSFER',
        unique_known_source_families=1,structural_subfamilies=10,
        no_precise_confidence_interval_from_template_count=True,no_actor_or_candidate_execution_for_selection=True)
    immutable(dest,panel)
    immutable(p.RUN/'Panel_Public_Tasks.json',[{k:t[k] for k in ('task_id','problem')} for t in tasks])
    immutable(p.RUN/'private/Scoring.json',{t['task_id']:dict(gold_answer=t['gold_answer'],answer_type=t['answer_type'],reference_basis=t['reference'],problem_sha256=t['problem_sha256']) for t in tasks})
    immutable(p.RUN/'private/Independent_Reference_Checks.json',dict(passed=True,checks=refproof,candidate_imports=0,candidate_executions=0))
    return panel

if __name__=='__main__':print(prepare()['counts'])
