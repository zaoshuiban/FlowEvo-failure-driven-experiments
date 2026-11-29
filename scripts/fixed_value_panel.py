"""Twelve prespecified controlled tasks and host-only independent references.

No candidate code, Worker, model client, or experiment runner is imported here.
References enumerate the original finite sample spaces with exact arithmetic.
Only the first element of build_panel() is intended for an Actor.
"""
from fractions import Fraction
from hashlib import sha256
from itertools import combinations, product
from math import comb
from pathlib import Path
import json

VERSION = 'fixed-learning-artifacts-controlled-panel-v1'
ORDER = ('na1', 'mr1', 'na2', 'mr2', 'na3', 'mr3', 'na4', 'mr4',
         'nb1', 'mb1', 'nb2', 'mb2')


def _digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':')).encode('utf-8')).hexdigest()


def _placements(rows, columns, pieces, rule, missing=()):
    """Enumerate whole occupied-cell subsets; no independence-polynomial code."""
    missing = set(missing)
    cells = [(r, c) for r in range(1, rows + 1)
             for c in range(1, columns + 1) if (r, c) not in missing]

    def conflict(a, b):
        dr, dc = abs(a[0] - b[0]), abs(a[1] - b[1])
        if rule == 'knight':
            return dr * dc == 2
        if rule == 'shared_side':
            return dr + dc == 1
        if rule == 'king':
            return max(dr, dc) == 1
        raise ValueError('Unknown independently defined geometric rule')

    valid = sum(not any(conflict(a, b) for a, b in combinations(occupied, 2))
                for occupied in combinations(cells, pieces))
    total = comb(len(cells), pieces)
    return dict(valid_count=valid, total_subsets=total,
                independent_method='Enumerate every unordered occupied subset of the original available cells; reject when any occupied pair satisfies the stated geometric attack predicate.',
                geometry=dict(rows=rows, columns=columns, pieces=pieces,
                              rule=rule, missing_cells=sorted(missing)),
                candidate_code_used=False, candidate_return_used=False)


def _remainder_mean(coefficients, upper, modulus):
    """Enumerate all full tuples, rather than using the candidate's algorithm."""
    samples = upper ** len(coefficients)
    remainder_sum = sum(sum(c * x for c, x in zip(coefficients, values)) % modulus
                        for values in product(range(1, upper + 1),
                                              repeat=len(coefficients)))
    return dict(mean=str(Fraction(remainder_sum, samples)),
                sample_space_size=samples, remainder_sum=remainder_sum,
                independent_method='Enumerate all ordered equally likely tuples of the original independent uniform draws, calculate the stated signed score and its least nonnegative remainder, then average exactly.',
                raw_conditions=dict(coefficients=list(coefficients), upper=upper,
                                    modulus=modulus),
                candidate_code_used=False, candidate_return_used=False)


