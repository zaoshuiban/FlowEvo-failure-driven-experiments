"""Zero-API MATH + publisher-tagged AIME preparation in a new immutable Run.

The old MATH-only rules, code, selected files and sealed payload are untouched.
No command reads either sealed future body or runs a model/Worker/scorer.
"""
import argparse
import ast
import collections
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys

REPO = Path(__file__).resolve().parents[1]
RUN_ID = 'natural_domain_baseline_probe_aime_20261129'
RUN = REPO / 'runs' / RUN_ID
OLD_RUN = REPO / 'runs/natural_domain_baseline_probe_20261129'
OLD_SEALED = REPO / 'datasets/natural_domain_baseline_probe_20261129/sealed/Frozen_Future.json'
SEALED = REPO / 'datasets' / RUN_ID / 'sealed/Frozen_Future.json'
VERSION = 'native-math-publisher-aime-domain-data-v3'
V2_COPY = RUN / 'frozen_source/prepare_natural_domain_data_v2.py'
V2_SHA = 'fd572d415bdcd2b62ae514848813e469b9efd8cbfdc82e22204aa3bf78730200'
AIME_PATH = OLD_RUN / 'source_aime/data/train-00000-of-00001.parquet'
AIME_SHA = '9f9066ff48ad2e31f9bf1b1ac6d5e80693195f987985f2859f89dd25ffa51c2d'
AIME_REVISION = 'c94da77eb22bbd6439e62a323bec18493a421302'
ALLOWED_AIME_TAGS = {'Number Theory', 'Combinatorics'}


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


if not V2_COPY.is_file() or file_sha(V2_COPY) != V2_SHA:
    raise ValueError('ARCHIVED_V2_HELPER_IDENTITY')
_spec = importlib.util.spec_from_file_location('immutable_domain_data_v2', V2_COPY)
base = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(base)
# The archival file is in frozen_source instead of scripts; only path context
# changes. The archived Python bytes and pure algorithms are not modified.
base.REPO = REPO
base.OLD = REPO / 'runs/archived_skill_workload_value_20261129'
base.DEPS = REPO / 'runs/taco_function_acquisition_20261120/preparation/python_deps'
base.SEALED = OLD_SEALED
SEED = base.SEED


def load(path):
    path = Path(path)
    if path.resolve() in {OLD_SEALED.resolve(), SEALED.resolve()}:
        raise PermissionError('FUTURE_PAYLOAD_READ_FORBIDDEN')
    return json.loads(path.read_text())


