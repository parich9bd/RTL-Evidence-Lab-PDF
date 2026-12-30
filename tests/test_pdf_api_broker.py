import asyncio
import io
import json
import os
from pathlib import Path
import struct
import tempfile
import threading

import pytest
from fastapi.testclient import TestClient
from reportlab.pdfgen import canvas

from api import accounts, pdf_backend, pdf_broker, pdf_broker_client, pdf_container, pdf_process
from api.main import app
from api.pdf_process import PDFError


def configure(monkeypatch, path, uid=None):
    monkeypatch.setenv('RTL_PDF_MODE', 'broker')
    monkeypatch.setenv('RTL_PDF_BROKER_SOCKET', str(path))
    monkeypatch.setenv('RTL_PDF_BROKER_UID', str(os.geteuid() if uid is None else uid))


@pytest.mark.parametrize('mode,path,uid', [
    ('invalid', '/tmp/b.sock', '1'), ('broker', '', '1'), ('broker', 'relative', '1'),
    ('broker', '/tmp/../b.sock', '1'), ('broker', '/tmp/b.sock', '-1'),
    ('broker', '/tmp/b.sock', '4294967295'), ('broker', '/tmp/b.sock', ''),
    ('local', '/tmp/b.sock', '1'),
])
def test_invalid_configuration(monkeypatch, mode, path, uid):
    monkeypatch.setenv('RTL_PDF_MODE', mode)
    monkeypatch.setenv('RTL_PDF_BROKER_SOCKET', path)
    monkeypatch.setenv('RTL_PDF_BROKER_UID', uid)
    with pytest.raises(PDFError, match='configuration'):
        pdf_backend.configuration()
    with pytest.raises(RuntimeError, match='configuration'):
        with TestClient(app):
            pass


def test_unsupported_credentials(monkeypatch):
    configure(monkeypatch, '/tmp/b.sock')
    monkeypatch.setattr(pdf_backend.sys, 'platform', 'unsupported')
    with pytest.raises(PDFError, match='unsupported'):
        pdf_backend.configuration()


def test_unavailable_never_falls_back(monkeypatch):
    configure(monkeypatch, '/tmp/nonexistent-rtl-broker.sock')
    async def forbidden(*args):
        pytest.fail('local fallback')
    monkeypatch.setattr(pdf_process, 'run_pdf', forbidden)
    for op in ('count', 'inspect', 'evidence'):
        with pytest.raises(PDFError, match='broker'):
            asyncio.run(pdf_backend.run_pdf(b'%PDF-test', op))


@pytest.mark.parametrize('payload', [
    b'', struct.pack('!I', 0), struct.pack('!I', pdf_broker.RESPONSE_LIMIT + 1),
    struct.pack('!I', 4) + b'bad', struct.pack('!I', 1) + b'{',
    struct.pack('!I', 25) + b'{"ok":true,"ok":true}     ',
    json.dumps({'ok': True, 'result': {'page_count': True}}).encode(),
    json.dumps({'ok': False, 'error': 'x' * 1001}).encode(),
])
def test_invalid_responses(monkeypatch, payload):
    async def scenario(path):
        async def handler(reader, writer):
            await pdf_broker.read_frame(reader, pdf_broker.HEADER_LIMIT)
            await pdf_broker.read_frame(reader, pdf_process.MAX_FILE)
            if payload.startswith(b'{'):
                writer.write(struct.pack('!I', len(payload)) + payload)
            else:
                writer.write(payload)
            await writer.drain()
            writer.close()
            await writer.wait_closed()
        server = await asyncio.start_unix_server(handler, path=str(path))
        async with server:
            configure(monkeypatch, path)
            with pytest.raises(PDFError):
                await pdf_backend.run_pdf(b'%PDF-test', 'count')
    with tempfile.TemporaryDirectory(dir='/tmp') as directory:
        asyncio.run(scenario(Path(directory) / 's'))


def test_peer_rejected_before_data_and_cancellation_timeout(monkeypatch):
    async def scenario(path):
        seen = []
        closed = asyncio.Event()
        async def handler(reader, writer):
            seen.append(await reader.read())
            closed.set()
            writer.close()
            await writer.wait_closed()
        server = await asyncio.start_unix_server(handler, path=str(path))
        async with server:
            configure(monkeypatch, path, os.geteuid() + 1)
            with pytest.raises(PDFError, match='identity'):
                await pdf_backend.run_pdf(b'%PDF-test', 'count')
            await asyncio.wait_for(closed.wait(), 2)
            assert seen == [b'']
            configure(monkeypatch, path)
            closed.clear()
            monkeypatch.setattr(pdf_process, 'TIMEOUT', .1)
            with pytest.raises(PDFError, match='timed out'):
                await pdf_backend.run_pdf(b'%PDF-test', 'count')
            await asyncio.wait_for(closed.wait(), 2)
            closed.clear()
            task = asyncio.create_task(pdf_backend.run_pdf(b'%PDF-test', 'count'))
            await asyncio.sleep(.05)
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task
            await asyncio.wait_for(closed.wait(), 2)
    with tempfile.TemporaryDirectory(dir='/tmp') as directory:
        asyncio.run(scenario(Path(directory) / 's'))


