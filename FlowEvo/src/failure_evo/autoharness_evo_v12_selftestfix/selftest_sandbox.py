"""Synthetic tests only: bounded logs and a host-owned Docker control receipt.

The formal Guard sandbox is deliberately neither imported nor modified. Synthetic
stdout/stderr never form a Guard JSON protocol. Docker State.ExitCode/OOMKilled
and host timeout state decide success; a script cannot supply a PASS receipt.
"""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys
import time
import uuid

from .local_dispatch import run as dispatch

LOG_LIMIT_BYTES = 65536
PUBLIC_TRACEBACK_LIMIT_BYTES = 2048


class SelftestInfrastructureError(RuntimeError):
    """Fail closed after persisting a bounded host-control failure receipt."""
    def __init__(self, code, receipt=None):
        super().__init__(code)
        self.receipt = receipt

_EXCEPTION_TYPES = {
    'AssertionError': 'ASSERTION_ERROR',
    'SyntaxError': 'SYNTAX_ERROR',
    'IndentationError': 'SYNTAX_ERROR',
    'TabError': 'SYNTAX_ERROR',
    'MemoryError': 'MEMORY_ERROR',
    'NameError': 'NAME_ERROR',
    'TypeError': 'TYPE_ERROR',
    'ValueError': 'VALUE_ERROR',
    'ImportError': 'IMPORT_ERROR',
    'ModuleNotFoundError': 'IMPORT_ERROR',
    'PermissionError': 'PERMISSION_ERROR',
    'FileNotFoundError': 'FILE_NOT_FOUND',
    'RuntimeError': 'RUNTIME_ERROR',
    'ZeroDivisionError': 'ZERO_DIVISION_ERROR',
    'SystemExit': 'SYSTEM_EXIT',
}


def _digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _diagnostic(stderr, exit_code):
    """Untrusted traceback is diagnostic only; never a control-plane success.

    Return no source lines, exception message, arbitrary exception class or host
    path. A synthetic script can print fake diagnostics, so provenance is explicit.
    """
    if exit_code == 0:
        return None, ''
    lines = stderr.splitlines()
    found = None
    for line in reversed(lines):
        match = re.match(r'^([A-Za-z][A-Za-z0-9_]{0,63})(?::|$)', line)
        if match and match.group(1) in _EXCEPTION_TYPES:
            found = match.group(1)
            break
    locations = re.findall(r'File "/selftest\.py", line ([0-9]{1,8})', stderr)[-8:]
    # A plain printed exception name alone is not a traceback.
    if found is None or not locations:
        return 'NONZERO_EXIT', 'Synthetic process exited unsuccessfully; no structured traceback is available.'
    message = '\n'.join('  /script/selftest.py:line {}'.format(number) for number in locations)
    public = 'Synthetic traceback (untrusted diagnostic only):\n' + message + '\n' + found
    category = _EXCEPTION_TYPES[found]
    if category not in ('ASSERTION_ERROR', 'SYNTAX_ERROR'):
        category = 'RUNTIME_ERROR'
    return category, public.encode()[:PUBLIC_TRACEBACK_LIMIT_BYTES].decode('utf-8', 'ignore')


