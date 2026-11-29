"""Bounded arithmetic for a read-only, post-hoc trace audit.

This module does not import any experiment runner, model client, candidate,
Worker, scorer or budget. It evaluates researcher-transcribed expressions only;
semantic eligibility and exact source quotes remain explicit review records.
It is NOT installed as an Actor tool or a new final-answer protocol.
"""
import ast
from fractions import Fraction
import math

VERSION = 'offline-exact-arithmetic-allowlist-v1'


class UnsupportedExpression(ValueError):
    pass


def calculate(expression, bindings=None):
    if not isinstance(expression, str) or len(expression) > 12000:
        raise UnsupportedExpression('EXPRESSION_SIZE')
    tree = ast.parse(expression, mode='eval')
    if sum(1 for _ in ast.walk(tree)) > 600:
        raise UnsupportedExpression('EXPRESSION_NODES')
    env = {k: Fraction(str(v)) for k, v in (bindings or {}).items()}

    def checked(value):
        value = Fraction(value)
        if max(value.numerator.bit_length(), value.denominator.bit_length()) > 4096:
            raise UnsupportedExpression('NUMBER_SIZE')
        return value

    def integer(value):
        if value.denominator != 1:
            raise UnsupportedExpression('INTEGER_ARGUMENT_REQUIRED')
        return value.numerator

    def visit(node, depth=0):
        if depth > 40:
            raise UnsupportedExpression('EXPRESSION_DEPTH')
        if isinstance(node, ast.Constant) and type(node.value) in (int, float):
            # Recover decimal text exactly rather than its binary float value.
            return checked(Fraction(ast.get_source_segment(expression, node)))
        if isinstance(node, ast.Name) and node.id in env:
            return checked(env[node.id])
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
            value = visit(node.operand, depth + 1)
            return value if isinstance(node.op, ast.UAdd) else -value
        if isinstance(node, ast.BinOp):
            left, right = visit(node.left, depth + 1), visit(node.right, depth + 1)
            if isinstance(node.op, ast.Add): result = left + right
            elif isinstance(node.op, ast.Sub): result = left - right
            elif isinstance(node.op, ast.Mult): result = left * right
            elif isinstance(node.op, ast.Div): result = left / right
            elif isinstance(node.op, ast.FloorDiv): result = left // right
            elif isinstance(node.op, ast.Mod): result = left % right
            elif isinstance(node.op, ast.Pow):
                exponent = integer(right)
                if abs(exponent) > 100:
                    raise UnsupportedExpression('EXPONENT_BOUND')
                result = left ** exponent
            else:
                raise UnsupportedExpression('OPERATOR_NOT_ALLOWED')
            return checked(result)
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and not node.keywords:
            args = [visit(x, depth + 1) for x in node.args]
            name = node.func.id
            if name in ('comb', 'binom', 'C') and len(args) == 2:
                n, k = map(integer, args)
                if not 0 <= k <= n <= 1000:
                    raise UnsupportedExpression('COMBINATION_RANGE')
                return checked(math.comb(n, k))
            if name in ('Fraction', 'Rational') and len(args) == 2:
                return checked(args[0] / args[1])
            if name == 'floor' and len(args) == 1:
                return checked(math.floor(args[0]))
            if name == 'factorial' and len(args) == 1 and 0 <= integer(args[0]) <= 500:
                return checked(math.factorial(integer(args[0])))
            raise UnsupportedExpression('CALL_NOT_ALLOWED')
        raise UnsupportedExpression('SYNTAX_NOT_ALLOWED:' + type(node).__name__)

    return checked(visit(tree.body))


def self_check():
    cases = [('340*10', '3400'), ('1-(1-1416/4845)**3', '2719012168/4212283375'),
             ('comb(5,2)', '10'), ('0.1+0.2', '3/10'), ('floor(7/3)', '2')]
    for expression, expected in cases:
        assert calculate(expression) == Fraction(expected)
    for bad in ['__import__("os").system("true")', '(1).__class__',
                '[x for x in range(3)]', '10**1000000', '2^3', 'unknown+1', 'True+1']:
        try:
            calculate(bad)
        except (UnsupportedExpression, ValueError, SyntaxError):
            continue
        raise AssertionError('UNSAFE_OR_UNSUPPORTED_EXPRESSION_ACCEPTED')
    return {'arithmetic_cases': len(cases), 'rejection_cases': 7, 'passed': True}


