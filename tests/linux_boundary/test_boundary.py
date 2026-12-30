"""Run as root inside the disposable Linux container; broker and clients drop privileges."""
import os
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