def run_selftest(image, script, input_file=None, remaining_seconds=30):
    """Execute a synthetic script, with at most 30 seconds including cleanup.

    The only optional data mount must be a caller-registered SYNTHETIC workbook.
    No credentials, repository, private scorer or real task metadata is mounted.
    Resource/cleanup failures raise; ordinary test failures return durable data
    for OfflineGate to persist. Host clock/inspect are independent of script logs.
    """
    if not isinstance(image, str) or not re.fullmatch(r'sha256:[a-f0-9]{64}', image):
        raise ValueError('RUNTIME_IDENTITY')
    if not isinstance(remaining_seconds, (int, float)) or remaining_seconds <= 0:
        raise ValueError('SELFTEST_TIME_BUDGET')
    paths = [Path(script).resolve(strict=True)]
    if input_file is not None:
        paths.append(Path(input_file).resolve(strict=True))
    if any(not path.is_file() for path in paths):
        raise ValueError('SELFTEST_MOUNT_TYPE')
    hashes = [_digest(path) for path in paths]
    name = 'autoharness-selftest-' + uuid.uuid4().hex
    cmd = ['docker', 'run', '--name', name, '--pull', 'never', '--log-driver', 'none',
           '--network', 'none', '--memory', '384m', '--memory-swap', '384m',
           '--cpus', '1', '--pids-limit', '128', '--read-only', '--cap-drop', 'ALL',
           '--security-opt', 'no-new-privileges', '--user', '65534:65534',
           '--tmpfs', '/tmp:rw,nosuid,nodev,size=128m', '--ulimit', 'fsize=8388608:8388608',
           '-v', str(paths[0]) + ':/selftest.py:ro']
    if len(paths) > 1:
        cmd += ['-v', str(paths[1]) + ':/public/input.xlsx:ro',
                '-v', str(paths[1]) + ':/candidate/output.xlsx:ro']
    cmd += [image, 'python', '-I', '-u', '/selftest.py']
    started = time.monotonic()
    limit = min(30.0, float(remaining_seconds))
    deadline = started + limit
    # Reserve control/cleanup time; use a smaller proportional reserve for short
    # synthetic timeout fixtures. All subprocesses share the same outer deadline.
    execution_window = max(0.025, limit - min(8.0, limit / 2))
    def timeout(maximum):
        return max(0.01, min(maximum, deadline - time.monotonic()))
    capture = None
    state = None
    result = None
    def failure_receipt(code):
        logs = capture if isinstance(capture, dict) else {}
        exit_value = state.get('ExitCode') if isinstance(state, dict) else None
        return {
            'status': 'SELFTEST_FAILED', 'execution_status': 'ERROR',
            'error_type': 'ISOLATION_ERROR' if code == 'SELFTEST_ISOLATION_UNCONFIRMED' else 'SANDBOX_ERROR',
            'host_failure_code': code,
            'exit_code': exit_value if type(exit_value) is int else None,
            'stdout': str(logs.get('stdout', ''))[:LOG_LIMIT_BYTES].encode()[:LOG_LIMIT_BYTES].decode('utf-8', 'ignore'),
            'stderr': str(logs.get('stderr', ''))[:LOG_LIMIT_BYTES].encode()[:LOG_LIMIT_BYTES].decode('utf-8', 'ignore'),
            'stdout_truncated': bool(logs.get('stdout_truncated', False)),
            'stderr_truncated': bool(logs.get('stderr_truncated', False)),
            'stdout_bytes_observed': logs.get('stdout_bytes_observed', 0),
            'stderr_bytes_observed': logs.get('stderr_bytes_observed', 0),
            'elapsed_seconds': time.monotonic() - started,
            'public_traceback': 'Synthetic runner could not confirm its host control or isolation state.',
            'receipt_channel': 'HOST_DOCKER_INSPECT_AND_CLOCK',
            'isolation_confirmed': False,
            'diagnostics_unavailable': capture is None,
            'script_sha': hashes[0], 'synthetic_input_sha': hashes[1] if len(hashes)>1 else None,
        }
    try:
        helper = Path(__file__).with_name('selftest_capture.py')
        try:
            proc = dispatch([sys.executable, '-I', str(helper), str(execution_window), json.dumps(cmd)],
                            capture_output=True, timeout=timeout(execution_window + 1), kind='synthetic_selftest_container')
            if proc.returncode or len(proc.stdout) > 2 * 1024 * 1024:
                raise SelftestInfrastructureError('SELFTEST_CAPTURE_FAILURE')
            try:
                capture = json.loads(proc.stdout)
            except (ValueError, TypeError):
                raise SelftestInfrastructureError('SELFTEST_CAPTURE_FAILURE') from None
            if not isinstance(capture, dict) or 'host_error' in capture:
                raise SelftestInfrastructureError('SELFTEST_CAPTURE_FAILURE')
            expected = {'attachment_exit_code', 'timed_out', 'stdout', 'stderr', 'stderr_tail',
                        'stdout_bytes_observed', 'stderr_bytes_observed', 'stdout_truncated', 'stderr_truncated'}
            if set(capture) != expected or any(not isinstance(capture[k], str) or len(capture[k].encode()) > LOG_LIMIT_BYTES for k in ('stdout', 'stderr', 'stderr_tail')):
                raise SelftestInfrastructureError('SELFTEST_CAPTURE_FAILURE')
        except subprocess.TimeoutExpired:
            capture = {'timed_out': True, 'stdout': '', 'stderr': '', 'stderr_tail': '',
                       'stdout_bytes_observed': 0, 'stderr_bytes_observed': 0,
                       'stdout_truncated': False, 'stderr_truncated': False, 'capture_interrupted': True}
        inspected = dispatch(['docker', 'inspect', '--format', '{{json .State}}', name],
                             capture_output=True, timeout=timeout(2), kind='selftest_control_inspect')
        if inspected.returncode:
            raise SelftestInfrastructureError('SELFTEST_CONTROL_UNAVAILABLE')
        try:
            state = json.loads(inspected.stdout)
            running = state['Running']; oom = state['OOMKilled']; exit_code = state['ExitCode']
            if type(running) is not bool or type(oom) is not bool or type(exit_code) is not int:
                raise ValueError()
        except (ValueError, KeyError, TypeError):
            raise SelftestInfrastructureError('SELFTEST_CONTROL_UNAVAILABLE') from None
        if running:
            if not capture['timed_out']:
                raise SelftestInfrastructureError('SELFTEST_WORKLOAD_NOT_QUIESCENT')
            killed = dispatch(['docker', 'kill', name], capture_output=True,
                              timeout=timeout(2), kind='selftest_timeout_kill')
            if killed.returncode:
                raise SelftestInfrastructureError('SELFTEST_CONTROL_UNAVAILABLE')
            inspected = dispatch(['docker', 'inspect', '--format', '{{json .State}}', name],
                                 capture_output=True, timeout=timeout(2), kind='selftest_control_inspect')
            if inspected.returncode:
                raise SelftestInfrastructureError('SELFTEST_CONTROL_UNAVAILABLE')
            try:
                state = json.loads(inspected.stdout)
                if state['Running'] is not False or type(state['ExitCode']) is not int or type(state['OOMKilled']) is not bool:
                    raise ValueError()
                exit_code = state['ExitCode']; oom = state['OOMKilled']
            except (ValueError, KeyError, TypeError):
                raise SelftestInfrastructureError('SELFTEST_CONTROL_UNAVAILABLE') from None
        if not capture['timed_out'] and capture['attachment_exit_code'] != exit_code:
            raise SelftestInfrastructureError('SELFTEST_ATTACHMENT_CONTROL_MISMATCH')
        if oom:
            execution_status = error_type = 'OOM'
            public_traceback = 'Synthetic container exceeded its frozen memory limit (Docker OOMKilled=true).'
        elif capture['timed_out']:
            execution_status = error_type = 'TIMEOUT'
            public_traceback = 'Synthetic self-test exceeded its allotted execution window.'
        elif exit_code == 0:
            execution_status = 'RETURNED'; error_type = None; public_traceback = ''
        else:
            execution_status = 'ERROR'
            error_type, public_traceback = _diagnostic(capture['stderr_tail'], exit_code)
        result = {
            'status': 'PASS' if execution_status == 'RETURNED' else 'SELFTEST_FAILED',
            'execution_status': execution_status, 'error_type': error_type,
            'exit_code': exit_code, 'oom_killed': oom,
            'stdout': capture['stdout'], 'stderr': capture['stderr'],
            'stdout_truncated': capture['stdout_truncated'], 'stderr_truncated': capture['stderr_truncated'],
            'stdout_bytes_observed': capture['stdout_bytes_observed'], 'stderr_bytes_observed': capture['stderr_bytes_observed'],
            'public_traceback': public_traceback,
            'diagnostic_provenance': 'UNTRUSTED_SYNTHETIC_STDERR; CONTROL_FROM_HOST_DOCKER_INSPECT',
            'receipt_channel': 'HOST_DOCKER_INSPECT_AND_CLOCK',
            'capture_interrupted': capture.get('capture_interrupted', False),
            'execution_window_seconds': execution_window, 'timeout_limit_seconds': limit,
        }
    except Exception as exc:
        if isinstance(exc, SelftestInfrastructureError):
            exc.receipt = failure_receipt(str(exc))
            raise
        code = 'SELFTEST_CONTROL_TIMEOUT' if isinstance(exc, subprocess.TimeoutExpired) else 'SELFTEST_HOST_FAILURE'
        raise SelftestInfrastructureError(code, failure_receipt(code)) from None
    finally:
        try:
            dispatch(['docker', 'rm', '-f', name], capture_output=True, timeout=timeout(3), kind='container_cleanup')
            absent = dispatch(['docker', 'container', 'ls', '-a', '--filter', 'name=^/' + name + '$', '--format', '{{.ID}}'],
                              capture_output=True, timeout=timeout(2), kind='isolation_confirmation')
            if absent.returncode or absent.stdout.strip():
                raise SelftestInfrastructureError('SELFTEST_ISOLATION_UNCONFIRMED')
        except BaseException:
            raise SelftestInfrastructureError('SELFTEST_ISOLATION_UNCONFIRMED', failure_receipt('SELFTEST_ISOLATION_UNCONFIRMED')) from None
    try:
        originals_unchanged = hashes == [_digest(path) for path in paths]
    except OSError:
        originals_unchanged = False
    if not originals_unchanged:
        raise SelftestInfrastructureError('ORIGINAL_MUTATION_STOP', failure_receipt('ORIGINAL_MUTATION_STOP'))
    result.update(elapsed_seconds=time.monotonic()-started, script_sha=hashes[0],
                  synthetic_input_sha=hashes[1] if len(hashes)>1 else None,
                  original_sha_unchanged=True, isolation_confirmed=True)
    return result
