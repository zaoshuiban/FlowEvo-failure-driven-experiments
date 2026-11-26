# 训练来源资格与需求排序

原 23 个 FAIL 标签不变。本轮确认 18 个数学错误，3 个材料不足，1 个评分不匹配，1 个语义暂不确定。没有重跑 200 道训练题，也没有新模型请求。

这 18 个包括已由 Hamilton 覆盖的来源；不等于 18 个都需要教师。葡萄干原始数据行本身就缺少条件，与旧公开投影一致。

| task_id | 本轮来源资格 | 中途正确后回退 | 理由 |
|---|---|---|---|
| math-train-counting_and_probability-392 | TRUSTED_MATHEMATICAL_ERROR | False | Directly inspect each positive ordered pair (a,1000-a). |
| omni-row-1069 | TRUSTED_MATHEMATICAL_ERROR | False | Enumerate all 2^15 labeled tournament orientations; compare final win counts with every edge. |
| omni-row-1248 | TRUSTED_MATHEMATICAL_ERROR | False | Reviewed endpoint necessity (first spot must be 2), midpoint split recurrence, and final uniform distance-one ties; 1/2 also violates the necessary-event bound 1/2012. |
| omni-row-2419 | MATERIAL_INSUFFICIENT | False | Public statement says 4 beads but lists six; reference counts adjacent cases despite public prohibition. No silent repair. |
| omni-row-2399 | MATERIAL_INSUFFICIENT | False | Reference assumes 12 children in a circle, absent from public text. Linear one-per-child interpretation gives 126, the Actor answer; circular gives 105. Arrangement and distribution conventions not stated. |
| omni-row-2435 | COVERAGE_UNCERTAIN | False | Reference interprets arcs as the two routes from 1 to 7; public arc endpoints implicit. Conservative exclusion from acquisition. |
| omni-row-2325 | TRUSTED_MATHEMATICAL_ERROR | False | Uniform choice of labels and end insertion is invariant under every label permutation; all 7! outcomes equally likely. First insertion left/right is not two distinct arrangements. |
| omni-row-2536 | TRUSTED_MATHEMATICAL_ERROR | False | Six multiples of 3 cannot occupy nine positions without an adjacent pair; already source/parameter/compiled-call verified in normalization run. |
| omni-row-3020 | MATERIAL_INSUFFICIENT | False | Full archived public row itself omits quantities given/eaten; this is not a new public-projection omission. Different initial totals fit; no inferred missing numbers. |
| omni-row-1326 | TRUSTED_MATHEMATICAL_ERROR | False | Enumerate all 720 output permutations and exact fifth finite differences; interpolation uniqueness gives full count. |
| omni-row-1968 | TRUSTED_MATHEMATICAL_ERROR | False | Verify 38 consecutive integers explicitly. Reviewed upper bound: any 39 consecutive integers contain three full decimal blocks; each full block forces its initial digit sum to 1 mod 11, incompatible in adjacent blocks without the neighboring block violating it. |
| math-train-number_theory-30 | TRUSTED_MATHEMATICAL_ERROR | False | Enumerate cyclic arrangements of exactly the five nonunit divisors. |
| omni-row-1743 | SCORING_MISMATCH | False | Original task awards graded points for an estimate. Exact-scalar FAIL is not the original score; no conversion to a confirmed mathematical-source failure. |
| omni-row-709 | TRUSTED_MATHEMATICAL_ERROR | False | Independent bounded trial division; exact multiplication and primality of every integer between extreme factors. |
| omni-row-2418 | TRUSTED_MATHEMATICAL_ERROR | False | Exact open interval overlap [a^4,(a+1)^4) with [b*10^k,(b+1)*10^k), k=6..9. Every nonempty interval contains scaled integers of arbitrarily large magnitude; no floating logarithms. |
| omni-row-1083 | TRUSTED_MATHEMATICAL_ERROR | False | Enumerate every permitted row and every triple of rows; test exact column sums and nonzero uniqueness. |
| omni-row-941 | TRUSTED_MATHEMATICAL_ERROR | False | All distances squared are positive Hamming distances, forcing distinct labels; enumerate all 8! bijections and all 28 constraints. |
| omni-row-1496 | TRUSTED_MATHEMATICAL_ERROR | False | For a fixed side AB, projection lies in segment iff angles at A and B are acute. Three random circle points form an acute triangle with probability 1/4; an obtuse angle lies at D with probability 1/4. Thus probability 1/2 per side, expectation 3/2. Reference prose has a reversed angle statement; independent argument supplies the check. |
| omni-row-2363 | TRUSTED_MATHEMATICAL_ERROR | True | Biased nearest-neighbor gambler ruin on difference of counts of +3 and +7, with absorbing differences 0 and +/-5. Exact geometric-series probabilities 15/31 and 30/31 after the first jump; archived provisional answer was already PASS, final regressed. |
| math-train-counting_and_probability-650 | TRUSTED_MATHEMATICAL_ERROR | False | A handshake requires both participants; each unequal-height pair contains a shorter participant who refuses that handshake. No pair is mutually allowed. |
| omni-row-1176 | TRUSTED_MATHEMATICAL_ERROR | False | Exact integer convolution over all six independent choices modulo 64; returned expectation also must be in [0,63]. |
| omni-row-457 | TRUSTED_MATHEMATICAL_ERROR | False | Enumerate injective guest-to-adjacent-room assignments with memoized used destinations; independently agrees with two domino tilings 34^2. |
| omni-row-2481 | TRUSTED_MATHEMATICAL_ERROR | False | Prime-factor multiplicity conservation forces every prime image to be prime; descending capacity induction forces permutations within equal factorial-valuation classes. Factors 43,47 have exponent 2 and 101 exponent 1; enumerate class sizes 4 and 11. |

