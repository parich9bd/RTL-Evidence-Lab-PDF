"""Standalone, same-UID local broker for the experimental PDF launcher."""
import argparse
import asyncio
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


def private_directory(path):
    path = Path(path)
    info = path.lstat()
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
        raise PDFError('Socket directory must be owned and private')
    return path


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
    def __init__(self):
        self.busy = False
        self.tasks = set()

    async def handle(self, reader, writer):
        task = asyncio.current_task()
        self.tasks.add(task)
        acquired = False
        try:
            if peer_uid(writer.get_extra_info('socket')) != os.geteuid():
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


async def serve(directory):
    path = private_directory(directory) / 'broker.sock'
    broker = Broker()
    # Never unlink a pre-existing endpoint, even if it appears stale.
    if os.path.lexists(path):
        raise PDFError('Socket path already exists')
    server = await asyncio.start_unix_server(broker.handle, path=str(path))
    os.chmod(path, 0o600)
    identity = path.lstat()
    try:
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
    args = parser.parse_args()
    try:
        asyncio.run(serve(args.socket_directory))
    except KeyboardInterrupt:
        return 0
    except (OSError, PDFError) as exc:
        print(f'Broker failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
