"""Zero-API W2 execution preparation. Never opens Gate task bodies or scores.

Source candidates remain Teacher work. This script freezes interfaces, public
synthetic tests, request capacity and metadata-only Gate sampling.
"""
import argparse
import copy
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'FlowEvo/src'))
from failure_evo.spreadsheet_domain import canonical, digest
from failure_evo.workflow_skill_package import OPERATIONS, VERSION
from prepare_spreadsheet_w2_selection import check_boundary, verify as verify_selection
from spreadsheet_w2_fixtures import save, read

OUT = ROOT / 'runs/spreadsheet_w2_execution_20261203'
OLD = ROOT / 'runs/spreadsheet_w2_selection_20261202'
W0 = ROOT / 'runs/spreadsheet_workflow_w0_20261201'
SEED = 20261203
GENERATION = 32768
WIRE_UPPER = 524288
CONTEXT = 1000000  # conservative decimal interpretation of published 1M
REVISION_ADDITION_BYTES = 180224

INTERFACE = {
    'version': VERSION,
    'entry_signature': 'def <entry_point>(request, semantic_guard=True): -> dict',
    'request_common': {'operation': 'one of the skill operations', 'workbook_path': '/workspace/input.xlsx',
        'output_path': '/workspace/checked.xlsx', 'remaining_requirements': 'list of requirements still belonging to Actor'},
    'return_common': {'status': 'OK | DECLINE | NEEDS_INFO | ERROR', 'task_complete_claim': False,
        'committed': 'bool: whether a validated output copy is offered, false on refusal',
        'remaining_requirements': 'list', 'issues': 'list of observed issues, not guessed answers'},
    'formula_request': {'operation': 'verify_formulas', 'targets': '[{sheet,range}]',
        'assertions': '[{sheet,cell,kind:equals|blank_allowed|nonblank|bounds,expected/min/max,public_basis}]',
        'preserve_regions': '[{sheet,range}], compare before/after work copy',
        'baseline_path': 'optional explicit original workbook for preservation comparison',
        'formula_required': 'bool; constants cannot satisfy true'},
    'formula_return': {'cache_values': '[{sheet,cell,value}] from actual post-LO data_only workbook',
        'cache_stats': '{blank,error,value} counts', 'checks': 'array of performed assertion/preservation results',
        'recalculation': 'actual process status, exit code, elapsed and output path',
        'output_path': 'actual checked copy if produced; diagnostic copies may exist after DECLINE, committed must be false'},
    'binding_profile_request': {'operation': 'profile_workbook', 'header_rows': '{actual_sheet: explicit_header_row}',
        'example_regions': 'explicit public ranges only; do not guess examples', 'summary_bytes_max': 2048},
    'binding_profile_return': {'profile': '{sheets:[{name,occupied_bounds,header_map,mixed_type_columns,duplicate_headers,formula_cells,merged_ranges,example_blocks}],omitted_sections:[...]}; <=2048 UTF8 bytes',
        'ambiguous_binding': 'NEEDS_INFO; absence of header/example binding is not permission to infer it'},
    'binding_write_request': {'operation': 'guarded_write', 'mode': 'key_join | explicit_cells',
        'source': '{sheet,key_column,value_column,start_row,end_row} for key_join',
        'target': '{sheet,key_column,value_column,start_row,end_row} for key_join',
        'writes': '[{sheet,cell,value}] for explicitly prepared bounded writes',
        'key_policy': '{strip:bool,numeric_equivalence:bool,casefold:bool}; no implicit policy',
        'cardinality': 'one_to_one in the fixed diagnostic interface; other modes only if clearly declared and tested',
        'missing_policy': 'decline or explicit behavior, never fuzzy fallback',
        'anchor': '{sheet,cell,expected}', 'preserve_regions': '[{sheet,range}]'},
    'semantic_guard': 'Production always true. False is only for the same-code local counterfactual: '
        'bypass semantic refusal while still performing core recalc/write and reporting raw observations. '
        'Never disable file isolation, security, resource or input immutability checks. '
        'For duplicate keys guard-off use the declared diagnostic first-occurrence rule, not arbitrary behavior.',
    'resources': {'python': 'frozen Worker installed version', 'seconds': 120, 'memory_mib': 384,
                  'network': 'none', 'L1_escaped_bytes': 4096, 'actor_request_bytes_plus_256': 96000},
    'source_examples': 'List of {task_id, public_input_state:input|actor_saved, request, '
        'public_basis, expected_scoped_observation}. These examples are training-only; never deployed. '
        'No benchmark answers or hidden scoring fields. Test assertions cannot use a self-invented gold.',
    'implementation_required': 'L1/L2 prose alone is invalid. Python must implement both declared '
        'operations for binding, and actual disposable-copy LO execution/cache verification for formula. '
        'Use subprocess.run/Popen with an explicit argv list (executable basename libreoffice or soffice) '
        'for real LibreOffice calls so the validation harness can independently '
        'observe process launch and exit. Internal helpers are allowed. Host supplies neither formula '
        'repair nor key/anchor algorithms.'}

