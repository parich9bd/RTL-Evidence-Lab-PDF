"""Run as root inside the disposable Linux container; broker and clients drop privileges."""
import os
import json
import threading
import time
from pathlib import Path
import shutil
import socket
import stat
import struct
import subprocess
import sys
import tempfile
import unittest

BROKER, CLIENT, OTHER, SHARED = 21001, 21002, 21003, 21004


def drop(uid, gid, groups=()):
    def run():
        os.setgroups(list(groups))
        os.setgid(gid)
        os.setuid(uid)
    return run


VALIDATE = '''
import asyncio, sys
from api.pdf_broker import serve
try:
    asyncio.run(serve(sys.argv[1], 'linux-allowlist', [21002], journal_directory=sys.argv[2], socket_gid=21004))
except Exception as exc:
    print(type(exc).__name__ + ': ' + str(exc), flush=True)
    sys.exit(1)
'''
SERVER = '''
import asyncio, sys
from pathlib import Path
from api import pdf_broker, pdf_container
async def worker(data, operation, page):
    return {'page_count': 1}
pdf_container.run_container_pdf = worker
async def main():
    task = asyncio.create_task(pdf_broker.serve(sys.argv[1], 'linux-allowlist', [21002], journal_directory=sys.argv[2], socket_gid=21004))
    for _ in range(500):
        if task.done():
            await task
        if (Path(sys.argv[1]) / 'broker.sock').exists():
            print('READY', flush=True)
            break
        await asyncio.sleep(.01)
    await task
asyncio.run(main())
'''
CLIENT_SCRIPT = '''
import asyncio, sys
from api.pdf_broker_client import run
try:
    result = asyncio.run(run(sys.argv[1], b'%PDF-test', 'count'))
    sys.exit(0 if result == {'page_count': 1} else 3)
except Exception:
    sys.exit(2)
'''


FAKE_DOCKER = r'''#!__PYTHON__
import json, os, socket, sys
args = sys.argv[1:]
data = sys.stdin.buffer.read().decode() if args[0] == 'run' else ''
s = socket.socket(socket.AF_UNIX)
s.connect(os.environ['DOCKER_HOST'][len('unix://'):])
s.sendall(json.dumps([args, data]).encode() + b'\n')
if not s.recv(16): sys.exit(1)
if args[0] == 'info': print('mock-daemon')
elif args[:2] == ['image', 'inspect']:
    from api.pdf_container import IMAGE
    print(IMAGE)
elif args[0] == 'run': print(json.dumps({'ok': True, 'result': {'page_count': 1}}))
elif args[:2] == ['container', 'inspect']:
    print('No such container', file=sys.stderr); sys.exit(1)
'''


@unittest.skipUnless(sys.platform == 'linux' and os.geteuid() == 0
                     and os.environ.get('RTL_DISPOSABLE_LINUX_TEST') == '1',
                     'requires the explicitly enabled disposable Linux container')
