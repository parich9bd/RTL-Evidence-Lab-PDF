import asyncio
import json
import io
import os
from pathlib import Path
import struct
import tempfile

import pytest

from api import pdf_broker as broker, pdf_broker_client as client, pdf_container
from api.pdf_process import PDFError

PDF = b'%PDF-synthetic'


def exercise(tmp_path, scenario):
    async def run():
        server_task = asyncio.create_task(broker.serve(tmp_path))
        path = tmp_path / 'broker.sock'
        try:
            for _ in range(100):
                if path.exists():
                    break
                await asyncio.sleep(.01)
            await scenario(path)
        finally:
            server_task.cancel()
            await asyncio.gather(server_task, return_exceptions=True)
    with tempfile.TemporaryDirectory(prefix="pdf-broker-", dir="/tmp") as directory:
        tmp_path = Path(directory)
        asyncio.run(run())


def test_valid_and_busy_and_disconnect(tmp_path, monkeypatch):
    async def scenario(path):
        started = asyncio.Event()
        cancelled = asyncio.Event()
        async def job(data, operation, page):
            if operation == 'inspect':
                started.set()
                try:
                    await asyncio.Event().wait()
                finally:
                    cancelled.set()
            return {'page_count': 1}
        monkeypatch.setattr(pdf_container, 'run_container_pdf', job)
        assert await client.run(path, PDF, 'count') == {'page_count': 1}
        first = asyncio.create_task(client.run(path, PDF, 'inspect'))
        await started.wait()
        with pytest.raises(PDFError, match='busy'):
            await client.run(path, PDF, 'count')
        first.cancel()
        await asyncio.gather(first, return_exceptions=True)
        await asyncio.wait_for(cancelled.wait(), 2)
        await asyncio.sleep(.05)
        assert await client.run(path, PDF, 'count') == {'page_count': 1}
    exercise(tmp_path, scenario)


@pytest.mark.parametrize('payload', [struct.pack('!I', 0), struct.pack('!I', broker.HEADER_LIMIT + 1),
    struct.pack('!I', 2) + b'{}', struct.pack('!I', 1) + b'{',
    struct.pack('!I', 72) + b'{"operation":"count","operation":"count","page":0,"size":5,"extra":true}'])
def test_bad_frames(tmp_path, payload):
    async def scenario(path):
        reader, writer = await asyncio.open_unix_connection(str(path))
        writer.write(payload)
        await writer.drain()
        writer.write_eof()
        assert await asyncio.wait_for(reader.read(), 2) == b''
        writer.close()
        await writer.wait_closed()
    exercise(tmp_path, scenario)


def test_reject_unauthorised_peer(tmp_path, monkeypatch):
    monkeypatch.setattr(broker, 'peer_uid', lambda sock: os.geteuid() + 1)
    async def scenario(path):
        reader, writer = await asyncio.open_unix_connection(str(path))
        assert await reader.read() == b''
        writer.close()
        await writer.wait_closed()
    exercise(tmp_path, scenario)


def test_fail_closed_and_deadline(tmp_path, monkeypatch):
    async def scenario(path):
        async def fail(*args):
            raise PDFError('manual recovery required')
        monkeypatch.setattr(pdf_container, 'run_container_pdf', fail)
        with pytest.raises(PDFError, match='manual recovery'):
            await client.run(path, PDF, 'count')
        cancelled = asyncio.Event()
        async def slow(*args):
            try:
                await asyncio.Event().wait()
            finally:
                cancelled.set()
        monkeypatch.setattr(pdf_container, 'run_container_pdf', slow)
        monkeypatch.setattr(broker, 'DEADLINE', .05)
        with pytest.raises(asyncio.IncompleteReadError):
            await client.run(path, PDF, 'count')
        assert cancelled.is_set()
    exercise(tmp_path, scenario)


def test_private_directory(tmp_path):
    tmp_path.chmod(0o755)
    with pytest.raises(PDFError):
        broker.private_directory(tmp_path)


@pytest.mark.skipif(os.environ.get('RTL_TEST_PDF_IMAGE') != '1', reason='requires pinned Docker worker')
@pytest.mark.parametrize('fixture', ['english', 'fixtures/phase02/pdf/harbour-1.pdf'])
@pytest.mark.parametrize('operation,page', [('count', 0), ('inspect', 0), ('evidence', 1)])
def test_real_worker(tmp_path, monkeypatch, fixture, operation, page):
    monkeypatch.setattr(pdf_container, 'JOURNAL_DIR', tmp_path / 'journal')
    from api.pdf_process import run_pdf
    from reportlab.pdfgen import canvas
    if fixture == 'english':
        output = io.BytesIO()
        document = canvas.Canvas(output, pagesize=(300, 300), invariant=1)
        document.drawString(30, 200, 'Synthetic evidence')
        document.showPage()
        document.save()
        data = output.getvalue()
    else:
        data = Path(fixture).read_bytes()
    async def scenario(path):
        result = await client.run(path, data, operation, page)
        assert result == await run_pdf(data, operation, page)
    exercise(tmp_path, scenario)
