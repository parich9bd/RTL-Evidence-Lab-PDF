import asyncio
import json
import subprocess
import sys

import pytest

from api import pdf_container as launcher
from api.pdf_process import PDFError


@pytest.fixture(autouse=True)
def journal(monkeypatch, tmp_path):
    monkeypatch.setattr(launcher, 'JOURNAL_DIR', tmp_path / 'journal')
    async def daemon():
        return ({}, b'daemon')
    monkeypatch.setattr(launcher, '_daemon', daemon)


def test_pending_is_durable_before_create_and_exclusive(monkeypatch):
    async def spawn(*args, **kwargs):
        if args[:3] == ('docker', 'image', 'inspect'):
            class Output:
                async def read(self, size):
                    return launcher.IMAGE.encode()
            class Inspect:
                stdout = Output()
                returncode = 0
                async def wait(self):
                    return 0
            return Inspect()
        record = json.loads((launcher.JOURNAL_DIR / 'pending.json').read_text())
        assert record == {'job_id': args[args.index('--name') + 1], 'state': 'pending-create'}
        assert (launcher.JOURNAL_DIR.stat().st_mode & 0o777) == 0o700
        assert ((launcher.JOURNAL_DIR / 'pending.json').stat().st_mode & 0o777) == 0o600
        raise OSError('uncertain create')
    monkeypatch.setattr(launcher, '_spawn', spawn)
    async def missing(name, daemon):
        pass
    monkeypatch.setattr(launcher, '_remove', missing)
    monkeypatch.setattr(launcher, '_verify_removed', missing)
    with pytest.raises(PDFError, match='pending job (rtl-pdf-[0-9a-f]{32})') as failure:
        asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count'))
    job_id = str(failure.value).split('pending job ')[1].split(';')[0]
    with pytest.raises(PDFError, match=job_id):
        asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count'))


def test_abrupt_exit_blocks_restart():
    code = ('from pathlib import Path; import os; from api import pdf_container as p; '
            f'p.JOURNAL_DIR = Path({str(launcher.JOURNAL_DIR)!r}); '
            "p._claim('rtl-pdf-' + 'a'*32); os._exit(17)")
    result = subprocess.run([sys.executable, '-c', code], check=False)
    assert result.returncode == 17
    with pytest.raises(PDFError, match='rtl-pdf-' + 'a' * 32):
        asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count'))


def test_verified_success_clears_journal(monkeypatch):
    async def job(data, operation, page, name, started, daemon):
        launcher._claim(name)
        started.append(True)
        return {'page_count': 1}
    calls = []
    async def remove(name, daemon):
        calls.append(('remove', name))
    async def verify(name, daemon):
        assert (launcher.JOURNAL_DIR / 'pending.json').exists()
        calls.append(('verify', name))
    monkeypatch.setattr(launcher, '_job', job)
    monkeypatch.setattr(launcher, '_remove', remove)
    monkeypatch.setattr(launcher, '_verify_removed', verify)
    assert asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count')) == {'page_count': 1}
    assert [call[0] for call in calls] == ['remove', 'verify']
    assert not (launcher.JOURNAL_DIR / 'pending.json').exists()


def test_failed_removal_keeps_pending(monkeypatch):
    async def job(data, operation, page, name, started, daemon):
        launcher._claim(name)
        started.append(True)
        return {'page_count': 1}
    async def remove(name, daemon):
        raise PDFError('daemon unavailable')
    monkeypatch.setattr(launcher, '_job', job)
    monkeypatch.setattr(launcher, '_remove', remove)
    with pytest.raises(PDFError, match='pending job rtl-pdf-'):
        asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count'))
    assert (launcher.JOURNAL_DIR / 'pending.json').exists()


def test_removal_in_progress_is_failure(monkeypatch):
    async def daemon_id(env):
        return b'daemon'
    async def command(args, env):
        return 1, b'', b'Error response from daemon: removal of container is already in progress'
    monkeypatch.setattr(launcher, '_daemon_id', daemon_id)
    monkeypatch.setattr(launcher, '_docker_output', command)
    with pytest.raises(PDFError, match='cleanup failed'):
        asyncio.run(launcher._remove('rtl-pdf-' + 'a' * 32, ({}, b'daemon')))


def test_changed_daemon_prevents_removal(monkeypatch):
    async def daemon_id(env):
        return b'other'
    async def command(args, env):
        pytest.fail('must not remove from another daemon')
    monkeypatch.setattr(launcher, '_daemon_id', daemon_id)
    monkeypatch.setattr(launcher, '_docker_output', command)
    with pytest.raises(PDFError, match='daemon changed'):
        asyncio.run(launcher._remove('rtl-pdf-' + 'a' * 32, ({}, b'daemon')))


def test_unverified_removal_keeps_pending(monkeypatch):
    async def job(data, operation, page, name, started, daemon):
        launcher._claim(name)
        started.append(True)
        return {'page_count': 1}
    async def remove(name, daemon):
        pass
    async def verify(name, daemon):
        raise PDFError('daemon unavailable')
    monkeypatch.setattr(launcher, '_job', job)
    monkeypatch.setattr(launcher, '_remove', remove)
    monkeypatch.setattr(launcher, '_verify_removed', verify)
    with pytest.raises(PDFError, match='Cleanup uncertain'):
        asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count'))
    assert (launcher.JOURNAL_DIR / 'pending.json').exists()