TEACHER_APPEND = '''
EXECUTABLE DELIVERY REQUIREMENT: prose-only SOP is not a delivery. Supply the complete
Python implementation of the attached public interface. Formula checking must actually
run LibreOffice on an isolated copy, inspect real cached results, templates, array
metadata, declared assertions and preserved cells. Binding must implement BOTH a compact
profiler and explicit key/anchor guarded writing, with collision detection and no fuzzy
fallback. Do not promise general semantic correctness or silently infer missing policies.
The attached entry signature is an invocation interface, not a prescribed algorithm.
Internal helper functions are allowed. Use the supplied local fixture requests as legal
interface examples. They are public training checks, not future evaluation tasks.
Ordinary string array syntax is only suspicious: calibration shows it can sometimes
work. Refuse on observed violations or unresolved conditions, not syntax alone.
Keep the full L1/L2/L3 fields directly at the JSON root. Final content, never reasoning,
is the only candidate. Return complete replacement code after any revision.
'''


def tokenizer():
    from tokenizers import Tokenizer
    return Tokenizer.from_file(str(OUT / 'tokenizer/deepseek_v4_tokenizer/tokenizer.json'))


def capacity(wire):
    tok = tokenizer()
    if [m['role'] for m in wire['messages']] != ['system', 'user']:
        raise ValueError('TOKEN_TEMPLATE_ONLY_SUPPORTS_FROZEN_SYSTEM_USER')
    # Exact official template branch for these two message roles, no native tools.
    text = '<｜begin▁of▁sentence｜>' + wire['messages'][0]['content'] + '<｜User｜>' + wire['messages'][1]['content'] + '<｜Assistant｜>'
    chat = len(tok.encode(text, add_special_tokens=False).ids)
    serialized = canonical(wire)
    wire_tokens = len(tok.encode(serialized, add_special_tokens=False).ids)
    byte_upper = len(serialized.encode()) + 256
    if byte_upper > WIRE_UPPER or chat + GENERATION + 4096 > CONTEXT:
        raise ValueError('TEACHER_INPUT_CAPACITY_NO_SEND')
    return {'official_chat_template_tokens': chat, 'serialized_json_tokens': wire_tokens,
        'wire_bytes_plus_256': byte_upper, 'generation_max': GENERATION,
        'context_lower_bound': CONTEXT, 'chat_context_remaining_after_output': CONTEXT-chat-GENERATION,
        'provider_envelope_reserve_tokens': 4096,
        'note': 'Official tokenizer estimate; provider usage authoritative. Serialized JSON tokens are '
        'a separate diagnostic, not the prompt token count. Tokenizer config model_max_length=16384 '
        'is stale/demo metadata, not the published API context.'}


def revision_wire(initial, previous_content, public_feedback):
    # Rebuild two messages; no chain accumulating unrelated revisions. All raw
    # responses and full Worker receipts are independently archived.
    addition = {'previous_formal_content': previous_content, 'public_validation_feedback': public_feedback,
                'instruction': 'Locate the actual observed problems and return a complete replacement. '
                'You may rewrite the implementation. Unexecuted checks are not numerical failures.'}
    check_boundary(addition)
    if len(canonical(addition).encode()) > REVISION_ADDITION_BYTES:
        raise ValueError('REVISION_PROJECTION_OVERSIZE_NOT_SENT')
    wire = copy.deepcopy(initial)
    payload = json.loads(wire['messages'][1]['content'])
    payload['revision'] = addition
    wire['messages'][1]['content'] = canonical(payload)
    if len(canonical(wire).encode())-len(canonical(initial).encode())>REVISION_ADDITION_BYTES:
        raise ValueError('REVISION_ESCAPED_WIRE_INCREMENT_OVERSIZE_NOT_SENT')
    capacity(wire)
    return wire


