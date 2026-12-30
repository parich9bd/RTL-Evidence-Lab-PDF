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
    async def missing(name):
        pass
    monkeypatch.setattr(launcher, '_remove', missing)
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
    async def job(data, operation, page, name, started):
        launcher._claim(name)
        started.append(True)
        return {'page_count': 1}
    calls = []
    async def remove(name):
        calls.append(('remove', name))
    async def verify(name):
        assert (launcher.JOURNAL_DIR / 'pending.json').exists()
        calls.append(('verify', name))
    monkeypatch.setattr(launcher, '_job', job)
    monkeypatch.setattr(launcher, '_remove', remove)
    monkeypatch.setattr(launcher, '_verify_removed', verify)
    assert asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count')) == {'page_count': 1}
    assert [call[0] for call in calls] == ['remove', 'verify']
    assert not (launcher.JOURNAL_DIR / 'pending.json').exists()


def test_failed_removal_keeps_pending(monkeypatch):
    async def job(data, operation, page, name, started):
        launcher._claim(name)
        started.append(True)
        return {'page_count': 1}
    async def remove(name):
        raise PDFError('daemon unavailable')
    monkeypatch.setattr(launcher, '_job', job)
    monkeypatch.setattr(launcher, '_remove', remove)
    with pytest.raises(PDFError, match='pending job rtl-pdf-'):
        asyncio.run(launcher.run_container_pdf(b'%PDF-synthetic', 'count'))
    assert (launcher.JOURNAL_DIR / 'pending.json').exists()
