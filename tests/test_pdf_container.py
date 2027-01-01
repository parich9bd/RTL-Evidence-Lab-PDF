import asyncio
import io
import os
import re
import subprocess

import pytest
from reportlab.pdfgen import canvas

from api import pdf_container as launcher
from api.pdf_process import PDFError


@pytest.fixture(autouse=True)
def private_journal(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher, 'JOURNAL_DIR', tmp_path / 'journal')
    # CI builds a fresh architecture-specific candidate; the production pin is unchanged.
    image = os.environ.get('RTL_TEST_PDF_IMAGE_ID')
    if image:
        assert re.fullmatch(r'sha256:[0-9a-f]{64}', image)
        inspected = subprocess.run(['docker', 'image', 'inspect', '--format', '{{.Id}}', image],
                                   check=True, capture_output=True, text=True).stdout.strip()
        assert inspected == image
        monkeypatch.setattr(launcher, 'IMAGE', image)


def pdf():
    out = io.BytesIO()
    doc = canvas.Canvas(out, invariant=1)
    doc.drawString(30, 200, 'Synthetic evidence')
    doc.showPage()
    doc.save()
    return out.getvalue()


def test_arguments_are_fixed():
    args = launcher._arguments('rtl-pdf-test')
    assert args == ['docker', 'run', '-i', '--pull', 'never', '--name', 'rtl-pdf-test',
                    '--network', 'none', '--read-only', '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=16m',
                    '--user', '65532:65532', '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges',
                    '--pids-limit', '32', '--memory', '512m', '--cpus', '1', '--log-driver', 'none', launcher.IMAGE]


def test_synthetic_pdf():
    assert asyncio.run(launcher.run_container_pdf(pdf(), 'count')) == {'page_count': 1}


def test_unavailable(monkeypatch):
    monkeypatch.setenv('PATH', '/nonexistent')
    with pytest.raises(PDFError, match='unavailable'):
        asyncio.run(launcher.run_container_pdf(pdf(), 'count'))


def test_invalid_image(monkeypatch):
    monkeypatch.setattr(launcher, 'IMAGE', 'sha256:' + '0' * 64)
    with pytest.raises(PDFError, match='verification'):
        asyncio.run(launcher.run_container_pdf(pdf(), 'count'))


def test_oversized_response(monkeypatch):
    monkeypatch.setattr(launcher, 'MAX_OUTPUT', 4)
    with pytest.raises(PDFError, match='output exceeds'):
        asyncio.run(launcher.run_container_pdf(pdf(), 'count'))


def test_timeout_removes_container(monkeypatch):
    name = 'rtl-pdf-' + 'a' * 32
    monkeypatch.setattr(launcher.secrets, 'token_hex', lambda _: 'a' * 32)
    monkeypatch.setattr(launcher, 'TIMEOUT', 0.5)
    original = launcher._arguments
    # Keep the real verified image and runtime, but withhold EOF to keep it waiting.
    async def wait_job(data, operation, page, container_name, started, daemon):
        launcher._claim(container_name)
        started.append(True)
        proc = await asyncio.create_subprocess_exec(*original(container_name), stdin=asyncio.subprocess.PIPE,
                                                   stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL, env=daemon[0])
        try:
            await proc.wait()
        finally:
            if proc.returncode is None:
                proc.kill()
            await proc.wait()
    monkeypatch.setattr(launcher, '_job', wait_job)
    with pytest.raises(PDFError, match='timed out'):
        asyncio.run(launcher.run_container_pdf(pdf(), 'count'))
    result = subprocess.run(['docker', 'container', 'inspect', name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    assert result.returncode != 0