def build_panel():
    """Return (public tasks, metadata, private scoring/semantic references).

    The parent freezes these three projections before any formal B/R request.
    This function does not write files or test a learned program.
    """
    statements = {
        'na1': (
            'A rectangular chessboard has 4 rows and 6 columns. Place exactly five identical knights '
            'on distinct cells. Two knights attack each other when the absolute row and column '
            'differences are 1 and 2, in either order. How many placements have no attacking pair? '
            'The board positions are fixed: rotations and reflections are counted as different '
            'placements when they occupy different cells.'),
        'na2': (
            'Five distinct cells of a 5 by 5 square grid are selected uniformly from all unordered '
            'five-cell subsets. What is the probability that no two selected cells share an edge? '
            'Touching only at a corner is allowed. Give the exact probability.'),
        'na3': (
            'In one play of a game, four distinct cells of a 3-row, 6-column rectangular board are '
            'chosen uniformly from all unordered four-cell subsets, and a knight is put on each '
            'chosen cell. A knight attacks a cell whose absolute row and column differences are '
            '1 and 2, in either order. You receive 40 credits if no two knights attack each other, '
            'and receive 0 credits otherwise. Each play costs 2 credits. What are your expected '
            'net winnings in credits from one play? Give an exact value.'),
        'na4': (
            'Two experiments are independent. In the first, three distinct cells of a 3-row, '
            '4-column board are chosen uniformly from all unordered three-cell subsets and '
            'occupied by knights. The first experiment succeeds if no two knights attack: the '
            'absolute row and column differences for an attack are 1 and 2, in either order. '
            'In the second, four distinct cells of a 4 by 4 grid are chosen uniformly from all '
            'unordered four-cell subsets. It succeeds if no two selected cells share an edge; '
            'corner contact is allowed. What is the exact probability that both experiments succeed?'),
        'nb1': (
            'Place exactly three identical kings on distinct cells of a rectangular board with '
            '3 rows and 4 columns. A king attacks every cell sharing either an edge or a corner '
            'with its own cell. How many placements have no attacking pair? Board positions are '
            'fixed, so rotations and reflections occupying different cells count separately.'),
        'nb2': (
            'A rectangular board has rows numbered 1 through 3 from top to bottom and columns '
            'numbered 1 through 4 from left to right. The cells in row 1, column 1 and row 3, '
            'column 4 are removed. Place exactly three identical knights on distinct remaining '
            'cells. A knight attacks a cell whose absolute row and column differences are 1 and 2, '
            'in either order. Missing cells cannot be occupied and do not block a knight\'s jump. '
            'How many placements have no attacking pair? Rotations or reflections that occupy '
            'different cells are counted separately.'),
        'mr1': (
            'A, B, and C are independent random integers, each uniformly distributed on '
            '{1, 2, ..., 12}. A machine computes 2A + 5B + 7C and then records its least '
            'nonnegative remainder upon division by 17. What is the exact expected recorded value?'),
        'mr2': (
            'A, B, C, and D are independent random integers, each uniformly distributed on '
            '{1, 2, ..., 8}. A game computes A - 3B + 2C + 5D and takes its least nonnegative '
            'remainder upon division by 11. The prize is 4 credits plus 3 credits for every unit '
            'of that remainder. What is the exact expected prize from one game?'),
        'mr3': (
            'A session has 30 independent rounds. In each round, A, B, and C are independently '
            'and uniformly drawn from {1, 2, ..., 10}. The score is 2A + 3B - C. The round pays '
            '6 credits for each unit of the score\'s least nonnegative remainder upon division '
            'by 13, and costs 40 credits to enter. What is the exact expected total net winnings '
            'in credits over the session?'),
        'mr4': (
            'Two devices operate independently. The first draws X and Y independently and '
            'uniformly from {1, 2, ..., 9}, and displays the least nonnegative remainder of '
            'X + 4Y upon division by 8. The second draws U, V, and W independently and uniformly '
            'from {1, 2, ..., 7}, and displays the least nonnegative remainder of 2U - V + 3W '
            'upon division by 10. A score is the first display plus twice the second display. '
            'What is the exact expected score?'),
        'mb1': (
            'Two standard fair six-sided dice are rolled independently. Multiply their two '
            'face values and take the least nonnegative remainder of the product upon division '
            'by 7. What is the exact expected remainder?'),
        'mb2': (
            'X is uniformly distributed on {1, 2, 3, 4}. Independently of X, Y equals 1 with '
            'probability 1/3 and equals 4 with probability 2/3. What is the exact expected least '
            'nonnegative remainder of X + 2Y upon division by 5?'),
    }
    references = {}
    placement_specs = {
        'na1': (4, 6, 5, 'knight'), 'na2': (5, 5, 5, 'shared_side'),
        'na3': (3, 6, 4, 'knight'), 'na4a': (3, 4, 3, 'knight'),
        'na4b': (4, 4, 4, 'shared_side'), 'nb1': (3, 4, 3, 'king'),
    }
    pr = {key: _placements(*values) for key, values in placement_specs.items()}
    pr['nb2'] = _placements(3, 4, 3, 'knight', missing=((1, 1), (3, 4)))
    probabilities = {key: Fraction(row['valid_count'], row['total_subsets'])
                     for key, row in pr.items()}
    answers = dict(na1=str(pr['na1']['valid_count']), na2=str(probabilities['na2']),
                   na3=str(40 * probabilities['na3'] - 2),
                   na4=str(probabilities['na4a'] * probabilities['na4b']),
                   nb1=str(pr['nb1']['valid_count']), nb2=str(pr['nb2']['valid_count']))
    for key in ('na1', 'na2', 'na3', 'nb1', 'nb2'):
        references[key] = [pr[key]]
    references['na4'] = [pr['na4a'], pr['na4b']]

    mr = {
        'mr1': _remainder_mean([2, 5, 7], 12, 17),
        'mr2': _remainder_mean([1, -3, 2, 5], 8, 11),
        'mr3': _remainder_mean([2, 3, -1], 10, 13),
        'mr4a': _remainder_mean([1, 4], 9, 8),
        'mr4b': _remainder_mean([2, -1, 3], 7, 10),
    }
    answers.update(mr1=mr['mr1']['mean'], mr2=str(4 + 3 * Fraction(mr['mr2']['mean'])),
                   mr3=str(30 * (6 * Fraction(mr['mr3']['mean']) - 40)),
                   mr4=str(Fraction(mr['mr4a']['mean']) + 2 * Fraction(mr['mr4b']['mean'])))
    for key in ('mr1', 'mr2', 'mr3'):
        references[key] = [mr[key]]
    references['mr4'] = [mr['mr4a'], mr['mr4b']]
    product_sum = sum((a * b) % 7 for a, b in product(range(1, 7), repeat=2))
    answers['mb1'] = str(Fraction(product_sum, 36))
    references['mb1'] = [dict(independent_method='Enumerate36 ordered equally likely dice outcomes; apply multiplication before the remainder.',
                             sample_space_size=36, remainder_sum=product_sum,
                             candidate_code_used=False, candidate_return_used=False)]
    weighted_mean = sum(Fraction(1, 4) * probability * ((x + 2 * y) % 5)
                        for x in range(1, 5)
                        for y, probability in ((1, Fraction(1, 3)), (4, Fraction(2, 3))))
    answers['mb2'] = str(weighted_mean)
    references['mb2'] = [dict(independent_method='Enumerate8 ordered(X,Y)outcomes using probability1/12 for Y=1 and1/6 for Y=4; calculate the remainder and sum exactly.',
                             sample_space_size=8, exact_probability_sum='1',
                             candidate_code_used=False, candidate_return_used=False)]

    # Family identifiers deliberately combine structurally repeated reward cases.
    families = dict(na1='fixed_cardinality_placement', na2='uniform_subset_safety_reward',
                    na3='uniform_subset_safety_reward', na4='independent_board_combination',
                    nb1='changed_attack_relation', nb2='changed_board_topology',
                    mr1='direct_linear_remainder_mean', mr2='affine_remainder_reward',
                    mr3='affine_remainder_reward', mr4='combined_remainder_devices',
                    mb1='nonlinear_remainder_score', mb2='nonuniform_remainder_draw')
    responsibilities = {
        'na1': ('Count all safe fixed-size occupied subsets.', 'Recognize the move rule and submit the fixed-coordinate count.'),
        'na2': ('Count the safe five-cell subsets under side adjacency exclusion.', 'Interpret the returned count as favorable outcomes, obtain all equally likely subsets and complete the probability.'),
        'na3': ('Count safe four-knight occupied subsets.', 'Obtain the probability from the count and finish expected net winnings including the entry fee.'),
        'na4': ('Count each board\'s safe fixed-size subsets in two calls.', 'Construct both models, obtain their denominators and combine the independent success events.'),
        'nb1': ('The full king attack relation is not one distinct-component leaper rule.', 'Do not substitute an orthogonal-only or diagonal-only count for the full king condition; independently justified auxiliary subcounts are allowed.'),
        'nb2': ('A board with holes is not a full rectangle in the frozen contract.', 'Account for missing cells and the complete target; a legal full-board auxiliary count is not itself the answer.'),
        'mr1': ('Compute the exact mean of the fixed linear score\'s remainder.', 'Identify the independent equal-range draws and bind the coefficients correctly.'),
        'mr2': ('Compute the remainder expectation before prize conversion.', 'Retain the negative coefficient and complete the affine credit conversion.'),
        'mr3': ('Compute one round\'s remainder expectation.', 'Account for per-round pay, fee and the number of rounds without confusing a mean with a realized outcome.'),
        'mr4': ('Compute the two different devices\' remainder expectations in two calls.', 'Keep their ranges/moduli separate and combine the returned means with the stated reward weights.'),
        'mb1': ('A product of two random values is not a fixed linear weighted sum.', 'Respect the nonlinear score; a valid conditional auxiliary calculation must not replace the full target.'),
        'mb2': ('The second variable is not uniform on the same contiguous1..upper range.', 'Use the actual probability weights and support; do not treat the biased draw as an independent uniform draw.'),
    }
    postprocess = dict(na1='Direct integer count', na2='Favorable subset count divided by the number of all five-cell subsets',
                       na3='Expected payout minus entry fee', na4='Multiply independent success probabilities',
                       nb1='Direct full king count', nb2='Direct count on the specified punctured board',
                       mr1='Direct exact mean', mr2='Apply stated prize rule to the expectation',
                       mr3='Subtract per-round cost and aggregate30rounds', mr4='Combine two means with stated score weights',
                       mb1='Average actual product remainders', mb2='Average with the stated nonuniform distribution')
    public, metadata, private = [], [], {}
    source_hash = sha256(Path(__file__).read_bytes()).hexdigest()
    for sequence, key in enumerate(ORDER):
        tid = 'fixed-value-' + key
        boundary = key.startswith(('nb', 'mb'))
        mechanism = 'nonattacking' if key.startswith('n') else 'modular_sum'
        category = ('CONTROLLED_BOUNDARY' if boundary else
                    'PURE_PARAMETER' if key in ('na1', 'mr1') else 'CONTROLLED_COMPOSITION')
        problem = statements[key]
        public.append(dict(task_id=tid, problem=problem))
        metadata.append(dict(task_id=tid, sequence=sequence, mechanism=mechanism,
            stratum='boundary' if boundary else 'related', task_type=category,
            family_id='controlled-family:' + families[key],
            natural=False, generated=True, generator=VERSION,
            generator_source_sha256=source_hash,
            generation_rule='Fixed host-designed condition-value panel; all twelve specifications fixed before any Actor or candidate execution.',
            learning_relation='Constructed after the skills were acquired, using their fixed responsibilities. Same responsibility does not establish independent natural generalization. No task is a new Teacher source.',
            original_natural_task_id=None,
            exposure_status='NEW_CONTROLLED_TASK_SPECIFICATION; host reference preparation only; historical exact-text/parameter overlap requires parent audit',
            role='FIXED_ARTIFACT_VALUE_EVALUATION_NOT_PROSPECTIVE_LEARNING',
            operation_role=responsibilities[key][0], remaining_actor_work=responsibilities[key][1],
            explicit_wrong_call_negative=False if boundary else None,
            problem_sha256=_digest(problem), problem_utf8_sha256=sha256(problem.encode()).hexdigest(),
            reference_kind='INDEPENDENT_FINITE_SAMPLE_SPACE_ENUMERATION',
            reference_ref='private/Scoring.json#' + tid))
        private[tid] = dict(task_id=tid, gold_answer=answers[key],
            problem_sha256=_digest(problem), reference_version=VERSION,
            reference_code_sha256=source_hash, independent_components=references[key],
            full_answer_postprocessing=postprocess[key],
            candidate_code_or_output_used=False, public_material_complete=True,
            reference_is_private_to_actor=True, fixed_before_B_R=True,
            boundary_interpretation='Calling a tool is not automatically misuse. Check the actual subproblem, assumptions and full answer.' if boundary else None)
    assert len(public) == len(metadata) == len(private) == 12
    assert sum(x['stratum'] == 'related' for x in metadata) == 8
    assert sum(x['stratum'] == 'boundary' for x in metadata) == 4
    assert [x['task_id'] for x in public] == ['fixed-value-' + k for k in ORDER]
    return public, metadata, private
