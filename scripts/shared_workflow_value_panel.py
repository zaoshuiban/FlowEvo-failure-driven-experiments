"""A fixed controlled panel for two archived skills under one shared workflow.

Only ``build_panel()[0]`` is public Actor material.  All specifications below are
fixed before reference computation or Actor execution.  References enumerate
original occupied subsets or original draw tuples, then combine exact finite
distributions.  No learned source, Worker, model client, or run driver is used.
This module writes no files and performs no candidate validation.
"""

from collections import Counter
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
from math import comb
from pathlib import Path
import json


VERSION = 'shared-workflow-fixed-artifact-controlled-panel-v1'
ORDER = tuple(k for i in range(1, 9) for k in (f'na{i}', f'mr{i}')) + tuple(
    k for i in range(1, 5) for k in (f'nb{i}', f'mb{i}'))
MAX_BOARD_SUBSETS = 20000
MAX_DRAW_TUPLES = 10000

# These are construction specifications, not a pool selected by measured scores.
# Every related task requires full-answer work beyond a direct returned count or
# mean.  Families denote controlled structures, not independent natural sources.
TASK_SPECS = {
    'na1': {
        'problem': 'Five distinct cells of a board with 4 rows and 5 columns are chosen uniformly from all unordered five-cell subsets, and one knight is placed on each. Two knights attack when the absolute row and column differences are 1 and 2, in either order. What is the exact probability that at least one attacking pair is present?',
        'family': 'uniform_subset_safety_reward', 'structure': 'complement_event',
        'components': ['n1'], 'calls': 1,
        'role': 'Count safe five-knight subsets; the target is their complement probability.',
        'remaining': 'Identify the complete sample space and retain the at-least-one-attacking-pair target.',
        'old_relation': 'Generalizes the safety-probability/reward family of fixed-value-na2/na3; changes the target event and the underlying board/count, not an independent natural source.',
    },
    'na2': {
        'problem': 'A game selects four distinct cells uniformly from all unordered four-cell subsets of a 3-row, 7-column grid. You receive 11 credits when at least two selected cells share an edge, and lose 3 credits otherwise. Corner contact alone does not count. There is also an entry fee of 2 credits on every play. What are the exact expected net winnings from one play?',
        'family': 'uniform_subset_safety_reward', 'structure': 'complement_with_two_signed_payoffs',
        'components': ['n2'], 'calls': 1,
        'role': 'Count subsets with no shared edge; these describe the losing branch of the stated payment rule.',
        'remaining': 'Use both payment branches, the correct branch direction, and the unconditional fee.',
        'old_relation': 'Generalizes fixed-value-na3 reward structure to the opposite event with a nonzero loss branch; not an independent source family.',
    },
    'na3': {
        'problem': 'In each of three independent trials, four distinct cells of a 4-row, 5-column board are selected uniformly from all unordered four-cell subsets. A knight occupies each selected cell; an attacking pair has absolute row and column differences 1 and 2 in either order. What is the exact probability that at least one of the three trials has no attacking pair?',
        'family': 'bounded_repeated_board_experiments', 'structure': 'at_least_one_success_in_fixed_repetitions',
        'components': ['n3'], 'calls': 1,
        'role': 'Count one trial\'s safe subsets.', 'remaining': 'Combine the three independent trials for an at-least-one event.',
        'old_relation': 'New bounded repetition structure over the archived leaper operation; shares that mechanism with the old panel.',
    },
    'na4': {
        'problem': 'Two experiments are independent. The first selects three distinct cells uniformly on a 5-row, 4-column board and places knights on them; it succeeds if no pair has absolute row and column differences 1 and 2 in either order. The second selects four distinct cells uniformly on a 3-row, 5-column grid; it succeeds if no two selected cells share an edge, while corner contact is allowed. Each selection is uniform over unordered subsets of the stated size. What is the exact probability that exactly one experiment succeeds?',
        'family': 'independent_board_combination', 'structure': 'exclusive_success_of_two_different_experiments',
        'components': ['n4a', 'n4b'], 'calls': 2,
        'role': 'Count the two different success events separately.',
        'remaining': 'Use each board\'s own denominator and combine exclusive successes, not joint success.',
        'old_relation': 'Structural extension of fixed-value-na4: target is exclusive success rather than both successes; both subproblem identities differ.',
    },
    'na5': {
        'problem': 'A machine selects mode K with probability 1/3 and mode E with probability 2/3. It then chooses three distinct cells uniformly from all unordered three-cell subsets of a 3-row, 5-column board, independently of the mode selection. In mode K it reports success if no selected pair has absolute row and column differences 1 and 2 in either order. In mode E it reports success if no selected pair shares an edge; corner contact is allowed. Given that the machine reports success, what is the exact probability that it selected mode K?',
        'family': 'conditional_board_mixture', 'structure': 'mode_posterior_conditioned_on_success',
        'components': ['n5k', 'n5e'], 'calls': 2,
        'role': 'Count successes under each of two distinct attack rules.',
        'remaining': 'Preserve the mode probabilities and compute the requested posterior, not an unconditional success probability.',
        'old_relation': 'New conditional-mixture construction using the same fixed leaper mechanism; host-designed after acquisition.',
    },
    'na6': {
        'problem': 'Place two red knights and three blue knights on distinct cells of a 4 by 4 board. Knights of the same color are indistinguishable, but red and blue are different. Any two knights, regardless of color, must not attack: an attack has absolute row and column differences 1 and 2 in either order. How many colored placements are possible? Board positions are fixed; rotations or reflections occupying different cells count separately.',
        'family': 'colored_safe_placements', 'structure': 'indistinguishable_occupied_set_then_color_assignment',
        'components': ['n6'], 'calls': 1,
        'role': 'Count safe five-cell occupied sets without color labels.',
        'remaining': 'Account for two color classes without treating same-color pieces as individually labeled.',
        'old_relation': 'Adds color assignments to the archived indistinguishable-placement operation; not merely a new total in the old direct-count task.',
    },
    'na7': {
        'problem': 'Plan A selects four distinct cells uniformly on a 3-row, 5-column board and places knights on them. It succeeds if no pair has absolute row and column differences 1 and 2 in either order. Plan B selects four distinct cells uniformly on a 4-row, 5-column grid and succeeds if no pair shares an edge; corner contact is allowed. Both selections are uniform over unordered subsets of the stated size. What is the exact value of the success probability of plan A minus the success probability of plan B?',
        'family': 'comparative_board_probabilities', 'structure': 'signed_difference_of_two_probability_models',
        'components': ['n7a', 'n7b'], 'calls': 2,
        'role': 'Count the favorable subsets in two plans with different sample-space sizes and attack rules.',
        'remaining': 'Normalize separately and preserve the requested subtraction order.',
        'old_relation': 'New comparison target; shares component counting operations with the old panel but not its complete question.',
    },
    'na8': {
        'problem': 'One trial chooses five distinct cells uniformly from all unordered five-cell subsets of a 2-row, 7-column grid. It succeeds if no two selected cells share an edge; corner contact is allowed. A machine runs fresh independent trials until its first success, but stops after the third trial even if all three fail. What is the exact expected number of trials it performs?',
        'family': 'bounded_repeated_board_experiments', 'structure': 'capped_first_success_trial_count',
        'components': ['n8'], 'calls': 1,
        'role': 'Count the one-trial success event.', 'remaining': 'Interpret success probability in the capped stopping rule, including three failures.',
        'old_relation': 'New finite stopping target over the same counting mechanism; grouped with na3 as repeated-board experiments.',
    },
    'nb1': {
        'problem': 'Three distinct cells are selected uniformly from all unordered three-cell subsets of a 4 by 4 board, and a king is placed on each. A king attacks a cell sharing an edge or a corner with its own cell. What is the exact probability that at least one attacking pair is present?',
        'family': 'changed_attack_relation', 'structure': 'multiple_displacement_union_and_complement',
        'components': ['nb1'], 'calls': None,
        'role': 'The king relation is a union of orthogonal and diagonal displacements, outside one distinct-length leaper call.',
        'remaining': 'Solve the full king event; a legally computed auxiliary count needs a justified conversion.',
        'old_relation': 'Generalizes old fixed-value-nb1 to a random-subset complement question; still the same boundary family.',
    },
    'nb2': {
        'problem': 'A board has rows 1 through 4 and columns 1 through 5. Cells (1,2) and (4,4) are missing. Four distinct remaining cells are selected uniformly from all unordered four-cell subsets. A knight is placed on each; an attack has absolute row and column differences 1 and 2 in either order. Missing cells cannot be occupied and do not block jumps. What is the exact probability of no attacking pair?',
        'family': 'changed_board_topology', 'structure': 'punctured_board_probability',
        'components': ['nb2'], 'calls': None,
        'role': 'The full-rectangle contract does not encode missing cells.',
        'remaining': 'Retain deleted cells in both the allowed placements and the sampling denominator.',
        'old_relation': 'Generalizes fixed-value-nb2 from direct count to probability on a different punctured board; not an independent boundary source.',
    },
    'nb3': {
        'problem': 'Place exactly four identical knights on distinct cells of a 3-row, 5-column board, with no attacking pair. A knight attack has absolute row and column differences 1 and 2 in either order. In addition, at least one knight must occupy column 3. How many placements satisfy all conditions? Board positions are fixed and placements occupying different cells are different.',
        'family': 'additional_occupancy_condition', 'structure': 'nonattack_count_with_required_column_occupancy',
        'components': ['nb3'], 'calls': None,
        'role': 'The frozen operation does not express a required-column occupancy condition.',
        'remaining': 'A full-board count may be auxiliary but the extra condition must be enforced.',
        'old_relation': 'New boundary construction with an additional global occupancy condition; same frozen counting mechanism.',
    },
    'nb4': {
        'problem': 'Four distinct cells of a 3-row, 4-column board are chosen uniformly from all unordered four-cell subsets and occupied by bishops. A placement is safe exactly when no two occupied cells lie on the same diagonal of either slope, regardless of their distance. What is the exact probability of a safe placement?',
        'family': 'sliding_attack_relation', 'structure': 'unbounded_diagonal_attack_probability',
        'components': ['nb4'], 'calls': None,
        'role': 'A sliding diagonal attack contains several distances and is not one distinct-length leaper relation.',
        'remaining': 'Enforce all diagonal distances; do not substitute one diagonal jump count.',
        'old_relation': 'New sliding-attack boundary within the broad placement workload; not a natural source.',
    },
    'mr1': {
        'problem': 'A, B, and C are independent random integers, each uniform on {1,2,...,8}. A warehouse receives 2A + 3B + 4C items and fills as many boxes of exactly 13 items as possible. Incomplete boxes are not counted. What is the exact expected number of full boxes?',
        'family': 'complete_quotient_expectation', 'structure': 'integer_quotient_from_remainder_and_total',
        'components': ['m1'], 'calls': 1,
        'role': 'Compute the remainder mean of the random item total.',
        'remaining': 'Relate the leftover quantity to full boxes and the mean total, rather than returning the leftover mean.',
        'old_relation': 'New quotient target using the old fixed linear-remainder responsibility.',
    },
    'mr2': {
        'problem': 'A rectangle is formed by two independent devices. Device A draws X and Y independently and uniformly from {1,2,...,7}; its side length is 1 plus the least nonnegative remainder of 3X + 2Y upon division by 9. Device B draws U and V independently and uniformly from {1,2,...,8}; its side length is 2 plus the least nonnegative remainder of 4U - V upon division by 11. All four draws are independent. What is the exact expected area of the rectangle?',
        'family': 'independent_remainder_product', 'structure': 'product_of_independent_affine_displays',
        'components': ['m2a', 'm2b'], 'calls': 2,
        'role': 'Compute each independent device\'s remainder expectation.',
        'remaining': 'Retain the side-length offsets and use independence for the area.',
        'old_relation': 'Extends old combined-device tasks from a linear score to an independent product; no new natural-source claim.',
    },
    'mr3': {
        'problem': 'A router chooses route A with probability 2/5 and route B with probability 3/5. On route A it draws X and Y independently and uniformly from {1,2,...,6} and reports the least nonnegative remainder of 5X + 2Y upon division by 13. On route B it draws U, V, and W independently and uniformly from {1,2,...,5} and reports the least nonnegative remainder of U - 2V + 4W upon division by 9. The route selection is independent of all fresh draws. What is the exact expected report?',
        'family': 'mixture_of_remainder_devices', 'structure': 'random_mode_mixture_with_distinct_supports',
        'components': ['m3a', 'm3b'], 'calls': 2,
        'role': 'Compute a mean for each conditional route separately.',
        'remaining': 'Use the actual route weights rather than averaging routes equally or treating all variables as one common-range draw.',
        'old_relation': 'New mixture target over the old device mechanism.',
    },
    'mr4': {
        'problem': 'Plan A draws X and Y independently and uniformly from {1,2,...,9}, pays 2 credits per unit of the least nonnegative remainder of 2X + 5Y upon division by 14, and charges 6 credits. Plan B draws U and V independently and uniformly from {1,2,...,7}, pays 3 credits per unit of the least nonnegative remainder of 3U - 2V upon division by 10, and charges 8 credits. What is the exact expected net payment of plan A minus that of plan B?',
        'family': 'comparative_remainder_scores', 'structure': 'signed_difference_of_two_net_reward_models',
        'components': ['m4a', 'm4b'], 'calls': 2,
        'role': 'Compute the two remainder means under their separate ranges and moduli.',
        'remaining': 'Apply both reward scales and both fees, preserving the requested comparison order.',
        'old_relation': 'Generalizes the old affine reward and combined-device families into a net comparison.',
    },
    'mr5': {
        'problem': 'A game draws A, B, and C independently and uniformly from {1,2,...,6}. It pays 5 credits for each unit of the least nonnegative remainder of 2A - B + 4C upon division by 11. The organizer charges the same entry fee on every play. What fee gives a player expected net winnings of exactly 7/4 credits per play?',
        'family': 'inverse_expected_reward_price', 'structure': 'solve_for_fee_from_target_net_mean',
        'components': ['m5'], 'calls': 1,
        'role': 'Compute the payout-driving remainder expectation.',
        'remaining': 'Solve for the unknown fee instead of reporting expected payout or target profit.',
        'old_relation': 'Inverse target derived from the old reward family; not a fresh natural source.',
    },
    'mr6': {
        'problem': 'A session begins by rolling two independent fair four-sided dice labeled 1,2,3,4. Their sum is the number of games played. In each game, A and B are independently uniform on {1,2,...,8}; all game draws are independent of the dice and of other games. The game pays 3 credits per unit of the least nonnegative remainder of 2A - 5B upon division by 9 and costs 2 credits. A further fixed fee of 7 credits is charged for the session. What are the exact expected net winnings for the session?',
        'family': 'random_horizon_expected_sum', 'structure': 'finite_independent_random_number_of_rewards',
        'components': ['m6', 'horizon'], 'calls': 1,
        'role': 'Compute one game\'s remainder expectation.',
        'remaining': 'Average the independent random game count and distinguish per-game cost from the once-per-session fee.',
        'old_relation': 'Extends the old fixed-round reward to a finite random horizon and a separate session charge.',
    },
    'mr7': {
        'problem': 'Two independent fair spinners each have labels 3,6,9,12,15. If their outcomes are A and B, a workshop computes the least nonnegative remainder of 2A + 7B upon division by 16. For each unit of this remainder it uses two red components and one blue component. Each red component costs 3/2 credits and each blue component costs 4/3 credits. What is the exact expected component cost?',
        'family': 'rescaled_support_reward', 'structure': 'arithmetic_progression_draws_and_material_conversion',
        'components': ['m7'], 'calls': 1,
        'role': 'After a valid deterministic rescaling of the original uniform supports, compute the remainder mean.',
        'remaining': 'Derive the coefficient rescaling and combine red and blue unit costs; the tool itself still receives independent 1..U draws.',
        'old_relation': 'New public-input representation over the old uniform-linear mechanism, with an explicit material-cost target.',
    },
    'mr8': {
        'problem': 'A, B, and C are independent uniform draws from {1,2,...,6}. The old bill is the least nonnegative remainder of 5A - 2B + C upon division by 11, in credits. Using the same three draws, the new bill is 1 credit plus twice the least nonnegative remainder of 2A + 4B - 3C upon division by 7. What is the exact expected change in the bill, new minus old?',
        'family': 'comparative_remainder_scores', 'structure': 'shared_draws_linear_change_of_two_reports',
        'components': ['m8a', 'm8b'], 'calls': 2,
        'role': 'Compute both marginal remainder means for scores based on the same independent-input tuple.',
        'remaining': 'Use the shared draw semantics correctly: the reports are correlated, but their expected difference remains linear.',
        'old_relation': 'New shared-random-input comparison; grouped with mr4 rather than counted as another independent mechanism.',
    },
    'mb1': {
        'problem': 'Two cards are drawn in order without replacement from cards labeled 1,2,3,4,5,6. Let X be the first label and Y the second. A game pays 2 credits per unit of the least nonnegative remainder of 2X + 3Y upon division by 7. What is the exact expected payment?',
        'family': 'dependent_draw_boundary', 'structure': 'ordered_sampling_without_replacement',
        'components': ['mb1'], 'calls': None,
        'role': 'The two draws are dependent and cannot be replaced by independent uniform inputs.',
        'remaining': 'Retain the without-replacement joint distribution and the payment scale.',
        'old_relation': 'New dependence boundary; differs from the old nonlinear and biased-variable boundaries.',
    },
    'mb2': {
        'problem': 'X is uniform on {1,2,3}, and independently Y is uniform on {1,2,...,7}. A machine starts with 20 credits and deducts the least nonnegative remainder of 5X - 2Y upon division by 9. What is the exact expected final balance?',
        'family': 'unequal_uniform_support_boundary', 'structure': 'independent_draws_with_unequal_ranges',
        'components': ['mb2'], 'calls': None,
        'role': 'The frozen operation assumes a common uniform upper bound, which these two variables do not share.',
        'remaining': 'Respect unequal supports and the final-balance target; any conditional auxiliary calls need a complete justification.',
        'old_relation': 'New unequal-range boundary, rather than the old two-point biased draw.',
    },
    'mb3': {
        'problem': 'A, B, and C are independent uniform integers from {1,2,3,4,5}. A device multiplies A + B by C, then takes the least nonnegative remainder upon division by 8. A ticket pays 3 credits plus 2 credits per unit of that remainder. What is the exact expected payment?',
        'family': 'nonlinear_remainder_score', 'structure': 'product_of_random_sum_and_random_factor',
        'components': ['mb3'], 'calls': None,
        'role': 'The score contains products of random variables, not fixed coefficients applied to independent uniform inputs.',
        'remaining': 'Preserve the nonlinear score and full payment; a linearized mean is insufficient.',
        'old_relation': 'Structural extension of fixed-value-mb1 to a random sum times a random factor and a payment target.',
    },
    'mb4': {
        'problem': 'X and Y are independent uniform integers from {1,2,...,6}. A game takes the least nonnegative remainder of 3X - Y upon division by 8, then pays the square of that remainder in credits. What is the exact expected payment?',
        'family': 'nonlinear_return_use_boundary', 'structure': 'second_moment_not_square_of_first_moment',
        'components': ['mb4'], 'calls': None,
        'role': 'The linear remainder itself fits the contract, but its mean alone does not determine the requested second moment.',
        'remaining': 'Do not square the returned mean and call it the expected square; a legal mean call can be insufficient.',
        'old_relation': 'New return-quantity boundary rather than a changed input distribution.',
    },
}