def test_missing_credentials_fail_closed(monkeypatch):
    async def scenario(path):
        received = []
        async def handler(reader, writer):
            received.append(await reader.read())
            writer.close()
        server = await asyncio.start_unix_server(handler, path=str(path))
        async with server:
            configure(monkeypatch, path)
            def failed(sock):
                raise OSError('credentials unavailable')
            monkeypatch.setattr(pdf_broker_client, 'broker_peer_uid', failed)
            with pytest.raises(PDFError, match='credentials'):
                await pdf_backend.run_pdf(b'%PDF-test', 'count')
            await asyncio.sleep(.05)
            assert received == [b'']
    with tempfile.TemporaryDirectory(dir='/tmp') as directory:
        asyncio.run(scenario(Path(directory) / 's'))


def test_api_all_operations_with_synthetic_english_and_persian(monkeypatch, tmp_path):
    output = io.BytesIO()
    doc = canvas.Canvas(output, pagesize=(300, 300), invariant=1)
    doc.drawString(30, 200, 'Synthetic evidence')
    doc.save()
    samples = [output.getvalue(), Path('fixtures/phase02/pdf/harbour-1.pdf').read_bytes()]
    local = pdf_process.run_pdf
    expected = [{op: asyncio.run(local(data, op, page)) for op, page in
                 [('count', 0), ('inspect', 0), ('evidence', 1)]} for data in samples]
    calls = []
    async def worker(data, operation, page):
        calls.append(operation)
        return await local(data, operation, page)
    monkeypatch.setattr(pdf_container, 'run_container_pdf', worker)
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    with tempfile.TemporaryDirectory(dir='/tmp') as directory:
        path = Path(directory) / 'broker.sock'
        loop = asyncio.new_event_loop()
        ready = threading.Event()
        def serve():
            asyncio.set_event_loop(loop)
            async def start():
                task = asyncio.create_task(pdf_broker.serve(directory))
                while not path.exists():
                    if task.done():
                        await task
                    await asyncio.sleep(.01)
                ready.set()
                await task
            try:
                loop.run_until_complete(start())
            except asyncio.CancelledError:
                pass
        thread = threading.Thread(target=serve)
        # Stop via cancellation to allow the broker to clean up its socket.
        async def stop():
            for task in asyncio.all_tasks():
                if task is not asyncio.current_task():
                    task.cancel()
        thread.start()
        try:
            assert ready.wait(5)
            configure(monkeypatch, path)
            with TestClient(app, base_url='http://127.0.0.1:8000') as client:
                origin = {'Origin': 'http://127.0.0.1:3000'}
                assert client.post('/api/account/signup', headers=origin, json={'email': 'test@example.com', 'password': 'correct horse battery staple'}).status_code == 200
                for data, want in zip(samples, expected):
                    response = client.post('/api/inspect', content=data)
                    assert response.status_code == 200 and response.json() == want['inspect']
                    response = client.post('/api/evidence/1', content=data)
                    assert response.status_code == 200 and response.json() == want['evidence']
                    response = client.post('/api/documents', headers={**origin, 'Content-Type': 'application/pdf', 'X-Filename': 'synthetic.pdf'}, content=data)
                    assert response.status_code == 201 and response.json()['page_count'] == want['count']['page_count']
            assert calls == ['inspect', 'evidence', 'count'] * 2
        finally:
            asyncio.run_coroutine_threadsafe(stop(), loop).result(5)
            thread.join(5)
            loop.close()


def test_api_unavailable_broker_fails_all_operations(monkeypatch, tmp_path):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    configure(monkeypatch, '/tmp/nonexistent-rtl-broker.sock')
    async def forbidden(*args):
        pytest.fail('local fallback')
    monkeypatch.setattr(pdf_process, 'run_pdf', forbidden)
    with TestClient(app, base_url='http://127.0.0.1:8000') as client:
        origin = {'Origin': 'http://127.0.0.1:3000'}
        assert client.post('/api/account/signup', headers=origin, json={'email': 'fail@example.com', 'password': 'correct horse battery staple'}).status_code == 200
        assert client.post('/api/inspect', content=b'%PDF-test').status_code == 400
        assert client.post('/api/evidence/1', content=b'%PDF-test').status_code == 400
        response = client.post('/api/documents', headers={**origin, 'Content-Type': 'application/pdf', 'X-Filename': 'synthetic.pdf'}, content=b'%PDF-test')
        assert response.status_code == 400
        assert client.get('/api/documents', headers=origin).json() == {'documents': []}