def audit_reviews(run):
    """Verify citations, recompute recorded arithmetic, preserve old verdicts."""
    from pathlib import Path
    import collections
    import datetime
    import hashlib
    import json
    import time

    run = Path(run)
    began = time.perf_counter()
    read = lambda p: json.loads(p.read_text())
    sha = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    manifest = read(run / 'Input_Manifest.json')
    expected = {(x['task_id'], x['group']): x for x in manifest}
    assert len(expected) == 48
    reviews = []
    for path in sorted((run / 'reviews').glob('*.json')):
        records = read(path)
        assert isinstance(records, list)
        reviews.extend(records)
    assert len(reviews) == 48 and {(x['task_id'], x['group']) for x in reviews} == set(expected)
    quotes = 0
    recomputations = []
    root_positive_checks = []

    for row in reviews:
        item = expected[row['task_id'], row['group']]
        trace_path = Path(item['trace'])
        assert sha(trace_path) == item['trace_sha256'], 'EXPORTED_TRACE_DRIFT'
        trace = read(trace_path)
        assert row['all_rounds_read'] == 4 and len(trace['responses']) == 4
        assert row['original_status'] == trace['original_status'] == item['original_status']
        raw = {x['request_id']: x for x in trace['responses']}

        def verify_quotes(value):
            nonlocal quotes
            if isinstance(value, dict):
                if all(k in value for k in ('request_id', 'exact_quote', 'char_start', 'char_end', 'content_sha256')):
                    response = raw[value['request_id']]
                    assert response['content_sha256'] == value['content_sha256']
                    assert response['content'][value['char_start']:value['char_end']] == value['exact_quote'], 'QUOTE_MISMATCH'
                    quotes += 1
                for child in value.values():
                    verify_quotes(child)
            elif isinstance(value, list):
                for child in value:
                    verify_quotes(child)

        verify_quotes(row)
        gold = Fraction(read(Path(trace['private_reference_path']))[row['task_id']]['gold_answer'])
        eligible = []
        for index, candidate in enumerate(row['expression_candidates']):
            expression = candidate.get('normalized_expression')
            result = dict(task_id=row['task_id'], group=row['group'], candidate_index=index,
                          expression=expression, gold_used_to_select_expression=False)
            if expression:
                try:
                    value = calculate(expression, candidate.get('bindings') or {})
                    result.update(status='RECOMPUTED', value=str(value), equals_frozen_answer=value == gold)
                    expected_value = candidate.get('evaluation_value')
                    if expected_value is not None:
                        assert Fraction(str(expected_value)) == value, 'REVIEW_ARITHMETIC_DISAGREEMENT'
                    # Semantic flags come from full-trace human/Codex-assisted review,
                    # not from inspecting whether arithmetic happens to match gold.
                    valid = all(candidate.get(k) is True for k in
                                ('complete_target', 'unambiguous', 'operational_at_end', 'valid_inputs'))
                    if valid and value == gold:
                        eligible.append(index)
                except (UnsupportedExpression, SyntaxError, ZeroDivisionError, ValueError) as error:
                    result.update(status='NOT_DIRECTLY_EVALUABLE', reason=str(error))
            else:
                result.update(status='NO_COMPLETE_NUMERIC_EXPRESSION')
            recomputations.append(result)
        computed_positive = row['original_status'] == 'FAIL' and bool(eligible)
        assert computed_positive == row['strict_mechanical_recoverable'], 'STRICT_CLASSIFICATION_DISAGREEMENT'
        if computed_positive:
            root_positive_checks.append(dict(task_id=row['task_id'], group=row['group'], eligible_candidates=eligible))

    originals = read(run / 'Protected_Originals.json')
    assert all(sha(Path(x['path'])) == x['sha256'] for x in originals), 'ORIGINAL_ARCHIVE_MODIFIED'
    groups = {}
    for group in ('B1', 'R1'):
        part = [x for x in reviews if x['group'] == group]
        groups[group] = dict(episodes=len(part), original_status=dict(collections.Counter(x['original_status'] for x in part)),
                             categories=dict(collections.Counter(x['category'] for x in part)),
                             strict_mechanical_recoverable=sum(x['strict_mechanical_recoverable'] for x in part))
    assert groups['B1']['original_status'] == {'PASS': 13, 'FAIL': 11}
    assert groups['R1']['original_status'] == {'PASS': 14, 'FAIL': 10}
    result = dict(version=VERSION, created_at_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
                  protocol_sha256=sha(run / 'Audit_Protocol.json'), tasks=24, episodes=48, original_responses=192,
                  exact_citations_verified=quotes, protected_original_files_verified=len(originals),
                  groups=groups, strict_positive_checks=root_positive_checks,
                  expression_recomputations=recomputations,
                  recomputation_status_counts=dict(collections.Counter(x['status'] for x in recomputations)),
                  semantic_eligibility='FULL_TRACE_RESEARCHER_ASSISTED_REVIEW_NOT_AUTOMATIC_GOLD_SELECTION',
                  new_experiment_model_requests=0, new_worker_calls=0, new_formal_scores=0,
                  old_scores_modified=False, production_interface_changed=False,
                  local_audit_seconds=time.perf_counter()-began, self_check=self_check(),
                  reviews=[dict(path=str(path), sha256=sha(path)) for path in sorted((run / 'reviews').glob('*.json'))])
    (run / 'Mechanical_Recalculation.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    (run / 'Episode_Audit.json').write_text(json.dumps(reviews, ensure_ascii=False, indent=2) + '\n')
    return result


if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser()
    parser.add_argument('--audit-run')
    args = parser.parse_args()
    if args.audit_run:
        result = audit_reviews(args.audit_run)
        print(json.dumps({k: result[k] for k in ('tasks', 'episodes', 'groups', 'strict_positive_checks',
                                               'exact_citations_verified', 'recomputation_status_counts')}))
    else:
        print(json.dumps(self_check()))