def gate_metadata_sample():
    """Only enumerates ID/stratum/split/group metadata; never returns question text."""
    manifest_path = W0 / '.private/dataset_manifest.private.json'
    data = read(manifest_path)
    metadata = [{k: row[k] for k in ('id', 'group_id', 'split', 'instruction_type')}
                for row in data['records'] if row['split'] == 'Gate']
    del data
    if len(metadata) != 38 or len({r['group_id'] for r in metadata}) != 38:
        raise ValueError('GATE_IDENTITY_OR_FAMILY_GROUPING_REQUIRES_REVIEW')
    strata = sorted({r['instruction_type'] for r in metadata})
    quotas = {s: int(24 * sum(r['instruction_type'] == s for r in metadata) / 38) for s in strata}
    leftovers = 24-sum(quotas.values())
    ranking = sorted(strata, key=lambda s: (-(24*sum(r['instruction_type']==s for r in metadata)/38-quotas[s]), s))
    for s in ranking[:leftovers]:
        quotas[s] += 1
    def rank(row, purpose):
        return hashlib.sha256(f'{SEED}|{purpose}|{row["instruction_type"]}|{row["id"]}'.encode()).hexdigest()
    selected = []
    for s in strata:
        selected.extend(sorted([r for r in metadata if r['instruction_type'] == s], key=lambda r: rank(r, 'sample'))[:quotas[s]])
    ids = {r['id'] for r in selected}
    heldout = [r for r in metadata if r['id'] not in ids]
    ordered = sorted(metadata, key=lambda r: rank(r, 'execution'))
    return {'version': 'gate-native-stratified-sha256-permutation-v1', 'seed': SEED,
        'native_metadata_source_sha256': digest(manifest_path), 'metadata': metadata,
        'method': 'Proportional largest-remainder allocation; SHA256(seed|purpose|stratum|id) ranks within stratum. '
        'No task body, workbook, answer, difficulty, skill opportunity or outcomes used.',
        'quotas': quotas, 'gate24_order': [r['id'] for r in ordered if r['id'] in ids],
        'heldout14_order': [r['id'] for r in ordered if r['id'] not in ids],
        'gate38_order': [r['id'] for r in ordered],
        'amendment': 'Supersedes old opportunity/control-based Gate24 selection; old freeze remains intact.',
        'isolation': 'Gate24 may inform the predeclared bounded Gate revisions. Heldout14 is not opened or run '
        'until final R38 package is frozen. Baseline is B24 first plus B14 after package freeze; '
        'never Teacher or single-skill selection input. '
        'No Gate questions/workbooks/gold have been opened by this preparation.',
        'counts': {'gate24': len(selected), 'heldout14': len(heldout)}}


