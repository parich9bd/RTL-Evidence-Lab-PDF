"""Disposable Linux root test: child clients drop to two unprivileged UIDs."""
import asyncio
import os
from pathlib import Path
import sys
import tempfile

import pytest

from api import pdf_broker as broker, pdf_container

pytestmark = pytest.mark.skipif(sys.platform != 'linux' or os.geteuid() != 0,
                                reason='requires a disposable Linux environment running as root')


def test_real_distinct_peer_uids(monkeypatch):
    # These numeric identities need no passwd entries; root is needed only to drop privileges.
    allowed, denied = 65534, 65533
    calls = []
    async def worker(data, operation, page):
        calls.append((data, operation, page))
        return {'page_count': 1}
    monkeypatch.setattr(pdf_container, 'run_container_pdf', worker)
    script = r'''
import json, socket, struct, sys
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.connect(sys.argv[1])
def frame(data): return struct.pack('!I', len(data)) + data
pdf = b'%PDF-synthetic'
try:
    s.sendall(frame(json.dumps({'operation':'count','page':0,'size':len(pdf)}).encode()) + frame(pdf))
    header = s.recv(4)
    if len(header) != 4: sys.exit(2)
    n = struct.unpack('!I', header)[0]
    data = b''
    while len(data) < n:
        chunk = s.recv(n - len(data))
        if not chunk: sys.exit(2)
        data += chunk
    sys.exit(0 if json.loads(data) == {'ok': True, 'result': {'page_count': 1}} else 3)
except (ConnectionResetError, BrokenPipeError):
    sys.exit(2)
'''
    async def run(directory):
        task = asyncio.create_task(broker.serve(directory, 'linux-allowlist', [allowed]))
        path = Path(directory) / 'broker.sock'
        try:
            for _ in range(200):
                if path.exists():
                    break
                if task.done():
                    await task
                await asyncio.sleep(.01)
            assert path.stat().st_mode & 0o777 == 0o666
            async def client(uid):
                def drop():
                    os.setgroups([])
                    os.setgid(uid)
                    os.setuid(uid)
                process = await asyncio.create_subprocess_exec(sys.executable, '-c', script, str(path), preexec_fn=drop)
                return await asyncio.wait_for(process.wait(), 5)
            assert await client(allowed) == 0
            assert await client(denied) == 2
            assert calls == [(b'%PDF-synthetic', 'count', 0)]
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
    with tempfile.TemporaryDirectory(prefix='broker-linux-', dir='/tmp') as directory:
        os.chmod(directory, 0o711)
        asyncio.run(run(directory))
