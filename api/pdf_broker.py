"""Standalone local broker for the experimental PDF launcher."""
import argparse
import asyncio
import errno
import json
import os
from pathlib import Path
import socket
import stat
import struct
import sys

from api import pdf_container
from api.pdf_process import MAX_FILE, MAX_OUTPUT, PDFError

HEADER_LIMIT = 1024
RESPONSE_LIMIT = MAX_OUTPUT + 1024
DEADLINE = 30


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError('Duplicate field')
        result[key] = value
    return result


def _decode(data):
    return json.loads(data, object_pairs_hook=_object,
                      parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))


def peer_uid(sock):
    if hasattr(socket, 'SO_PEERCRED'):
        return struct.unpack('3i', sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12))[1]
    if sys.platform == 'darwin' and hasattr(socket, 'LOCAL_PEERCRED'):
        credentials = sock.getsockopt(0, socket.LOCAL_PEERCRED, 12)
        version, uid = struct.unpack_from('=II', credentials)
        if version != 0:
            raise PDFError('Unsupported peer credentials')
        return uid
    if hasattr(sock, 'getpeereid'):
        return sock.getpeereid()[0]
    # asyncio's TransportSocket does not expose getpeereid on all platforms.
    if hasattr(socket.socket, 'getpeereid'):
        duplicate = socket.fromfd(sock.fileno(), socket.AF_UNIX, socket.SOCK_STREAM)
        try:
            return duplicate.getpeereid()[0]
        finally:
            duplicate.close()
    raise PDFError('Peer credentials unavailable')


def linux_peer_uid(sock):
    if sock is None:
        raise PDFError('Peer credentials unavailable')
    try:
        credentials = sock.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
        if len(credentials) != 12:
            raise PDFError('Invalid peer credentials')
        pid, uid, _ = struct.unpack('=iII', credentials)
        if pid <= 0 or uid == 0xffffffff:
            raise PDFError('Invalid peer credentials')
        return uid
    except (AttributeError, OSError, struct.error) as exc:
        raise PDFError('Peer credentials unavailable') from exc


def validate_policy(mode, uids):
    if mode == 'same-uid':
        if uids:
            raise PDFError('UID allowlist requires linux-allowlist mode')
        return frozenset()
    if mode != 'linux-allowlist':
        raise PDFError('Invalid peer credential mode')
    if sys.platform != 'linux' or not hasattr(socket, 'SO_PEERCRED'):
        raise PDFError('Linux SO_PEERCRED required')
    if not uids or any(type(uid) is not int or not 0 <= uid < 0xffffffff for uid in uids):
        raise PDFError('Invalid UID allowlist')
    return frozenset(uids)


def numeric_uid(value):
    if not value.isascii() or not value.isdecimal():
        raise argparse.ArgumentTypeError('UID must be an unsigned decimal integer')
    uid = int(value)
    if uid >= 0xffffffff:
        raise argparse.ArgumentTypeError('UID out of range')
    return uid


def private_directory(path, mode='same-uid'):
    path = Path(path)
    info = path.lstat()
    if (not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid()
            or info.st_mode & (0o077 if mode == 'same-uid' else 0o022)):
        raise PDFError('Socket directory must be owned and protected from other writers')
    return path


def linux_boundary_directory(path, *, owner, group=None, mode=None):
    """Validate every component using directory descriptors, without following links."""
    path = Path(path)
    if not path.is_absolute() or '..' in path.parts:
        raise PDFError('Boundary paths must be absolute and contain no ..')
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW | os.O_CLOEXEC
    fd = None
    try:
        fd = os.open('/', flags)
        parts = path.parts[1:]
        for index in range(len(parts) + 1):
            info = os.fstat(fd)
            final = index == len(parts)
            if info.st_uid not in (0, owner) or info.st_mode & 0o022:
                raise PDFError('Unsafe boundary directory owner or permissions')
            if final and (info.st_uid != owner or info.st_gid != group
                          or stat.S_IMODE(info.st_mode) != mode):
                raise PDFError('Invalid boundary directory owner, group or mode')
            for name in ('system.posix_acl_access', 'system.posix_acl_default'):
                try:
                    os.getxattr(fd, name)
                except OSError as exc:
                    if exc.errno != errno.ENODATA:
                        raise PDFError('Cannot validate directory ACLs') from exc
                else:
                    raise PDFError('Unexpected directory ACL')
            if not final:
                next_fd = os.open(parts[index], flags, dir_fd=fd)
                os.close(fd)
                fd = next_fd
    except (OSError, AttributeError) as exc:
        raise PDFError('Cannot validate boundary directory') from exc
    finally:
        if fd is not None:
            os.close(fd)
    return path


def validate_linux_boundary(socket_dir, journal_dir, socket_gid, mode, uids):
    if (sys.platform != 'linux' or mode != 'linux-allowlist' or os.geteuid() == 0
            or os.getegid() == 0 or type(socket_gid) is not int or socket_gid <= 0
            or socket_gid not in (os.getegid(), *os.getgroups())
            or not uids or any(uid == 0 or uid == os.geteuid() for uid in uids)):
        raise PDFError('Invalid Linux filesystem boundary identity configuration')
    socket_dir = linux_boundary_directory(socket_dir, owner=os.geteuid(), group=socket_gid, mode=0o750)
    journal_dir = linux_boundary_directory(journal_dir, owner=os.geteuid(), group=os.getegid(), mode=0o700)
    if socket_dir == journal_dir or socket_dir in journal_dir.parents or journal_dir in socket_dir.parents:
        raise PDFError('Socket and journal directories must be separate')
    return socket_dir, journal_dir


