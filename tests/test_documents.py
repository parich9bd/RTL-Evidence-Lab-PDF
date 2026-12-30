import hashlib
import time
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from api import accounts, documents
from api.main import app

ORIGIN = {'Origin': 'http://127.0.0.1:3000'}
PDF = Path('fixtures/phase02/pdf/atlas-1.pdf').read_bytes()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    monkeypatch.delenv('RTL_DOCUMENT_DIR', raising=False)
    with TestClient(app, base_url='http://127.0.0.1:8000') as c:
        yield c


def signup(c, email):
    return c.post('/api/account/signup', headers=ORIGIN, json={'email': email, 'password': 'correct horse battery staple'})


def upload(c, data=PDF, name='test.pdf'):
    return c.post('/api/documents', headers={**ORIGIN, 'Content-Type': 'application/pdf', 'X-Filename': name}, content=data)


def requests(c, doc):
    return [c.get('/api/documents', headers=ORIGIN), c.post('/api/documents', headers={**ORIGIN, 'Content-Type': 'application/pdf', 'X-Filename': 'x.pdf'}, content=PDF),
            c.get(f'/api/documents/{doc}', headers=ORIGIN), c.get(f'/api/documents/{doc}/download', headers=ORIGIN),
            c.put(f'/api/documents/{doc}/session', headers=ORIGIN, json={}), c.patch(f'/api/documents/{doc}', headers=ORIGIN, json={'filename': 'x.pdf'}),
            c.delete(f'/api/documents/{doc}', headers=ORIGIN)]


def test_ownership_persistence_and_deletion(client):
    signup(client, 'one@example.com')
    token = client.cookies.get(accounts.COOKIE)
    result = upload(client)
    assert result.status_code == 201
    doc = result.json()['id']
    assert result.json()['source_sha256'] == hashlib.sha256(PDF).hexdigest()
    session = client.get(f'/api/documents/{doc}', headers=ORIGIN).json()['session']
    assert client.put(f'/api/documents/{doc}/session', headers=ORIGIN, json=session).status_code == 200
    signup(client, 'two@example.com')
    assert client.get('/api/documents', headers=ORIGIN).json() == {'documents': []}
    assert upload(client).status_code == 201
    for response in requests(client, doc)[2:]: assert response.status_code == 404
    client.cookies.set(accounts.COOKIE, token, domain='127.0.0.1', path='/')
    accounts.migrate()
    assert client.get(f'/api/documents/{doc}/download', headers=ORIGIN).content == PDF
    assert client.patch(f'/api/documents/{doc}', headers=ORIGIN, json={'filename': 'renamed.pdf'}).status_code == 200
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 200
    assert client.get(f'/api/documents/{doc}', headers=ORIGIN).status_code == 404
    assert len(list((accounts.DB.parent / 'documents').iterdir())) == 1


def test_guest_expired_and_invalid_sessions(client):
    assert all(r.status_code == 401 for r in requests(client, 'unknown'))
    signup(client, 'one@example.com')
    token = client.cookies.get(accounts.COOKIE)
    with accounts.connect() as db:
        db.execute('UPDATE sessions SET expires=? WHERE token_hash=?', (int(time.time()) - 1, accounts.digest(token)))
    assert all(r.status_code == 401 for r in requests(client, 'unknown'))
    client.cookies.set(accounts.COOKIE, 'invalid', domain='127.0.0.1', path='/')
    assert all(r.status_code == 401 for r in requests(client, 'unknown'))


def test_origin_and_validation(client, monkeypatch):
    signup(client, 'one@example.com')
    doc = upload(client).json()['id']
    for method, path in [('get', '/api/documents'), ('post', '/api/documents'), ('get', f'/api/documents/{doc}'), ('get', f'/api/documents/{doc}/download'), ('put', f'/api/documents/{doc}/session'), ('patch', f'/api/documents/{doc}'), ('delete', f'/api/documents/{doc}')]:
        assert getattr(client, method)(path, headers={'Origin': 'http://evil.example'}).status_code == 403
        assert getattr(client, method)(path).status_code == 403
    assert upload(client, b'%PDF-invalid').status_code == 400
    assert upload(client, name='../test.pdf').status_code == 400
    assert client.patch(f'/api/documents/{doc}', headers=ORIGIN, json={'filename': '../x'}).status_code == 400
    monkeypatch.setattr(documents, 'MAX_FILE', 10)
    assert upload(client).status_code == 413
    assert client.put(f'/api/documents/{doc}/session', headers=ORIGIN, json={'bad': 1}).status_code == 400
    session = client.get(f'/api/documents/{doc}', headers=ORIGIN).json()['session']
    session['source_sha256'] = '0' * 64
    assert client.put(f'/api/documents/{doc}/session', headers=ORIGIN, json=session).status_code == 400
    monkeypatch.setattr(documents, 'MAX_SESSION', 10)
    assert client.put(f'/api/documents/{doc}/session', headers=ORIGIN, json=session).status_code == 413


