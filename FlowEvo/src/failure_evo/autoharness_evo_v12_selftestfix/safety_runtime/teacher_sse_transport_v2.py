"""SSE with independent raw-wire and decoded-text limits, opt-in for new runs.

Frozen v1 and its interrupted records remain unchanged. Parsing and the parent
deadline/budget/process boundary are reused. Only byte accounting changes:
32 MiB raw SSE; 4 MiB of UTF-8 content + reasoning_content combined.
"""
import hashlib
import json
import math
import os
import time
import types
from pathlib import Path
from . import deadline_transport as base
from . import teacher_sse_transport as v1

VERSION = 'teacher-sse-dual-byte-limits-v2'
MIB = 1024 * 1024
LIMITS = dict(total_seconds=600, cleanup_seconds=10, progress_seconds=15,
              raw_sse_bytes_limit=32 * MIB, decoded_text_bytes_limit=4 * MIB)
StreamError = v1.StreamError


def validated_limits(overrides=None):
    supplied = {} if overrides is None else dict(overrides)
    if 'max_response_bytes' in supplied:
        raise ValueError('AMBIGUOUS_LEGACY_LIMIT: use raw_sse_bytes_limit and decoded_text_bytes_limit')
    if set(supplied) - set(LIMITS):
        raise ValueError('UNKNOWN_SSE_LIMIT_KEY')
    limits = {**LIMITS, **supplied}
    for key, maximum in [('raw_sse_bytes_limit', 64 * MIB), ('decoded_text_bytes_limit', 4 * MIB)]:
        if type(limits[key]) is not int or not 0 < limits[key] <= maximum:
            raise ValueError('INVALID_LIMIT:' + key)
    for key in ('total_seconds', 'cleanup_seconds', 'progress_seconds'):
        value = limits[key]
        if type(value) not in (int, float) or not math.isfinite(value) or not 0 < value <= LIMITS[key]:
            raise ValueError('INVALID_LIMIT:' + key)
    return limits


class StreamLimitError(StreamError):
    def __init__(self, code, limit, observed):
        super().__init__(code)
        self.code = code
        self.limit = limit
        self.observed = observed


class _TextParts(list):
    """The v1 parser only adds generated text via append, after type checks."""
    def __init__(self, owner, field):
        super().__init__()
        self.owner, self.field = owner, field

    def append(self, value):
        size = len(value.encode('utf-8'))
        attempted = self.owner.decoded_text_bytes + size
        if attempted > self.owner.decoded_text_bytes_limit:
            raise StreamLimitError('DECODED_TEXT_BYTE_LIMIT', self.owner.decoded_text_bytes_limit, attempted)
        super().append(value)
        self.owner.decoded_text_bytes = attempted
        self.owner.field_bytes[self.field] += size


class Collector(v1.Collector):
    def __init__(self, *, raw_sse_bytes_limit=32 * MIB, decoded_text_bytes_limit=4 * MIB):
        limits = validated_limits(dict(raw_sse_bytes_limit=raw_sse_bytes_limit,
                                       decoded_text_bytes_limit=decoded_text_bytes_limit))
        super().__init__()
        self.raw_sse_bytes_limit = limits['raw_sse_bytes_limit']
        self.decoded_text_bytes_limit = limits['decoded_text_bytes_limit']
        self.raw_sse_bytes = 0
        self.decoded_text_bytes = 0
        self.field_bytes = dict(content=0, reasoning_content=0)
        self.content = _TextParts(self, 'content')
        self.reasoning = _TextParts(self, 'reasoning_content')

    def feed(self, block):
        self.raw_sse_bytes += len(block)
        if self.raw_sse_bytes > self.raw_sse_bytes_limit:
            raise StreamLimitError('RAW_SSE_BYTE_LIMIT', self.raw_sse_bytes_limit, self.raw_sse_bytes)
        super().feed(block)


