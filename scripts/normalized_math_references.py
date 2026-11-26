"""Independent finite host references for the four already exposed sources.

Never imports or executes a candidate, reads private answers, or opens future
tasks. Reference arithmetic/enumeration is deliberately separate from the DP
implementations in the archived candidates.
"""
import itertools
import math


def digit_pairs(n):
    return sum('0' not in str(a) and '0' not in str(n-a) for a in range(1,n))


def graph(n,edges):
    matrix=[[False]*n for _ in range(n)]
    for a,b in edges:matrix[a][b]=matrix[b][a]=True
    return matrix


def paths(matrix):
    n=len(matrix)
    return sum(all(matrix[order[i]][order[i+1]] for i in range(n-1))
               for order in itertools.permutations(range(n)))


def exact_sum(values):
    # Independent, direct integer addition, not a call to candidate sum_ints.
    value=0
    for number in values:value+=number
    return value


def plan(candidate):
    entry=candidate['entry_point']
    if entry=='count_no_zero_digit_pairs':
        checks=[dict(kind='boundary' if n in {2,1000000} else 'basic',arguments={'n':n},
                     expected=digit_pairs(n),reference='Enumerate every a in [1,n-1]; b=n-a; inspect decimal digits.')
                for n in [2,3,10,11,100,1000000]]
        checks.append(dict(kind='unsupported',arguments={'n':1},expect_contract_rejection=True))
        source=dict(determinate=True,expected_answer=str(digit_pairs(1000)),
            method='Independent enumeration of all 999 ordered positive pairs summing to the public 1000.',
            source_arguments_match_public_problem=candidate['source_arguments']=={'n':1000})
    elif entry=='count_hamiltonian_paths':
        examples=[('boundary',2,[(0,1)]),('basic',2,[]),
                  ('basic',4,[(0,1),(1,2),(2,3),(3,0)]),
                  ('basic',4,[(0,1),(0,2),(0,3)]),
                  ('basic',5,list(itertools.combinations(range(5),2)))]
        checks=[]
        for kind,n,edges in examples:
            matrix=graph(n,edges)
            checks.append(dict(kind=kind,arguments={'n':n,'adj':matrix},expected=paths(matrix),
                reference='Enumerate all vertex permutations; accept exactly those with adjacent consecutive vertices.'))
        checks.append(dict(kind='boundary',arguments={'n':12,'adj':graph(12,list(itertools.combinations(range(12),2)))},
            expected=math.factorial(12),reference='In the complete graph every one of 12! vertex permutations is a path.'))
        checks.append(dict(kind='unsupported',arguments={'n':3,'adj':graph(2,[(0,1)])},
            expect_error='ValueError',reference='Existing contract explicitly rejects matrix dimensions inconsistent with n.'))
        checks.append(dict(kind='unsupported',arguments={'n':13,'adj':[]},expect_contract_rejection=True))
        numbers=[int(''.join(str(k) for k in range(1,n+1))) for n in range(1,10)]
        actual=[[i!=j and math.gcd(a,b)==1 for j,b in enumerate(numbers)] for i,a in enumerate(numbers)]
        authored=candidate['source_arguments']['adj']
        differences=[dict(row=i,column=j,archived=authored[i][j],public_gcd_graph=actual[i][j])
            for i in range(9) for j in range(9) if authored[i][j]!=actual[i][j]]
        source=dict(determinate=True,expected_answer=str(paths(actual)),
            method='Public integers 1,12,...,123456789; exact gcd edges, followed by all 9! permutations.',
            source_arguments_match_public_problem=not differences and candidate['source_arguments']['n']==9,
            mapping_differences=differences,public_numbers=numbers)
    elif entry=='sum_ints':
        values=[[],[-2,0,5],[123]*100,[-10**12,10**12,7]]
        checks=[dict(kind='boundary' if i in {0,2,3} else 'basic',arguments={'nums':nums},
                     expected=exact_sum(nums),reference='Direct exact integer addition of the listed constants.') for i,nums in enumerate(values)]
        checks += [dict(kind='unsupported',arguments={'nums':value},expect_contract_rejection=True)
                   for value in [[True],['1'],'not a list']]
        source=dict(determinate=False,expected_answer=None,
            method='The public problem specifies only 16 remaining raisins and no removed quantities.',
            reason='Two different positive removal assignments satisfy the statement. No unique initial quantity is determined.',
            countermodels=[dict(given_away=1,eaten=1,remaining=16,initial=18),
                           dict(given_away=2,eaten=1,remaining=16,initial=19)],
            archived_mapping_issue='The original adapter explicitly assumes zero removed; this condition is absent from the public problem.')
    else:
        return dict(status='REFERENCE_UNAVAILABLE',reason='No independent host reference is defined for this entry.')
    return dict(status='INDEPENDENT_REFERENCE_READY',entry_point=entry,checks=checks,source_reference=source,
        no_candidate_execution=True,no_future_material=True,private_reference_not_used_to_build_tests=True)
