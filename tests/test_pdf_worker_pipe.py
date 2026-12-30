import io
import json
import subprocess
import sys

from reportlab.pdfgen import canvas

from api.pdf_process import WORKER


def invoke(payload):
    result = subprocess.run(
        [sys.executable, '-I', str(WORKER), '--pipe'], input=payload,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20, check=True,
    )
    return json.loads(result.stdout)


def test_pipe_synthetic_pdf_operations():
    output = io.BytesIO()
    pdf = canvas.Canvas(output, pagesize=(300, 300))
    pdf.drawString(30, 200, 'Synthetic evidence')
    pdf.showPage()
    pdf.save()
    for operation in ('count', 'inspect', 'evidence'):
        payload = json.dumps({'operation': operation, 'page': 1}).encode() + b'\n' + output.getvalue()
        response = invoke(payload)
        assert response['ok'] is True
        if operation == 'count':
            assert response['result'] == {'page_count': 1}
        elif operation == 'inspect':
            assert response['result']['pages'][0]['source'] == 'digital'
        else:
            assert response['result']['glyphs']


def test_pipe_rejects_invalid_headers_and_pdf():
    for payload in (b'{}', b'x' * 4097 + b'\n', b'{}\n%PDF-invalid',
                    b'{"operation":"count","page":0}\n%PDF-' + b'x' * (10 * 1024 * 1024)):
        assert invoke(payload)['ok'] is False
