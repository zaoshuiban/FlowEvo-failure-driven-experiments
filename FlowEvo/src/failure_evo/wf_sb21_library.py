"""WF-SB-2.1 deployment adapter; copied into a read-only experiment library.

Original learned modules remain byte-identical. This file changes delivery,
transaction boundaries and diagnostic contracts, not the learned computation.
No dataset, network, scorer, model or task-specific answer is accessible here.
"""
import contextvars
import functools
import hashlib
import importlib.util
import json
import os
import pathlib
import signal
import subprocess
import tempfile
import time
import uuid
from datetime import datetime, timezone

VERSION = 'wf-sb-2.1-library-1'
ROOT = pathlib.Path(__file__).resolve().parent
PARENT = contextvars.ContextVar('skill_parent', default=None)


def enc(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':'), default=str)


def sha(path):
    try:
        return hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()
    except (OSError, TypeError):
        return None


def identities():
    return json.loads((ROOT / 'Manifest.json').read_text())


def _load(name):
    p = ROOT / (name + '_learned.py')
    assert sha(p) == identities()['sources'][name], 'LEARNED_SOURCE_IDENTITY'
    spec = importlib.util.spec_from_file_location('_wf_sb21_' + name, p)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def artifact_hashes(value):
    result = {}
    def walk(x):
        if isinstance(x, str) and x.endswith('.xlsx') and x.startswith(('/workspace/', '/input/')):
            p = pathlib.Path(x)
            if p.resolve().is_relative_to('/workspace') or p.resolve().is_relative_to('/input'):
                h = sha(p)
                result[x] = {'sha256': h, 'reason': None if h else 'not_readable_at_event'}
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, (list, tuple)):
            for v in x:
                walk(v)
    walk(value)
    return result


def emit(event):
    """Atomic per-event files: no shared FileHandler, bounded writes, no stdout.

    Host collects after every tool call. Same-UID forgery/deletion is possible;
    the collector does not claim tamper-proof telemetry.
    """
    sink = pathlib.Path(os.environ.get('WF_SB_AUDIT_DIR', '/tmp/wf_sb_audit'))
    try:
        sink.mkdir(exist_ok=True)
        payload = enc(event).encode()
        if len(payload) > 16384:
            raise ValueError('AUDIT_EVENT_TOO_LARGE')
        target = sink / (uuid.uuid4().hex + '.json')
        tmp = target.with_suffix('.pending')
        with tmp.open('xb') as f:
            f.write(payload)
            f.flush()
        os.replace(tmp, target)
    except Exception:
        # A collector-visible fault marker when possible; never change return.
        try:
            (sink / 'AUDIT_FAILURE').touch()
        except Exception:
            pass


def audited(fn):
    @functools.wraps(fn)
    def wrapped(*args, **kwargs):
        manifest = identities()
        call_id = uuid.uuid4().hex
        parent = PARENT.get()
        bound = {'args': args, 'kwargs': kwargs}
        raw_summary = enc(bound)
        record = dict(schema_version=VERSION, run_id=manifest['run_id'],
                      episode_id=os.environ.get('WF_SB_EPISODE_ID', 'unknown'),
                      arm=os.environ.get('WF_SB_ARM', 'unknown'),
                      package_hash=manifest['package_hash'], deployed_module_hash=sha(__file__),
                      function_name=fn.__name__, call_id=call_id, parent_call_id=parent,
                      process_id=os.getpid(), args_summary=raw_summary[:1024],
                      args_summary_truncated=len(raw_summary) > 1024,
                      args_sha256=hashlib.sha256(raw_summary.encode()).hexdigest(),
                      input_artifact_hashes=artifact_hashes(bound), output_artifact_hashes={},
                      status='started', error_type=None, elapsed_ms=0)
        def send(kind, **updates):
            emit({**record, **updates, 'event': kind,
                  'timestamp_utc': datetime.now(timezone.utc).isoformat()})
        send('call_enter')
        token = PARENT.set(call_id)
        start = time.monotonic()
        try:
            result = fn(*args, **kwargs)
            send('call_return', status=result.get('status', 'unknown') if isinstance(result, dict) else 'returned',
                 output_artifact_hashes=artifact_hashes(result),
                 elapsed_ms=round((time.monotonic() - start)*1000, 3))
            return result
        except BaseException as exc:
            send('call_error', status='error', error_type=type(exc).__name__,
                 elapsed_ms=round((time.monotonic() - start)*1000, 3))
            raise
        finally:
            PARENT.reset(token)
    return wrapped