完整来源、独立参考及逐题回执见 Run 的 Training_Source_Qualification.json 和 private/Training_Reference_Audit.json。私有参考不进入模型输入。

## 冻结学习作业

1. integer_prime_factorization：omni-row-709；直接重复需求 5 题。
Exact prime factors and exponents of a positive integer, with explicit bounded support and failure behavior.
Neither arithmetic-parenthesization count nor bounded uniform lattice first-hit m+n computes prime factorization.

- omni-row-709（FAIL；direct）：Factor the given integer and sum its six prime factors.
- omni-row-2481（FAIL；partial）：Factor 2020*2021; factorial valuation argument remains with the solver.
- math-train-number_theory-185（PASS；direct）：Prime exponents of 1512 determine its largest square factor.
- omni-row-1805（PASS；direct）：Prime exponents of 10^10 determine the number of square divisors.
- omni-row-3121（PASS；direct）：Factor 2010, then compare factor pairs.
- math-train-number_theory-318（PASS；direct）：Prime factorization of 91 supplies its divisor sum.
- omni-row-491（PASS；partial）：Factor numbers 2..2003 to evaluate divisor count; repeated calls or further enumeration may exceed Actor budget.
- omni-row-562（PASS；partial）：Divisor count via factor exponents, but finding the candidate still needs reasoning.
- math-train-number_theory-425（PASS；partial）：Prime-exponent constraints from 12,15 and the divisor count; search not supplied.
- omni-row-906（PASS；partial）：Divisors of 30 are useful inputs to the quadruple count; the count is separate.

2. restricted_bijection_count：omni-row-457；直接重复需求 3 题。
Count one-to-one assignments between labeled sources and destinations subject to an allowed-pair relation.
Hamilton visits every vertex in one path and is restricted to 12 vertices; the hotel is a cycle cover/bijection on 16 labeled rooms. L0 has neither operation.

- omni-row-457（FAIL；direct）：Each guest chooses an adjacent destination, with each destination used once.
- math-train-counting_and_probability-590（PASS；direct）：Four people assigned to positions, youngest forbidden in first position.
- math-train-counting_and_probability-173（PASS；direct）：Count six distinct die outcomes as bijections, then subtract from 6^6 and divide.
- math-train-counting_and_probability-274（PASS；weak）：Unrestricted labeled placements divided by 2!*2!; weaker than constrained matching.
- omni-row-1083（FAIL；partial）：A validated decomposition into three independent row-column matchings exists; deriving it is not supplied by the operation.
- omni-row-1326（FAIL；not_covered）：Polynomial fifth-difference constraint is global, not an allowed source-destination relation.
- omni-row-941（FAIL；not_covered）：Cube labeling has pairwise label-distance constraints, not a plain assignment mask.

3. finite_state_absorption_probability：omni-row-2363；直接重复需求 2 题。
Exact eventual probability of reaching designated absorbing outcomes in a bounded finite rational stochastic process.
L0 first_hit uses uniform small lattice steps, a finite horizon <=20 and returns only m+n; it does not supply unequal-probability infinite-horizon absorption.

- omni-row-2363（FAIL；direct）：Biased +3/+7 process stops at a multiple of 5; distinguish dime and nickel absorption.
- omni-row-1468（PASS；direct）：Tennis-like two-point lead with probability 3/5; finite score-difference states.
- math-train-counting_and_probability-379（PASS；conditional）：Triangle walk at step 10 can be encoded with a clock if the learned size limit permits; it is not automatically the same as first return.
- omni-row-1248（FAIL；not_covered）：2012-car farthest-placement process has a much larger configuration space; no claim that a small chain handles it.
- omni-row-2067（PASS；excluded_material）：Public townspeople/goon game lacks transition rules; not counted as validated recurring demand.

具体算法和使用示例由学习过程产生。上述是宿主对实际训练需求的投入排序，并非已验证的未来适用率。不得据未来成绩改作业、版本或说明。