def test_approval_is_historical_and_bad_groups_rejected(client):
    signup(client, 'one@example.com')
    doc = upload(client).json()['id']
    url = f'/api/documents/{doc}'
    session = client.get(url, headers=ORIGIN).json()['session']
    glyph = {'id': 'g', 'text': 'x', 'bbox': [0, 0, 1, 1], 'provenance': {'engine': 'pdfplumber', 'object_index': 0}}
    group = {'id': '12345678-1234-4234-8234-123456789abc', 'page': 1, 'glyphs': [glyph], 'original': 'x', 'value': 'x', 'header': [glyph], 'assertions': True, 'decision': 'approved', 'history': [], 'imported': False, 'proposed_header': 'x', 'uncertainty': 'reviewer_asserted'}
    session['groups'] = [group]
    assert client.put(url + '/session', headers=ORIGIN, json=session).status_code == 200
    restored = client.get(url, headers=ORIGIN).json()['session']['groups'][0]
    assert restored['decision'] == 'unreviewed' and not restored['assertions'] and restored['imported']
    assert restored['history'][-1]['decision'] == 'approved'
    group['header'] = [None]
    assert client.put(url + '/session', headers=ORIGIN, json=session).status_code == 400


def test_integrity_and_failed_write_cleanup(client, monkeypatch):
    signup(client, 'one@example.com')
    doc = upload(client).json()['id']
    path = next((accounts.DB.parent / 'documents').iterdir())
    path.write_bytes(b'tampered')
    assert client.get(f'/api/documents/{doc}/download', headers=ORIGIN).status_code == 500
    assert upload(client).status_code == 409
    assert list((accounts.DB.parent / 'documents').iterdir()) == [path]


