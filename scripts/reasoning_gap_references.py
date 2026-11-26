"""Host-only finite references for two exposed training gaps; never a skill.

No candidate import, future task read, or model call. These implementations
remain outside Teacher/Actor/compiler projections.
"""
from fractions import Fraction
from math import gcd


def digit_pairs(total):
    return sum('0' not in str(a) + str(total - a) for a in range(1, total))


def digit_breakdown(total):
    counts = {}
    for a in range(1, total):
        b = total - a
        if '0' not in str(a) + str(b):
            key = f'{len(str(a))},{len(str(b))}'
            counts[key] = counts.get(key, 0) + 1
    return counts


def coin_reference(steps, probabilities, stop_multiple, success_multiple):
    """Exact equations on position residues, plus independently propagated paths.

    All fixed fixtures use positive steps, success_multiple divisible by the
    stopping multiple, and almost-sure absorption. Initial position 0 is empty:
    boundary tests occur after the first jump, not at time zero.
    """
    ps = list(map(Fraction, probabilities))
    assert sum(ps) == 1 and all(p >= 0 for p in ps)
    assert all(type(s) is int and s > 0 for s in steps)
    assert success_multiple % stop_multiple == 0
    period = success_multiple
    reachable = {s % period for s, p in zip(steps, ps) if p and s % stop_multiple}
    frontier = list(reachable)
    while frontier:
        r = frontier.pop()
        for s, p in zip(steps, ps):
            nxt = (r + s) % period
            if p and nxt % stop_multiple and nxt not in reachable:
                reachable.add(nxt)
                frontier.append(nxt)
    transient = sorted(reachable)
    idx = {r: i for i, r in enumerate(transient)}
    matrix = [[Fraction(i == j) for j in range(len(idx))] + [Fraction(0)]
              for i in range(len(idx))]
    for r, i in idx.items():
        for step, probability in zip(steps, ps):
            nxt = (r + step) % period
            if nxt in idx:
                matrix[i][idx[nxt]] -= probability
            elif nxt == 0:
                matrix[i][-1] += probability
    for col in range(len(idx)):
        pivot = next(i for i in range(col, len(idx)) if matrix[i][col])
        matrix[col], matrix[pivot] = matrix[pivot], matrix[col]
        scale = matrix[col][col]
        matrix[col] = [x / scale for x in matrix[col]]
        for i in range(len(idx)):
            if i != col:
                scale = matrix[i][col]
                matrix[i] = [a - scale * b for a, b in zip(matrix[i], matrix[col])]
    values = {r: matrix[i][-1] for r, i in idx.items()}
    answer = sum(p * (values[s % period] if s % period in values
                      else Fraction(s % period == 0))
                 for s, p in zip(steps, ps))
    # A second, finite method propagates explicit surviving paths. No equations.
    alive = {0: Fraction(1)}
    success = Fraction(0)
    for _ in range(256):
        nxt = {}
        for position, mass in alive.items():
            for step, p in zip(steps, ps):
                new = position + step
                if new % stop_multiple == 0:
                    if new % success_multiple == 0:
                        success += mass * p
                else:
                    nxt[new] = nxt.get(new, Fraction(0)) + mass * p
        alive = {x: p for x, p in nxt.items() if p}
        if not alive:
            break
    unresolved = sum(alive.values(), Fraction(0))
    assert success <= answer <= success + unresolved
    assert unresolved < Fraction(1, 10**10)
    return dict(answer=str(answer),
                fraction=[answer.numerator, answer.denominator],
                finite_path_lower=str(success), finite_path_remaining=str(unresolved),
                independent_methods_agree=True)


def references():
    digit_values = [2, 3, 10, 11, 100, 1000000, 1, 101]
    digits = [
        dict(label=f'total_{n}', raw_conditions={'total': n},
             expected=digit_pairs(n),
             purpose=('Empty positive-pair boundary; a truthful scope rejection is allowed.'
                      if n == 1 else 'Ordered positive pairs, actual decimal digits without padding.'))
        for n in digit_values
    ]
    coin_inputs = [
        ('unbiased', [3, 7], ['1/2', '1/2'], 5, 10),
        ('reversed_bias', [3, 7], ['1/3', '2/3'], 5, 10),
        ('strong_bias', [3, 7], ['3/4', '1/4'], 5, 10),
        ('only_three', [3, 7], ['1', '0'], 5, 10),
        ('only_seven', [3, 7], ['0', '1'], 5, 10),
        ('first_jump_success', [10, 10], ['1/2', '1/2'], 5, 10),
        ('first_jump_failure', [5, 5], ['1/2', '1/2'], 5, 10),
        ('changed_coin_period', [1, 2], ['1/2', '1/2'], 3, 6),
    ]
    coins = []
    for label, steps, probabilities, stop, success in coin_inputs:
        raw = dict(steps=steps, probabilities=probabilities,
                   stop_multiple=stop, success_multiple=success,
                   initial_position=0, initial_position_empty=True)
        coins.append(dict(label=label, raw_conditions=raw,
                          **coin_reference(steps, probabilities, stop, success)))
    source_coin = coin_reference([3, 7], ['2/3', '1/3'], 5, 10)
    assert source_coin['answer'] == '20/31'
    source_digits = digit_pairs(1000)
    assert source_digits == 738 and digit_breakdown(1000)['3,3'] == 576
    return dict(
        digits=dict(source_answer=str(source_digits), source_total=1000,
                    source_length_breakdown=digit_breakdown(1000), cases=digits),
        absorption=dict(source_answer=source_coin['answer'],
                        source_independent_check=source_coin, cases=coins),
        method=dict(digits='Directly enumerate a=1..total-1; b=total-a; inspect actual decimal representations.',
                    absorption='Exact rational residue equations and a separate 256-step absolute-position path propagation bound. Start0 is empty; test coins only after jumps.'),
        no_candidate_execution=True, future_material_read=False)
