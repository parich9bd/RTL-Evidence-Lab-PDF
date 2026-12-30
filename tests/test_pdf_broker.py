import argparse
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


def test_linux_credentials_validation(monkeypatch):
    class Sock:
        def __init__(self, value):
            self.value = value

        def getsockopt(self, *args):
            if isinstance(self.value, Exception):
                raise self.value
            return self.value

    monkeypatch.setattr(broker.socket, 'SO_PEERCRED', 17, raising=False)
    assert broker.linux_peer_uid(Sock(struct.pack('=iII', 123, 42, 99))) == 42
    for value in (b'', b'bad', struct.pack('=iII', 0, 42, 99),
                  struct.pack('=iII', 123, 0xffffffff, 99), OSError('failed')):
        with pytest.raises(PDFError):
            broker.linux_peer_uid(Sock(value))
    with pytest.raises(PDFError):
        broker.linux_peer_uid(None)


def test_allowlist_configuration(monkeypatch):
    monkeypatch.setattr(broker.sys, 'platform', 'linux')
    monkeypatch.setattr(broker.socket, 'SO_PEERCRED', 17, raising=False)
    assert broker.validate_policy('linux-allowlist', [42, 43]) == {42, 43}
    for mode, uids in [('linux-allowlist', []), ('linux-allowlist', [-1]),
                       ('linux-allowlist', [True]), ('linux-allowlist', [0xffffffff]),
                       ('same-uid', [42]), ('bad', [42])]:
        with pytest.raises(PDFError):
            broker.validate_policy(mode, uids)
    monkeypatch.setattr(broker.sys, 'platform', 'darwin')
    with pytest.raises(PDFError, match='Linux'):
        broker.validate_policy('linux-allowlist', [42])
    for value in ('-1', '+1', ' 1', '1.0', '4294967295', ''):
        with pytest.raises(argparse.ArgumentTypeError):
            broker.numeric_uid(value)
    assert broker.numeric_uid('123') == 123


def test_linux_mode_rejects_before_request(tmp_path, monkeypatch):
    monkeypatch.setattr(broker.sys, 'platform', 'linux')
    monkeypatch.setattr(broker.socket, 'SO_PEERCRED', 17, raising=False)
    for result in (99, PDFError('unavailable')):
        instance = broker.Broker('linux-allowlist', [42])
        class Writer:
            closed = False
            def get_extra_info(self, name):
                return object()
            def close(self):
                self.closed = True
            async def wait_closed(self):
                pass
        writer = Writer()
        def credentials(sock):
            if isinstance(result, Exception):
                raise result
            return result
        monkeypatch.setattr(broker, 'linux_peer_uid', credentials)
        async def forbidden(*args):
            pytest.fail('request was processed')
        monkeypatch.setattr(instance, 'request', forbidden)
        asyncio.run(instance.handle(None, writer))
        assert writer.closed


def test_allowlist_directory_rejects_other_writers(tmp_path):
    tmp_path.chmod(0o711)
    assert broker.private_directory(tmp_path, 'linux-allowlist') == tmp_path
    tmp_path.chmod(0o733)
    with pytest.raises(PDFError):
        broker.private_directory(tmp_path, 'linux-allowlist')


def test_linux_mode_allows_configured_peer(monkeypatch):
    monkeypatch.setattr(broker.sys, 'platform', 'linux')
    monkeypatch.setattr(broker.socket, 'SO_PEERCRED', 17, raising=False)
    monkeypatch.setattr(broker, 'linux_peer_uid', lambda sock: 42)
    instance = broker.Broker('linux-allowlist', [42])
    called = []
    async def request(reader, writer):
        called.append(True)
    monkeypatch.setattr(instance, 'request', request)
    class Writer:
        def get_extra_info(self, name):
            return object()
        def close(self):
            pass
        async def wait_closed(self):
            pass
    asyncio.run(instance.handle(None, Writer()))
    assert called == [True]