def test_persists_across_application_restart(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    monkeypatch.delenv('RTL_DOCUMENT_DIR', raising=False)
    with TestClient(app, base_url='http://127.0.0.1:8000') as first:
        signup(first, 'one@example.com')
        doc = upload(first).json()['id']
        token = first.cookies.get(accounts.COOKIE)
    with TestClient(app, base_url='http://127.0.0.1:8000') as second:
        second.cookies.set(accounts.COOKIE, token, domain='127.0.0.1', path='/')
        assert second.get(f'/api/documents/{doc}/download', headers=ORIGIN).content == PDF
        assert second.get(f'/api/documents/{doc}', headers=ORIGIN).json()['session']['source_sha256'] == hashlib.sha256(PDF).hexdigest()


def test_unicode_filename_header_and_invalid_encoding(client):
    signup(client, 'unicode@example.com')
    from urllib.parse import quote
    name = 'گزارش فارسی.pdf'
    response = client.post('/api/documents', headers={**ORIGIN, 'Content-Type': 'application/pdf', 'X-Filename-Encoded': quote(name)}, content=PDF)
    assert response.status_code == 201
    assert response.json()['filename'] == name
    assert client.get('/api/documents', headers=ORIGIN).json()['documents'][0]['filename'] == name
    assert client.get('/api/documents', headers=ORIGIN).headers['cache-control'] == 'no-store'
    for invalid in ('%ff', '%zz', '..%2Fsecret.pdf'):
        response = client.post('/api/documents', headers={**ORIGIN, 'Content-Type': 'application/pdf', 'X-Filename-Encoded': invalid}, content=PDF)
        assert response.status_code == 400


def test_integrity_required_for_document_operations(client):
    signup(client, 'integrity@example.com')
    doc = upload(client).json()['id']
    path = next((accounts.DB.parent / 'documents').iterdir())
    path.write_bytes(b'tampered')
    base = f'/api/documents/{doc}'
    assert client.get('/api/documents', headers=ORIGIN).status_code == 500
    assert client.get(base, headers=ORIGIN).status_code == 500
    assert client.get(base + '/download', headers=ORIGIN).status_code == 500
    assert client.put(base + '/session', headers=ORIGIN, json={}).status_code == 500
    assert client.patch(base, headers=ORIGIN, json={'filename': 'new.pdf'}).status_code == 500
    assert client.delete(base, headers=ORIGIN).status_code == 500
    assert path.read_bytes() == b'tampered'


def test_storage_name_and_symlink_are_rejected(client, tmp_path):
    signup(client, 'paths@example.com')
    doc = upload(client).json()['id']
    path = next((accounts.DB.parent / 'documents').iterdir())
    outside = tmp_path / 'outside.pdf'
    outside.write_bytes(PDF)
    path.unlink()
    path.symlink_to(outside)
    assert client.get(f'/api/documents/{doc}/download', headers=ORIGIN).status_code == 500
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    assert outside.read_bytes() == PDF
    with accounts.connect() as db:
        db.execute('UPDATE documents SET storage_name=? WHERE id=?', ('../outside.pdf', doc))
    assert client.get(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    assert outside.read_bytes() == PDF


def test_replacement_during_read_is_rejected(client, monkeypatch, tmp_path):
    signup(client, 'replace-read@example.com')
    doc = upload(client).json()['id']
    path = next((accounts.DB.parent / 'documents').iterdir())
    replacement = tmp_path / 'replacement.pdf'
    replacement.write_bytes(b'replacement')
    original_check = documents.current_file
    def replace_before_check(directory, name, info):
        replacement.replace(path)
        return original_check(directory, name, info)
    monkeypatch.setattr(documents, 'current_file', replace_before_check)
    assert client.get(f'/api/documents/{doc}/download', headers=ORIGIN).status_code == 500
    assert path.read_bytes() == b'replacement'


def test_replacement_before_delete_is_not_removed(client, monkeypatch, tmp_path):
    signup(client, 'replace-delete@example.com')
    doc = upload(client).json()['id']
    path = next((accounts.DB.parent / 'documents').iterdir())
    replacement = tmp_path / 'replacement.pdf'
    replacement.write_bytes(b'replacement')
    original_read = documents.read_verified
    def replace_after_read(directory, record):
        result = original_read(directory, record)
        replacement.replace(path)
        return result
    monkeypatch.setattr(documents, 'read_verified', replace_after_read)
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    assert path.read_bytes() == b'replacement'
    with accounts.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM documents WHERE id=?', (doc,)).fetchone()[0] == 1


def test_missing_file_and_invalid_id(client):
    signup(client, 'missing@example.com')
    doc = upload(client).json()['id']
    path = next((accounts.DB.parent / 'documents').iterdir())
    path.unlink()
    assert client.get(f'/api/documents/{doc}/download', headers=ORIGIN).status_code == 500
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    assert client.get('/api/documents/invalid', headers=ORIGIN).status_code == 404
    with accounts.connect() as db:
        assert db.execute('SELECT COUNT(*) FROM documents WHERE id=?', (doc,)).fetchone()[0] == 1


def test_symlinked_storage_ancestor_rejected(client, monkeypatch, tmp_path):
    signup(client, 'ancestor@example.com')
    real = tmp_path / 'real'
    real.mkdir()
    link = tmp_path / 'link'
    link.symlink_to(real, target_is_directory=True)
    monkeypatch.setenv('RTL_DOCUMENT_DIR', str(link / 'documents'))
    assert upload(client).status_code == 500
    assert list(real.iterdir()) == []


def test_delete_tombstone_collision_preserves_existing_file(client, monkeypatch):
    signup(client, 'collision@example.com')
    doc = upload(client).json()['id']
    directory = accounts.DB.parent / 'documents'
    collision = directory / ('a' * 64 + '.deleting')
    collision.write_bytes(b'leave this alone')
    monkeypatch.setattr(documents.secrets, 'token_hex', lambda _: 'a' * 64)
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    assert collision.read_bytes() == b'leave this alone'
    assert client.get(f'/api/documents/{doc}/download', headers=ORIGIN).content == PDF
