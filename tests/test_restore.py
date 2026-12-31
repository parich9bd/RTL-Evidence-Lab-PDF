import hashlib
import os
import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import accounts, account_recovery, backup, documents, restore
from api.main import app

ORIGIN = {'Origin': 'http://127.0.0.1:3000'}
PASSWORD = 'correct horse battery staple'
PDFS = [Path('fixtures/phase02/pdf/atlas-1.pdf').read_bytes(), Path('fixtures/phase02/pdf/atlas-2.pdf').read_bytes()]


@pytest.fixture
def snapshot(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'live.sqlite3')
    monkeypatch.delenv('RTL_DOCUMENT_DIR', raising=False)
    ids, tokens = [], []
    with TestClient(app, base_url='http://127.0.0.1:8000') as client:
        for i, pdf in enumerate(PDFS):
            assert client.post('/api/account/signup', headers=ORIGIN, json={'email': f'synthetic{i}@example.com', 'password': PASSWORD}).status_code == 200
            tokens.append(client.cookies.get(accounts.COOKIE))
            response = client.post('/api/documents', headers={**ORIGIN, 'Content-Type': 'application/pdf', 'X-Filename': 'synthetic.pdf'}, content=pdf)
            assert response.status_code == 201
            ids.append(response.json()['id'])
        url = '/api/documents/' + ids[1]
        session = client.get(url, headers=ORIGIN).json()['session']
        glyph = {'id': 'g', 'text': 'x', 'bbox': [0, 0, 1, 1], 'provenance': {'engine': 'pdfplumber', 'object_index': 0}}
        session['groups'] = [{'id': '12345678-1234-4234-8234-123456789abc', 'page': 1, 'glyphs': [glyph], 'original': 'x', 'value': 'x', 'header': [glyph], 'assertions': True, 'decision': 'approved', 'history': [], 'imported': False, 'proposed_header': 'x', 'uncertainty': 'reviewer_asserted'}]
        assert client.put(url + '/session', headers=ORIGIN, json=session).status_code == 200
    target = tmp_path / 'backup'
    backup.create(target)
    return tmp_path, target, ids, tokens


def contents(root):
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest() for p in root.rglob('*') if p.is_file()}


def test_multi_account_restore_drill(snapshot, monkeypatch):
    tmp, source, ids, tokens = snapshot
    before = contents(source)
    dest = tmp / 'restored'
    restore.restore(source, dest)
    assert contents(source) == before
    assert dest.stat().st_mode & 0o777 == 0o700
    assert (dest / 'accounts.sqlite3').stat().st_mode & 0o777 == 0o600
    assert (dest / 'documents').stat().st_mode & 0o777 == 0o700
    assert all(p.stat().st_mode & 0o777 == 0o600 for p in (dest / 'documents').iterdir())
    with sqlite3.connect(dest / 'accounts.sqlite3') as db:
        assert db.execute('SELECT count(*) FROM users').fetchone()[0] == 2
        assert db.execute('SELECT count(*) FROM sessions').fetchone()[0] == 0
        assert db.execute('SELECT owner_id, count(*) FROM documents GROUP BY owner_id ORDER BY owner_id').fetchall() == [(1, 1), (2, 1)]
        assert all(not accounts.verify(PASSWORD, row[0]) for row in db.execute('SELECT password FROM users'))
        pdf_fd = backup.directory(dest / 'documents')
        try:
            assert documents.quota_usage(db, pdf_fd, 1) == (1, len(PDFS[0]), 2, sum(map(len, PDFS)))
            hashes = {v['sha256'] for v in backup.validate(db, pdf_fd).values()}
        finally:
            os.close(pdf_fd)
        assert hashes == {hashlib.sha256(p).hexdigest() for p in PDFS}
    fresh = 'a fresh synthetic password'
    account_recovery.recover(dest, 2, 'synthetic1@example.com', fresh)
    with pytest.raises(ValueError):
        account_recovery.recover(dest, 2, 'synthetic1@example.com', 'another fresh password')
    monkeypatch.setattr(accounts, 'DB', dest / 'accounts.sqlite3')
    monkeypatch.setenv('RTL_DOCUMENT_DIR', str(dest / 'documents'))
    with TestClient(app, base_url='http://127.0.0.1:8000') as client:
        client.cookies.set(accounts.COOKIE, tokens[1], domain='127.0.0.1', path='/')
        assert client.get('/api/documents', headers=ORIGIN).status_code == 401
        assert client.post('/api/account/login', headers=ORIGIN, json={'email': 'synthetic1@example.com', 'password': PASSWORD}).status_code == 400
        assert client.post('/api/account/login', headers=ORIGIN, json={'email': 'synthetic0@example.com', 'password': PASSWORD}).status_code == 400
        assert client.post('/api/account/login', headers=ORIGIN, json={'email': 'synthetic1@example.com', 'password': fresh}).status_code == 200
        assert client.get('/api/documents/' + ids[0], headers=ORIGIN).status_code == 404
        assert client.get('/api/documents/' + ids[1] + '/download', headers=ORIGIN).content == PDFS[1]
        group = client.get('/api/documents/' + ids[1], headers=ORIGIN).json()['session']['groups'][0]
        assert group['decision'] == 'unreviewed' and not group['assertions'] and group['imported']
        assert group['history'][-1]['decision'] == 'approved'