async def read_frame(reader, limit):
    length = struct.unpack('!I', await reader.readexactly(4))[0]
    if not 0 < length <= limit:
        raise ValueError('Invalid frame length')
    return await reader.readexactly(length)


async def write_frame(writer, data, limit):
    if not 0 < len(data) <= limit:
        raise ValueError('Invalid frame length')
    writer.write(struct.pack('!I', len(data)) + data)
    await writer.drain()


class Broker:
    def __init__(self, mode='same-uid', uids=()):
        self.uids = validate_policy(mode, uids)
        self.mode = mode
        self.busy = False
        self.tasks = set()

    async def handle(self, reader, writer):
        task = asyncio.current_task()
        self.tasks.add(task)
        acquired = False
        try:
            sock = writer.get_extra_info('socket')
            if self.mode == 'same-uid':
                if peer_uid(sock) != os.geteuid():
                    return
            elif linux_peer_uid(sock) not in self.uids:
                return
            if self.busy:
                await asyncio.wait_for(self.respond(writer, {'ok': False, 'error': 'Broker busy'}), 2)
                return
            self.busy = acquired = True
            await asyncio.wait_for(self.request(reader, writer), DEADLINE)
        except (ValueError, UnicodeError, RecursionError, asyncio.IncompleteReadError,
                asyncio.TimeoutError, ConnectionError, OSError, PDFError):
            pass
        finally:
            if acquired:
                self.busy = False
            writer.close()
            try:
                await writer.wait_closed()
            except (ConnectionError, OSError):
                pass
            self.tasks.discard(task)

    async def respond(self, writer, value):
        data = json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(',', ':')).encode()
        await write_frame(writer, data, RESPONSE_LIMIT)

    async def request(self, reader, writer):
        request = _decode(await read_frame(reader, HEADER_LIMIT))
        if (not isinstance(request, dict) or set(request) != {'operation', 'page', 'size'}
                or request['operation'] not in ('count', 'inspect', 'evidence')
                or type(request['page']) is not int or not -(2**63) <= request['page'] < 2**63
                or type(request['size']) is not int or not 1 <= request['size'] <= MAX_FILE):
            raise ValueError('Invalid request')
        data = await read_frame(reader, MAX_FILE)
        if len(data) != request['size'] or not data.startswith(b'%PDF-'):
            raise ValueError('Invalid PDF')
        job = asyncio.create_task(pdf_container.run_container_pdf(data, request['operation'], request['page']))
        disconnect = asyncio.create_task(reader.read(1))
        try:
            done, _ = await asyncio.wait((job, disconnect), return_when=asyncio.FIRST_COMPLETED)
            if disconnect in done:
                return
            try:
                result = await job
                response = {'ok': True, 'result': result}
            except PDFError as exc:
                response = {'ok': False, 'error': str(exc)[:1000]}
            await self.respond(writer, response)
        finally:
            for pending in (job, disconnect):
                if not pending.done():
                    pending.cancel()
            await asyncio.gather(job, disconnect, return_exceptions=True)


async def serve(directory, mode='same-uid', uids=(), *, journal_directory=None, socket_gid=None):
    broker = Broker(mode, uids)
    boundary = journal_directory is not None or socket_gid is not None
    if boundary:
        if journal_directory is None or socket_gid is None:
            raise PDFError('Both journal directory and socket group are required')
        directory, journal = validate_linux_boundary(directory, journal_directory, socket_gid, mode, broker.uids)
        pdf_container.JOURNAL_DIR = journal
    else:
        directory = private_directory(directory, mode)
    path = directory / 'broker.sock'
    # Never unlink a pre-existing endpoint, even if it appears stale.
    if os.path.lexists(path):
        raise PDFError('Socket path already exists')
    # Do not expose a newly bound socket before its final group and mode are set.
    old_umask = os.umask(0o077)
    try:
        server = await asyncio.start_unix_server(broker.handle, path=str(path))
    finally:
        os.umask(old_umask)
    identity = path.lstat()
    try:
        if boundary:
            os.chown(path, -1, socket_gid)
        os.chmod(path, 0o660 if boundary else (0o600 if mode == 'same-uid' else 0o666))
        async with server:
            await server.serve_forever()
    finally:
        server.close()
        await server.wait_closed()
        for task in tuple(broker.tasks):
            task.cancel()
        await asyncio.gather(*tuple(broker.tasks), return_exceptions=True)
        try:
            current = path.lstat()
            if (current.st_dev, current.st_ino) == (identity.st_dev, identity.st_ino):
                path.unlink()
        except FileNotFoundError:
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('socket_directory', type=Path)
    parser.add_argument('--peer-mode', choices=('same-uid', 'linux-allowlist'), default='same-uid')
    parser.add_argument('--allow-uid', type=numeric_uid, action='append', default=[])
    parser.add_argument('--journal-directory', type=Path)
    parser.add_argument('--socket-gid', type=numeric_uid)
    args = parser.parse_args()
    try:
        asyncio.run(serve(args.socket_directory, args.peer_mode, args.allow_uid,
                          journal_directory=args.journal_directory, socket_gid=args.socket_gid))
    except KeyboardInterrupt:
        return 0
    except (OSError, PDFError) as exc:
        print(f'Broker failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