def receipt_at(folder, request_id, wire_sha):
    recovered = base.receipt_at(folder, request_id, wire_sha)
    if recovered is None:
        return None
    receipt, aggregate = recovered
    folder = Path(folder)
    identity = json.loads((folder / 'Request_Identity.json').read_text())
    if identity['version'] != VERSION or receipt['transport_version'] != VERSION:
        raise ValueError('SSE_TRANSPORT_VERSION_CONFLICT')
    limits = validated_limits(identity['limits'])
    stream = folder / 'response.sse.complete.bin'
    if stream.stat().st_size > limits['raw_sse_bytes_limit']:
        raise ValueError('REPLAY_RAW_LIMIT_CONFLICT')
    collector = Collector(raw_sse_bytes_limit=limits['raw_sse_bytes_limit'],
                          decoded_text_bytes_limit=limits['decoded_text_bytes_limit'])
    sha = hashlib.sha256()
    # Bounded chunks avoid repeatedly slicing a 12-32MiB buffer for each line.
    with stream.open('rb') as f:
        while True:
            block = f.read(65536)
            if not block:
                break
            sha.update(block)
            collector.feed(block)
    if (sha.hexdigest() != receipt['sse_sha256'] or collector.raw_sse_bytes != receipt['sse_bytes'] or
            collector.decoded_text_bytes != receipt['decoded_text_bytes'] or
            collector.field_bytes != receipt['decoded_field_bytes']):
        raise ValueError('SSE_ARCHIVE_IDENTITY_CONFLICT')
    if json.loads(aggregate) != collector.result():
        raise ValueError('SSE_AGGREGATE_CONFLICT')
    return receipt, aggregate