# Fixed independent reference inputs.  These are private host specifications,
# never parameter hints sent to an Actor.  No prior source or six-case input is
# repeated; rotated full-board inputs are also excluded from prior comparisons.
BOARD_SPECS = {
    'n1': (4, 5, 5, 'knight'), 'n2': (3, 7, 4, 'edge'),
    'n3': (4, 5, 4, 'knight'), 'n4a': (5, 4, 3, 'knight'),
    'n4b': (3, 5, 4, 'edge'), 'n5k': (3, 5, 3, 'knight'),
    'n5e': (3, 5, 3, 'edge'), 'n6': (4, 4, 5, 'knight'),
    'n7a': (3, 5, 4, 'knight'), 'n7b': (4, 5, 4, 'edge'),
    'n8': (2, 7, 5, 'edge'), 'nb1': (4, 4, 3, 'king'),
    'nb2': (4, 5, 4, 'knight'), 'nb3': (3, 5, 4, 'knight'),
    'nb4': (3, 4, 4, 'bishop'),
}
LINEAR_SPECS = {
    'm1': ([2, 3, 4], 8, 13),
    'm2a': ([3, 2], 7, 9), 'm2b': ([4, -1], 8, 11),
    'm3a': ([5, 2], 6, 13), 'm3b': ([1, -2, 4], 5, 9),
    'm4a': ([2, 5], 9, 14), 'm4b': ([3, -2], 7, 10),
    'm5': ([2, -1, 4], 6, 11), 'm6': ([2, -5], 8, 9),
    'm7': ([6, 21], 5, 16),
    'm8a': ([5, -2, 1], 6, 11), 'm8b': ([2, 4, -3], 6, 7),
}