def prepare():
    verify_selection()
    marker = OUT / 'Protocol.json'
    if marker.exists():
        raise FileExistsError('Use verify; preparation already materialized.')
    save(OUT / 'Invocation_Interface.json', INTERFACE)
    matrix = read(OUT / 'fixtures/Matrix.json')
    counts = []
    for p in sorted((OLD / 'teacher_previews').glob('*.json')):
        wire = read(p); before = capacity({**wire, 'max_tokens': GENERATION})
        wire['max_tokens'] = GENERATION
        wire['messages'][0]['content'] += TEACHER_APPEND
        payload = json.loads(wire['messages'][1]['content'])
        payload['invocation_interface'] = INTERFACE
        payload['delivery_schema']['contract'] = {'operations': OPERATIONS[p.stem], 'network': 'none',
            'input_semantics': 'complete explicit supported scope and refusal cases',
            'resources': INTERFACE['resources']}
        payload['public_fixture_requests'] = [
            {'test_id': s['test_id'], 'variant': s['variant'],
             'request': read(OUT / 'fixtures' / s['fixture'] / 'Request.json')}
            for s in matrix['specifications'] if s['skill_id'] == p.stem]
        payload['public_source_operation_checks'] = [
            {'task_id':s['task_id'], 'request':read(OUT/'source_checks'/s['fixture']/'Request.json'),
             'public_reference':s['reference_source'], 'input_state':s['artifact_source'],
             'scope':s['interpretation']}
            for s in read(OUT/'source_checks/Matrix.json')['specifications'] if s['skill_id']==p.stem]
        wire['messages'][1]['content'] = canonical(payload)
        check_boundary(wire)
        bound = capacity(wire)
        if bound['wire_bytes_plus_256'] + REVISION_ADDITION_BYTES + 128 > WIRE_UPPER:
            raise ValueError('REVISION_HEADROOM_NOT_PROVEN')
        save(OUT / 'teacher_previews' / p.name, wire)
        counts.append({'skill_id': p.stem, 'original_preview': before, 'new_preview': bound,
                       'reserved_revision_wire_bytes': REVISION_ADDITION_BYTES,
                       'no_public_evidence_removed': True})
    save(OUT / 'Tokenizer_Audit.json', {'official_source': 'https://api-docs.deepseek.com/quick_start/token_usage/',
        'download': 'https://cdn.deepseek.com/api-docs/deepseek_v4_tokenizer.zip',
        'zip_sha256': digest(OUT/'tokenizer/official.zip'),
        'tokenizer_sha256': digest(OUT/'tokenizer/deepseek_v4_tokenizer/tokenizer.json'),
        'tokenizers_version': '0.22.2', 'official_model_context_source': 'https://api-docs.deepseek.com/quick_start/pricing/',
        'retrieved_date': '2026-12-03', 'published_context': '1M', 'published_output_max': '384K',
        'frozen_output': GENERATION, 'thinking': 'enabled', 'reasoning_effort': 'high',
        'revision_increment_definition': 'Maximum 180224 additional bytes in the FINAL escaped request wire, including prior formal content and feedback; not inner JSON bytes alone.',
        'temperature': 'omitted; not a determinism guarantee in thinking mode', 'previews': counts,
        'runtime_check': 'Apply official tokenizer AND actual escaped wire byte cap before every draft/revision send; '
        'refuse oversize before sending. No automatic truncation, free summary model or reasoning-to-code extraction.'})
    save(OUT / 'Gate_Metadata_Freeze.json', gate_metadata_sample())
    teacher = 8*(WIRE_UPPER*1.32+GENERATION*3.96)/1e6
    gate = 172*(200000*.3+32000*1.2)/1e6
    protocol = {'run_id': OUT.name, 'predecessor_selection_sha256': read(OLD/'Selection_Freeze.json')['sha256'],
        'stage': 'W2 two-package acquisition and conditional Gate; no Dev/Future', 'teacher_max': 8,
        'teacher_learn_drafts': 2, 'teacher_learn_revisions_max': 4, 'teacher_gate_revisions_max': 2,
        'teacher_model': 'deepseek-v4-pro', 'generation_max': GENERATION,
        'teacher_input_upper': WIRE_UPPER, 'context_minimum': CONTEXT,
        'gate_episodes_max': 172, 'gate_actor_requests_max': 5504, 'gate_actor_tools_max': 22016,
        'gate_scores_max': 172, 'local_probe_total_max': 135, 'original_local_probe_ceiling':400,
        'local_probe_derivation':'Preparation16 (including finish artifact checks) + Learn3*(formula10+source2+binding1) + Learn3*(binding13+source2+binding1) + Gate2*max(13,16) =135; unused original ceiling is not reallocated.',
        'preparation_probe_cap': 16, 'preparation_counts_against_local_total': True,
        'actor': 'deepseek-flash, unchanged v2.2 native tools and per-episode budgets',
        'production_guard_scope':'Registered /skills/invoke.py calls always set semantic_guard=True and reject override. '
        'General Bash/Python remains available equally; this is not an unbypassable Python sandbox. '
        'Off-path imports/guard bypasses, if observed in full commands, are policy violations and not counted as compliant skill calls. '
        'Code inspection alone is not a verified invocation.',
        'prices_usd_per_million': {'teacher_input_miss':1.32,'teacher_output':3.96,'actor_input_miss':.3,'actor_output':1.2},
        'teacher_worst_upper_usd': teacher, 'gate_worst_upper_usd':gate,
        'total_worst_upper_usd': teacher+gate, 'usd_cap':24,
        'price_basis': 'Official peak all-miss input plus full generation caps; not predicted actual spend.',
        'deadline': '2026-12-10T23:59:59+08:00', 'online_wall_seconds':86400,
        'start_time': 'Persist first paid run start; preparation/waiting authorization separate. Never reset.',
        'send_rule': 'Remaining run, absolute and episode time >=600+10+30 seconds before send; '
        'otherwise NOT_SENT_TIME_BUDGET. SEND_UNKNOWN stops all paid work and retains full reservation; no retry.',
        'accounting': 'UsageUpperBudget exact full-usage all-miss settlement; unknown retains original reserve. '
        'All source, counterfactual, regression, compile-binding, failed and preparation dispatches count.',
        'admission': read(OLD/'Gate_Plan.json'), 'authorization': 'PENDING_NEW_RUN_AUTHORIZATION',
        'no_future_task_material_in_teacher':True, 'new_paid_calls':0}
    protocol['admission']['selection'] = 'Gate_Metadata_Freeze.json; metadata-only stratified sample supersedes old wording'
    protocol['admission']['execution_order'] = 'B24 → each local-qualified R24 → up to two bounded Gate revisions and R24 → frozen package → B14 → R38'
    protocol['admission']['heldout14_not_opened_until_package_freeze'] = True
    protocol['admission']['failed_gate_revision'] = 'Retire that candidate from this package if new version fails local regression; no old-version result shopping.'
    save(marker, protocol)
    print(json.dumps({'prepared': True, 'teacher':teacher,'gate':gate,'total':teacher+gate,'token_previews':counts},ensure_ascii=False))


