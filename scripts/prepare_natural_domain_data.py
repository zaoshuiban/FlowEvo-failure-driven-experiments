"""Bounded zero-API preparation for a native-label MATH domain workload.

Commands freeze/prepare/verify/fixtures never invoke a model or a Worker.
There is deliberately no future-read, unseal, scoring, or execution command.
Only aggregate counts are printed. Future text and answers leave RAM only in
the single sealed payload; verification uses its metadata/stat, never its body.
"""
import argparse
import ast
import collections
import datetime as dt
from fractions import Fraction
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
import tempfile
import unicodedata

REPO = Path(__file__).resolve().parents[1]
RUN_ID = 'natural_domain_baseline_probe_20261129'
RUN = REPO / 'runs' / RUN_ID
SEALED = REPO / 'datasets' / RUN_ID / 'sealed' / 'Frozen_Future.json'
VERSION = 'native-math-domain-zero-api-v2-proportional'
SEED = 'natural-domain-20261129-v1'
OLD = REPO / 'runs/archived_skill_workload_value_20261129'
DEPS = REPO / 'runs/taco_function_acquisition_20261120/preparation/python_deps'
SUBJECTS = {'counting_and_probability': 'Counting & Probability',
            'number_theory': 'Number Theory'}
PINNED = {'counting_and_probability': 'd37ae017930df41678edee50dcde18c17fb06afaff9eb505c1b95f1002bfcb31',
          'number_theory': '81c08649149b39811f2d1d7ddf5dfccf6c4c8044a2e169cfb24db09160c941f4'}
REVISION = '21a5633873b6a120296cce3e2df9d5550074f4a3'
VISUAL = r'(?i)\[asy\]|<img|\\includegraphics|!\[|\b(diagram|figure|pictured|shaded region|shown below|shown above|graph below|graph above)\b'
PROOF = r'(?i)\b(prove|proof|show that|demonstrate that|justify your answer)\b'
APPROX = r'(?i)\b(approximate|approximately|approximation|estimate|nearest|round(?:ed|ing)?|decimal places|significant figures)\b'
EMBEDDED_SOLUTION = r'(?i)(?:^|\n|\[i\]|\[b\])\s*(?:solution|proof)\s*[.::]'
CARD_EXAMPLES = [r'(?is)Tom.*marble', r'(?is)x\s*\^\s*\{?2\}?.*2\s*x.*=.?i']


def now():
    return dt.datetime.now(dt.timezone.utc).isoformat()


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'))


def digest(text):
    return hashlib.sha256(text.encode('utf-8')).hexdigest()


def file_sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def load(path):
    path = Path(path)
    if path.resolve() == SEALED.resolve():
        raise PermissionError('FUTURE_PAYLOAD_READ_FORBIDDEN')
    return json.loads(path.read_text())


def immutable(path, value, mode=0o600):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(value, ensure_ascii=False, indent=2) + '\n').encode()
    with path.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    os.chmod(path, mode)
    return hashlib.sha256(raw).hexdigest()


def normalized(text):
    text = unicodedata.normalize('NFKC', text).lower()
    return re.sub(r'\s+', ' ', text.replace('\\dfrac', '\\frac').replace('\\tfrac', '\\frac')).strip()


def masked(text):
    return re.sub(r'\d+(?:\.\d+)?', 'N', normalized(text))


def grams(text):
    tokens = re.findall(r'[a-z]+|N|[^\w\s]', masked(text))
    return {tuple(tokens[i:i + 5]) for i in range(len(tokens) - 4)} if len(tokens) >= 5 else {tuple(tokens)}


def canonical_id(value):
    m = re.fullmatch(r'(?:hard140-)?((?:math-train-[a-z_]+-\d+|omni-row-\d+))(?:-(?:FC|F|T))?', value)
    return m.group(1) if m else value


