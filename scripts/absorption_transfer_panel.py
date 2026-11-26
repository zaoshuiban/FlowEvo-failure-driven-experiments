"""Host-only bounded review and independent, predeclared absorption panel.

No candidate import/execution, model request, or Actor feedback in selection.
"""
from fractions import Fraction as F
from itertools import product

import prepare_absorption_transfer as p
from reasoning_gap_references import coin_reference
from failure_evo.contracts import fingerprint
from failure_evo.math_acquisition import immutable

# Ordered full-text review of the 100 records fixed by Selection_Rules.json.
# These are contract-mapping judgments, not claims that no mathematical reduction
# could ever be invented. No selected candidate output informed this review.
REVIEW = [
('omni-row-1998','Six-outcome die and last-two-roll patterns; event depends on previous symbol, not two fixed additive jumps and periodic first hit.'),
('omni-row-1112','Single-elimination seed tournament; target is possible champions, not a first-hit probability.'),
('omni-row-2413','Permutation copying and annoyance expectation; no periodic additive walk.'),
('math-train-counting_and_probability-763','Two departures among fixed tribes; finite hypergeometric sample, no stopping walk.'),
('math-train-counting_and_probability-129','Six categorical islands and fixed visit count; three outcomes and traps, not the frozen stopping process.'),
('omni-row-1065','Last-two digits summing to prime; four outcomes and previous-digit memory, not a residue first hit of two jumps.'),
('math-train-number_theory-122','Equality of independently sampled multiples; no sequential absorption computation.'),
('omni-row-1516','Switch probabilities depend on time; finite 15-tick process, not fixed independent jump probabilities.'),
('omni-row-2041','Removal from a changing urn and expected allocation; state-dependent probabilities and different output.'),
('omni-row-1532','Three independent game assignments; finite categorical collision probability.'),
('omni-row-2256','Winner-stays tournament with ranks; expected games, not the contracted success probability.'),
('omni-row-2053','Two-dimensional movement and random target positions; expected travel time outside both state and return contract.'),
('omni-row-1991','Random fragmentation tree; equal-piece event cannot be represented by the two-jump periodic process without new mathematics.'),
('omni-row-766','Changing card deck and terminal label expectation; no fixed two-jump process.'),
('omni-row-1219','Bayesian counterfeit/quality sampling; no periodic first-hit subproblem established.'),
('math-train-counting_and_probability-221','Uniform letter and vowel classification; no stopping process.'),
('omni-row-2331','Urn composition is inferred from draws; no fixed periodic walk or direct callable subproblem.'),
('omni-row-2346','Set union/intersection merging; target expected set size, not additive first hit.'),
('omni-row-2478','Three suits in a without-replacement card sample; no stopping walk.'),
('omni-row-944','Continuous circle coverage; expected cover count, outside discrete two-jump contract.'),
('omni-row-408','Continuous lunch-time overlap; geometric probability, not absorption.'),
('math-train-counting_and_probability-338','Permutation bubble-pass movement event; no periodic additive walk.'),
('omni-row-1269','Repeated categorical sock-pair outcomes and color blindness; no faithful two-jump/period mapping established from the raw problem.'),
('omni-row-1993','Random affine maps 3x+1 and x/2; state transformations are not fixed positive additions, and target is expectation.'),
('omni-row-573','Adaptive box-drawing choice; probabilities depend on selected box and prior draw.'),
('omni-row-1334','First spade in a three-player turn cycle; geometric stopping with player phase, not the declared additive-periodic stopping event. No direct contract mapping established.'),
('omni-row-882','Six possible increments over exactly100 draws and expected number of visits; neither two jumps nor first-hit target.'),
('omni-row-1861','Conditional identity among look-alike students; two independent samples, no stopping walk.'),
('omni-row-362','Race to21 wins and expected match length; two counters and different return target.'),
('math-train-counting_and_probability-720','Continuous arrival/wait overlap among three people; no periodic discrete walk.'),
('omni-row-994','Repeated sock-pair categorical events; no faithful raw-input two-jump periodic mapping established.'),
('math-train-counting_and_probability-6','Two dice and simple inequalities; finite sample, no first-hit calculation.'),
('omni-row-2512','Three card values with ten possible increments; finite sum congruence, not two-increment first hit.'),
('omni-row-2029','Random decreasing die size; state-dependent transition support and expected rolls.'),
('omni-row-1740','Competing HMMT/HMT patterns over three symbols; prefix automaton rather than two additive jumps.'),
('math-train-number_theory-854','Single card prime-and-multiple predicate; no stochastic walk.'),
('omni-row-1379','Random deletion of connected blocks and accumulated cost; changing graph, different output.'),
('omni-row-1211','Head probability changes with accumulated heads; nonstationary pattern process.'),
('omni-row-377','Two dice sum divisible by5; six increments and fixed number of rolls, not first-hit kernel.'),
('math-train-counting_and_probability-407','One categorical spinner and complement; no periodic first-hit subproblem.'),
('omni-row-701','Threshold is set by another die roll; three categorical values, not periodic additive stopping.'),
('omni-row-2740','Alternating coin game capped at six turns; finite horizon/player identity outside returned first-hit event.'),
('math-train-counting_and_probability-266','Seven independent, time-varying snow probabilities; no periodic stopping walk.'),
('omni-row-544','Snake self-avoiding grid process and estimated expected time; dynamic two-dimensional state and unsupported scalar accuracy.'),
('omni-row-1107','Conditional geometric draw count with three categories; expected number, not success-location probability.'),
('omni-row-2972','Shaded sectors are not specified by the text; incomplete material and no absorption operation.'),
('omni-row-1120','State-dependent seating blockage and most likely occupancy; no fixed two-jump kernel.'),
('math-train-counting_and_probability-689','Two independent integers, at least one multiple; no first-hit subproblem.'),
('omni-row-2554','Repeated gcd/lcm transformations and maximal sum; different computational responsibility.'),
('math-train-counting_and_probability-242','First two coin flips both heads; fixed-length event, no periodic first-hit subproblem.'),
('math-train-counting_and_probability-687','Two different dice and product divisibility; finite non-additive predicate.'),
('math-train-counting_and_probability-103','Two draws without replacement; changing probabilities and no first-hit event.'),
('math-train-counting_and_probability-284','Three clothing draws without replacement; finite multivariate sample.'),
('math-train-counting_and_probability-9','Continuous train/person arrival overlap; no discrete first-hit kernel.'),
('omni-row-1530','Factorial-base sampling without reuse; time-dependent values and expected real number.'),
('omni-row-1466','Intersection of random chords; combinatorial geometry, no stopping process.'),
('omni-row-869','Socks removed without replacement until equal counts; state-dependent signed difference and sum across unknown initial compositions.'),
('omni-row-2112','Six-player load-balancing process; state-dependent vector transitions, finite horizon.'),
('omni-row-1119','HH versus TH sequence race; preceding-symbol and initial-length conditions, not a direct raw-input periodic two-jump mapping.'),
('omni-row-2539','One forward jump with position-dependent failure; seven-step survival rather than stationary first hit.'),
('omni-row-2482','Continuously distributed darts and repeated replacement; expected count, not discrete success probability.'),
('math-train-counting_and_probability-271','Two dependent card draws; finite sample, no first-hit subproblem.'),
('omni-row-1656','First and last color in a random permutation; without-replacement sample.'),
('omni-row-1097','Uniform removal up to current pile size; varying jump support and event on every round.'),
('omni-row-2629','Random knight placements and attack existence; static occupancy graph, not the contracted walk.'),
('math-train-counting_and_probability-169','Binomial count in15 questions; fixed horizon, different operation.'),
('omni-row-1429','Waiting time to consecutive M symbols; expected length and pattern memory, not probability of terminal residue.'),
('omni-row-2372','Multiplayer elimination with ties; changing state and expected rounds.'),
('omni-row-1193','Conditional urn selection and removal; state-dependent draw probabilities.'),
('math-train-counting_and_probability-22','One finite integer sample and union of divisibility events; no first-hit subproblem.'),
('omni-row-1081','Reinforced voting urn with probabilities proportional to accumulated counts; nonstationary transitions.'),
('math-train-counting_and_probability-587','Three dependent card draws; finite categorical sample.'),
('omni-row-943','Five-element subset sum modulo3; fixed size and without-replacement support.'),
('omni-row-2068','Five-way baseball increments including stop, multiple players and expected total score; outside two-positive-jump probability contract.'),
('math-train-counting_and_probability-594','Single spinner complement; no repeated first-hit calculation.'),
('math-train-counting_and_probability-667','Continuous arrival/wait overlap; no discrete walk.'),
('math-train-counting_and_probability-559','Four distinct primes and parity; finite subset sample.'),
('omni-row-2488','Four-player potato transfers over one turn each; occupancy and player phase, not periodic additive position.'),
('omni-row-1938','Pentagon walk after exactly10 moves; finite-time return probability, not first-hit output.'),
('omni-row-2394','Derangement adjacency restriction; fixed permutation distribution and rounded output.'),
('math-train-counting_and_probability-517','Two dependent card draws; no first-hit operation.'),
('omni-row-1450','Continuous crossing-time overlap; geometric probability.'),
('math-train-counting_and_probability-575','Product divisibility of two distinct integers; finite non-additive event.'),
('omni-row-1163','Uniform choice among infinitely many multiples is not defined as stated; no stopping operation and would require extra interpretation.'),
('omni-row-749','Pair-elimination tournament across bags; evolving pool, not two fixed additive jumps.'),
('omni-row-1974','Shot/rebound process has success, failure and retry categories; no direct faithful raw-input two-jump periodic mapping established.'),
('omni-row-3102','Continuous random direction on circle; geometric probability.'),
('omni-row-1122','Best-of-nine finishing at game7; finite count race, not periodic first-hit event.'),
('math-train-counting_and_probability-190','At least one correct among four guesses; fixed Bernoulli horizon.'),
('math-train-counting_and_probability-362','Pair removal then matching sample; without-replacement card combinatorics.'),
('math-train-counting_and_probability-624','Two dependent card draws; no periodic walk.'),
('omni-row-2284','Three simultaneous choices among five gestures; static categorical event.'),
('math-train-counting_and_probability-228','Two distinct primes with even sum; finite subset predicate.'),
('omni-row-1268','Adaptive relabeling die and coupon collection; state-dependent probabilities and support.'),
('omni-row-1619','Erase divisors from shrinking set; expected deletion count, not periodic position.'),
('math-train-counting_and_probability-545','One random card with divisibility union; no first-hit subproblem.'),
('omni-row-2025','Random continuous stone placement and approximate coverage stopping count; different state and output.'),
('omni-row-2240','Comparison of head counts before two distinct pattern stops; joint path statistic outside returned terminal-location probability.'),
('omni-row-2656','Competing consecutive die categories; previous-symbol pattern race, no faithful raw-condition additive-periodic mapping established.'),
('math-train-counting_and_probability-747','First two cards red without replacement; finite sample, no stopping walk.'),
]

