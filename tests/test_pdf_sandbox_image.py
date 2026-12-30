"""Opt-in image smoke tests; these do not certify sandbox isolation."""
import asyncio
import io
import json
import os
from pathlib import Path
import subprocess

import pytest
from reportlab.pdfgen import canvas

from api.pdf_process import run_pdf

pytestmark = pytest.mark.skipif(os.environ.get('RTL_TEST_PDF_IMAGE') != '1', reason='Linux image test is opt-in')
ROOT = Path(__file__).resolve().parents[1]


@pytest.mark.parametrize('fixture', ['english', 'fixtures/phase02/pdf/harbour-1.pdf'])
@pytest.mark.parametrize('operation,page', [('count', 0), ('inspect', 0), ('evidence', 1)])
def test_image_matches_local_worker(fixture, operation, page):
    if fixture == 'english':
        buffer = io.BytesIO()
        pdf = canvas.Canvas(buffer, pagesize=(300, 300), invariant=1)
        pdf.drawString(30, 200, 'Synthetic evidence')
        pdf.showPage()
        pdf.save()
        data = buffer.getvalue()
    else:
        data = (ROOT / fixture).read_bytes()
    request = json.dumps({'operation': operation, 'page': page}).encode() + b'\n' + data
    result = subprocess.run([
        'docker', 'run', '--rm', '-i', '--network', 'none', '--read-only',
        '--tmpfs', '/tmp:rw,noexec,nosuid,nodev,size=16m', '--user', '65532:65532',
        '--cap-drop', 'ALL', '--security-opt', 'no-new-privileges', '--pids-limit', '32',
        '--memory', '512m', '--cpus', '1', 'rtl-pdf-worker:phase113a2',
    ], input=request, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30, check=True)
    response = json.loads(result.stdout)
    assert response == {'ok': True, 'result': asyncio.run(run_pdf(data, operation, page))}