def capped_hamilton(weights, units, capacities):
    if set(weights) != set(capacities) or min(weights.values(), default=0) < 0 or units > sum(capacities.values()):
        raise ValueError('INSUFFICIENT_STRATIFIED_CAPACITY')
    denominator = sum(weights.values())
    if not denominator:
        raise ValueError('EMPTY_POOL')
    quota = {key: min(capacities[key], units * value // denominator) for key, value in weights.items()}
    order = sorted(weights, key=lambda key: (-(units * weights[key] % denominator), key))
    while sum(quota.values()) < units:
        changed = False
        for key in order:
            if quota[key] < capacities[key]:
                quota[key] += 1
                changed = True
                if sum(quota.values()) == units:
                    break
        if not changed:
            raise ValueError('CAPACITY_ALLOCATION_STALLED')
    return quota


def aime_label(tags):
    if not isinstance(tags, list) or not tags or any(not isinstance(tag, str) for tag in tags):
        return None
    if not set(tags) <= ALLOWED_AIME_TAGS:
        return None
    return '+'.join(sorted(set(tags)))


def freeze():
    if (RUN / 'Data_Rules_Freeze.json').exists():
        verify_rules()
        return {'status': 'DATA_RULES_ALREADY_FROZEN', 'rules_sha256': file_sha(RUN / 'Data_Rules.json')}
    prior = load(OLD_RUN / 'Data_Rules_v2.json')
    prior_freeze = load(OLD_RUN / 'Data_Rules_Freeze_v2.json')
    if file_sha(OLD_RUN / 'Data_Rules_v2.json') != prior_freeze['rules_sha256'] or prior_freeze['script_sha256'] != V2_SHA:
        raise ValueError('OLD_V2_IDENTITY')
    if file_sha(AIME_PATH) != AIME_SHA:
        raise ValueError('PINNED_AIME_SOURCE_DRIFT')
    inputs = dict(prior['input_identity'])
    for path in [V2_COPY, OLD_RUN / 'Data_Rules_v2.json', OLD_RUN / 'Data_Rules_Freeze_v2.json',
                 OLD_RUN / 'source_aime/Download_Receipt.json', OLD_RUN / 'source_aime/Label_Metadata_Inspection.json']:
        inputs[str(path.relative_to(REPO))] = file_sha(path)
    for path, sha in inputs.items():
        if file_sha(REPO / path) != sha:
            raise ValueError('INPUT_IDENTITY_DRIFT')
    sources = list(prior['sources']) + [dict(dataset='MathArena/aime_2025', revision=AIME_REVISION,
        split='train', year=2025, path=str(AIME_PATH), sha256=AIME_SHA, source_kind='AIME_PUBLISHER_TAGGED',
        subject_tags_field='problem_type', problem_field='problem', answer_field='answer', id_field='problem_idx',
        record_id='aime-2025-{problem_idx}', label_provenance='MathArena publisher classification, not MATH native labels or asserted MAA official classification')]
    rules = dict(version=VERSION, run_id=RUN_ID, frozen_at=base.now(), seed=SEED,
        scope='MATH native Counting&Probability/NumberTheory Level4/5 plus AIME2025 with publisher target tags; provenance distinct',
        sources=sources, math_filters_and_labels='unchanged from immutable v2 helper/rules', filters=prior['filters'],
        historical_policy=prior['historical_policy'], normalization=prior['normalization'], near_metric=prior['near_metric'],
        target=280, target_pairs=140, train_future_ratio=[1, 1], probe_total=40,
        aime_inclusion='nonempty original problem_type list, set subset of {Combinatorics,Number Theory}; full original list retained',
        aime_label_mapping={'Combinatorics': 'Counting & Probability (publisher mapping)', 'Number Theory': 'Number Theory (publisher mapping)'},
        aime_multilabel='both tags remain a separate original-label-signature stratum; no guessed single label or MATH level',
        aime_reference='publisher answer must be integer0..999, booleans excluded; no inferred solution or model score',
        aime_year='2025 provenance only; NOT a combined year-based Train/Future holdout; AIME I/II not inferred',
        allocation='Hamilton largest remainder140pair units proportional to available family counts; stratum lexical ties; cap each at floor(count/2); leftover units cycle fixed remainder order within capacity; singleton stratumquota0 explicitly retained',
        probe_allocation='Hamilton40 proportional to actualTrain strata, capped by eachTrain count; fixed lexical remainder ties',
        stratum_identity='MATH/subject/Level versus AIME2025/sorted-original-tag-combination',
        family_representative='Source priority MATH then AIME; within source SHA256(seed|family|task_id). Exact/numeric-mask/near connected families across both sources; one record per family.',
        selection_order='SHA256(seed|select|task_id) within strata before split',
        split_order='SHA256(seed|split|task_id), alternatingTrain/Future within each stratum',
        probe_order='SHA256(seed|probe|task_id) withinTrain quota; SHA256(seed|schedule|task_id) for40episode order',
        future_policy=dict(path=str(SEALED), mode='000', verify='metadata andstat only; old and new sealed bodies forbidden',
            security_limit='Raw source files remain readable;000 is an operational barrier, not same-user/root sandbox isolation. No unseal/future-run command.'),
        reference_limit='MATH last balanced boxed exact rational extraction; AIME published exact answer range/type check. Not manual independent re-solving of all references.',
        input_identity=inputs, old_math_only_run=str(OLD_RUN.relative_to(REPO)),
        old_preparation_preserved=True, old_sealed_body_read=False,
        source_scope_change='User approved publisher-tagged AIME after MATH-only zero-request preparation; no authorized/paid model request or outcomes; no full new v2 task text manually read, exposure set unchanged.',
        model_requests=0, worker_calls=0, future_model_scoring=0)
    base.immutable(RUN / 'Data_Rules.json', rules)
    base.immutable(RUN / 'Data_Rules_Freeze.json', dict(version=VERSION, rules_sha256=file_sha(RUN / 'Data_Rules.json'),
        script_sha256=file_sha(Path(__file__)), immutable_v2_helper_sha256=V2_SHA, rules_saved_before_merged_selection=True))
    return dict(status='DATA_RULES_FROZEN', rules_sha256=file_sha(RUN / 'Data_Rules.json'))


def verify_rules():
    frozen = load(RUN / 'Data_Rules_Freeze.json')
    if frozen['script_sha256'] != file_sha(Path(__file__)) or frozen['rules_sha256'] != file_sha(RUN / 'Data_Rules.json'):
        raise ValueError('RULE_SCRIPT_DRIFT')
    rules = load(RUN / 'Data_Rules.json')
    for path, expected in rules['input_identity'].items():
        if file_sha(REPO / path) != expected:
            raise ValueError('INPUT_DRIFT:' + path)
    for source in rules['sources']:
        if file_sha(source['path']) != source['sha256']:
            raise ValueError('RAW_SOURCE_DRIFT')
    return rules


def metadata(row, role=None):
    keys = ['task_id', 'source_kind', 'dataset', 'revision', 'source_split', 'row_index', 'source_subject', 'source_label_provenance',
            'publisher_tags', 'level', 'year', 'problem_idx', 'stratum', 'problem_sha256', 'normalized_problem_sha256',
            'numeric_mask_sha256', 'solution_sha256']
    result = {key: row.get(key) for key in keys}
    if role:
        result.update(role=role, family_id=row['family_id'], original_contest_lineage='NOT_FULLY_AUDITED; text-proxy connected family',
                      reference_validation='MECHANICAL_REFERENCE_CHECK_NOT_MANUAL_RE_SOLVING')
    return result


def prepare():
    rules = verify_rules()
    if (RUN / 'Data_Preparation_Result.json').exists() or SEALED.exists():
        raise ValueError('PREPARATION_ALREADY_CONSUMED')
    ids, normhash, exact, ambiguous, historical_texts, hist = base.exposure(load(OLD_RUN / 'Data_Rules_v2.json'))
    history_index = base.NearIndex()
    for key, text in sorted(historical_texts.items()):
        history_index.add(key, text)
    reference = base.strict_reference_function()
    sys.path.insert(0, str(base.DEPS))
    import pyarrow.parquet as pq
    candidates, excluded = [], []
    totals, aime_tags = collections.Counter(), collections.Counter()
    for source in rules['sources']:
        is_aime = source.get('source_kind') == 'AIME_PUBLISHER_TAGGED'
        columns = ['problem_idx', 'problem', 'answer', 'problem_type'] if is_aime else ['problem', 'solution', 'level', 'type']
        rows = pq.read_table(source['path'], columns=columns).to_pylist()
        for index, raw in enumerate(rows):
            tags = raw.get('problem_type', []) if is_aime else []
            signature = aime_label(tags) if is_aime else None
            if is_aime:
                aime_tags[base.canonical(tags)] += 1
                tid = 'aime-2025-' + str(raw['problem_idx'])
                source_subject = signature
                stratum = 'AIME2025/' + signature if signature else None
                reference_value = raw['answer']
                solution = None
                ref = dict(raw_box=str(reference_value), canonical_answer=str(reference_value)) if isinstance(reference_value, int) and not isinstance(reference_value, bool) and 0 <= reference_value <= 999 else None
            else:
                tid = f"math-train-{source['subject']}-{index}"
                source_subject = source['subject']
                stratum = 'MATH/' + source_subject + '/' + str(raw['level'])
                solution = raw['solution']
                ref = None
            problem = raw['problem']
            n = base.normalized(problem)
            row = dict(task_id=tid, source_kind='AIME' if is_aime else 'MATH', dataset=source['dataset'], revision=source['revision'],
                source_split=source['split'], row_index=index, source_subject=source_subject, stratum=stratum,
                source_label_provenance='publisher_problem_type' if is_aime else 'dataset_native_type', publisher_tags=tags,
                level=None if is_aime else raw['level'], year=2025 if is_aime else None, problem_idx=raw.get('problem_idx'),
                problem_sha256=base.digest(problem), normalized_problem_sha256=base.digest(n), numeric_mask_sha256=base.digest(base.masked(n)),
                solution_sha256=base.digest(base.canonical(raw['answer'])) if is_aime else base.digest(solution))
            reason, matches = None, []
            totals[row['source_kind'] + ':RAW'] += 1
            if (is_aime and signature is None) or (not is_aime and not base.is_native_row(source['subject'], raw)):
                reason = 'OUTSIDE_NATIVE_OR_PUBLISHER_LABEL_SCOPE'
            else:
                totals[row['source_kind'] + ':LABEL_ELIGIBLE'] += 1
                hashes = {row['problem_sha256'], base.digest(base.canonical(problem)), base.digest(n), base.digest(base.canonical(n))}
                classes = set(ambiguous.get(tid, set()))
                for h in hashes:
                    classes |= ambiguous.get(h, set())
                if tid in ids or base.digest(n) in normhash or hashes & exact:
                    reason = 'CONFIRMED_OR_120_REVIEW_ID_OR_EXACT_HASH'
                elif classes - {'AUTOMATIC_INDEX_OR_QUEUE_NOT_PROOF_OF_REVIEW'}:
                    reason = 'INHERITED_UNCLASSIFIED_AMBIGUITY_NOT_INCLUDED_NOT_ASSERTED_LEAKAGE'
                elif (reason := base.public_filter(problem)):
                    pass
                elif (is_aime and ref is None) or (not is_aime and not (ref := reference(solution))):
                    reason = 'NO_STRICT_EXACT_SCALAR_REFERENCE'
                elif (matches := history_index.matches(problem)):
                    reason = 'HISTORICAL_NUMERIC_MASK_OR_NEAR_FAMILY'
                else:
                    row.update(problem=problem, solution=solution, reference=ref, automatic_index_only_preserved=bool(classes))
                    candidates.append(row)
            totals[row['source_kind'] + ':' + (reason or 'ELIGIBLE_BEFORE_FAMILY_DEDUP')] += 1
            if reason:
                excluded.append(dict(metadata(row), reason=reason,
                                     historical_family_match_hashes=[history_index.ids[i] for i in matches]))
    parent = list(range(len(candidates)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    idx = base.NearIndex()
    for i, row in enumerate(candidates):
        for j in idx.matches(row['problem']):
            a, b = find(i), find(j)
            parent[max(a, b)] = min(a, b)
        idx.add(row['task_id'], row['problem'])
    groups = collections.defaultdict(list)
    for i, row in enumerate(candidates):
        groups[find(i)].append(row)
    representatives, duplicates = [], []
    for members in groups.values():
        chosen = min(members, key=lambda r: (0 if r['source_kind'] == 'MATH' else 1, base.digest(SEED + '|family|' + r['task_id'])))
        chosen['family_id'] = 'proxy:' + base.digest(base.canonical(sorted(r['normalized_problem_sha256'] for r in members)))
        representatives.append(chosen)
        for row in members:
            if row is not chosen:
                duplicates.append(dict(metadata(row), family_id=chosen['family_id'], reason='CROSS_OR_WITHIN_SOURCE_CONNECTED_FAMILY',
                                       representative_task_id=chosen['task_id'], representative_source=chosen['source_kind']))
    strata = collections.defaultdict(list)
    for row in representatives:
        strata[row['stratum']].append(row)
    counts = {key: len(strata[key]) for key in sorted(strata)}
    capacities = {key: value // 2 for key, value in counts.items()}
    capacity_ok = sum(capacities.values()) >= rules['target_pairs'] and not hist['missing_old_text_hashes']
    quotas = capped_hamilton(counts, 140, capacities) if capacity_ok else None
    probe_quota = capped_hamilton(quotas, 40, quotas) if quotas else None
    audit = dict(version=VERSION, rules_sha256=file_sha(RUN / 'Data_Rules.json'), prepared_at=base.now(),
        aggregate_funnel=dict(totals), aime_original_tag_combination_counts=dict(aime_tags), exposure=hist,
        eligible_records=len(candidates), proxy_family_count=len(representatives), duplicate_extra_records=len(duplicates),
        available_families_by_stratum=counts, pair_capacity=capacities, train_future_pair_quota=quotas, probe_quota=probe_quota,
        zero_pair_strata={key: 'fewer than2 families or zero proportional allocation; no manual reassignment' for key in counts if quotas and quotas[key] == 0},
        model_requests=0, worker_calls=0, old_sealed_payload_read=False, future_results_read=0)
    base.immutable(RUN / 'private/Data_Exclusions.json', excluded)
    base.immutable(RUN / 'private/Family_Duplicate_Exclusions.json', duplicates)
    base.immutable(RUN / 'Data_Cleaning_Funnel.json', audit)
    if not capacity_ok:
        result = dict(audit, status='NO_GO_DATA_CAPACITY_OR_HISTORY', actual_selected=0, future_payload_written=False)
        base.immutable(RUN / 'Data_Preparation_Result.json', result)
        return dict(status=result['status'], counts=counts, model_requests=0, worker_calls=0)
    train, future = [], []
    for key in sorted(strata):
        selected = sorted(strata[key], key=lambda r: base.digest(SEED + '|select|' + r['task_id']))[:2 * quotas[key]]
        selected.sort(key=lambda r: base.digest(SEED + '|split|' + r['task_id']))
        train.extend(selected[::2])
        future.extend(selected[1::2])
    probe = []
    for key in sorted(strata):
        rows = [r for r in train if r['stratum'] == key]
        probe.extend(sorted(rows, key=lambda r: base.digest(SEED + '|probe|' + r['task_id']))[:probe_quota[key]])
    probe.sort(key=lambda r: base.digest(SEED + '|schedule|' + r['task_id']))
    assert len(train) == len(future) == 140 and len(probe) == 40
    assert len({r['family_id'] for r in train + future}) == 280
    assert len({r['normalized_problem_sha256'] for r in train + future}) == 280
    def priv(row):
        return dict(task_id=row['task_id'], problem_sha256=row['problem_sha256'], gold_answer=row['reference']['canonical_answer'],
            reference_raw_box=row['reference']['raw_box'], official_solution=row['solution'], solution_sha256=row['solution_sha256'],
            reference_origin='publisher integer answer' if row['source_kind'] == 'AIME' else 'dataset boxed scalar from solution',
            validation='mechanical exact reference extraction; not independent manual re-solving')
    files = {}
    outputs = {'Train/Public_Tasks.json': [dict(task_id=r['task_id'], problem=r['problem']) for r in train],
        'Train/Task_Manifest.json': [metadata(r, 'Train') for r in train],
        'Train/Probe_Tasks.json': [dict(task_id=r['task_id'], problem=r['problem']) for r in probe],
        'Train/Probe_Schedule.json': [dict(sequence=i, task_id=r['task_id'], episode_id=RUN_ID + '/train/' + r['task_id'] + '/r0/TEXT') for i, r in enumerate(probe)],
        'private/Probe_Scoring.json': {r['task_id']: priv(r) for r in probe},
        'private/Train_References.json': [priv(r) for r in train],
        'Future_Metadata.json': [metadata(r, 'FrozenFuture') for r in future]}
    for name, value in outputs.items():
        files[name] = base.immutable(RUN / name, value)
    payload = dict(version=VERSION, run_id=RUN_ID, data_rules_sha256=file_sha(RUN / 'Data_Rules.json'),
        role='FROZEN_FUTURE_NOT_FOR_CURRENT_PROBE_OR_LEARNING',
        tasks=[dict(task_id=r['task_id'], problem=r['problem'], metadata=metadata(r, 'FrozenFuture'), private_reference=priv(r)) for r in future])
    SEALED.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(SEALED.parent, 0o700)
    payload_sha = base.immutable(SEALED, payload, mode=0)
    s = SEALED.stat()
    receipt = dict(path=str(SEALED), payload_sha256_at_write=payload_sha, byte_length_at_write=s.st_size,
        mode_at_write='000', file_inode_at_write=s.st_ino, task_count=140, sealed_at=base.now(),
        content_verified_from_bytes_before_close_not_reopened=True, boundary=rules['future_policy']['security_limit'])
    files['Future_Write_Receipt.json'] = base.immutable(RUN / 'Future_Write_Receipt.json', receipt)
    source_counts = dict(collections.Counter(r['source_kind'] for r in train + future))
    result = dict(audit, status='DATA_PREPARED_PROBE_NOT_RUN', actual_selected=280, train_count=140, frozen_future_count=140,
        probe_count=40, source_counts=source_counts, train_source_counts=dict(collections.Counter(r['source_kind'] for r in train)),
        future_source_counts=dict(collections.Counter(r['source_kind'] for r in future)), probe_source_counts=dict(collections.Counter(r['source_kind'] for r in probe)),
        aime_selected=source_counts.get('AIME', 0), aime_label_candidates=totals['AIME:LABEL_ELIGIBLE'],
        aime_label_candidates_not_selected=totals['AIME:LABEL_ELIGIBLE'] - source_counts.get('AIME', 0),
        files=files, future_payload_written=True, security_boundary=rules['future_policy']['security_limit'])
    base.immutable(RUN / 'Data_Preparation_Result.json', result)
    return dict(status=result['status'], selected=280, train=140, future=140, probe=40, source_counts=source_counts,
                pair_quotas=quotas, probe_quotas=probe_quota, model_requests=0, worker_calls=0)


def verify():
    verify_rules()
    result = load(RUN / 'Data_Preparation_Result.json')
    if result['status'].startswith('NO_GO'):
        return dict(status=result['status'], future_payload_read=False)
    for name, expected in result['files'].items():
        path = RUN / name
        if path.resolve() in {SEALED.resolve(), OLD_SEALED.resolve()} or file_sha(path) != expected:
            raise ValueError('TRAIN_OR_METADATA_DRIFT')
    train = load(RUN / 'Train/Task_Manifest.json')
    future = load(RUN / 'Future_Metadata.json')
    for key in ['task_id', 'family_id', 'normalized_problem_sha256']:
        if {r[key] for r in train} & {r[key] for r in future}:
            raise ValueError('TRAIN_FUTURE_OVERLAP:' + key)
    schedule = load(RUN / 'Train/Probe_Schedule.json')
    scoring = load(RUN / 'private/Probe_Scoring.json')
    if [r['sequence'] for r in schedule] != list(range(40)) or any(set(r) != {'sequence', 'task_id', 'episode_id'} for r in schedule):
        raise ValueError('SCHEDULE_SCHEMA')
    if set(scoring) != {r['task_id'] for r in schedule} or not set(scoring) <= {r['task_id'] for r in train}:
        raise ValueError('PROBE_REFERENCE_MAPPING')
    sealed = base.verify_future_stat(load(RUN / 'Future_Write_Receipt.json'))
    return dict(status='VERIFIED_TRAIN_AND_FUTURE_METADATA_ONLY', train=len(train), future=len(future), probe=len(schedule),
        sealed_future_stat=sealed, old_future_read=False, model_requests=0, worker_calls=0)


def fixtures():
    prior = base.fixtures()
    tests = dict(prior['tests'])
    imported = set()
    for path in [Path(__file__), V2_COPY]:
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.Import):
                imported.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                imported.add(node.module or '')
    tests['no_model_transport_or_worker_imports'] = not any(name.split('.')[0] in {'openai', 'anthropic', 'requests', 'httpx', 'urllib', 'subprocess'} or 'worker' in name or name.startswith('failure_evo') for name in imported)
    tests['aime_publisher_tags'] = aime_label(['Combinatorics', 'Number Theory']) == 'Combinatorics+Number Theory' and aime_label(['Algebra', 'Number Theory']) is None and aime_label([]) is None
    q = capped_hamilton({'AIME/both': 1, 'MATH/a': 7, 'MATH/b': 10}, 7, {'AIME/both': 0, 'MATH/a': 3, 'MATH/b': 5})
    tests['singleton_capped_and_remainder_reallocated'] = q['AIME/both'] == 0 and sum(q.values()) == 7 and q['MATH/a'] <= 3
    for label, path in [('old', OLD_SEALED), ('new', SEALED)]:
        try:
            load(path)
        except PermissionError:
            tests[label + '_future_read_forbidden'] = True
        else:
            tests[label + '_future_read_forbidden'] = False
    if not all(tests.values()):
        raise AssertionError(tests)
    return dict(status='FIXTURES_PASS', tests=tests, model_requests=0, worker_calls=0, selection_performed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['freeze', 'prepare', 'verify', 'fixtures'])
    args = parser.parse_args()
    print(json.dumps(globals()[args.command](), ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