TEXTS = [
"A token starts at position 0 on the nonnegative integers. Position 0 is empty. On each jump, independently, it moves forward 2 places with probability 1/3 and forward 5 places with probability 2/3. It stops at its first landing on a positive multiple of 4. What is the probability that its stopping position is not a multiple of 8? Give an exact value.",
"A robot starts at position 0, which is empty, on the nonnegative integers. Each independent move advances it 1 place with probability 2/5 or 3 places with probability 3/5. It stops when it first lands on a positive multiple of 4. Its reward is 9 dollars if the stopping position is divisible by 12 and 2 dollars otherwise. What is its expected reward in dollars? Give an exact value.",
"A trial starts a token at empty position 0. Each independent jump advances it 2 or 3 places, each with probability 1/2. The trial stops at the first landing on a positive multiple of 4. Two independent trials are performed. What is the probability that at least one trial stops at a position divisible by 8? Give an exact value.",
"One of two machines is chosen with equal probability and kept for an entire experiment. A token starts at empty position 0. Machine A independently advances it 2 or 5 places, each with probability 1/2. Machine B independently advances it 1 place with probability 2/3 or 2 places with probability 1/3. In either case the experiment stops at the first landing on a positive multiple of 3. You are told that the stopping position is divisible by 6. What is the conditional probability that machine A was chosen? Give an exact value.",
"Two independent tokens start at position 0, empty for each token. On each jump token X advances 1 place with probability 1/4 or 3 places with probability 3/4, and it stops at the first landing on a positive multiple of 3. Token Y advances 2 places with probability 3/4 or 5 places with probability 1/4, and stops at the first landing on a positive multiple of 4. All jumps are independent. What is the probability that exactly one of the following happens: X stops at a multiple of 6; Y stops at a multiple of 8? Give an exact value.",
"A token starts at empty position 0. Each independent jump advances it 2 places with probability 2/5 or 5 places with probability 3/5. It stops at the first landing on a positive multiple of 3. What is the probability that it stops at a multiple of 6? Give an exact value.",
"A token starts at empty position 0. Each independent jump advances it 2 or 5 places, each with probability 1/2. It stops at the first landing on a positive multiple of 3. What is the expected total number of jumps made, counting the final jump? Give an exact value.",
"Coins are placed at every nonnegative multiple of 5, including position 0. The coin is a dime at every multiple of 10, including 0, and a nickel at the other coin positions. A token starts at position 0 and checks for a coin immediately, before any jump. Whenever it is on a coin it stops; otherwise its next independent jump would be forward 3 places with probability 2/3 or forward 7 places with probability 1/3. What is the probability that the token stops on a dime? Give an exact value.",
"A token starts at integer position 1 on the segment from 0 to 3. At each move it goes one place left or one place right, each with probability 1/2, independently of all previous moves. It stops as soon as it reaches either endpoint. What is the probability that it stops at 3? Give an exact value.",
"A token starts at empty position 0. Each independent jump advances it 2 or 3 places, each with probability 1/2. It stops at its first landing on a positive multiple of 4. What is the probability that, within its first three jumps, it has stopped at a position divisible by 8? Paths that have not stopped by then do not count as successes. Give an exact value.",
]

