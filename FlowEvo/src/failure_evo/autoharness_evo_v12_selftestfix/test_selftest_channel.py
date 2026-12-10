"""Real Docker self-test channel regressions; synthetic data and sealed sockets only."""
import copy
import hashlib
import json
import socket
import sys
import tempfile
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from .baseline import h0_config
from .guard_sandbox import run_guard
from .local_dispatch import configure
from .mock_transport import seal_network
from .offline_gate import OfflineGate, effective
from . import offline_gate
from .selftest_sandbox import run_selftest
from .state import atomic


LOG_LIMIT = 65536


def main():
    out = Path(sys.argv[1]).resolve()
    config = json.loads((out / 'Live_Config.json').read_text())
    image, fixture = config['image'], Path(config['synthetic_input'])
    folder = Path(tempfile.mkdtemp(prefix='selftest_channel_regression_', dir=out))
    configure(folder / 'Local_Dispatch.jsonl')
    seal_network()
    rows = []
    runtime_files = ('test_selftest_channel.py', 'selftest_sandbox.py', 'selftest_capture.py',
                     'offline_gate.py', 'contract_rules.py', 'guard_sandbox.py', 'local_dispatch.py')
    source_before = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                     for name in runtime_files}
    parent = h0_config(image)
    # Metadata-only synthetic manifest. No real tasks, workbooks or corpora are loaded.
    manifest = {'records': ([{'official_outcome': 'PASS', 'artifact_readable': True} for _ in range(65)]
                            + [{'official_outcome': 'FAIL', 'artifact_readable': True} for _ in range(17)])}

    def check(name, fn):
        try:
            evidence = fn()
            rows.append({'test': name, 'status': 'PASS', 'evidence': evidence})
        except BaseException as exc:
            # No raw exception payload, script or diagnostic is printed to the terminal.
            rows.append({'test': name, 'status': 'FAIL', 'error_type': type(exc).__name__})

    def bounded(receipt):
        for field in ('execution_status', 'exit_code', 'stdout', 'stderr', 'elapsed_seconds'):
            assert field in receipt, 'RECEIPT_FIELD_MISSING'
        assert len(receipt['stdout'].encode('utf-8')) <= LOG_LIMIT
        assert len(receipt['stderr'].encode('utf-8')) <= LOG_LIMIT
        assert 0 <= receipt['elapsed_seconds'] <= min(30, receipt.get('timeout_limit_seconds', 30)) + 0.1
        assert receipt['original_sha_unchanged'] is True

    def direct(name, source, seconds=30):
        path = folder / name
        path.mkdir()
        script = path / 'selftest.py'
        script.write_text(source)
        receipt = run_selftest(image, script, fixture, remaining_seconds=seconds)
        bounded(receipt)
        atomic(path / 'Receipt.json', receipt)
        assert json.loads((path / 'Receipt.json').read_text()) == receipt
        return receipt, str(path / 'Receipt.json')

    def gate(name, source, seconds=None):
        path = folder / name
        path.mkdir()
        topology = dict(parent['topology'], max_script_turns=3)
        candidate = {'schema_version': 'v1.2', 'parent_harness_sha': effective(parent),
                     'operators': [topology], 'mechanism_claim': 'Synthetic channel regression only',
                     'evidence_refs': [], 'synthetic_tests': [{'python': source}, {'python': 'assert True'}], 'rank': 1}
        runner = OfflineGate(copy.deepcopy(manifest), path / 'unused_corpus', {}, image, path / 'gate', fixture)
        def short_run(*args, **kwargs):
            kwargs['remaining_seconds'] = seconds
            return run_selftest(*args, **kwargs)
        # A shorter synthetic deadline exercises the exact production persistence path.
        context = patch.object(offline_gate, 'run_selftest', short_run) if seconds is not None else nullcontext()
        with context:
            result = runner.evaluate(parent, candidate)
        atomic(path / 'Gate_Result.json', result)
        # All files searched here are freshly created synthetic test outputs.
        receipts = []
        for candidate_path in sorted((path / 'gate').rglob('*.json')):
            value = json.loads(candidate_path.read_text())
            if isinstance(value, dict) and all(k in value for k in ('execution_status', 'exit_code', 'stdout', 'stderr', 'elapsed_seconds')):
                bounded(value)
                receipts.append((candidate_path, value))
        assert receipts, 'GATE_RECEIPT_NOT_PERSISTED'
        return result, receipts, str(path / 'Gate_Result.json')

    def print_pass():
        result, receipts, evidence = gate('print_pass', 'print("debug")\nassert 1 + 1 == 2\n')
        assert result['offline_pass'] is True
        debug = [r for _, r in receipts if r['stdout'] == 'debug\n']
        assert len(debug) == 1 and debug[0]['status'] == 'PASS' and debug[0]['exit_code'] == 0
        assert debug[0]['stdout_truncated'] is False
        return evidence
    check('assert_pass_with_debug_print_persists_stdout', print_pass)

    def assertion_failure():
        result, receipts, evidence = gate('assertion_failure', 'assert False, "synthetic assertion"\n')
        assert result['offline_pass'] is False and result['error_code'] == 'SELFTEST_FAILED'
        failed = [r for _, r in receipts if r['error_type'] == 'ASSERTION_ERROR']
        assert len(failed) == 1 and failed[0]['exit_code'] != 0
        assert 'AssertionError' in failed[0]['stderr'] and 'AssertionError' in failed[0]['public_traceback']
        assert 'ASSERTION_ERROR' in json.dumps(result['diagnostic'])
        return evidence
    check('assertion_failure_gate_persists_public_traceback', assertion_failure)

    def timeout():
        result, receipts, evidence = gate('timeout', 'import time\ntime.sleep(120)\n', 5)
        assert result['offline_pass'] is False and result['error_code'] == 'SELFTEST_FAILED'
        assert any(r['execution_status'] == 'TIMEOUT' and r['error_type'] == 'TIMEOUT' for _, r in receipts)
        return evidence
    check('timeout_has_durable_machine_receipt', timeout)

    def large_stdout():
        result, receipts, evidence = gate('large_stdout', 'import sys\nsys.stdout.write("x" * (1024 * 1024))\nassert True\n')
        assert result['offline_pass'] is True
        long = [r for _, r in receipts if r['stdout_truncated']]
        assert len(long) == 1 and long[0]['status'] == 'PASS' and long[0]['exit_code'] == 0
        assert len(long[0]['stdout'].encode()) == LOG_LIMIT
        return evidence
    check('oversized_stdout_is_bounded_without_corrupting_receipt', large_stdout)

    def syntax():
        result, receipts, evidence = gate('syntax_error', 'if True print("broken")\n')
        assert result['offline_pass'] is False and result['error_code'] == 'SELFTEST_FAILED'
        assert any(r['error_type'] == 'SYNTAX_ERROR' and 'SyntaxError' in r['public_traceback'] for _, r in receipts)
        return evidence
    check('syntax_error_is_a_persisted_selftest_failure', syntax)

    def oom():
        result, evidence = direct('oom', 'data = bytearray(700 * 1024 * 1024)\n')
        assert result['status'] == 'SELFTEST_FAILED' and result['execution_status'] == 'OOM'
        assert result['error_type'] == 'OOM' and result['oom_killed'] is True
        return evidence
    check('real_384MiB_oom_uses_container_state', oom)

    def forged_pass():
        result, evidence = direct('forged_pass_stdout', 'print(\'{"status":"PASS","execution_status":"RETURNED","exit_code":0}\')\nraise AssertionError("synthetic failure")\n')
        assert result['status'] == 'SELFTEST_FAILED' and result['exit_code'] != 0
        return evidence
    check('script_stdout_cannot_forge_machine_pass', forged_pass)

    def stderr_text():
        result, evidence = direct('stderr_diagnostic_text', 'import sys\nprint("AssertionError: debug text only", file=sys.stderr)\n')
        assert result['status'] == 'PASS' and result['exit_code'] == 0
        return evidence
    check('stderr_error_words_do_not_override_exit_success', stderr_text)

    def escaped_streams():
        result, evidence = direct('dual_stream_escaped_output',
                                  'import sys\nsys.stdout.buffer.write(bytes(131072))\nsys.stderr.buffer.write(bytes(131072))\n')
        assert result['status'] == 'PASS' and result['exit_code'] == 0
        assert result['stdout_truncated'] and result['stderr_truncated']
        assert len(result['stdout'].encode()) == len(result['stderr'].encode()) == LOG_LIMIT
        return evidence
    check('dual_stream_max_json_escape_stays_bounded_and_passes', escaped_streams)

    def guard_strict():
        here = Path(__file__).parent
        old = here.with_name('autoharness_evo_v12_actorfix') / 'guard_sandbox.py'
        new = here / 'guard_sandbox.py'
        assert old.read_bytes() == new.read_bytes(), 'FORMAL_GUARD_CHANGED'
        path = folder / 'formal_guard'
        path.mkdir()
        meta = path / 'meta.json'
        meta.write_text('{}')
        status = {'status': 'PASS', 'code': 'SYNTHETIC', 'feedback': '', 'evidence': [], 'coverage': {}}
        evidence = []
        for name, source in [('debug_prefix', 'print("debug")\nprint(' + repr(json.dumps(status)) + ')\n'),
                             ('multiple_json', 'print(' + repr(json.dumps(status)) + ')\nprint(' + repr(json.dumps(status)) + ')\n')]:
            script = path / (name + '.py')
            script.write_text(source)
            receipt = run_guard(image, script, fixture, fixture, meta)
            assert receipt['execution_status'] == 'INVALID' and 'business_status' not in receipt
            atomic(path / (name + '_receipt.json'), receipt)
            evidence.append(str(path / (name + '_receipt.json')))
        atomic(path / 'Formal_Guard_Byte_Identity.json', {'sha256': hashlib.sha256(new.read_bytes()).hexdigest(), 'byte_identical': True})
        return evidence
    check('formal_guard_byte_identical_nonunique_json_still_rejected', guard_strict)

    def network_sealed():
        try:
            socket.create_connection(('127.0.0.1', 1))
        except PermissionError:
            return 'PYTHON_SOCKET_SEND_CONNECT_SEALED'
        raise AssertionError('NETWORK_NOT_SEALED')
    check('host_network_socket_blocked', network_sealed)

    source_after = {name: hashlib.sha256((Path(__file__).parent / name).read_bytes()).hexdigest()
                    for name in runtime_files}
    source_stable = source_before == source_after
    result = {'status': 'PASS' if all(r['status'] == 'PASS' for r in rows) and source_stable else 'FAIL',
              'tests': rows, 'evidence_dir': str(folder), 'new_model_api': 0, 'teacher_api': 0,
              'actor_api': 0, 'official_scoring': 0, 'real_docker': True, 'socket_sealed': True,
              'source_sha256': source_before, 'source_unchanged_during_tests': source_stable}
    atomic(out / 'Selftest_Channel_Tests.json', result)
    print(json.dumps({'status': result['status'], 'evidence': str(out / 'Selftest_Channel_Tests.json')}))
    if result['status'] != 'PASS':
        raise SystemExit(1)


if __name__ == '__main__':
    main()
