"""Predeclared paired endpoints. Pure Python; no task/answer/model access."""
import collections
import math
import random

RESOLVED = {'PASS', 'FAIL', 'FAIL_NO_FINISH', 'FAIL_NO_SUBMIT'}


def mcnemar(gain, loss):
    n = gain + loss
    return min(1., 2 * sum(math.comb(n, k) for k in range(min(gain, loss)+1)) / 2**n) if n else 1.


def binomial_tail(k, n, p):
    return sum(math.comb(n, j) * p**j * (1-p)**(n-j) for j in range(k, n+1))


def exact_interval(k, n):
    if not n:
        return None
    def invert(k, q):
        lo, hi = 0., 1.
        for _ in range(80):
            mid = (lo+hi)/2
            if binomial_tail(k, n, mid) < q: lo = mid
            else: hi = mid
        return (lo+hi)/2
    return [0. if not k else invert(k, .025), 1. if k == n else invert(k+1, .975)]


def compare(pairs, costs, walls, rescue_rule, integrity_passed=False):
    """All frozen tasks remain in denominator; missing outcomes are not FAIL."""
    n = len(pairs)
    assert n and rescue_rule in ('positive_count_descriptive', 'above_5pct_exact')
    bp = sum(x['D']=='PASS' for x in pairs)
    cp = sum(x['C']=='PASS' for x in pairs)
    complete = [x for x in pairs if x['D'] in RESOLVED and x['C'] in RESOLVED]
    gain = sum(x['D']!='PASS' and x['C']=='PASS' for x in complete)
    loss = sum(x['D']=='PASS' and x['C']!='PASS' for x in complete)
    both = sum(x['D']==x['C']=='PASS' for x in complete)
    neither = len(complete)-gain-loss-both
    missing = len(complete) != n
    lo = hi = 0
    for x in pairs:
        d = [int(x['D']=='PASS')] if x['D'] in RESOLVED else [0,1]
        c = [int(x['C']=='PASS')] if x['C'] in RESOLVED else [0,1]
        lo += min(c)-max(d); hi += max(c)-min(d)
    nofinish = [x for x in pairs if x['D']=='FAIL_NO_FINISH']
    rescued = sum(x['C']=='PASS' for x in nofinish)
    rescue_complete = bool(nofinish) and all(x['C'] in RESOLVED for x in nofinish)
    rescue_p = binomial_tail(rescued, len(nofinish), .05) if rescue_complete else None
    rescue_ok = rescue_complete and (rescued >= 1 if rescue_rule == 'positive_count_descriptive' else rescue_p < .05)
    p = mcnemar(gain, loss) if not missing else None
    groups = collections.defaultdict(list)
    for x in complete: groups[x['group_id']].append(int(x['C']=='PASS')-int(x['D']=='PASS'))
    draws=[]
    if not missing:
        rng=random.Random(20261208); gs=list(groups.values())
        for _ in range(10000):
            sample=[rng.choice(gs) for _ in gs]
            draws.append(sum(map(sum,sample))/sum(map(len,sample)))
        draws.sort()
    gates={
        'accuracy':not missing and cp-bp >= math.ceil(.10*n) and p < .01,
        'retention_and_rescue':not missing and bp>0 and both >= math.ceil(.9*bp) and rescue_ok,
        'efficiency':not missing and bp>0 and cp>0 and costs['D']>0 and walls['D']>0
            and costs['C']<=.5*costs['D'] and costs['C']/cp<=.35*costs['D']/bp and walls['C']<=.6*walls['D'],
        'integrity':not missing and integrity_passed,
    }
    return dict(N=n, groups=len({x['group_id'] for x in pairs}), D_PASS=bp,C_PASS=cp,
        complete_pairs=len(complete),excluded_from_complete_pairs=n-len(complete),gain=gain,loss=loss,
        both=both,neither=neither,observed_success_difference=cp-bp,
        missing_outcome_difference_bounds=[lo,hi],mcnemar_two_sided=p,
        complete_subset_mcnemar=mcnemar(gain,loss),
        group_bootstrap_95=[draws[249],draws[9749]] if draws else None,
        bootstrap_seed=20261208,bootstrap_replicates=len(draws),
        retention=both/bp if bp else None, rescue=dict(denominator=len(nofinish),success=rescued,
        rate=rescued/len(nofinish) if nofinish else None,
        interval_95=exact_interval(rescued,len(nofinish)) if rescue_complete else None,
        rule=rescue_rule,p_above_5pct=rescue_p if rescue_rule=='above_5pct_exact' else None,
        estimable=rescue_complete),gates=gates,
        decision='PASSED' if all(gates.values()) else 'NOT_PASSED')
