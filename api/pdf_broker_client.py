"""Minimal client for the standalone PDF broker."""
import argparse
import asyncio
import json
from pathlib import Path
import sys
import struct

from api.pdf_broker import HEADER_LIMIT, RESPONSE_LIMIT, _decode, linux_peer_uid, peer_uid, read_frame, write_frame
from api.pdf_process import MAX_FILE, PDFError


def broker_peer_uid(sock):
    return linux_peer_uid(sock) if sys.platform.startswith('linux') else peer_uid(sock)


async def run(socket_path, data, operation, page=0, *, expected_uid=None):
    if (not isinstance(data, bytes) or not 1 <= len(data) <= MAX_FILE
            or not data.startswith(b'%PDF-') or operation not in ('count', 'inspect', 'evidence')
            or type(page) is not int or not -(2**63) <= page < 2**63):
        raise PDFError('Invalid PDF request')
    reader, writer = await asyncio.open_unix_connection(str(socket_path))
    try:
        if expected_uid is not None:
            sock = writer.get_extra_info('socket')
            try:
                uid = broker_peer_uid(sock) if sock is not None else None
            except (OSError, ValueError, struct.error, AttributeError) as exc:
                raise PDFError('Broker peer credentials unavailable') from exc
            if uid != expected_uid:
                raise PDFError('Broker peer identity mismatch')
        header = json.dumps({'operation': operation, 'page': page, 'size': len(data)}).encode()
        await write_frame(writer, header, HEADER_LIMIT)
        await write_frame(writer, data, MAX_FILE)
        response = _decode(await read_frame(reader, RESPONSE_LIMIT))
        if not isinstance(response, dict) or type(response.get('ok')) is not bool:
            raise PDFError('Invalid broker response')
        if response['ok'] is False and set(response) == {'ok', 'error'} and isinstance(response['error'], str) and len(response['error']) <= 1000:
            raise PDFError(response['error'])
        if response['ok'] is not True or set(response) != {'ok', 'result'}:
            raise PDFError('Invalid broker response')
        return response['result']
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except (ConnectionError, OSError):
            pass


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('socket', type=Path)
    parser.add_argument('pdf', type=Path)
    parser.add_argument('operation', choices=('count', 'inspect', 'evidence'))
    parser.add_argument('--page', type=int, default=0)
    args = parser.parse_args()
    try:
        with args.pdf.open('rb') as file:
            data = file.read(MAX_FILE + 1)
        print(json.dumps(asyncio.run(run(args.socket, data, args.operation, args.page)), ensure_ascii=False))
    except (OSError, PDFError, ValueError, asyncio.IncompleteReadError) as exc:
        print(f'Broker request failed: {exc}', file=sys.stderr)
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main())