def freeze():
    if (OUT/'Freeze.json').exists():
        raise FileExistsError('Frozen identity cannot be overwritten; use verify.')
    verify_selection()
    acceptance = read(OUT/'zero_api/Acceptance.json')
    if acceptance['status'] != 'PASS' or acceptance['model_requests'] != 0:
        raise ValueError('ZERO_API_ACCEPTANCE_REQUIRED')
    paths = [p for p in OUT.rglob('*') if p.is_file() and not any(x in p.parts for x in
             ('global_slots','__pycache__')) and p.name not in ('Freeze.json','Authorization_Template.json')]
    paths += [Path(__file__), ROOT/'scripts/spreadsheet_w2_fixtures.py',
        ROOT/'scripts/spreadsheet_w2_source_checks.py',ROOT/'scripts/run_spreadsheet_w2_execution.py',
        ROOT/'scripts/test_spreadsheet_w2_matrix_harness.py',ROOT/'scripts/test_spreadsheet_w2_paid_boundaries.py',
        ROOT/'scripts/test_spreadsheet_w2_execution.py', ROOT/'FlowEvo/src/failure_evo/workflow_skill_package.py']
    files = {str(p.relative_to(ROOT)):digest(p) for p in sorted(paths)}
    sha = hashlib.sha256(canonical(files).encode()).hexdigest()
    save(OUT/'Freeze.json', {'sha256':sha,'files':files})
    p=read(OUT/'Protocol.json')
    save(OUT/'Authorization_Template.json', {'approved':False,'run_id':OUT.name,'protocol_sha256':sha,
        'endpoint':'https://api.deepseek.com/chat/completions','teacher_max':p['teacher_max'],
        'actor_max':p['gate_actor_requests_max'],'local_probes_max':p['local_probe_total_max'],'gate_episodes_max':172,
        'usd_cap':24,'online_wall_seconds':p['online_wall_seconds'],'deadline':p['deadline'],
        'user_approval_reference':''})
    print(sha)


def verify():
    verify_selection()
    f=read(OUT/'Freeze.json')
    assert hashlib.sha256(canonical(f['files']).encode()).hexdigest()==f['sha256']
    for name, expected in f['files'].items():
        assert digest(ROOT/name)==expected,name
    print(f['sha256'])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('command',choices=['prepare','freeze','verify']);a=p.parse_args()
    globals()[a.command]()