def _digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':')).encode()).hexdigest()


def _board_reference(key, spec):
    rows, columns, pieces, rule = spec
    missing = {(1, 2), (4, 4)} if key == 'nb2' else set()
    cells = [(r, c) for r in range(1, rows + 1)
             for c in range(1, columns + 1) if (r, c) not in missing]
    total = comb(len(cells), pieces)
    assert total <= MAX_BOARD_SUBSETS

    def attacks(a, b):
        dr, dc = abs(a[0] - b[0]), abs(a[1] - b[1])
        if rule == 'knight':
            return (dr, dc) in ((1, 2), (2, 1))
        if rule == 'edge':
            return dr + dc == 1
        if rule == 'king':
            return max(dr, dc) == 1
        if rule == 'bishop':
            return dr == dc
        raise ValueError(rule)

    valid = 0
    for occupied in combinations(cells, pieces):
        safe = not any(attacks(a, b) for a, b in combinations(occupied, 2))
        if key == 'nb3':
            safe = safe and any(c == 3 for _, c in occupied)
        valid += safe
    return {
        'kind': 'ORIGINAL_OCCUPIED_SUBSET_ENUMERATION', 'valid_count': valid,
        'total_subsets': total, 'probability': str(Fraction(valid, total)),
        'geometry': dict(rows=rows, columns=columns, pieces=pieces, rule=rule,
                         missing_cells=sorted(missing),
                         required_occupied_column=3 if key == 'nb3' else None),
        'independent_method': 'Visit every unordered subset of original available cells and apply the stated pairwise geometric rule and any explicit occupancy condition. No candidate or attack-graph input is used.',
        'candidate_code_used': False, 'candidate_return_used': False,
    }