class NearIndex:
    """Exact numeric-mask/token5gram Jaccard tests; no semantic model."""
    def __init__(self):
        self.sets, self.ids, self.postings, self.masks = [], [], collections.defaultdict(list), collections.defaultdict(list)

    def add(self, identity, text):
        index = len(self.sets)
        self.ids.append(identity)
        self.sets.append(grams(text))
        self.masks[digest(masked(text))].append(index)
        for gram in self.sets[index]:
            self.postings[gram].append(index)

    def matches(self, text):
        query = grams(text)
        counts = collections.Counter(i for gram in query for i in self.postings.get(gram, []))
        result = set(self.masks.get(digest(masked(text)), []))
        for i, intersection in counts.items():
            union = len(query) + len(self.sets[i]) - intersection
            if union and 100 * intersection >= 88 * union:
                result.add(i)
        return sorted(result)


def is_native_row(subject, row):
    return subject in SUBJECTS and row.get('type') == SUBJECTS[subject] and row.get('level') in ('Level 4', 'Level 5')


def public_filter(problem):
    if not isinstance(problem, str) or not problem.strip():
        return 'MISSING_PUBLIC_TEXT'
    if len(problem.encode()) > 9000:
        return 'PUBLIC_INPUT_TOO_LONG'
    for pattern in CARD_EXAMPLES:
        if re.search(pattern, problem):
            return 'DATA_CARD_OR_PAPER_EXAMPLE_EXPOSED'
    for pattern, reason in [(VISUAL, 'VISUAL_REQUIRED_OR_UNCERTAIN'),
                            (PROOF, 'PROOF_REQUEST_OR_PUBLIC_PROOF'),
                            (APPROX, 'APPROXIMATE_REQUEST'),
                            (EMBEDDED_SOLUTION, 'PUBLIC_SOLUTION_CONTAMINATION')]:
        if re.search(pattern, problem):
            return reason
    return None