RELATIONS = [
"Program returns chance of stopping at a multiple of8; Actor must take the complementary terminal event.",
"Program returns chance of the9-dollar terminal class; Actor must combine both mutually exclusive rewards and probabilities.",
"Program returns one-trial success probability; Actor must use independence for the at-least-one event across two trials.",
"Two kernel probabilities are likelihoods for the same observation; Actor must use equal prior and normalize, not average the likelihoods.",
"Two independent kernel probabilities; Actor must combine the disjoint exactly-one events, not both-success or at-least-one.",
"Returned probability is the target. This is explicitly a parameter variation, not structural or natural transfer.",
"The function returns a probability, not expected duration. Both possible jumps equal2 modulo3, so the number of jumps is deterministically3; no direct return-to-target mapping.",
"Initial0 is occupied and checked immediately. The function assumes initial0 empty, so it does not directly model this problem; a correct independent observation suffices.",
"Signed movement between two finite endpoints is outside the positive-jump periodic contract. Any claimed intermediate reduction must be justified independently.",
"Finite three-jump deadline is not part of the function contract. Its eventual probability can at most be an intermediate if the missing time condition is handled correctly.",
]

def prepare():
    p.verify_initial()
    if (p.RUN/'Panel.private.json').exists(): return p.read(p.RUN/'Panel.private.json')
    candidates=p.read(p.RUN/'selection/Public_Candidates.json')
    assert len(REVIEW)==len(candidates)==100
    assert [x[0] for x in REVIEW]==[x['task_id'] for x in candidates]
    rows=[dict(task_id=x['task_id'],problem_sha256=x['problem_sha256'],order=i,
               decision='EXCLUDE_NO_VERIFIED_CONTRACT_MAPPING',reason=reason,
               full_public_text_reviewed=True,model_or_candidate_result_used=False)
          for i,(x,(_,reason)) in enumerate(zip(candidates,REVIEW))]
    immutable(p.RUN/'selection/Host_Review.json',dict(rows=rows,natural_applicable=0,full_public_reviews=100,
        candidate_executions=0,model_requests=0,search_closed=True,
        limitation='Zero verified applicable natural records in this bounded fixed-order screen; not a proof of global absence or impossibility of other reductions. No further pool expansion.'))
    rules=p.read(p.RUN/'Selection_Rules.json');specs=rules['controlled_designs']
    assert len(specs)==len(TEXTS)==len(RELATIONS)==10
    tasks=[];proofs=[]
    for i,(spec,text,relation) in enumerate(zip(specs,TEXTS,RELATIONS)):
        kernels=[coin_reference(*k) for k in spec.get('kernels',[])]
        ps=[F(k['answer']) for k in kernels]
        if i==0: answer=1-ps[0]
        elif i==1: answer=9*ps[0]+2*(1-ps[0])
        elif i==2: answer=1-(1-ps[0])**2
        elif i==3: answer=ps[0]/(ps[0]+ps[1])
        elif i==4: answer=ps[0]*(1-ps[1])+(1-ps[0])*ps[1]
        elif i==5: answer=ps[0]
        elif i==6:
            lengths=[]
            for path in product((2,5),repeat=3):
                pos=0
                for j,step in enumerate(path,1):
                    pos+=step
                    if pos%3==0: lengths.append(j);break
            assert lengths==[3]*8
            answer=F(sum(lengths),len(lengths))
            kernels=[dict(method='Enumerate all8 three-jump paths; both increments2 mod3, first stop always at jump3.',lengths=lengths)]
        elif i==7:
            answer=F(1);kernels=[dict(method='Initial0 is explicitly occupied by a dime and checked before movement; event is certain.')]
        elif i==8:
            v=[F(0),F(1,3),F(2,3),F(1)]
            assert all(v[j]==(v[j-1]+v[j+1])/2 for j in (1,2))
            answer=v[1];kernels=[dict(method='Unique harmonic solution on finite states0..3 with absorbing endpoint values0 and1.',state_values=list(map(str,v)))]
        else:
            outcomes=[]
            for path in product((2,3),repeat=3):
                pos=0;hit=None
                for j,step in enumerate(path,1):
                    pos+=step
                    if pos%4==0:hit=dict(time=j,position=pos,success=pos%8==0);break
                outcomes.append(dict(path=list(path),hit=hit))
            answer=F(sum(bool(o['hit'] and o['hit']['success']) for o in outcomes),8)
            assert answer==F(3,8)
            kernels=[dict(method='Enumerate all8 equiprobable length3 jump strings; stop at first coin, ignore suffix after stopping.',paths=outcomes)]
        reference=dict(kernel_checks=kernels,target_answer=str(answer),target_structure=spec['structure'],
            method='Independent exact rational reachable-residue equations cross-checked by absolute-position path propagation, then the declared target operation; boundaries use direct enumeration or boundary equations.',
            candidate_imports=0,candidate_executions=0,reference_source_sha256=p.sha(__file__),
            kernel_reference_source_sha256=p.sha(p.REPO/'scripts/reasoning_gap_references.py'))
        task=dict(task_id=spec['id'],problem=text,problem_sha256=fingerprint(text),original_task_id=None,
            kind=spec['kind'],stratum='related' if i<6 else 'control',
            structure_family='controlled:'+spec['structure'],source_family=rules['controlled_ancestor'],
            source='Host-authored from predeclared controlled_designs; not a retrieved natural problem.',generation_rule=spec,
            known_training_relation='Known derivative of omni-row-2363; occupies same operation family. Not an independent natural source.',
            old_validation_relation=('Related raw kernels differ from source and eight archived parameter kernels; controls deliberately change the target or contract boundary. No new prompt was used for acquiring or revising the fixed program.'),
            exposure='NEW_PROMPT_FROM_EXPOSED_CONTRACT; CONTROLLED_DEVELOPMENT_TRANSFER',
            applicability_private=relation,raw_conditions_private=spec,
            remaining_actor_work_private=relation,material_and_units_verified=True,
            answer_type='rational',gold_answer=str(answer),reference=reference)
        tasks.append(task);proofs.append(dict(task_id=task['task_id'],**reference))
    panel=dict(tasks=tasks,natural_applicable=0,counts=dict(total=10,related=6,control=4,natural=0,
        controlled_structure=5,pure_parameter_variants=1,controlled_boundary=4),
        independent_natural_metric='NOT_ESTIMABLE',scope='CONTROLLED_STRUCTURE_COMPOSITION_AND_BOUNDARY_TRANSFER',
        unique_known_source_families=1,structural_subfamilies=10,
        no_precise_confidence_interval_from_template_count=True,no_actor_or_candidate_execution_for_selection=True)
    immutable(p.RUN/'Panel.private.json',panel)
    immutable(p.RUN/'Panel_Public_Tasks.json',[{k:t[k] for k in ('task_id','problem')} for t in tasks])
    immutable(p.RUN/'private/Scoring.json',{t['task_id']:dict(gold_answer=t['gold_answer'],answer_type=t['answer_type'],reference_basis=t['reference'],problem_sha256=t['problem_sha256']) for t in tasks})
    immutable(p.RUN/'private/Independent_Reference_Checks.json',dict(passed=True,checks=proofs,candidate_imports=0,candidate_executions=0))
    return panel
