"""Host-only independent TRAIN references. Never installed as a learned skill."""
from fractions import Fraction
from itertools import combinations, permutations, product
from math import prod
import time


def modular_expectation(weights, upper, modulus):
    # Source: integer convolution; small cases independently use full tuples.
    counts = [1] + [0] * (modulus - 1)
    for w in weights:
        nxt = [0] * modulus
        for r, count in enumerate(counts):
            for x in range(1, upper + 1):
                nxt[(r + w * x) % modulus] += count
        counts = nxt
    answer = Fraction(sum(r * c for r, c in enumerate(counts)), upper ** len(weights))
    if upper ** len(weights) <= 200000:
        brute = Fraction(sum(sum(w*x for w,x in zip(weights, xs)) % modulus
                             for xs in product(range(1, upper+1), repeat=len(weights))),
                         upper ** len(weights))
        assert brute == answer
    return str(answer)


def grid_count(size, total):
    rows = [r for r in product(range(total+1), repeat=size)
            if sum(r) == total and len([v for v in r if v]) == len({v for v in r if v})]
    # Full Cartesian product of permissible rows, no candidate's recurrence.
    return str(sum(all(sum(col) == total and len([v for v in col if v]) == len({v for v in col if v})
                       for col in zip(*g)) for g in product(rows, repeat=size)))


def polynomial_count(size, degree):
    counts = [0] * size
    for ys in permutations(range(1, size+1)):
        differences = list(ys)
        actual = 0
        for d in range(1, size):
            differences = [b-a for a,b in zip(differences,differences[1:])]
            if any(differences): actual = d
        counts[actual] += 1
    return str(counts[degree] if degree < size else 0)


def tournament_count(players):
    edges = list(combinations(range(players), 2))
    result = 0
    for bits in range(1 << len(edges)):
        wins = [0] * players
        played = []
        for k,(a,b) in enumerate(edges):
            win,lose = (a,b) if bits >> k & 1 else (b,a)
            wins[win] += 1
            played.append((win,lose))
        result += all(wins[win] >= wins[lose] for win,lose in played)
    return str(result)


def references():
    begun = time.monotonic()
    specification = {
        'modular_sum': (modular_expectation, dict(weights=[1,2,4,8,16,32], upper=100, modulus=64), [
            ('one_value',dict(weights=[1],upper=1,modulus=2)),
            ('wrap',dict(weights=[1],upper=5,modulus=3)),
            ('dependent_carries',dict(weights=[1,2],upper=3,modulus=4)),
            ('noncoprime',dict(weights=[2,4],upper=4,modulus=6)),
            ('unequal_weights',dict(weights=[1,3,5],upper=3,modulus=7)),
            ('modulus_one',dict(weights=[1,2],upper=3,modulus=1))]),
        'integer_grid': (grid_count, dict(size=3,total=7), [
            ('zero_repeated',dict(size=2,total=0)), ('one_cell',dict(size=1,total=5)),
            ('two_by_two',dict(size=2,total=3)), ('nonzero_equality',dict(size=2,total=4)),
            ('three_by_three_small',dict(size=3,total=2)), ('three_by_three_distinct',dict(size=3,total=4))]),
        'polynomial_permutations': (polynomial_count, dict(size=6,degree=5), [
            ('linear_two',dict(size=2,degree=1)), ('constant_two',dict(size=2,degree=0)),
            ('quadratic_three',dict(size=3,degree=2)), ('linear_four',dict(size=4,degree=1)),
            ('cubic_four',dict(size=4,degree=3)), ('quartic_five',dict(size=5,degree=4))]),
        'score_ordered_tournaments': (tournament_count, dict(players=6), [
            (f'players_{n}',dict(players=n)) for n in range(0,6)])}
    result = {}
    for job,(fn,source,cases) in specification.items():
        result[job] = dict(source_conditions=source,source_answer=fn(**source),
            cases=[dict(label=label,raw_conditions=args,expected=fn(**args)) for label,args in cases],
            method={'modular_sum':'Exact integer residue convolution; all six small cases also independently enumerate tuples.',
                    'integer_grid':'Enumerate all admissible rows and their Cartesian products; test each column directly.',
                    'polynomial_permutations':'Enumerate every output permutation; exact successive finite differences determine its interpolant degree.',
                    'score_ordered_tournaments':'Enumerate all labeled edge orientations, compute wins, then check every edge against final scores.'}[job])
    return dict(jobs=result,elapsed_seconds=time.monotonic()-begun,
                reference_is_host_code_not_candidate=True,model_calls=0,worker_calls=0)
