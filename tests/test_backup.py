import hashlib
import json
import multiprocessing
import os
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import accounts, backup, upload_recovery
from api.main import app

ORIGIN = {'Origin': 'http://127.0.0.1:3000'}
PDFS = [Path('fixtures/phase02/pdf/atlas-1.pdf').read_bytes(), Path('fixtures/phase02/pdf/atlas-2.pdf').read_bytes()]


@pytest.fixture
def state(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    monkeypatch.delenv('RTL_DOCUMENT_DIR', raising=False)
    with TestClient(app, base_url='http://127.0.0.1:8000') as client:
        for i, pdf in enumerate(PDFS):
            assert client.post('/api/account/signup', headers=ORIGIN, json={'email': f'synthetic{i}@example.com', 'password': 'correct horse battery staple'}).status_code == 200
            assert client.post('/api/documents', headers={**ORIGIN, 'Content-Type': 'application/pdf', 'X-Filename': 'synthetic.pdf'}, content=pdf).status_code == 201
        yield tmp_path


def test_backup_and_verify_multi_account(state):
    target = state / 'backup'
    backup.create(target)
    backup.verify(target)
    manifest = json.loads((target / 'manifest.json').read_text())
    assert len(manifest['files']) == 3
    assert {hashlib.sha256(p).hexdigest() for p in PDFS} == {v['sha256'] for k, v in manifest['files'].items() if k.startswith('documents/')}
    assert os.stat(target).st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in [target / 'accounts.sqlite3', target / 'manifest.json', *(target / 'documents').iterdir()])
    with pytest.raises(FileExistsError): backup.create(target)


@pytest.mark.parametrize('damage', ['intent', 'missing', 'corrupt', 'unknown', 'symlink'])
def test_refuses_inconsistent_storage_and_cleans_up(state, damage):
    storage = state / 'documents'
    pdf = next(storage.iterdir())
    if damage == 'intent':
        with accounts.connect() as db:
            db.execute("INSERT INTO upload_intents VALUES (?, 1, ?, ?, ?, 1, 'reserved', NULL, NULL)", ('a'*32, 'b'*32, 'c'*64+'.pdf', 'd'*64))
    elif damage == 'missing': pdf.unlink()
    elif damage == 'corrupt': pdf.write_bytes(b'broken')
    elif damage == 'unknown': (storage / 'unexpected').write_text('unknown')
    else:
        pdf.unlink()
        pdf.symlink_to('/dev/null')
    target = state / 'backup'
    with pytest.raises((ValueError, OSError)): backup.create(target)
    assert not target.exists()


def test_tamper_and_unexpected_backup_file(state):
    target = state / 'backup'
    backup.create(target)
    manifest = json.loads((target / 'manifest.json').read_text())
    manifest['files']['accounts.sqlite3']['sha256'] = '0' * 64
    (target / 'manifest.json').write_text(json.dumps(manifest))
    with pytest.raises(ValueError): backup.verify(target)
    (target / 'extra').write_text('unexpected')
    with pytest.raises(ValueError): backup.verify(target)


def test_rejects_symlink_parent(state):
    link = state / 'link'
    link.symlink_to(state, target_is_directory=True)
    with pytest.raises(OSError): backup.create(link / 'backup')


def hold_lock(db_path, ready, release):
    accounts.DB = Path(db_path)
    with upload_recovery.upload_lock():
        ready.set()
        release.wait(10)
        with accounts.connect() as db:
            db.execute("UPDATE documents SET filename='changed.pdf' WHERE owner_id=1")


def test_concurrent_lock_waits(state):
    ctx = multiprocessing.get_context('spawn')
    ready, release = ctx.Event(), ctx.Event()
    process = ctx.Process(target=hold_lock, args=(str(accounts.DB), ready, release))
    process.start()
    assert ready.wait(5)
    target = state / 'backup'
    import threading
    errors = []
    def run():
        try: backup.create(target)
        except Exception as exc: errors.append(exc)
    worker = threading.Thread(target=run)
    worker.start()
    time.sleep(.2)
    assert worker.is_alive()
    release.set()
    worker.join(10)
    process.join(10)
    assert not errors and not worker.is_alive() and process.exitcode == 0
    backup.verify(target)
    import sqlite3
    with sqlite3.connect(target / 'accounts.sqlite3') as db:
        assert db.execute('SELECT filename FROM documents WHERE owner_id=1').fetchone() == ('changed.pdf',)


def test_corrupt_account_and_failed_write(state, monkeypatch):
    with accounts.connect() as db:
        db.execute("UPDATE users SET password='invalid' WHERE id=1")
    target = state / 'backup'
    with pytest.raises(ValueError): backup.create(target)
    assert not target.exists()


def test_pdf_tampering_rejected(state):
    target = state / 'backup'
    backup.create(target)
    next((target / 'documents').iterdir()).write_bytes(b'tampered')
    with pytest.raises(ValueError): backup.verify(target)


def test_failure_during_copy_cleans_staging(state, monkeypatch):
    original = backup.read_file
    def fail(fd, name, limit):
        if name.endswith('.pdf'):
            raise OSError('injected write failure')
        return original(fd, name, limit)
    monkeypatch.setattr(backup, 'read_file', fail)
    target = state / 'backup'
    with pytest.raises(OSError): backup.create(target)
    assert not target.exists()