def _paths(path, output_path=None):
    src = pathlib.Path(path).resolve()
    if src.suffix != '.xlsx' or not src.is_file() or not any(src.is_relative_to(p) for p in ('/workspace', '/input')):
        raise ValueError('INPUT_PATH_MUST_BE_PUBLIC_XLSX')
    if output_path is None:
        return str(src), None
    dst = pathlib.Path(output_path).resolve()
    if dst.suffix != '.xlsx' or not dst.is_relative_to('/workspace') or dst == src or not dst.parent.is_dir():
        raise ValueError('OUTPUT_MUST_BE_DISTINCT_WORKSPACE_XLSX')
    return str(src), str(dst)


def _failure(status, exc):
    return {'status': status, 'warnings': [str(exc)[:1500]], 'error_type': type(exc).__name__,
            'task_verdict': 'not_assessed', 'artifact_path': None}


class _IsolatedLO:
    """Only subprocess plumbing changes: unique profile and kill process group.

    The original module's command, conversion and diagnostics remain intact.
    Outer Worker still enforces its 120s tool / 1200s episode limits.
    """
    def __init__(self, directory):
        self.directory = directory

    def run(self, argv, **kwargs):
        cmd = list(argv)
        cmd.insert(1, '-env:UserInstallation=' + pathlib.Path(self.directory, 'lo_profile').as_uri())
        limit = min(float(kwargs.pop('timeout', 110)), 110)
        kwargs.pop('capture_output', None)
        text = kwargs.pop('text', False)
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=text,
                             start_new_session=True, **kwargs)
        try:
            stdout, stderr = p.communicate(timeout=limit)
        except BaseException:
            try:
                os.killpg(p.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            p.communicate(timeout=5)
            raise
        return subprocess.CompletedProcess(cmd, p.returncode, stdout, stderr)


def compat_formula(request):
    """Test-only compatibility adapter: original parameters and side effects."""
    return _load('formula').run(request, semantic_guard=True)


def compat_binding(request):
    """Test-only compatibility adapter: original parameters and side effects."""
    return _load('binding').run(request, semantic_guard=True)


def _progress_key(function, args):
    from workbook_semantics import workbook_hash
    paths = artifact_hashes(args)
    semantic = {}
    for p in paths:
        # Outputs do not reset a failed input request merely by ZIP timestamp.
        if p == args.get('output_path'):
            continue
        try:
            semantic[p] = workbook_hash(p)
        except Exception:
            semantic[p] = paths[p]
    return hashlib.sha256(enc([function, args, semantic]).encode()).hexdigest()


def _with_progress(function, args, operation):
    """No package lock. Only a third identical unsuccessful call is blocked."""
    import fcntl
    path = pathlib.Path('/tmp/wf_sb_progress.json')
    with pathlib.Path('/tmp/wf_sb_progress.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        state = json.loads(path.read_text()) if path.exists() else {}
        key = _progress_key(function, args)
        previous = state.get(function, {})
        if previous.get('key') == key and previous.get('count', 0) >= 2:
            return {'status': 'invalid_argument', 'warnings': ['IDENTICAL_FAILED_CALL_BLOCKED: change arguments/input or use native Python.'],
                    'task_verdict': 'not_assessed', 'executed_core': False}
        result = operation()
        failed = result.get('status') != 'ok'
        signature = hashlib.sha256(enc([result.get('status'), result.get('warnings', []), result.get('binding_diagnostics')]).encode()).hexdigest()
        count = previous.get('count', 0)+1 if failed and previous.get('key') == key and previous.get('signature') == signature else int(failed)
        state[function] = {'key': key, 'signature': signature, 'count': count}
        path.write_text(enc(state))
        return result


@audited
def profile_workbook(path, *, header_rows=None, example_regions=None, max_bytes=6000):
    """Archived full scan, deterministic bounded projection; no inferred header."""
    try:
        src, _ = _paths(path)
        if not isinstance(max_bytes, int) or not 512 <= max_bytes <= 12000:
            raise ValueError('max_bytes must be 512..12000')
    except (ValueError, TypeError) as exc:
        return _failure('invalid_argument', exc)
    import shutil
    with tempfile.TemporaryDirectory(prefix='wfprofile_', dir='/workspace') as directory:
        work = str(pathlib.Path(directory, 'input.xlsx'))
        shutil.copyfile(src, work)
        result = _load('binding').run({'operation': 'profile_workbook', 'workbook_path': work,
            'output_path': str(pathlib.Path(directory, 'copy.xlsx')), 'header_rows': header_rows or {},
            'example_regions': example_regions or [], 'summary_bytes_max': max_bytes}, True)
    if result['status'] != 'OK' or not isinstance(result.get('profile'), dict):
        return {'status': 'execution_error', 'warnings': result.get('issues', []), 'task_verdict': 'not_assessed'}
    profile = result['profile']
    total = len(profile.get('sheets', []))
    result = {'status': 'ok', 'profile': profile, 'warnings': result['issues'],
              'coverage': {'scanned_sheets': total, 'scan': 'all allocated cells via archived implementation',
                           'displayed_sheets': total, 'truncated': bool(profile.get('omitted_sections'))},
              'task_verdict': 'not_assessed'}
    # Original cap only marks overflow for long headers. Bounded host projection
    # is an explicit contract change; no new workbook analysis is invented.
    fields = ('example_blocks', 'formula_cells', 'merged_ranges', 'header_map', 'duplicate_headers', 'mixed_type_columns')
    for field in fields:
        if len(enc(result).encode()) <= max_bytes:
            break
        for sheet in profile['sheets']:
            if field in sheet:
                sheet[field] = {} if field == 'header_map' else []
        if field not in profile['omitted_sections']:
            profile['omitted_sections'].append(field)
        result['coverage']['truncated'] = True
    while len(enc(result).encode()) > max_bytes and profile['sheets']:
        profile['sheets'].pop()
        result['coverage'].update(truncated=True, displayed_sheets=len(profile['sheets']))
    if len(enc(result).encode()) > max_bytes:
        return _failure('invalid_argument', ValueError('metadata exceeds requested summary cap'))
    return result


@audited
def recalc_and_read(path, ranges, *, output_path, preserved_ranges=None, reference_path=None):
    args = dict(path=path, ranges=ranges, output_path=output_path,
                preserved_ranges=preserved_ranges, reference_path=reference_path)
    def operation():
        try:
            src, dst = _paths(path, output_path)
            if not isinstance(ranges, list) or not ranges:
                raise ValueError('ranges required: [{sheet, ref}]')
            mod = _load('formula')
            targets = [{'sheet': r['sheet'], 'range': r['ref']} for r in ranges]
            if any(not mod._parse_range(t['range']) for t in targets):
                raise ValueError('invalid target range')
        except (KeyError, TypeError, ValueError) as exc:
            return _failure('invalid_argument', exc)
        import shutil
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory(prefix='wfrecalc_', dir='/workspace') as directory:
            work = str(pathlib.Path(directory, 'input.xlsx'))
            staged = str(pathlib.Path(directory, 'result.xlsx'))
            shutil.copyfile(src, work)
            # Capture original metadata before LO can rewrite array XML.
            array_meta = mod._inspect_array_metadata(work)
            formulas = load_workbook(work, data_only=False)
            templates = []
            for t in targets:
                if t['sheet'] not in formulas.sheetnames:
                    formulas.close()
                    return _failure('invalid_argument', ValueError('target sheet missing: '+t['sheet']))
                c1, r1, c2, r2 = mod._parse_range(t['range'])
                for row in formulas[t['sheet']].iter_rows(min_row=r1, max_row=r2, min_col=c1, max_col=c2):
                    for cell in row:
                        text = getattr(cell.value, 'text', cell.value)
                        if mod._looks_unexpanded_template(text):
                            templates.append({'sheet': t['sheet'], 'cell': cell.coordinate, 'formula': text})
            formulas.close()
            mod.subprocess = _IsolatedLO(directory)
            import types
            mod.tempfile = types.SimpleNamespace(mkdtemp=lambda **kw: tempfile.mkdtemp(prefix=kw.get('prefix',''), dir=directory), gettempdir=tempfile.gettempdir)
            # No mandatory assertion or preservation business gate. Retain the
            # learned conversion and cache inspection on a transactional copy.
            raw = mod.run({'operation': 'verify_formulas', 'workbook_path': work,
                           'output_path': staged, 'targets': targets, 'assertions': [],
                           'preserve_regions': [], 'formula_required': False}, True)
            info = raw.get('recalculation', {})
            if raw['status'] == 'ERROR' or info.get('exit_code') != 0 or not pathlib.Path(staged).is_file():
                return {'status': 'execution_error', 'warnings': raw.get('issues', []),
                        'recalculation_performed': info.get('exit_code') == 0, 'task_verdict': 'not_assessed'}
            output = load_workbook(staged, data_only=True)
            preservation = {'status': 'not_checked', 'reason': 'not_requested',
                            'ranges': preserved_ranges or [], 'reference_sha256': None,
                            'output_sha256': sha(staged)}
            if preserved_ranges:
                preservation['reason'] = 'valid_distinct_reference_required'
                try:
                    ref, _ = _paths(reference_path)
                    if ref == src:
                        raise ValueError('reference must be a distinct explicit snapshot')
                    baseline = load_workbook(ref, data_only=True)
                    before, after, issues = {}, {}, []
                    for r in preserved_ranges:
                        before.update(mod._capture_region(baseline, r['sheet'], r['ref'], issues))
                        after.update(mod._capture_region(output, r['sheet'], r['ref'], issues))
                    baseline.close()
                    differences = [{'sheet': k[0], 'cell': k[1], 'reference': mod._jsonable(before.get(k)),
                                    'output': mod._jsonable(after.get(k))}
                                   for k in sorted(set(before)|set(after)) if before.get(k) != after.get(k)]
                    preservation.update(status='fail' if differences else 'pass', reason='explicit_reference_cached_value_comparison',
                                        reference_sha256=sha(ref), differences=differences)
                    if issues:
                        preservation.update(status='not_checked', reason='; '.join(issues))
                except (OSError, TypeError, ValueError, KeyError) as exc:
                    preservation['reason'] = str(exc)
            errors = [dict(x) for x in raw.get('cache_values', []) if mod._classify_cache(x['value']) == 'error']
            output.close()
            # Publish only a complete readable artifact; rollback on failure.
            os.replace(staged, dst)
            return dict(status='ok', artifact_path=dst, artifact_sha256=sha(dst),
                        recalculation_performed=True, observations=raw.get('cache_values', []),
                        cache_stats=raw.get('cache_stats', {}), array_formula_metadata=array_meta,
                        template_findings=templates, formula_errors=errors,
                        preservation_check=preservation,
                        coverage={'targets': ranges, 'array_scan': 'entire original input XML',
                                  'template_and_error_scan': 'requested ranges', 'truncated': False},
                        warnings=raw.get('issues', []), task_verdict='not_assessed')
    return _with_progress('recalc_and_read', args, operation)


@audited
def guarded_write(path, *, write_spec, output_path):
    args = dict(path=path, write_spec=write_spec, output_path=output_path)
    def operation():
        try:
            src, dst = _paths(path, output_path)
            if not isinstance(write_spec, dict) or set(write_spec) & {'operation', 'workbook_path', 'output_path', 'semantic_guard'}:
                raise ValueError('write_spec cannot override paths, operation or guard')
        except (TypeError, ValueError) as exc:
            return _failure('invalid_argument', exc)
        import shutil
        from openpyxl import load_workbook
        with tempfile.TemporaryDirectory(prefix='wfwrite_', dir='/workspace') as directory:
            work = str(pathlib.Path(directory, 'input.xlsx'))
            staged = str(pathlib.Path(directory, 'result.xlsx'))
            shutil.copyfile(src, work)
            raw = _load('binding').run({**write_spec, 'operation': 'guarded_write',
                                      'workbook_path': work, 'output_path': staged}, True)
            committed = raw.get('committed') is True and raw['status'] == 'OK'
            if committed:
                load_workbook(staged).close()
                os.replace(staged, dst)
            return {'status': 'ok' if committed else {'DECLINE':'invalid_argument', 'NEEDS_INFO':'invalid_argument', 'ERROR':'execution_error'}.get(raw['status'], 'execution_error'),
                    'committed': committed, 'artifact_path': dst if committed else None,
                    'artifact_sha256': sha(dst) if committed else None,
                    'warnings': raw.get('issues', []), 'binding_diagnostics': raw.get('binding_diagnostics', {}),
                    'task_verdict': 'not_assessed', 'original_status': raw['status']}
    return _with_progress('guarded_write', args, operation)


__all__ = ['profile_workbook', 'recalc_and_read', 'guarded_write']
