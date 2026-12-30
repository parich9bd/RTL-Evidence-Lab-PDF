"""Bounded subprocess transport for local PDF processing (not a sandbox)."""
import asyncio
import hashlib
import json
import math
import os
from pathlib import Path
import signal
import sys
import tempfile
import threading

MAX_FILE = 10 * 1024 * 1024
MAX_OUTPUT = 8 * 1024 * 1024
TIMEOUT = 20
_slots = threading.BoundedSemaphore(2)
WORKER = Path(__file__).with_name('pdf_worker.py').resolve()


class PDFError(Exception):
    pass


def _validate(result, operation, data, page):
    if not isinstance(result, dict):
        raise PDFError('Invalid worker response')
    if operation == 'count':
        if set(result) != {'page_count'} or type(result['page_count']) is not int or not 1 <= result['page_count'] <= 30:
            raise PDFError('Invalid worker response')
        return
    digest = hashlib.sha256(data).hexdigest()
    if result.get('document_id') != digest:
        raise PDFError('Invalid worker response')
    def number(n):
        return type(n) in (int, float) and math.isfinite(n)
    def box(b):
        return isinstance(b, list) and len(b) == 4 and all(number(n) for n in b)
    if operation == 'inspect':
        pages = result.get('pages')
        if set(result) != {'document_id', 'pages'} or not isinstance(pages, list) or not 1 <= len(pages) <= 30:
            raise PDFError('Invalid worker response')
        for i, item in enumerate(pages):
            if (not isinstance(item, dict) or set(item) != {'index', 'width', 'height', 'source', 'cells'}
                or type(item['index']) is not int or item['index'] != i or not number(item['width']) or not number(item['height'])
                or item['width'] <= 0 or item['height'] <= 0 or item['width'] * item['height'] > 2_000_000
                or item['source'] not in ('digital', 'mixed', 'scanned') or not isinstance(item['cells'], list)):
                raise PDFError('Invalid worker response')
            for cell in item['cells']:
                if (not isinstance(cell, dict) or set(cell) != {'id', 'value', 'header', 'status', 'bbox'}
                    or not all(isinstance(cell[k], str) for k in ('id', 'value', 'status'))
                    or (cell['header'] is not None and not isinstance(cell['header'], str)) or not box(cell['bbox'])):
                    raise PDFError('Invalid worker response')
    else:
        if (set(result) != {'document_id', 'page', 'width', 'height', 'page_id', 'coordinate_system', 'glyphs'}
            or type(result['page']) is not int or result['page'] != page or result['page_id'] != f'{digest}:{page}'
            or result['coordinate_system'] != 'points from top-left' or not number(result['width']) or not number(result['height'])
            or result['width'] <= 0 or result['height'] <= 0 or result['width'] * result['height'] > 2_000_000
            or not isinstance(result['glyphs'], list) or len(result['glyphs']) > 10000):
            raise PDFError('Invalid worker response')
        for i, glyph in enumerate(result['glyphs']):
            if (not isinstance(glyph, dict) or set(glyph) != {'id', 'text', 'bbox', 'provenance'}
                or glyph['id'] != f'{digest}:{page}:glyph:{i}' or not isinstance(glyph['text'], str)
                or not box(glyph['bbox']) or glyph['provenance'] != {'engine': 'pdfplumber', 'object_index': i}):
                raise PDFError('Invalid worker response')


async def _run(data, operation, page):
    acquired = False
    proc = None
    try:
        while not _slots.acquire(blocking=False):
            await asyncio.sleep(0.02)
        acquired = True
        with tempfile.TemporaryDirectory(prefix='rtl-pdf-') as directory:
            Path(directory, 'input.pdf').write_bytes(data)
            # Explicit environment: no inherited credentials, proxy settings or Python path.
            env = {'PATH': os.defpath, 'HOME': directory, 'TMPDIR': directory, 'LANG': 'C.UTF-8', 'PYTHONNOUSERSITE': '1'}
            spawning = asyncio.create_task(asyncio.create_subprocess_exec(
                sys.executable, '-I', str(WORKER), cwd=directory, env=env,
                stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.DEVNULL, start_new_session=True))
            try:
                proc = await asyncio.shield(spawning)
            except asyncio.CancelledError:
                proc = await spawning
                raise
            try:
                proc.stdin.write(json.dumps({'operation': operation, 'page': page}).encode())
                await proc.stdin.drain()
                proc.stdin.close()
                output = bytearray()
                while True:
                    chunk = await proc.stdout.read(min(65536, MAX_OUTPUT + 1 - len(output)))
                    if not chunk:
                        break
                    output.extend(chunk)
                    if len(output) > MAX_OUTPUT:
                        raise PDFError('PDF output exceeds limit')
                if await proc.wait() != 0:
                    raise PDFError('PDF worker failed')
                try:
                    response = json.loads(output, parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
                except (ValueError, UnicodeError, RecursionError):
                    raise PDFError('Invalid worker response') from None
                if not isinstance(response, dict) or type(response.get('ok')) is not bool:
                    raise PDFError('Invalid worker response')
                if response['ok'] is False:
                    if set(response) != {'ok', 'error'} or not isinstance(response['error'], str) or len(response['error']) > 1000:
                        raise PDFError('Invalid worker response')
                    raise PDFError(response['error'])
                if set(response) != {'ok', 'result'}:
                    raise PDFError('Invalid worker response')
                _validate(response['result'], operation, data, page)
                return response['result']
            finally:
                # Kill descendants even if the direct child exited or the request was cancelled.
                try:
                    os.killpg(proc.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                while await proc.stdout.read(65536):
                    pass
                await proc.wait()
    except OSError as exc:
        raise PDFError('PDF worker unavailable') from exc
    finally:
        if acquired:
            _slots.release()


async def run_pdf(data, operation, page=0):
    if (not isinstance(data, bytes) or len(data) > MAX_FILE or not data.startswith(b'%PDF-')
        or operation not in ('inspect', 'evidence', 'count') or type(page) is not int):
        raise PDFError('Invalid PDF request')
    try:
        return await asyncio.wait_for(_run(data, operation, page), timeout=TIMEOUT)
    except asyncio.TimeoutError:
        raise PDFError('PDF processing timed out') from None