@pytest.mark.parametrize('damage', ['manifest', 'pdf', 'database', 'missing', 'symlink', 'extra'])
def test_invalid_backup_refused(snapshot, damage):
    tmp, source, _, _ = snapshot
    pdf = next((source / 'documents').iterdir())
    if damage == 'manifest': (source / 'manifest.json').write_text('{}')
    elif damage == 'pdf': pdf.write_bytes(b'altered')
    elif damage == 'database': (source / 'accounts.sqlite3').write_bytes(b'altered')
    elif damage == 'missing': pdf.unlink()
    elif damage == 'symlink':
        pdf.unlink()
        pdf.symlink_to('/dev/null')
    else: (source / 'unexpected').write_text('unexpected')
    dest = tmp / 'restored'
    with pytest.raises((ValueError, OSError, sqlite3.Error)): restore.restore(source, dest)
    assert not dest.exists()


def test_paths_and_existing_destination(snapshot):
    tmp, source, _, _ = snapshot
    dest = tmp / 'restored'
    dest.mkdir()
    (dest / 'keep').write_text('keep')
    with pytest.raises(FileExistsError): restore.restore(source, dest)
    assert (dest / 'keep').read_text() == 'keep'
    with pytest.raises(ValueError): restore.restore(source, tmp / '..' / 'escape')
    with pytest.raises(ValueError): restore.restore(source, source / 'inside')
    link = tmp / 'link'
    link.symlink_to(tmp, target_is_directory=True)
    with pytest.raises(OSError): restore.restore(source, link / 'other')


@pytest.mark.parametrize('point', ['copied', 'verified', 'revoked', 'database-published'])
def test_interruption_preserves_artifacts_and_retry(snapshot, monkeypatch, point):
    tmp, source, _, _ = snapshot
    before = contents(source)
    target = tmp / 'interrupted'
    def fail(name):
        if name == point: raise RuntimeError('interrupted')
    monkeypatch.setattr(restore, 'checkpoint', fail)
    with pytest.raises(RuntimeError): restore.restore(source, target)
    assert (target / '.staging').is_dir()
    with pytest.raises(FileExistsError): restore.restore(source, target)
    monkeypatch.setattr(restore, 'checkpoint', lambda _: None)
    restore.restore(source, tmp / 'retry')
    assert contents(source) == before


def test_pending_intent_rejected_even_with_updated_manifest(snapshot):
    import json
    tmp, source, _, _ = snapshot
    db_path = source / 'accounts.sqlite3'
    with sqlite3.connect(db_path) as db:
        db.execute("INSERT INTO upload_intents VALUES (?, 1, ?, ?, ?, 1, 'reserved', NULL, NULL)", ('a'*32, 'b'*32, 'c'*64+'.pdf', 'd'*64))
    manifest_path = source / 'manifest.json'
    manifest = json.loads(manifest_path.read_text())
    manifest['files']['accounts.sqlite3'] = backup.digest(db_path.read_bytes())
    manifest_path.write_text(json.dumps(manifest))
    with pytest.raises(ValueError): restore.restore(source, tmp / 'restored')
    assert not (tmp / 'restored').exists()


def test_recovery_rejects_bad_selection_and_unsafe_paths(snapshot):
    tmp, source, _, _ = snapshot
    dest = tmp / 'restored'
    restore.restore(source, dest)
    password = 'fresh synthetic password'
    for user_id, email, candidate in [(1, 'synthetic1@example.com', password), (3, 'missing@example.com', password), (1, 'synthetic0@example.com', 'short')]:
        with pytest.raises(ValueError):
            account_recovery.recover(dest, user_id, email, candidate)
    link = tmp / 'link'
    link.symlink_to(dest, target_is_directory=True)
    with pytest.raises(OSError):
        account_recovery.recover(link, 1, 'synthetic0@example.com', password)
    (dest / 'accounts.sqlite3').chmod(0o644)
    with pytest.raises(ValueError):
        account_recovery.recover(dest, 1, 'synthetic0@example.com', password)
    with sqlite3.connect(dest / 'accounts.sqlite3') as db:
        assert all(row[0].startswith('disabled:') for row in db.execute('SELECT password FROM users'))


def test_recovery_cli_requires_terminal_and_never_prints_password(snapshot, monkeypatch, capsys):
    import sys
    tmp, source, _, _ = snapshot
    dest = tmp / 'restored'
    restore.restore(source, dest)
    monkeypatch.setattr(sys, 'argv', ['account_recovery', str(dest), '--user-id', '1', '--email', 'synthetic0@example.com', '--identity-verified'])
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: False)
    with pytest.raises(SystemExit):
        account_recovery.main()
    monkeypatch.setattr(sys.stdin, 'isatty', lambda: True)
    values = iter(['secret synthetic passphrase', 'secret synthetic passphrase'])
    monkeypatch.setattr(account_recovery.getpass, 'getpass', lambda _: next(values))
    assert account_recovery.main() == 0
    output = capsys.readouterr()
    assert 'secret synthetic passphrase' not in output.out + output.err
    with sqlite3.connect(dest / 'accounts.sqlite3') as db:
        stored = db.execute('SELECT password FROM users WHERE id=1').fetchone()[0]
        assert accounts.verify('secret synthetic passphrase', stored)
        assert 'secret synthetic passphrase' not in stored


def test_recovery_refuses_active_account_and_incomplete_restore(snapshot):
    tmp, source, _, _ = snapshot
    dest = tmp / 'restored'
    restore.restore(source, dest)
    (dest / '.staging').mkdir()
    with pytest.raises(ValueError):
        account_recovery.recover(dest, 1, 'synthetic0@example.com', 'fresh synthetic password')
    (dest / '.staging').rmdir()
    account_recovery.recover(dest, 1, 'synthetic0@example.com', 'fresh synthetic password')
    with pytest.raises(ValueError):
        account_recovery.recover(dest, 1, 'synthetic0@example.com', 'another synthetic password')
