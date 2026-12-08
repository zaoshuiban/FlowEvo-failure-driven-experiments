"""Download the pinned public Qwen snapshot; verify against Hugging Face identities."""
import argparse
import concurrent.futures
import hashlib
import json
import os
from pathlib import Path
import time
import urllib.request


def hashes(path):
    sha256 = hashlib.sha256()
    blob = hashlib.sha1(f"blob {path.stat().st_size}\0".encode())
    with path.open('rb') as stream:
        for chunk in iter(lambda: stream.read(8 * 1024**2), b''):
            sha256.update(chunk)
            blob.update(chunk)
    return sha256.hexdigest(), blob.hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('manifest', type=Path)
    p.add_argument('destination', type=Path)
    args = p.parse_args()
    spec = json.loads(args.manifest.read_text())
    root = args.destination
    root.mkdir(parents=True, exist_ok=True)

    def verify(path, entry):
        sha256, blob = hashes(path)
        assert path.stat().st_size == entry['size'], f'SIZE: {path.name}'
        if 'lfs' in entry:
            assert sha256 == entry['lfs']['sha256'], f'LFS_SHA256: {path.name}'
        else:
            assert blob == entry['blobId'], f'GIT_BLOB_SHA1: {path.name}'
        return dict(name=path.name, bytes=path.stat().st_size, sha256=sha256,
                    hf_blob_id=entry['blobId'], verified=True)

    def download(entry):
        name = entry['name']
        assert Path(name).name == name and name not in {'.', '..'}
        final = root / name
        if final.exists():
            return verify(final, entry)
        partial = root / (name + '.part')
        url = ('https://modelscope.cn/models/' + spec['mirror_model_id'] +
               '/resolve/' + spec['modelscope_revision'] + '/' + name)
        for attempt in range(1, 4):
            offset = partial.stat().st_size if partial.exists() else 0
            try:
                if offset == entry['size']:
                    result = verify(partial, entry)
                    partial.rename(final)
                    return dict(result, name=name)
                req = urllib.request.Request(url, headers={'Range': f'bytes={offset}-'} if offset else {})
                with urllib.request.urlopen(req, timeout=45) as response:
                    if offset and response.status == 206:
                        assert response.headers['Content-Range'].startswith(f'bytes {offset}-')
                    elif response.status == 200:
                        offset = 0
                    else:
                        raise ValueError('UNEXPECTED_DOWNLOAD_STATUS')
                    began = last = time.monotonic()
                    transferred = 0
                    with partial.open('ab' if offset else 'wb') as target:
                        while True:
                            chunk = response.read(4 * 1024**2)
                            if not chunk:
                                break
                            target.write(chunk)
                            transferred += len(chunk)
                            if offset + transferred > entry['size']:
                                raise ValueError('OVERSIZED_DOWNLOAD')
                            if time.monotonic() - last >= 15:
                                print(json.dumps(dict(event='DOWNLOAD', file=name,
                                    bytes=offset + transferred, total=entry['size'],
                                    mb_per_second=round(transferred / 1e6 / (time.monotonic()-began), 2))), flush=True)
                                last = time.monotonic()
                        target.flush()
                        os.fsync(target.fileno())
                result = verify(partial, entry)
                partial.rename(final)
                print(json.dumps(dict(event='VERIFIED', file=name, bytes=entry['size'])), flush=True)
                return dict(result, name=name)
            except Exception as exc:
                print(json.dumps(dict(event='DOWNLOAD_ERROR', file=name, attempt=attempt,
                                      error=type(exc).__name__ + ':' + str(exc))), flush=True)
                if attempt == 3 or isinstance(exc, AssertionError):
                    raise
                time.sleep(2)

    # Small configuration files must match the official snapshot before weights.
    entries = spec['files']
    results = [download(x) for x in entries if not x['name'].endswith('.safetensors')]
    with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
        results.extend(pool.map(download, [x for x in entries if x['name'].endswith('.safetensors')]))
    receipt = dict(model_id=spec['model_id'], hf_revision=spec['hf_revision'],
                   modelscope_revision=spec['modelscope_revision'], files=results,
                   total_bytes=sum(x['bytes'] for x in results), all_verified=True)
    with (root / 'Source_Verification.json').open('x') as f:
        json.dump(receipt, f, indent=2)
    print(json.dumps(dict(event='SOURCE_READY', total_bytes=receipt['total_bytes'])), flush=True)


if __name__ == '__main__':
    main()
