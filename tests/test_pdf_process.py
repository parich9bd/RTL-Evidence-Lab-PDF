import asyncio
import hashlib
import os
from pathlib import Path
import time

import pytest

from api import pdf_process as process

DATA = b'%PDF-synthetic'


def worker(tmp_path, monkeypatch, code):
    script = tmp_path / 'worker.py'
    script.write_text(code)
    monkeypatch.setattr(process, 'WORKER', script)
    monkeypatch.setattr(process.tempfile, 'tempdir', str(tmp_path))
    return script


def assert_clean(tmp_path):
    assert not list(tmp_path.glob('rtl-pdf-*'))


def test_crash_invalid_response_and_oversized_output(tmp_path, monkeypatch):
    for code in ("raise SystemExit(3)", "print('not json')", "print('x' * (9 * 1024 * 1024))"):
        worker(tmp_path, monkeypatch, code)
        with pytest.raises(process.PDFError):
            asyncio.run(process.run_pdf(DATA, 'count'))
        assert_clean(tmp_path)


def test_timeout_kills_process_group_and_cleans(tmp_path, monkeypatch):
    pidfile = tmp_path / 'child.pid'
    worker(tmp_path, monkeypatch, f'''import subprocess, sys, time\np = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\nopen({str(pidfile)!r}, 'w').write(str(p.pid))\ntime.sleep(30)\n''')
    monkeypatch.setattr(process, 'TIMEOUT', 0.5)
    with pytest.raises(process.PDFError, match='timed out'):
        asyncio.run(process.run_pdf(DATA, 'count'))
    assert_clean(tmp_path)
    pid = int(pidfile.read_text())
    # A killed orphan can briefly remain a zombie until the OS reaps it.
    for _ in range(50):
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            break
        stat = Path(f'/proc/{pid}/stat')
        if stat.exists() and stat.read_text().split()[2] == 'Z':
            break
        time.sleep(0.02)
    else:
        pytest.fail('worker descendant survived')


def test_cancellation_and_concurrency(tmp_path, monkeypatch):
    worker(tmp_path, monkeypatch, "import time; time.sleep(0.5); print('{\"ok\":true,\"result\":{\"page_count\":1}}')")
    async def run():
        start = time.monotonic()
        results = await asyncio.gather(*(process.run_pdf(DATA, 'count') for _ in range(3)))
        assert time.monotonic() - start >= 0.9
        assert results == [{'page_count': 1}] * 3
        task = asyncio.create_task(process.run_pdf(DATA, 'count'))
        await asyncio.sleep(0.15)
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    asyncio.run(run())
    assert_clean(tmp_path)


def test_input_validation():
    with pytest.raises(process.PDFError):
        asyncio.run(process.run_pdf(b'bad', 'count'))
    with pytest.raises(process.PDFError):
        asyncio.run(process.run_pdf(b'%PDF-' + b'x' * process.MAX_FILE, 'count'))


def test_inspect_rejects_non_string_non_null_header():
    result = {'document_id': hashlib.sha256(DATA).hexdigest(), 'pages': [{
        'index': 0, 'width': 100, 'height': 100, 'source': 'digital',
        'cells': [{'id': '1', 'value': '42', 'header': 42, 'status': 'abstain', 'bbox': [0, 0, 1, 1]}],
    }]}
    with pytest.raises(process.PDFError, match='Invalid worker response'):
        process._validate(result, 'inspect', DATA, 0)


def test_synthetic_pdf_all_operations():
    import io
    from reportlab.pdfgen import canvas
    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(300, 300))
    pdf.drawString(30, 200, 'Synthetic evidence')
    pdf.showPage()
    pdf.save()
    data = buffer.getvalue()
    assert asyncio.run(process.run_pdf(data, 'count')) == {'page_count': 1}
    assert asyncio.run(process.run_pdf(data, 'inspect'))['pages'][0]['source'] == 'digital'
    assert asyncio.run(process.run_pdf(data, 'evidence', 1))['glyphs']
    with pytest.raises(process.PDFError):
        asyncio.run(process.run_pdf(b'%PDF-invalid', 'count'))
