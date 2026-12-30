"""Opt-in Docker Desktop isolation probes; evidence, not a security certification."""
import asyncio
import http.server
import io
import json
import os
from pathlib import Path
import subprocess
import threading
import uuid

import pytest

from api import pdf_container as launcher
from api.pdf_process import PDFError, run_pdf
from reportlab.pdfgen import canvas

pytestmark = pytest.mark.skipif(os.environ.get('RTL_TEST_PDF_PROBE') != '1', reason='synthetic Docker probe is opt-in')
PROBE = Path(__file__).parent / 'isolation_probe'


@pytest.fixture(scope='module')
def probe_image():
    base = subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}',
                                    'rtl-pdf-worker:phase113a2'], text=True).strip()
    assert base == launcher.IMAGE
    tag = 'rtl-pdf-isolation-probe:' + uuid.uuid4().hex
    subprocess.run(['docker', 'build', '-t', tag, str(PROBE)], check=True, capture_output=True, timeout=120)
    image = subprocess.check_output(['docker', 'image', 'inspect', '--format', '{{.Id}}', tag], text=True).strip()
    yield image
    subprocess.run(['docker', 'image', 'rm', tag], check=True, capture_output=True, timeout=30)


@pytest.fixture
def endpoint(probe_image):
    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.end_headers()
            self.wfile.write(b'synthetic endpoint')
        def log_message(self, *args):
            pass
    server = http.server.ThreadingHTTPServer(('0.0.0.0', 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    name = 'rtl-pdf-' + uuid.uuid4().hex
    args = launcher._arguments(name)
    args[args.index('none')] = 'bridge'  # Positive control only, never the isolation probe.
    args[-1:] = ['--entrypoint', '/usr/local/bin/python', probe_image, '-c',
                 'import socket,sys; a=socket.gethostbyname("host.docker.internal"); '
                 's=socket.create_connection((a,int(sys.argv[1])),3); '
                 's.sendall(b"GET / HTTP/1.0\\r\\nHost: test\\r\\n\\r\\n"); '
                 'assert b"200" in s.recv(128); print(a)', str(server.server_port)]
    try:
        control = subprocess.run(args, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20, check=True)
        yield control.stdout.strip(), server.server_port
    finally:
        result = subprocess.run(['docker', 'rm', '-f', name], capture_output=True, text=True, timeout=20)
        server.shutdown()
        thread.join()
        server.server_close()
        if result.returncode:
            raise RuntimeError('Could not remove the exact positive-control container')


@pytest.fixture
def probe(monkeypatch, tmp_path, probe_image, endpoint):
    monkeypatch.setattr(launcher, 'IMAGE', probe_image)
    monkeypatch.setattr(launcher, 'JOURNAL_DIR', tmp_path / 'journal')
    monkeypatch.setenv('RTL_SYNTHETIC_MARKER', 'synthetic-only')
    marker = tmp_path / 'synthetic-host-marker'
    marker.write_text('synthetic-only')
    account = tmp_path / 'synthetic-host-passwd'
    account.write_text('rtl-synthetic-account-marker-123:x:123:123::/nonexistent:/bin/false\n')
    config = {'address': endpoint[0], 'port': endpoint[1], 'marker': str(marker), 'account_path': str(account),
              'account_marker': 'rtl-synthetic-account-marker-123'}
    payload = b'%PDF-' + json.dumps(config).encode()
    async def run(page=0):
        return await launcher.run_container_pdf(payload, 'count', page)
    return run


def test_isolation_observations(probe):
    with pytest.raises(PDFError) as failure:
        asyncio.run(probe())
    observation = json.loads(str(failure.value).split('; pending job ')[0])
    print('ISOLATION_OBSERVATION', json.dumps(observation, sort_keys=True))
    assert observation['uid'] == observation['gid'] == 65532
    assert observation['caps'] == '0000000000000000'
    assert observation['seccomp'] == '2' and observation['nnp'] == '1'
    assert observation['memory'] == str(512 * 1024 * 1024)
    assert observation['cpu'] == '100000 100000' and observation['pids'] == '32'
    assert not any(observation[key] for key in ('host_marker', 'host_account_file', 'host_account_marker', 'env_marker', 'docker_sock', 'home_docker'))
    assert observation['root_write'] in ('EROFS', 'EACCES')
    assert observation['tmp_exec'] == 'EACCES' and observation['raw_socket'] == 'EPERM'
    assert observation['scratch_errno'] == 'ENOSPC' and observation['scratch_bytes'] <= 16 * 1024 * 1024
    assert observation['network'] == 'ENETUNREACH'
    assert observation['fork_error'] == 'EAGAIN' and observation['forked'] < 32
    assert (launcher.JOURNAL_DIR / 'pending.json').exists()


def test_probe_timeout_retains_journal(probe):
    with pytest.raises(PDFError, match='timed out.*pending job'):
        asyncio.run(probe(1))
    assert (launcher.JOURNAL_DIR / 'pending.json').exists()


def test_probe_oversized_output_retains_journal(probe):
    with pytest.raises(PDFError, match='output exceeds limit.*pending job'):
        asyncio.run(probe(2))
    assert (launcher.JOURNAL_DIR / 'pending.json').exists()


def test_probe_memory_limit(probe, monkeypatch):
    observed = []
    remove = launcher._remove
    async def inspect_then_remove(name, daemon):
        try:
            code, output, _ = await launcher._docker_output(
                ['container', 'inspect', '--format', '{{.State.OOMKilled}}', name], daemon[0])
            assert code == 0
            observed.append(output.strip())
        finally:
            await remove(name, daemon)
    monkeypatch.setattr(launcher, '_remove', inspect_then_remove)
    with pytest.raises(PDFError, match='worker failed.*pending job'):
        asyncio.run(probe(3))
    assert observed == [b'true']
    assert (launcher.JOURNAL_DIR / 'pending.json').exists()


@pytest.mark.parametrize('fixture', ['english', 'fixtures/phase02/pdf/harbour-1.pdf'])
@pytest.mark.parametrize('operation,page', [('count', 0), ('inspect', 0), ('evidence', 1)])
def test_operator_matches_local_worker(monkeypatch, tmp_path, fixture, operation, page):
    monkeypatch.setattr(launcher, 'JOURNAL_DIR', tmp_path / 'journal')
    if fixture == 'english':
        out = io.BytesIO()
        pdf = canvas.Canvas(out, pagesize=(300, 300), invariant=1)
        pdf.drawString(30, 200, 'Synthetic evidence')
        pdf.showPage()
        pdf.save()
        data = out.getvalue()
    else:
        data = (Path(__file__).resolve().parents[1] / fixture).read_bytes()
    assert asyncio.run(launcher.run_container_pdf(data, operation, page)) == asyncio.run(run_pdf(data, operation, page))
    assert not (launcher.JOURNAL_DIR / 'pending.json').exists()
