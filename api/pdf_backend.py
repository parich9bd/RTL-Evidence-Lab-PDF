"""Explicit local-demo or experimental broker PDF transport."""
import asyncio
import os
import socket
import sys
from pathlib import Path

from api import pdf_broker_client, pdf_process
from api.pdf_process import PDFError


def configuration():
    mode = os.environ.get('RTL_PDF_MODE', 'local')
    socket_path = os.environ.get('RTL_PDF_BROKER_SOCKET')
    uid = os.environ.get('RTL_PDF_BROKER_UID')
    if mode == 'local' and socket_path is None and uid is None:
        return mode, None, None
    if (mode != 'broker' or not socket_path or not Path(socket_path).is_absolute()
            or '..' in Path(socket_path).parts or '\x00' in socket_path
            or not uid or not uid.isascii() or not uid.isdecimal()
            or len(uid) > 10 or int(uid) >= 0xffffffff):
        raise PDFError('Invalid PDF backend configuration')
    if not ((sys.platform.startswith('linux') and hasattr(socket, 'SO_PEERCRED'))
            or (sys.platform == 'darwin' and (hasattr(socket, 'LOCAL_PEERCRED')
                or hasattr(socket.socket, 'getpeereid')))):
        raise PDFError('Broker peer credentials unsupported')
    return mode, socket_path, int(uid)


async def run_pdf(data, operation, page=0):
    mode, socket_path, uid = configuration()
    if mode == 'local':
        return await pdf_process.run_pdf(data, operation, page)
    try:
        result = await asyncio.wait_for(
            pdf_broker_client.run(socket_path, data, operation, page, expected_uid=uid),
            timeout=pdf_process.TIMEOUT)
        pdf_process._validate(result, operation, data, page)
        return result
    except asyncio.TimeoutError:
        raise PDFError('PDF processing timed out') from None
    except (OSError, ValueError, UnicodeError, RecursionError, asyncio.IncompleteReadError):
        raise PDFError('PDF broker unavailable or invalid response') from None