def hamilton(weights, units, minimum_one=False):
    """Integer Hamilton quotas with stratum-lexical ties, independent of scores."""
    if not weights or units < 0 or any(value < 0 for value in weights.values()) or not sum(weights.values()):
        raise ValueError('INVALID_ALLOCATION_WEIGHTS')
    total = sum(weights.values())
    quota = {key: units * value // total for key, value in weights.items()}
    order = sorted(weights, key=lambda key: (-(units * weights[key] % total), key))
    for key in order[:units - sum(quota.values())]:
        quota[key] += 1
    if minimum_one:
        positive = sorted(key for key, value in weights.items() if value)
        if units < len(positive):
            raise ValueError('UNITS_BELOW_NONEMPTY_STRATA')
        for key in positive:
            if quota[key] == 0:
                donors = [other for other in positive if quota[other] > 1]
                donor = min(donors, key=lambda other: (-quota[other], other))
                quota[donor] -= 1
                quota[key] = 1
    assert sum(quota.values()) == units
    return quota


def strict_reference_function():
    """Reuse the exact existing host reference() function, not candidate code.

    Extracting its AST avoids importing the old script's unrelated history,
    solver/request-building helpers. Only its pure scalar normalization helpers
    are imported. No solution is printed and no model scorer is involved.
    """
    sys.path.insert(0, str(REPO / 'FlowEvo/src'))
    from code_math.private_math_scoring import normalized as scalar_normalized, extract_answer
    source = REPO / 'scripts/prepare_math_long_stream200.py'
    functions = [n for n in ast.parse(source.read_text()).body if isinstance(n, ast.FunctionDef) and n.name == 'reference']
    if len(functions) != 1:
        raise ValueError('REFERENCE_FUNCTION_IDENTITY')
    scope = {'re': re, 'Fraction': Fraction, 'normalized': scalar_normalized, 'extract_answer': extract_answer}
    exec(compile(ast.Module(body=functions, type_ignores=[]), str(source), 'exec'), scope)
    return scope['reference']


def freeze():
    if (RUN / 'Data_Rules_Freeze_v2.json').exists():
        return verify_rules()
    old_frozen = load(RUN / 'Data_Rules_Freeze.json')
    old_rules = load(RUN / 'Data_Rules.json')
    preserved = load(RUN / 'V1_Code_Preservation.json')
    if file_sha(RUN / 'Data_Rules.json') != old_frozen['rules_sha256'] or file_sha(REPO / preserved['path']) != old_frozen['script_sha256']:
        raise ValueError('V1_IDENTITY_NOT_PRESERVED')
    old_result = load(RUN / 'Data_Preparation_Result.json')
    if old_result['status'] != 'NO_GO_DATA_CAPACITY' or old_result.get('actual_selected') != 0 or SEALED.exists():
        raise ValueError('V2_NOT_PREOUTCOME_ALLOCATION_ONLY')
    for path, expected in old_rules['input_identity'].items():
        if file_sha(REPO / path) != expected:
            raise ValueError('FROZEN_INPUT_DRIFT:' + path)
    for source in old_rules['sources']:
        if file_sha(source['path']) != source['sha256']:
            raise ValueError('SOURCE_DRIFT')
    rules = dict(old_rules)
    for key in ['nominal_per_stratum', 'nominal_train_per_stratum', 'nominal_future_per_stratum', 'fallback', 'probe_per_train_stratum']:
        rules.pop(key, None)
    rules.update(version=VERSION, frozen_at=now(), target=280, target_train_future_pairs=140,
                 allocation='Hamilton largest remainder of140 pair units proportional to the four eligible family counts; lexical stratum tie-break; take2*quota from each stratum; no filter/source change',
                 capacity_policy='Require enough unchanged eligible families for280 records and every2*pair quota. Otherwise NO_GO; no pool expansion or relaxation.',
                 split_order='within selected stratum SHA256(seed|split|task_id), alternating Train then FrozenFuture; exact50/50 overall and within each stratum',
                 probe_order='Hamilton40 units proportional to Train stratum counts, lexical ties; ensure>=1 if any zero quota by transfer from largest quota with lexical tie; then firstquota by SHA256(seed|probe|task_id); schedule all40 by SHA256(seed|schedule|task_id)',
                 probe_schedule_schema='exactly sequence(0..39),task_id,episode_id; episode_id=run/train/task/r0/TEXT',
                 probe_scoring_schema='object keyed by task_id, values are private reference objects with gold_answer',
                 v1_preserved=True, change_reason='Equal per-stratum counts were a preparation design choice, not a user-required minimum.430 unchanged eligible families suffice; adjust allocation before any split/model outcome, retaining original v1NO_GO.',
                 original_v1_rule_sha256=old_frozen['rules_sha256'])
    immutable(RUN / 'Data_Rules_v2.json', rules)
    immutable(RUN / 'Data_Rules_Freeze_v2.json', dict(version=VERSION, rules_sha256=file_sha(RUN / 'Data_Rules_v2.json'),
             script_sha256=file_sha(Path(__file__)), rule_saved_before_selection=True, v1_script_sha256=old_frozen['script_sha256']))
    immutable(RUN / 'Data_Allocation_Amendment_v2.json', dict(version=VERSION, at=now(),
             old_rule_sha256=old_frozen['rules_sha256'], old_result_sha256=file_sha(RUN / 'Data_Preparation_Result.json'),
             old_code_preservation=preserved, new_rule_sha256=file_sha(RUN / 'Data_Rules_v2.json'),
             reason=rules['change_reason'], unchanged=['source revisions', 'native subjects and levels', 'reference extraction', 'all public filters', 'exposure exclusions', 'exact/masked/near families', 'seed', '50/50Train-Future', '40Probe'],
             changed=['four-stratum equal quotas to proportional Hamilton quotas', 'runner schedule/reference record serialization'],
             scores_seen=0, model_requests=0, selected_before_amendment=0))
    return dict(status='DATA_RULES_V2_FROZEN', rules_sha256=file_sha(RUN / 'Data_Rules_v2.json'))


def verify_rules():
    frozen = load(RUN / 'Data_Rules_Freeze_v2.json')
    if file_sha(RUN / 'Data_Rules_v2.json') != frozen['rules_sha256'] or file_sha(Path(__file__)) != frozen['script_sha256']:
        raise ValueError('RULE_OR_SCRIPT_DRIFT')
    rules = load(RUN / 'Data_Rules_v2.json')
    for path, expected in rules['input_identity'].items():
        if file_sha(REPO / path) != expected:
            raise ValueError('FROZEN_INPUT_DRIFT:' + path)
    for source in rules['sources']:
        if file_sha(source['path']) != source['sha256']:
            raise ValueError('SOURCE_DRIFT')
    if rules['seed'] != SEED or rules['mode'] != 'STRICT_MATH_NATIVE_LABELS_ONLY':
        raise ValueError('RULE_IDENTITY')
    return rules


def exposure(rules):
    union = load(OLD / 'private/Exposure_Union.json')
    ids = {canonical_id(x) for x in union['confirmed_ids']}
    normalized_hashes = set(union['normalized_text_hashes'])
    exact = set(union['exact_and_legacy_text_hashes'])
    reviewed = {canonical_id(x['task_id']) for x in [json.loads(line) for line in (OLD / 'private/Full_Review_Access.jsonl').read_text().splitlines()] if x.get('curator_viewed')}
    ids |= reviewed
    texts = {}
    def visit(value):
        if isinstance(value, str):
            if digest(normalized(value)) in normalized_hashes:
                texts[digest(normalized(value))] = normalized(value)
        elif isinstance(value, list):
            for child in value:
                visit(child)
        elif isinstance(value, dict):
            for child in value.values():
                if isinstance(child, str) and child.startswith(('{', '[')):
                    try:
                        visit(json.loads(child))
                    except (ValueError, TypeError):
                        pass
                visit(child)
    for record in union['source_references']:
        visit(load(record['path']))
    prior_review_rows = load(OLD / 'private/Review_Items.json')
    for row in prior_review_rows:
        if canonical_id(row['task_id']) in reviewed:
            text = row['problem']
            n = normalized(text)
            texts[digest(n)] = n
            normalized_hashes.add(digest(n))
            exact.update([digest(text), digest(canonical(text)), digest(n), digest(canonical(n))])
    ambiguity = collections.defaultdict(set)
    for row in union['ambiguous_records']:
        ambiguity[canonical_id(row['task_id'])].update(row['classes'])
    missing = set(union['normalized_text_hashes']) - set(texts)
    # Some old hash-only references have no recoverable text. They remain exact
    # exclusions; silently claiming a complete near-template audit is forbidden.
    inventory = dict(confirmed_ids=len(ids), old_review_unique_ids=len(reviewed), normalized_hashes=len(normalized_hashes),
                     recovered_historical_texts=len(texts), missing_old_text_hashes=sorted(missing),
                     near_history_completeness='COMPLETE' if not missing else 'INCOMPLETE_HASH_ONLY_REFERENCES',
                     ambiguous_record_count=len(ambiguity))
    return ids, normalized_hashes, exact, ambiguity, texts, inventory


def identity(row):
    return {k: row[k] for k in ['task_id', 'subject', 'level', 'dataset', 'revision', 'split', 'row_index',
                               'problem_sha256', 'normalized_problem_sha256', 'numeric_mask_sha256', 'solution_sha256']}


def prepare():
    rules = verify_rules()
    if (RUN / 'Data_Preparation_Result_v2.json').exists() or SEALED.exists():
        raise ValueError('PREPARATION_ALREADY_CONSUMED')
    ids, normhash, exact, ambiguous, historical_texts, hist = exposure(rules)
    history_index = NearIndex()
    for key, text in sorted(historical_texts.items()):
        history_index.add(key, text)
    reference = strict_reference_function()
    sys.path.insert(0, str(DEPS))
    import pyarrow.parquet as pq
    candidates, exclusions = [], []
    totals = collections.Counter()
    for source in rules['sources']:
        # Machine-only reading. Neither statement nor solution is printed.
        rows = pq.read_table(source['path'], columns=['level', 'type', 'problem', 'solution']).to_pylist()
        for index, raw in enumerate(rows):
            subject = source['subject']
            tid = f'math-train-{subject}-{index}'
            problem = raw.get('problem', '')
            solution = raw.get('solution', '')
            n = normalized(problem) if isinstance(problem, str) else ''
            rec = dict(task_id=tid, subject=subject, level=raw.get('level'), dataset=source['dataset'], revision=REVISION,
                       split='train', row_index=index, problem_sha256=digest(problem) if isinstance(problem, str) else None,
                       normalized_problem_sha256=digest(n), numeric_mask_sha256=digest(masked(n)),
                       solution_sha256=digest(solution) if isinstance(solution, str) else None)
            reason, matches, ref = None, [], None
            if not is_native_row(subject, raw):
                reason = 'NOT_NATIVE_SUBDOMAIN_LEVEL4_OR5'
            else:
                totals['native_L4_L5'] += 1
                hashes = {rec['problem_sha256'], digest(canonical(problem)), digest(n), digest(canonical(n))}
                classes = set(ambiguous.get(tid, set()))
                for h in hashes:
                    classes |= ambiguous.get(h, set())
                if tid in ids or digest(n) in normhash or hashes & exact:
                    reason = 'CONFIRMED_OR_120_REVIEW_ID_OR_EXACT_HASH'
                elif classes - {'AUTOMATIC_INDEX_OR_QUEUE_NOT_PROOF_OF_REVIEW'}:
                    reason = 'INHERITED_UNCLASSIFIED_AMBIGUITY_NOT_INCLUDED_NOT_ASSERTED_LEAKAGE'
                elif (reason := public_filter(problem)):
                    pass
                elif not isinstance(solution, str) or not (ref := reference(solution)):
                    reason = 'NO_STRICT_EXACT_SCALAR_REFERENCE'
                elif (matches := history_index.matches(problem)):
                    reason = 'HISTORICAL_NUMERIC_MASK_OR_NEAR_FAMILY'
                else:
                    rec.update(problem=problem, solution=solution, reference=ref,
                               automatic_index_only_preserved=bool(classes), native_type=raw['type'])
                    candidates.append(rec)
            totals[reason or 'ELIGIBLE_BEFORE_FAMILY_DEDUP'] += 1
            if reason:
                out = dict(identity(rec), reason=reason)
                if matches:
                    out['historical_family_match_hashes'] = [history_index.ids[i] for i in matches]
                exclusions.append(out)
    # Full connected components avoid putting transitive paraphrase relatives
    # across Train/Future. Components contain only frozen-eligible rows.
    parent = list(range(len(candidates)))
    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    def union(a, b):
        a, b = find(a), find(b)
        if a != b:
            parent[max(a, b)] = min(a, b)
    index = NearIndex()
    for i, row in enumerate(candidates):
        for old in index.matches(row['problem']):
            union(i, old)
        index.add(row['task_id'], row['problem'])
    components = collections.defaultdict(list)
    for i, row in enumerate(candidates):
        components[find(i)].append(row)
    representatives, duplicate_receipts = [], []
    for members in components.values():
        family = digest(canonical(sorted(x['normalized_problem_sha256'] for x in members)))
        chosen = min(members, key=lambda x: digest(SEED + '|family|' + x['task_id']))
        chosen['family_id'] = 'proxy:' + family
        representatives.append(chosen)
        for member in members:
            if member is not chosen:
                duplicate_receipts.append(dict(identity(member), reason='WITHIN_POOL_CONNECTED_MASK_NEAR_FAMILY',
                                               family_id=chosen['family_id'], representative_task_id=chosen['task_id']))
    strata = {name: [] for name in rules['strata']}
    for row in representatives:
        strata[row['subject'] + '/' + row['level']].append(row)
    counts = {key: len(value) for key, value in strata.items()}
    total = rules['target']
    pair_quota = hamilton(counts, rules['target_train_future_pairs'])
    capacity_ok = sum(counts.values()) >= total and all(counts[key] >= 2 * pair_quota[key] for key in counts)
    old_funnel = load(RUN / 'Data_Cleaning_Funnel.json')
    unchanged_pool = (counts == old_funnel['available_unique_proxy_families_by_stratum']
                      and len(candidates) == old_funnel['candidate_records']
                      and len(representatives) == old_funnel['proxy_family_count']
                      and dict(totals) == old_funnel['aggregate_funnel'])
    if not unchanged_pool:
        raise ValueError('V2_FILTER_OR_POOL_DRIFT')
    probe_quota = hamilton(pair_quota, rules['probe_total'], minimum_one=True)
    audit = dict(version=VERSION, rules_sha256=file_sha(RUN / 'Data_Rules_v2.json'), prepared_at=now(),
                 aggregate_funnel=dict(totals), exposure=hist, available_unique_proxy_families_by_stratum=counts,
                 candidate_records=len(candidates), proxy_family_count=len(representatives),
                 within_pool_family_extra_records=len(duplicate_receipts), computed_total=total,
                 train_future_pair_quota=pair_quota, probe_quota=probe_quota,
                 identical_cleaning_pool_to_v1=unchanged_pool,
                 model_requests=0, worker_calls=0, future_results_read=0,
                 family_limit='Text/numeric-mask/near connected proxy families, not proof of independent original-contest lineage.')
    immutable(RUN / 'private/Data_Exclusions_v2.json', exclusions)
    immutable(RUN / 'private/Family_Duplicate_Exclusions_v2.json', duplicate_receipts)
    immutable(RUN / 'Data_Cleaning_Funnel_v2.json', audit)
    if not capacity_ok or hist['missing_old_text_hashes']:
        result = dict(audit, status='NO_GO_DATA_CAPACITY' if not capacity_ok else 'NO_GO_HISTORICAL_NEAR_AUDIT_INCOMPLETE',
                      reason='Fixed280 proportional allocation or complete historical near audit unavailable; no data expansion or changed filter.',
                      actual_selected=0, future_payload_written=False)
        immutable(RUN / 'Data_Preparation_Result_v2.json', result)
        return dict(status=result['status'], counts=counts, computed_total=total,
                    missing_historical_texts=len(hist['missing_old_text_hashes']), model_requests=0, worker_calls=0)
    train, future = [], []
    for name in rules['strata']:
        selected = sorted(strata[name], key=lambda x: digest(SEED + '|select|' + x['task_id']))[:2 * pair_quota[name]]
        selected.sort(key=lambda x: digest(SEED + '|split|' + x['task_id']))
        train.extend(selected[::2])
        future.extend(selected[1::2])
    probe = []
    for name in rules['strata']:
        subset = [r for r in train if r['subject'] + '/' + r['level'] == name]
        probe.extend(sorted(subset, key=lambda r: digest(SEED + '|probe|' + r['task_id']))[:probe_quota[name]])
    probe.sort(key=lambda r: digest(SEED + '|schedule|' + r['task_id']))
    def meta(row, role):
        return dict(identity(row), family_id=row['family_id'], role=role, native_type=row['native_type'],
                    automatic_index_only_preserved=row['automatic_index_only_preserved'],
                    original_contest_lineage='UNRESOLVED; text-proxy family only',
                    reference_validation='MECHANICAL_STRICT_SCALAR_EXTRACTION_NOT_MANUAL_RESOLUTION')
    train_meta, future_meta = [meta(r, 'Train') for r in train], [meta(r, 'FrozenFuture') for r in future]
    assert len(train) == len(future) == total // 2 and len(probe) == 40
    assert not ({r['family_id'] for r in train} & {r['family_id'] for r in future})
    assert len({r['normalized_problem_sha256'] for r in train + future}) == total
    def private_reference(row):
        return dict(task_id=row['task_id'], problem_sha256=row['problem_sha256'], gold_answer=row['reference']['canonical_answer'],
                    reference_raw_box=row['reference']['raw_box'], official_solution=row['solution'], solution_sha256=row['solution_sha256'],
                    validation='original dataset solution with strict scalar extraction; not all independently re-solved')
    files = {}
    train_files = {'Train/Public_Tasks.json': [dict(task_id=r['task_id'], problem=r['problem']) for r in train],
                   'Train/Task_Manifest.json': train_meta,
                   'Train/Probe_Tasks.json': [dict(task_id=r['task_id'], problem=r['problem']) for r in probe],
                   'Train/Probe_Schedule.json': [dict(sequence=i, task_id=r['task_id'],
                         episode_id=RUN_ID + '/train/' + r['task_id'] + '/r0/TEXT') for i, r in enumerate(probe)],
                   'private/Probe_Scoring.json': {r['task_id']: private_reference(r) for r in probe},
                   'private/Train_References.json': [private_reference(r) for r in train],
                   'Future_Metadata.json': future_meta}
    for name, value in train_files.items():
        files[name] = immutable(RUN / name, value)
    payload = dict(version=VERSION, run_id=RUN_ID, data_rules_sha256=file_sha(RUN / 'Data_Rules_v2.json'),
                   role='FROZEN_FUTURE_NOT_FOR_CURRENT_PROBE_OR_LEARNING',
                   tasks=[dict(task_id=r['task_id'], problem=r['problem'], metadata=meta(r, 'FrozenFuture'),
                               private_reference=private_reference(r)) for r in future])
    SEALED.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(SEALED.parent, 0o700)
    sealed_sha = immutable(SEALED, payload, mode=0)
    seal_stat = SEALED.stat()
    receipt = dict(path=str(SEALED), payload_sha256_at_write=sealed_sha, byte_length_at_write=seal_stat.st_size,
                   mode_at_write='000', sealed_at=now(), task_count=len(future), file_inode_at_write=seal_stat.st_ino,
                   content_verified_from_bytes_before_close_not_reopened=True,
                   boundary=rules['future_policy']['security_limit'])
    files['Future_Write_Receipt.json'] = immutable(RUN / 'Future_Write_Receipt.json', receipt)
    result = dict(audit, status='DATA_PREPARED_PROBE_NOT_RUN', actual_selected=total, train_count=len(train),
                  frozen_future_count=len(future), probe_count=40, per_stratum_train=pair_quota, per_stratum_future=pair_quota,
                  future_payload_written=True, files=files, probe_requests_sent=0,
                  known_exposure_and_cross_split_checks='PASS exact/masked/near; proxy lineage limitations retained',
                  security_boundary=rules['future_policy']['security_limit'])
    immutable(RUN / 'Data_Preparation_Result_v2.json', result)
    return dict(status=result['status'], selected=total, train=len(train), future=len(future), probe=40, counts=counts,
                model_requests=0, worker_calls=0)


def verify_future_stat(receipt):
    path = Path(receipt['path'])
    if path.is_symlink():
        raise PermissionError('SEALED_FUTURE_SYMLINK')
    s = path.stat()  # No open/read/hash of sealed contents is permitted here.
    if stat.S_IMODE(s.st_mode) != 0 or s.st_size != receipt['byte_length_at_write']:
        raise ValueError('SEALED_FUTURE_STAT_DRIFT')
    if s.st_ino != receipt['file_inode_at_write']:
        raise ValueError('SEALED_FUTURE_IDENTITY_DRIFT')
    return dict(mode='000', bytes=s.st_size, content_reopened=False,
                limitation='stat does not independently prove content equality; receipt hash was computed at write time')


def verify():
    rules = verify_rules()
    result = load(RUN / 'Data_Preparation_Result_v2.json')
    if result['status'].startswith('NO_GO'):
        return dict(status=result['status'], future_payload_read=False, model_requests=0, worker_calls=0)
    for name, expected in result['files'].items():
        path = RUN / name
        if path.resolve() == SEALED.resolve() or file_sha(path) != expected:
            raise ValueError('TRAIN_OR_METADATA_DRIFT:' + name)
    train = load(RUN / 'Train/Task_Manifest.json')
    future = load(RUN / 'Future_Metadata.json')
    if {r['task_id'] for r in train} & {r['task_id'] for r in future}:
        raise ValueError('ID_SPLIT_OVERLAP')
    if {r['family_id'] for r in train} & {r['family_id'] for r in future}:
        raise ValueError('FAMILY_SPLIT_OVERLAP')
    if {r['normalized_problem_sha256'] for r in train} & {r['normalized_problem_sha256'] for r in future}:
        raise ValueError('EXACT_SPLIT_OVERLAP')
    probe = load(RUN / 'Train/Probe_Schedule.json')
    if len(probe) != 40 or len({r['episode_id'] for r in probe}) != 40 or not {r['task_id'] for r in probe} <= {r['task_id'] for r in train}:
        raise ValueError('PROBE_IDENTITY')
    if [r['sequence'] for r in probe] != list(range(40)) or any(set(r) != {'sequence', 'task_id', 'episode_id'} for r in probe):
        raise ValueError('PROBE_SCHEDULE_SCHEMA')
    references = load(RUN / 'private/Probe_Scoring.json')
    if not isinstance(references, dict) or set(references) != {r['task_id'] for r in probe} or any('gold_answer' not in r for r in references.values()):
        raise ValueError('PROBE_REFERENCE_MAPPING')
    sealed = verify_future_stat(load(RUN / 'Future_Write_Receipt.json'))
    return dict(status='VERIFIED_TRAIN_AND_FUTURE_METADATA_ONLY', train=len(train), future=len(future), probe=len(probe),
                sealed_future_stat=sealed, rules_sha256=file_sha(RUN / 'Data_Rules_v2.json'), model_requests=0, worker_calls=0)


def fixtures():
    tests = {}
    tests['native_labels_only'] = is_native_row('number_theory', {'type': 'Number Theory', 'level': 'Level 4'}) and not is_native_row('number_theory', {'type': 'Algebra', 'level': 'Level 4'}) and not is_native_row('number_theory', {'type': 'Number Theory', 'level': 'Level 3'})
    idx = NearIndex()
    idx.add('first', 'How many subsets of size 3 can be chosen from 12 objects?')
    tests['numeric_family'] = idx.matches('How many subsets of size 4 can be chosen from 15 objects?') == [0]
    tests['different_mechanism_not_auto_family'] = not idx.matches('Find the least positive root of the quadratic equation.')
    tests['public_filters'] = public_filter('Prove that the sum is even.') == 'PROOF_REQUEST_OR_PUBLIC_PROOF' and public_filter('Find the nearest integer to the given ratio.') == 'APPROXIMATE_REQUEST' and public_filter('Tom has some marble tokens.') == 'DATA_CARD_OR_PAPER_EXAMPLE_EXPOSED'
    ref = strict_reference_function()
    tests['strict_reference'] = ref('Reason. \\boxed{\\frac{2}{3}}')['canonical_answer'] == '2/3' and ref('The answer is 4.') is None and ref('\\boxed{\\sqrt{2}}') is None
    try:
        load(SEALED)
    except PermissionError:
        tests['future_generic_read_refused'] = True
    else:
        tests['future_generic_read_refused'] = False
    with tempfile.TemporaryDirectory(prefix='domain-data-fixture-') as tmp:
        p = Path(tmp) / 'future.json'
        immutable(p, {'synthetic_fixture': True}, mode=0)
        s = p.stat()
        receipt = dict(path=str(p), byte_length_at_write=s.st_size, file_inode_at_write=s.st_ino)
        original = Path.open
        def forbidden(*args, **kwargs):
            raise AssertionError('VERIFY_MUST_NOT_OPEN_FUTURE')
        try:
            Path.open = forbidden
            tests['stat_verifier_never_reads_body'] = verify_future_stat(receipt)['content_reopened'] is False
        finally:
            Path.open = original
            os.chmod(p, 0o600)
    weights = {'counting_and_probability/Level 4': 59, 'counting_and_probability/Level 5': 103,
               'number_theory/Level 4': 105, 'number_theory/Level 5': 163}
    q = hamilton(weights, 140)
    tests['proportional_pairs'] = list(q.values()) == [19, 34, 34, 53] and sum(q.values()) == 140
    tests['proportional_probe'] = list(hamilton(q, 40, minimum_one=True).values()) == [5, 10, 10, 15]
    tests['hamilton_lexical_tie'] = hamilton({'b': 1, 'a': 1}, 1) == {'b': 0, 'a': 1}
    tests['hamilton_positive_strata'] = all(hamilton({'a': 1, 'b': 999}, 2, minimum_one=True).values())
    if not all(tests.values()):
        raise AssertionError(tests)
    return dict(status='FIXTURES_PASS', tests=tests, model_requests=0, worker_calls=0, real_data_split_performed=False)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=['freeze', 'prepare', 'verify', 'fixtures'])
    args = parser.parse_args()
    result = globals()[args.command]()
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))


if __name__ == '__main__':
    main()