def _child(pipe, identity, wire, key, policy, limits, folder, deadline, factory):
    connection = None
    folder = Path(folder)
    collector = Collector(raw_sse_bytes_limit=limits['raw_sse_bytes_limit'],
                          decoded_text_bytes_limit=limits['decoded_text_bytes_limit'])

    def exchange(kind, **payload):
        pipe.send((kind, payload))
        if pipe.recv() != 'ACK':
            raise PermissionError('parent permission missing')

    try:
        # Same connection-only retry and one-POST policy as frozen v1.
        for attempt in range(1, policy['max_connect_attempts'] + 1):
            if attempt > 1:
                delay = policy['backoff_seconds'][attempt - 2]
                pipe.send(('CONNECT_WAIT', dict(seconds=delay, next_attempt=attempt)))
                time.sleep(delay)
            if time.monotonic() >= deadline:
                raise TimeoutError('total deadline before connect')
            exchange('CONNECT_ATTEMPT', attempt=attempt)
            try:
                connection = factory(policy, min(policy['connect_timeout_seconds'], max(.001, deadline - time.monotonic())))
                connection.connect()
                break
            except Exception as exc:
                pipe.send(('CONNECT_FAILED', dict(attempt=attempt, error_type=type(exc).__name__)))
                if connection is not None:
                    connection.close()
                    connection = None
                if not base._retryable(exc) or attempt == policy['max_connect_attempts']:
                    raise
        exchange('SEND_PERMISSION')
        connection.sock.settimeout(min(policy['response_timeout_seconds'], max(.001, deadline - time.monotonic())))
        connection.request('POST', '/chat/completions', body=wire,
                           headers={'Content-Type': 'application/json', 'Accept': 'text/event-stream',
                                    'Authorization': 'Bearer ' + key})
        pipe.send(('WAITING_HEADERS', {}))
        response = connection.getresponse()
        pipe.send(('READING_SSE', dict(http_status=response.status)))
        n = 0
        sha = hashlib.sha256()
        with (folder / 'response.partial.bin').open('xb') as f:
            while not collector.done:
                if time.monotonic() >= deadline:
                    raise TimeoutError('total deadline while reading SSE')
                block = response.read1(min(65536, limits['raw_sse_bytes_limit'] + 1 - n))
                if not block:
                    raise EOFError('SSE ended before DONE')
                # Preserve the exact bytes, including the first byte over a cap.
                f.write(block)
                f.flush()
                os.fsync(f.fileno())
                n += len(block)
                sha.update(block)
                if response.status != 200:
                    raise StreamError('HTTP_STATUS:' + str(response.status))
                if 'text/event-stream' not in (response.getheader('Content-Type') or ''):
                    raise StreamError('SSE_CONTENT_TYPE')
                collector.feed(block)
        result = collector.result()
        os.replace(folder / 'response.partial.bin', folder / 'response.sse.complete.bin')
        base.fsync_dir(folder)
        aggregate = base.canonical(result).encode()
        with (folder / 'response.complete.bin').open('xb') as f:
            f.write(aggregate)
            f.flush()
            os.fsync(f.fileno())
        base.fsync_dir(folder)
        receipt = dict(request_id=identity['request_id'], wire_sha256=identity['wire_sha256'],
                       identity_sha256=base.fingerprint(identity), body_complete=True,
                       body_sha256=hashlib.sha256(aggregate).hexdigest(), body_bytes=len(aggregate),
                       http_status=response.status, response_id_header=response.getheader('x-request-id'),
                       monotonic_completed=time.monotonic(), transport_version=VERSION,
                       sse_sha256=sha.hexdigest(), sse_bytes=n, sse_events=collector.events,
                       decoded_text_bytes=collector.decoded_text_bytes, decoded_field_bytes=collector.field_bytes,
                       raw_sse_bytes_limit=limits['raw_sse_bytes_limit'],
                       decoded_text_bytes_limit=limits['decoded_text_bytes_limit'],
                       done_received=True, usage_received=True, finish_reason=collector.finish,
                       delivery_complete=collector.finish == 'stop',
                       non_stop_policy='Complete transport with usage is settled; non-stop candidate is rejected, not executed.')
        base.durable_json(folder / 'Response_Complete.json', receipt)
        pipe.send(('BODY_DURABLE', dict(body_bytes=n, decoded_text_bytes=collector.decoded_text_bytes)))
    except BaseException as exc:
        detail = dict(type=type(exc).__name__, message=str(exc)[:500], candidate_execution='NOT_EXECUTED',
                      no_resend=True, raw_sse_bytes_observed=collector.raw_sse_bytes,
                      decoded_text_bytes_accepted=collector.decoded_text_bytes,
                      raw_sse_bytes_limit=limits['raw_sse_bytes_limit'],
                      decoded_text_bytes_limit=limits['decoded_text_bytes_limit'])
        if isinstance(exc, StreamLimitError):
            detail.update(error_code=exc.code, limit_bytes=exc.limit, attempted_bytes=exc.observed)
        base.durable_json(folder / 'SSE_Error.json', detail)
        try:
            pipe.send(('TRANSPORT_ERROR', dict(error_type=type(exc).__name__)))
        except (OSError, EOFError):
            pass
    finally:
        if connection is not None:
            connection.close()
        pipe.close()


# Reuse the killable parent, monotonic total deadline, budget ownership and
# cleanup semantics. No global monkeypatch and no SDK/POST retry.
_env = dict(base.post_with_deadline.__globals__)
_env.update(_child=_child, receipt_at=receipt_at, VERSION=VERSION)
_post = types.FunctionType(base.post_with_deadline.__code__, _env, 'teacher_sse_v2_post',
                          base.post_with_deadline.__defaults__)
_post.__kwdefaults__ = base.post_with_deadline.__kwdefaults__


def post_with_deadline(body, key, *, limits=None, **kwargs):
    if body.get('stream') is not True or body.get('stream_options') != {'include_usage': True}:
        raise ValueError('TEACHER_SSE_WIRE_REQUIRED_BEFORE_SEND')
    return _post(body, key, limits=validated_limits(limits), **kwargs)
