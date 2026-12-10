"""Opt-in, killable boundary around the existing non-streaming HTTP transport.

The parent alone owns the ledger and grants one write-ahead send permission.
The child owns the socket. No thread, SDK retry, second POST, or API change.
"""
import hashlib
import json
import multiprocessing as mp
import os
from pathlib import Path
import time

from .contracts import canonical, fingerprint
from .evidence import EvidenceStore
from .network_transport import (_connection, _retryable, validate_policy,
                                DefinitelyNotSent, SendUnknown)

VERSION = 'killable-http-total-deadline-v1'
LIMITS = dict(total_seconds=600, cleanup_seconds=10, progress_seconds=15,
              max_response_bytes=4*1024*1024)


def durable_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (canonical(value)+'\n').encode()
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('immutable receipt conflict: '+str(path))
        return
    tmp = path.with_suffix(path.suffix+'.tmp')
    with tmp.open('wb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    os.replace(tmp, path)
    fsync_dir(path.parent)


def fsync_dir(path):
    fd = os.open(path, os.O_RDONLY)
    try: os.fsync(fd)
    finally: os.close(fd)


def receipt_at(folder, request_id, wire_sha):
    """Only an EOF-proven, identity-bound full body is replayable."""
    folder = Path(folder)
    marker = folder/'Response_Complete.json'
    if not marker.exists():
        return None
    receipt = json.loads(marker.read_text())
    identity = json.loads((folder/'Request_Identity.json').read_text())
    if (identity['request_id'] != request_id or identity['wire_sha256'] != wire_sha or
        receipt['request_id'] != request_id or receipt['wire_sha256'] != wire_sha or
        receipt['identity_sha256'] != fingerprint(identity) or not receipt['body_complete']):
        raise ValueError('response/request identity conflict')
    raw = (folder/'response.complete.bin').read_bytes()
    if hashlib.sha256(raw).hexdigest() != receipt['body_sha256'] or len(raw) != receipt['body_bytes']:
        raise ValueError('complete response bytes changed')
    return receipt, raw


def _child(pipe, identity, wire, key, policy, limits, folder, deadline, factory):
    connection = None
    def exchange(kind, **payload):
        pipe.send((kind, payload))
        if pipe.recv() != 'ACK':
            raise PermissionError('parent did not grant transport transition')
    try:
        for attempt in range(1, policy['max_connect_attempts']+1):
            if attempt > 1:
                delay = policy['backoff_seconds'][attempt-2]
                pipe.send(('CONNECT_WAIT', dict(seconds=delay, next_attempt=attempt)))
                time.sleep(delay)
            if time.monotonic() >= deadline:
                raise TimeoutError('total deadline before connect')
            exchange('CONNECT_ATTEMPT', attempt=attempt)
            try:
                connection = factory(policy, min(policy['connect_timeout_seconds'],
                                                  max(.001, deadline-time.monotonic())))
                connection.connect()
                break
            except Exception as exc:
                pipe.send(('CONNECT_FAILED', dict(attempt=attempt, error_type=type(exc).__name__)))
                if connection is not None:
                    connection.close(); connection = None
                if not _retryable(exc) or attempt == policy['max_connect_attempts']:
                    raise
        exchange('SEND_PERMISSION')
        connection.sock.settimeout(min(policy['response_timeout_seconds'], max(.001, deadline-time.monotonic())))
        # Exactly one POST. The original connection has auto_open=0.
        connection.request('POST', '/chat/completions', body=wire,
                           headers={'Content-Type':'application/json', 'Authorization':'Bearer '+key})
        pipe.send(('WAITING_HEADERS', {}))
        response = connection.getresponse()
        pipe.send(('READING_BODY', dict(http_status=response.status)))
        partial = Path(folder)/'response.partial.bin'
        n = 0; digest = hashlib.sha256()
        with partial.open('xb') as f:
            while True:
                if time.monotonic() >= deadline:
                    raise TimeoutError('total deadline while reading body')
                block = response.read1(min(65536, limits['max_response_bytes']+1-n))
                if not block:
                    # read1 can return EOF before Content-Length has been fulfilled.
                    if response.length not in (None, 0):
                        raise EOFError('truncated Content-Length body')
                    break
                n += len(block)
                f.write(block); f.flush(); os.fsync(f.fileno()); digest.update(block)
                if n > limits['max_response_bytes']:
                    raise ValueError('response byte limit exceeded')
            f.flush(); os.fsync(f.fileno())
        os.replace(partial, Path(folder)/'response.complete.bin'); fsync_dir(folder)
        receipt = dict(request_id=identity['request_id'], wire_sha256=identity['wire_sha256'],
                       identity_sha256=fingerprint(identity), body_complete=True,
                       body_sha256=digest.hexdigest(), body_bytes=n, http_status=response.status,
                       response_id_header=response.getheader('x-request-id'),
                       monotonic_completed=time.monotonic(), transport_version=VERSION)
        durable_json(Path(folder)/'Response_Complete.json', receipt)
        pipe.send(('BODY_DURABLE', dict(body_bytes=n)))
    except BaseException as exc:
        try: pipe.send(('TRANSPORT_ERROR', dict(error_type=type(exc).__name__)))
        except (OSError, EOFError): pass
    finally:
        if connection is not None:
            connection.close()
        pipe.close()


def post_with_deadline(body, key, *, budget, request_id, policy, folder,
                       emit=lambda *a: None, limits=None, connection_factory=None):
    limits = dict(LIMITS if limits is None else limits)
    policy = validate_policy(policy); folder = Path(folder)
    wire = canonical(body).encode(); wh = fingerprint(body)
    if receipt_at(folder, request_id, wh) is not None:
        raise RuntimeError('durable response must be replayed, never sent')
    state = budget.request_state(request_id)
    if state.get('network_send_started') or state['status'] != 'reserved':
        raise RuntimeError('consumed request cannot enter HTTP executor')
    if not key:
        budget.mark_not_sent(request_id, 'MISSING_API_KEY', retry_allowed=False)
        raise DefinitelyNotSent('API credential unavailable')
    budget.bind_network(request_id, policy, wh)
    identity = dict(version=VERSION, request_id=request_id, wire_sha256=wh,
                    network_policy_sha256=fingerprint(policy), limits=limits)
    durable_json(folder/'Request_Identity.json', identity)
    started = time.monotonic()
    allowance = min(limits['total_seconds'], budget.remaining_seconds)
    deadline = started + max(0, allowance)
    ctx = mp.get_context('spawn'); parent, child = ctx.Pipe()
    process = ctx.Process(target=_child, args=(child, identity, wire, key, policy, limits,
                            str(folder), deadline, connection_factory or _connection))
    process.daemon = True
    stage = 'STARTING_EXECUTOR'; error = None; last_progress = started
    process.start(); child.close()
    durable_json(folder/'Executor_Started.json', dict(pid=process.pid, parent_pid=os.getpid(),
                 request_id=request_id, started_monotonic=started, deadline_monotonic=deadline))
    emit('EXECUTOR_STARTED', dict(request_id=request_id, pid=process.pid, total_seconds=allowance))
    try:
        while process.is_alive():
            now = time.monotonic()
            if now >= deadline:
                error = 'TOTAL_DEADLINE'; break
            if parent.poll(min(.2, deadline-now)):
                try: kind, payload = parent.recv()
                except EOFError: break
                stage = kind
                if kind == 'CONNECT_ATTEMPT':
                    budget.start_connection_attempt(request_id)
                    emit(kind, dict(request_id=request_id, **payload)); parent.send('ACK')
                elif kind == 'SEND_PERMISSION':
                    budget.mark_network_send(request_id)
                    emit('SEND_STARTED', dict(request_id=request_id, wire_sha256=wh))
                    parent.send('ACK')
                else:
                    emit(kind, dict(request_id=request_id, **payload))
                    if kind == 'TRANSPORT_ERROR': error = payload['error_type']
            now = time.monotonic()
            if now-last_progress >= limits['progress_seconds']:
                emit('REQUEST_PROGRESS', dict(request_id=request_id, phase=stage,
                     elapsed_seconds=round(now-started, 3), remaining_total_seconds=round(max(0, deadline-now), 3)))
                last_progress = now
    finally:
        cleanup = time.monotonic()
        # Even a child stuck in socket.close()/finally cannot hold this parent.
        if process.is_alive(): process.terminate()
        process.join(min(1, limits['cleanup_seconds']/2))
        if process.is_alive():
            process.kill(); process.join(max(0, limits['cleanup_seconds']-(time.monotonic()-cleanup)))
        stopped = not process.is_alive()
        exitcode = process.exitcode
        parent.close()
        record = dict(request_id=request_id, pid=process.pid, stopped=stopped,
                      exitcode=exitcode, cleanup_seconds=time.monotonic()-cleanup,
                      elapsed_seconds=time.monotonic()-started, terminal_reason=error or stage)
        durable_json(folder/'Executor_Cleanup.json', record)
        emit('EXECUTOR_CLEANED', record)
        if not stopped: raise RuntimeError('EXECUTOR_CLEANUP_FAILED_GLOBAL_STOP')
        process.close()
    recovered = receipt_at(folder, request_id, wh)
    if recovered is not None:
        return recovered
    state = budget.request_state(request_id)
    if state.get('network_send_started'):
        budget.settle(request_id)
        emit('SEND_UNKNOWN', dict(request_id=request_id, error_type=error or stage,
                                 no_retry=True, executor_stopped=True))
        raise SendUnknown(error or 'response not durably complete')
    budget.mark_not_sent(request_id, error or stage, retry_allowed=False)
    emit('NOT_SENT', dict(request_id=request_id, reason=error or stage, model_http_started=False))
    raise DefinitelyNotSent(error or 'no send permission issued')
