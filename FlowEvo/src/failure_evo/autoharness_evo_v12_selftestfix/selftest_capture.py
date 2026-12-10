"""Trusted host-side bounded Docker attachment; never executed inside the test.

Only this host process emits its control JSON. The child's two pipes are drained
continuously into fixed-size buffers and never forwarded to our stdout.
"""
import json
import os
import selectors
import subprocess
import sys
import time

LIMIT = 65536


def bounded_run(argv, timeout):
    started = time.monotonic()
    process = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    selector = selectors.DefaultSelector()
    buffers = {'stdout': bytearray(), 'stderr': bytearray()}
    totals = {'stdout': 0, 'stderr': 0}
    stderr_tail = bytearray()
    for name, pipe in (('stdout', process.stdout), ('stderr', process.stderr)):
        selector.register(pipe, selectors.EVENT_READ, name)
    timed_out = False
    killed_at = None
    try:
        while selector.get_map():
            now = time.monotonic()
            if now - started >= timeout and killed_at is None:
                timed_out = True
                killed_at = now
                if process.poll() is None:
                    process.kill()
            if killed_at is not None and now - killed_at >= 0.25:
                break
            for key, _ in selector.select(0.025):
                data = os.read(key.fileobj.fileno(), 65536)
                if not data:
                    selector.unregister(key.fileobj)
                    continue
                name = key.data
                totals[name] += len(data)
                buffers[name].extend(data[:max(0, LIMIT - len(buffers[name]))])
                if name == 'stderr':
                    stderr_tail.extend(data)
                    if len(stderr_tail) > LIMIT:
                        del stderr_tail[:-LIMIT]
        if process.poll() is None:
            process.kill()
        returncode = process.wait(timeout=0.5)
    finally:
        selector.close()
        for pipe in (process.stdout, process.stderr):
            pipe.close()
        if process.poll() is None:
            process.kill()
            process.wait(timeout=0.5)
    def decode(value):
        return bytes(value).decode('utf-8', 'replace').encode('utf-8')[:LIMIT].decode('utf-8', 'ignore')
    return {
        'attachment_exit_code': returncode,
        'timed_out': timed_out,
        'stdout': decode(buffers['stdout']),
        'stderr': decode(buffers['stderr']),
        'stderr_tail': decode(stderr_tail),
        'stdout_bytes_observed': totals['stdout'],
        'stderr_bytes_observed': totals['stderr'],
        'stdout_truncated': totals['stdout'] > LIMIT,
        'stderr_truncated': totals['stderr'] > LIMIT,
    }


def main():
    try:
        timeout = float(sys.argv[1])
        argv = json.loads(sys.argv[2])
        if not 0 < timeout <= 30 or not isinstance(argv, list) or not all(isinstance(x, str) for x in argv):
            raise ValueError('CAPTURE_ARGUMENTS')
        result = bounded_run(argv, timeout)
    except BaseException as exc:
        result = {'host_error': type(exc).__name__}
    print(json.dumps(result, ensure_ascii=True, separators=(',', ':')))


if __name__ == '__main__':
    main()