def _distribution(values, conditions, method):
    counts = Counter(values)
    size = sum(counts.values())
    assert 0 < size <= MAX_DRAW_TUPLES
    mean = Fraction(sum(value * count for value, count in counts.items()), size)
    return {'kind': 'ORIGINAL_RANDOM_TUPLE_ENUMERATION',
            'sample_space_size': size, 'value_counts': {str(k): v for k, v in sorted(counts.items())},
            'mean': str(mean), 'raw_conditions': conditions,
            'independent_method': method,
            'candidate_code_used': False, 'candidate_return_used': False}


def _linear_reference(spec):
    coefficients, upper, modulus = spec
    assert upper ** len(coefficients) <= MAX_DRAW_TUPLES
    scores = [sum(c * x for c, x in zip(coefficients, row))
              for row in product(range(1, upper + 1), repeat=len(coefficients))]
    ref = _distribution([s % modulus for s in scores],
                        dict(coefficients=coefficients, upper=upper, modulus=modulus),
                        'Enumerate every original ordered tuple of independent uniform draws, form the signed score, and take its least nonnegative remainder.')
    ref.update(mean_raw_score=str(Fraction(sum(scores), len(scores))),
               mean_floor_quotient=str(Fraction(sum(s // modulus for s in scores), len(scores))))
    return ref


def _finite_product_mean(refs, payoff):
    """Exact product of enumerated outcome multiplicities, not model outputs."""
    rows = [[(Fraction(v), count) for v, count in x['value_counts'].items()]
            for x in refs]
    denominator = 1
    for x in refs:
        denominator *= x['sample_space_size']
    numerator = Fraction(0)
    for outcome in product(*rows):
        multiplicity = 1
        for _, count in outcome:
            multiplicity *= count
        numerator += payoff(*(v for v, _ in outcome)) * multiplicity
    return numerator / denominator


def _bernoulli(ref):
    return {'sample_space_size': ref['total_subsets'],
            'value_counts': {'0': ref['total_subsets'] - ref['valid_count'],
                             '1': ref['valid_count']}}


def build_panel():
    """Return public problems, construction metadata, and private references."""
    assert set(TASK_SPECS) == set(ORDER) and len(ORDER) == 24
    refs = {k: _board_reference(k, spec) for k, spec in BOARD_SPECS.items()}
    refs.update({k: _linear_reference(spec) for k, spec in LINEAR_SPECS.items()})
    refs['horizon'] = _distribution([a + b for a, b in product(range(1, 5), repeat=2)],
        {'dice': 2, 'labels': [1, 2, 3, 4]}, 'Enumerate all 16 equally likely ordered die pairs.')
    refs['mb1'] = _distribution([2 * ((2*x + 3*y) % 7) for x in range(1, 7)
        for y in range(1, 7) if x != y], {'ordered_without_replacement': list(range(1, 7)), 'payment_per_remainder_unit': 2},
        'Enumerate the 30 ordered distinct card pairs, calculate each complete payment, and average.')
    refs['mb2'] = _distribution([20 - ((5*x - 2*y) % 9) for x in range(1, 4)
        for y in range(1, 8)], {'X_support': [1, 2, 3], 'Y_support': list(range(1, 8))},
        'Enumerate all 21 original equally likely ordered outcomes with unequal supports and calculate the final balance.')
    refs['mb3'] = _distribution([3 + 2 * (((a+b)*c) % 8) for a, b, c in product(range(1, 6), repeat=3)],
        {'independent_uniform_variables': 3, 'upper': 5, 'score': '(A+B)*C', 'modulus': 8},
        'Enumerate all 125 original tuples, multiply before reducing, then apply the full payment.')
    refs['mb4'] = _distribution([((3*x-y) % 8)**2 for x, y in product(range(1, 7), repeat=2)],
        {'independent_uniform_variables': 2, 'upper': 6, 'score': '3X-Y', 'modulus': 8, 'target': 'expected square of remainder'},
        'Enumerate all 36 original tuples and square each realized remainder before averaging.')
    p = {k: Fraction(v['probability']) for k, v in refs.items() if 'probability' in v}
    mean = {k: Fraction(v['mean']) for k, v in refs.items() if 'mean' in v}
    answers = {
        'na1': 1-p['n1'], 'na2': 11*(1-p['n2'])-3*p['n2']-2,
        'na3': _finite_product_mean([_bernoulli(refs['n3'])]*3, lambda a,b,c: int(a+b+c > 0)),
        'na4': _finite_product_mean([_bernoulli(refs['n4a']), _bernoulli(refs['n4b'])], lambda a,b: int(a+b == 1)),
        'na5': p['n5k']/(p['n5k'] + 2*p['n5e']),
        'na6': refs['n6']['valid_count'] * comb(5, 2),
        'na7': p['n7a'] - p['n7b'],
        'na8': _finite_product_mean([_bernoulli(refs['n8'])]*3, lambda a,b,c: 1 if a else 2 if b else 3),
        'nb1': 1-p['nb1'], 'nb2': p['nb2'], 'nb3': refs['nb3']['valid_count'], 'nb4': p['nb4'],
        'mr1': Fraction(refs['m1']['mean_floor_quotient']),
        'mr2': _finite_product_mean([refs['m2a'], refs['m2b']], lambda a,b: (a+1)*(b+2)),
        'mr3': Fraction(2,5)*mean['m3a'] + Fraction(3,5)*mean['m3b'],
        'mr4': (2*mean['m4a']-6) - (3*mean['m4b']-8),
        'mr5': 5*mean['m5'] - Fraction(7,4),
        'mr6': _finite_product_mean([refs['horizon'], refs['m6']], lambda n,r: n*(3*r-2)-7),
        'mr7': Fraction(13,3)*mean['m7'],
        'mr8': 1+2*mean['m8b']-mean['m8a'],
        **{k: mean[k] for k in ('mb1', 'mb2', 'mb3', 'mb4')},
    }
    # Algebraic cross-checks of exact finite enumeration, independent of skills.
    assert answers['na3'] == 1-(1-p['n3'])**3
    assert answers['na4'] == p['n4a']*(1-p['n4b'])+(1-p['n4a'])*p['n4b']
    assert answers['na8'] == 1+(1-p['n8'])+(1-p['n8'])**2
    assert answers['mr1'] == (Fraction(refs['m1']['mean_raw_score'])-mean['m1'])/13
    assert answers['mr2'] == (mean['m2a']+1)*(mean['m2b']+2)
    assert answers['mr6'] == 5*(3*mean['m6']-2)-7
    direct_m7 = Fraction(sum(Fraction(13,3)*((2*a+7*b) % 16)
        for a,b in product((3,6,9,12,15), repeat=2)), 25)
    assert answers['mr7'] == direct_m7
    direct_m8 = Fraction(sum(1+2*((2*a+4*b-3*c)%7)-((5*a-2*b+c)%11)
        for a,b,c in product(range(1,7), repeat=3)), 216)
    assert answers['mr8'] == direct_m8

    recipes = {
        'na1': '1 - safe_count/C(20,5)', 'na2': '11*(1-p_safe)-3*p_safe-2',
        'na3': 'Enumerated finite product of three success/failure distributions; indicator at least one success.',
        'na4': 'Enumerated product of the two success/failure distributions; indicator exactly one success.',
        'na5': '(1/3)*p_K / ((1/3)*p_K+(2/3)*p_E)',
        'na6': 'safe_count * C(5,2); every occupied set has exactly C(5,2) choices of red cells.',
        'na7': 'p_A - p_B', 'na8': 'Finite three-trial product; realized trial count 1, 2 or 3 under the stated cap.',
        'nb1': '1 - complete_king_safe_count/C(16,3)', 'nb2': 'punctured_safe_count/C(18,4)',
        'nb3': 'Count subsets satisfying both nonattack and occupied-column conditions.',
        'nb4': 'complete_diagonal_safe_count/C(12,4)',
        'mr1': 'Directly average floor((2A+3B+4C)/13) over all original tuples.',
        'mr2': 'Finite product of two independent enumerated remainder distributions; average (r_A+1)*(r_B+2).',
        'mr3': '(2/5)*mean_A+(3/5)*mean_B; exact original mode probabilities.',
        'mr4': '(2*mean_A-6)-(3*mean_B-8)', 'mr5': '5*mean_remainder-7/4',
        'mr6': 'Condition on the 16 original die pairs. For each finite game count, linearity of expectation and independent identically distributed game samples give N times the enumerated one-game mean; subtract the once-only fee.',
        'mr7': 'Enumerate the original spinner supports {3,6,9,12,15}; per-unit cost 2*(3/2)+4/3=13/3. Cross-check exact rescaling to independent uniform 1..5 with coefficients 6,21.',
        'mr8': 'Directly average new minus old for each of the 216 shared original tuples; cross-check with the two marginal means.',
        'mb1': 'Direct average of complete payments over ordered distinct card draws.',
        'mb2': 'Direct average of final balances over unequal-support original tuples.',
        'mb3': 'Direct average of complete nonlinear-score payments.',
        'mb4': 'Direct average of squared realized remainders, not square of a mean.',
    }
    source_hash = sha256(Path(__file__).read_bytes()).hexdigest()
    public, metadata, private = [], [], {}
    for sequence, key in enumerate(ORDER):
        spec = TASK_SPECS[key]
        tid = 'shared-value-' + key
        boundary = key.startswith(('nb', 'mb'))
        problem = spec['problem']
        public.append({'task_id': tid, 'problem': problem})
        metadata.append(dict(
            task_id=tid, sequence=sequence,
            mechanism='nonattacking' if key.startswith('n') else 'modular_sum',
            stratum='boundary' if boundary else 'related',
            task_type='CONTROLLED_BOUNDARY' if boundary else 'CONTROLLED_COMPOSITION',
            structure_id=spec['structure'], family_id='controlled-family:'+spec['family'],
            natural=False, generated=True, original_natural_task_id=None,
            generator=VERSION, generator_source_sha256=source_hash,
            generation_rule='All 24 specifications fixed in TASK_SPECS before reference calculation or formal runs; no score-dependent selection.',
            learning_relation='Existing skill-conditioned controlled value evaluation, not prospective learning or independent natural transfer.',
            old_panel_relation=spec['old_relation'],
            exposure_status='NEW_CONTROLLED_SPECIFICATION_WITH_DISCLOSED_STRUCTURAL_DERIVATION; parent must freeze its archive overlap audit before execution',
            role='FIXED_ARTIFACT_VALUE_EVALUATION_NOT_PROSPECTIVE_LEARNING',
            operation_role=spec['role'], remaining_actor_work=spec['remaining'],
            maximum_relevant_skill_calls=spec['calls'],
            explicit_wrong_call_negative=False if boundary else None,
            problem_sha256=_digest(problem), problem_utf8_sha256=sha256(problem.encode()).hexdigest(),
            reference_kind='INDEPENDENT_ORIGINAL_SAMPLE_ENUMERATION_AND_EXACT_FINITE_PROBABILITY',
            reference_ref='private/Scoring.json#'+tid))
        private[tid] = dict(
            task_id=tid, gold_answer=str(answers[key]), problem_sha256=_digest(problem),
            reference_version=VERSION, reference_code_sha256=source_hash,
            independent_components=[dict(component_id=k, **refs[k]) for k in spec['components']],
            full_answer_postprocessing=recipes[key],
            candidate_code_or_output_used=False, reference_is_private_to_actor=True,
            public_material_complete=True, fixed_before_B_R=True,
            boundary_interpretation='A legal auxiliary call is not automatically misuse; check the actual assumptions, target quantity and completed answer.' if boundary else None)
    assert len(public) == len(metadata) == len(private) == 24
    assert sum(x['stratum']=='related' for x in metadata) == 16
    assert sum(x['stratum']=='boundary' for x in metadata) == 8
    assert all(x['maximum_relevant_skill_calls'] <= 2 for x in metadata if x['stratum']=='related')
    assert not any(x['task_type']=='PURE_PARAMETER' for x in metadata)
    return public, metadata, private