class BoundaryTest(unittest.TestCase):
    def setUp(self):
        self.base = Path(tempfile.mkdtemp(dir='/boundary'))
        self.base.chmod(0o755)
        self.sockdir = self.base / 'socket'
        self.journal = self.base / 'journal'
        self.sockdir.mkdir(mode=0o750)
        self.journal.mkdir(mode=0o700)
        os.chown(self.sockdir, BROKER, SHARED)
        os.chown(self.journal, BROKER, BROKER)
        # mkdir is affected by umask.
        self.sockdir.chmod(0o750)
        self.journal.chmod(0o700)

    def tearDown(self):
        shutil.rmtree(self.base)

    def command(self, script, uid=BROKER, gid=BROKER, groups=(SHARED,), args=None, **kw):
        return subprocess.run([sys.executable, '-c', script, *(args or [str(self.sockdir), str(self.journal)])],
                              preexec_fn=drop(uid, gid, groups), capture_output=True, text=True, timeout=5, **kw)

    def rejected(self):
        result = self.command(VALIDATE)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('PDFError:', result.stdout)
        self.assertFalse(os.path.lexists(self.sockdir / 'broker.sock'))

    def test_running_boundary_and_real_peers(self):
        secret = self.journal / 'pending.json'
        secret.write_text('private')
        os.chown(secret, BROKER, BROKER)
        secret.chmod(0o600)
        proc = subprocess.Popen([sys.executable, '-c', SERVER, str(self.sockdir), str(self.journal)],
                                preexec_fn=drop(BROKER, BROKER, (SHARED,)), stdout=subprocess.PIPE,
                                stderr=subprocess.PIPE, text=True)
        try:
            # Bound the wait even if startup fails.
            import select
            self.assertTrue(select.select([proc.stdout], [], [], 5)[0], 'broker did not start')
            self.assertEqual(proc.stdout.readline().strip(), 'READY')
            endpoint = self.sockdir / 'broker.sock'
            info = endpoint.stat()
            self.assertTrue(stat.S_ISSOCK(info.st_mode))
            self.assertEqual((info.st_uid, info.st_gid, stat.S_IMODE(info.st_mode)), (BROKER, SHARED, 0o660))
            args = [str(endpoint)]
            self.assertEqual(self.command(CLIENT_SCRIPT, CLIENT, CLIENT, (SHARED,), args).returncode, 0)
            self.assertEqual(self.command(CLIENT_SCRIPT, OTHER, OTHER, (SHARED,), args).returncode, 2)
            access = '''
import os, sys
for flags in (os.O_RDONLY, os.O_WRONLY):
    try: os.open(sys.argv[1], flags)
    except PermissionError: continue
    sys.exit(1)
try: open(sys.argv[2], 'w')
except PermissionError: sys.exit(0)
sys.exit(1)
'''
            self.assertEqual(self.command(access, CLIENT, CLIENT, (SHARED,), [str(secret), str(self.journal / 'new')]).returncode, 0)
        finally:
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
            proc.stderr.close()


    def test_launcher_mock_socket_cancellation_and_recovery(self):
        # The fake CLI speaks only to this fixture socket; no Docker daemon is used.
        private = self.base / 'worker'
        private.mkdir(mode=0o700)
        os.chown(private, BROKER, BROKER)
        cli = private / 'docker'
        cli.write_text(FAKE_DOCKER.replace('__PYTHON__', sys.executable))
        cli.chmod(0o700)
        os.chown(cli, BROKER, BROKER)
        mock_path = self.base / 'mock-docker.sock'
        mock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        mock.bind(str(mock_path))
        os.chown(mock_path, BROKER, BROKER)
        mock_path.chmod(0o600)
        mock.listen()
        mock.settimeout(.1)
        calls = []
        waiting = threading.Event()
        release = threading.Event()
        stop = threading.Event()
        threads = []

        def serve_connection(conn):
            with conn:
                request = b''
                while not request.endswith(b'\n'):
                    chunk = conn.recv(65536)
                    if not chunk:
                        return
                    request += chunk
                args, data = json.loads(request)
                calls.append(args)
                if args[0] == 'run' and 'WAIT' in data:
                    waiting.set()
                    release.wait(5)
                try:
                    conn.sendall(b'ok\n')
                except BrokenPipeError:
                    pass

        def accept():
            while not stop.is_set():
                try:
                    conn, _ = mock.accept()
                except socket.timeout:
                    continue
                thread = threading.Thread(target=serve_connection, args=(conn,))
                threads.append(thread)
                thread.start()

        listener = threading.Thread(target=accept)
        listener.start()
        env = os.environ.copy()
        env.update(PATH=str(private) + os.pathsep + env.get('PATH', ''),
                   DOCKER_HOST='unix://' + str(mock_path), PYTHONPATH=os.getcwd())
        server = SERVER.replace('pdf_container.run_container_pdf = worker', '')
        proc = subprocess.Popen([sys.executable, '-c', server, str(self.sockdir), str(self.journal)],
                                preexec_fn=drop(BROKER, BROKER, (SHARED,)), env=env,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            import select
            self.assertTrue(select.select([proc.stdout], [], [], 5)[0])
            self.assertEqual(proc.stdout.readline().strip(), 'READY')
            endpoint = str(self.sockdir / 'broker.sock')
            access = r"""
import os, socket, sys
for path, flags in ((sys.argv[1], os.O_RDONLY), (sys.argv[1], os.O_WRONLY),
                    (sys.argv[2], os.O_RDONLY), (sys.argv[2], os.O_WRONLY)):
    try: fd = os.open(path, flags)
    except PermissionError: continue
    else: os.close(fd); sys.exit(1)
for path in (sys.argv[3], sys.argv[4]):
    try: open(path, 'w').close()
    except PermissionError: continue
    else: sys.exit(2)
s = socket.socket(socket.AF_UNIX)
try: s.connect(sys.argv[5])
except PermissionError: sys.exit(0)
sys.exit(3)
"""
            # A real pending record also proves the client cannot read or alter it.
            pending = self.journal / 'pending.json'
            pending.write_text('private')
            os.chown(pending, BROKER, BROKER)
            pending.chmod(0o600)
            result = self.command(access, CLIENT, CLIENT, (SHARED,),
                                  [str(pending), str(cli), str(self.journal / 'new'),
                                   str(private / 'new'), str(mock_path)])
            self.assertEqual(result.returncode, 0, result.stderr)
            pending.unlink()
            self.assertEqual(self.command(CLIENT_SCRIPT, CLIENT, CLIENT, (SHARED,), [endpoint]).returncode, 0)
            count = len(calls)
            self.assertEqual(self.command(CLIENT_SCRIPT, OTHER, OTHER, (SHARED,), [endpoint]).returncode, 2)
            self.assertEqual(len(calls), count)
            self.assertTrue(any(args[0] == 'run' for args in calls))
            self.assertFalse(pending.exists())

            disconnect = r"""
import json, socket, struct, sys, time
s = socket.socket(socket.AF_UNIX); s.connect(sys.argv[1])
data = b'%PDF-WAIT'
def frame(x): return struct.pack('!I', len(x)) + x
s.sendall(frame(json.dumps({'operation':'count','page':0,'size':len(data)}).encode()) + frame(data))
time.sleep(.5); s.close()
"""
            client = subprocess.Popen([sys.executable, '-c', disconnect, endpoint],
                                      preexec_fn=drop(CLIENT, CLIENT, (SHARED,)))
            self.assertTrue(waiting.wait(5), 'worker did not start')
            self.assertEqual(client.wait(timeout=5), 0)
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not any(a[0] == 'rm' for a in calls[count:]):
                time.sleep(.02)
            self.assertTrue(any(a[0] == 'rm' for a in calls[count:]), 'cleanup did not run')
            release.set()
            deadline = time.monotonic() + 5
            while time.monotonic() < deadline and not any(a[:2] == ['container', 'inspect'] for a in calls[count:]):
                time.sleep(.02)
            self.assertTrue(any(a[:2] == ['container', 'inspect'] for a in calls[count:]))
            record = json.loads(pending.read_text())
            self.assertEqual(record['state'], 'pending-create')
            before = sum(a[0] == 'run' for a in calls)
            pending_client = '''
import asyncio, sys
from api.pdf_broker_client import run
try: asyncio.run(run(sys.argv[1], b'%PDF-test', 'count'))
except Exception as exc: print(str(exc)); sys.exit(2)
sys.exit(1)
'''
            deadline = time.monotonic() + 5
            while True:
                result = self.command(pending_client, CLIENT, CLIENT, (SHARED,), [endpoint])
                if 'manual recovery required' in result.stdout or time.monotonic() >= deadline:
                    break
                time.sleep(.02)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn(record['job_id'], result.stdout)
            self.assertIn('manual recovery required', result.stdout)
            self.assertEqual(sum(a[0] == 'run' for a in calls), before)
            self.assertEqual(json.loads(pending.read_text()), record)

            # Simulate an operator restart after inspecting the stale endpoint.
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
            proc.stderr.close()
            Path(endpoint).unlink(missing_ok=True)
            proc = subprocess.Popen([sys.executable, '-c', server, str(self.sockdir), str(self.journal)],
                                    preexec_fn=drop(BROKER, BROKER, (SHARED,)), env=env,
                                    stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            self.assertTrue(select.select([proc.stdout], [], [], 5)[0])
            self.assertEqual(proc.stdout.readline().strip(), 'READY')
            result = self.command(pending_client, CLIENT, CLIENT, (SHARED,), [endpoint])
            self.assertIn(record['job_id'], result.stdout)
            self.assertIn('manual recovery required', result.stdout)
            self.assertEqual(json.loads(pending.read_text()), record)
            self.assertEqual(sum(a[0] == 'run' for a in calls), before)
        finally:
            release.set()
            proc.terminate()
            proc.wait(timeout=5)
            proc.stdout.close()
            proc.stderr.close()
            stop.set()
            listener.join(timeout=5)
            mock.close()
            for thread in threads:
                thread.join(timeout=5)

    def test_unsafe_modes_and_ownership(self):
        for path, mode in ((self.base, 0o777), (self.sockdir, 0o770), (self.journal, 0o750)):
            original = stat.S_IMODE(path.stat().st_mode)
            path.chmod(mode)
            self.rejected()
            path.chmod(original)
        os.chown(self.sockdir, OTHER, SHARED)
        self.rejected()
        os.chown(self.sockdir, BROKER, BROKER)
        self.rejected()
        os.chown(self.sockdir, BROKER, SHARED)
        os.chown(self.journal, OTHER, BROKER)
        self.rejected()
        os.chown(self.journal, BROKER, SHARED)
        self.rejected()

    def test_symlink_and_stale_endpoint(self):
        link = self.base / 'link'
        link.symlink_to(self.sockdir, target_is_directory=True)
        result = self.command(VALIDATE, args=[str(link), str(self.journal)])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('PDFError:', result.stdout)
        ancestor = self.base / 'ancestor'
        ancestor.symlink_to(self.base, target_is_directory=True)
        result = self.command(VALIDATE, args=[str(ancestor / 'socket'), str(self.journal)])
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('PDFError:', result.stdout)
        stale = self.sockdir / 'broker.sock'
        sock = socket.socket(socket.AF_UNIX)
        sock.bind(str(stale))
        sock.close()
        self.rejected_stale(stale)

    def rejected_stale(self, stale):
        result = self.command(VALIDATE)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn('Socket path already exists', result.stdout)
        self.assertTrue(stale.exists())

    def test_unexpected_acl(self):
        # Linux POSIX ACL xattr v2: owner, named user, owning group, mask, other.
        acl = struct.pack('<I', 2) + b''.join(struct.pack('<HHI', *entry) for entry in (
            (1, 7, 0xffffffff), (2, 5, OTHER), (4, 5, 0xffffffff),
            (16, 5, 0xffffffff), (32, 5, 0xffffffff)))
        os.setxattr(self.base, 'system.posix_acl_access', acl)
        self.rejected()
        os.removexattr(self.base, 'system.posix_acl_access')
        os.setxattr(self.base, 'system.posix_acl_default', acl)
        self.rejected()
        os.removexattr(self.base, 'system.posix_acl_default')

    def test_acl_validation_unavailable(self):
        script = '''
import asyncio, errno, os, sys
from api import pdf_broker
from api.pdf_process import PDFError
def unavailable(*args): raise OSError(errno.ENOTSUP, 'unsupported')
pdf_broker.os.getxattr = unavailable
try: asyncio.run(pdf_broker.serve(sys.argv[1], 'linux-allowlist', [21002], journal_directory=sys.argv[2], socket_gid=21004))
except PDFError: sys.exit(0)
sys.exit(1)
'''
        self.assertEqual(self.command(script).returncode, 0)
        self.assertFalse(os.path.lexists(self.sockdir / 'broker.sock'))


if __name__ == '__main__':
    unittest.main(verbosity=2)
