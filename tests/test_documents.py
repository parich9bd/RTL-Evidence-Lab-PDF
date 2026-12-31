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
    assert client.get(f'/api/documents/{doc}/download', headers=ORIGIN).status_code == 404
    with accounts.connect() as db:
        assert db.execute("SELECT state FROM delete_intents WHERE document_id=?", (doc,)).fetchone() == ('pending',)


def test_quota_limits_and_delete(client, monkeypatch):
    signup(client, 'quota@example.com')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_COUNT', '2')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_BYTES', str(len(PDF) * 2 + 2))
    first = upload(client)
    assert first.status_code == 201
    assert upload(client, PDF + b'1').status_code == 201
    rejected = upload(client, PDF + b'2')
    assert rejected.status_code == 413
    assert rejected.json() == {'error': 'Document storage quota exceeded'}
    assert client.delete('/api/documents/' + first.json()['id'], headers=ORIGIN).status_code == 200
    assert upload(client, PDF + b'2').status_code == 201


def test_quota_bytes_existing_and_global(client, monkeypatch):
    signup(client, 'existing@example.com')
    assert upload(client).status_code == 201
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_BYTES', str(len(PDF) * 2))
    assert upload(client, PDF + b'1').status_code == 413
    signup(client, 'other@example.com')
    monkeypatch.setenv('RTL_DOCUMENT_GLOBAL_COUNT', '1')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_COUNT', '1')
    response = upload(client, PDF + b'2')
    assert response.status_code == 413
    assert response.json() == {'error': 'Document storage quota exceeded'}


def test_quota_failed_write_releases_capacity(client, monkeypatch):
    signup(client, 'failure@example.com')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_COUNT', '1')
    original = documents.os.fsync
    def fail(_):
        raise OSError('synthetic failure')
    monkeypatch.setattr(documents.os, 'fsync', fail)
    assert upload(client).status_code == 500
    assert list((accounts.DB.parent / 'documents').iterdir()) == []
    monkeypatch.setattr(documents.os, 'fsync', original)
    assert upload(client).status_code == 201


@pytest.mark.parametrize('name,value', [
    ('RTL_DOCUMENT_ACCOUNT_COUNT', '0'), ('RTL_DOCUMENT_ACCOUNT_COUNT', '-1'),
    ('RTL_DOCUMENT_GLOBAL_BYTES', 'nope'), ('RTL_DOCUMENT_GLOBAL_COUNT', '10001'),
    ('RTL_DOCUMENT_ACCOUNT_BYTES', '999999999999999999999'),
    ('RTL_DOCUMENT_GLOBAL_COUNT', '1'),
])
def test_invalid_quota_configuration(monkeypatch, name, value):
    monkeypatch.setenv(name, value)
    with pytest.raises(ValueError):
        documents.quota_configuration()


def _concurrent_upload(db_path, token, data, barrier, queue):
    import asyncio
    accounts.DB = Path(db_path)
    async def count(*args):
        await asyncio.to_thread(barrier.wait, 10)
        return {'page_count': 1}
    documents.run_pdf = count
    with TestClient(app, base_url='http://127.0.0.1:8000') as c:
        c.cookies.set(accounts.COOKIE, token, domain='127.0.0.1', path='/')
        result = upload(c, data)
        queue.put((result.status_code, result.json()))


@pytest.mark.parametrize('same_account', [True, False])
@pytest.mark.parametrize('limit_kind', ['count', 'bytes'])
def test_quota_concurrent_processes(client, monkeypatch, same_account, limit_kind):
    import multiprocessing
    signup(client, 'concurrent1@example.com')
    first = client.cookies.get(accounts.COOKIE)
    signup(client, 'concurrent2@example.com')
    second = first if same_account else client.cookies.get(accounts.COOKIE)
    if limit_kind == 'count':
        monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_COUNT', '1')
        monkeypatch.setenv('RTL_DOCUMENT_GLOBAL_COUNT', '1' if not same_account else '2')
    else:
        monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_BYTES', str(len(PDF) + 1))
        monkeypatch.setenv('RTL_DOCUMENT_GLOBAL_BYTES', str((len(PDF) + 1) * (2 if same_account else 1)))
    ctx = multiprocessing.get_context('spawn')
    barrier, queue = ctx.Barrier(2), ctx.Queue()
    processes = [ctx.Process(target=_concurrent_upload, args=(str(accounts.DB), token, PDF + bytes([i]), barrier, queue))
                 for i, token in enumerate((first, second))]
    for process in processes: process.start()
    for process in processes:
        process.join(30)
        assert process.exitcode == 0
    assert sorted(queue.get(timeout=2)[0] for _ in processes) == [201, 413]
    with accounts.connect() as db:
        assert db.execute('SELECT count(*) FROM documents').fetchone()[0] == 1


def test_global_byte_limit_and_account_independence(client, monkeypatch):
    signup(client, 'global1@example.com')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_BYTES', str(len(PDF) + 1))
    monkeypatch.setenv('RTL_DOCUMENT_GLOBAL_BYTES', str(2 * len(PDF) + 1))
    assert upload(client).status_code == 201
    signup(client, 'global2@example.com')
    assert upload(client, PDF + b'1').status_code == 201
    signup(client, 'global3@example.com')
    assert upload(client, PDF + b'2').status_code == 413


def test_corrupt_other_account_fails_closed_without_disclosure(client):
    signup(client, 'damaged@example.com')
    assert upload(client).status_code == 201
    next((accounts.DB.parent / 'documents').iterdir()).write_bytes(b'damaged')
    signup(client, 'unrelated@example.com')
    result = upload(client, PDF + b'1')
    assert result.status_code == 500
    assert result.json() == {'error': 'Unable to save document'}


def test_cancelled_write_releases_capacity(client, monkeypatch):
    import asyncio
    signup(client, 'cancel@example.com')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_COUNT', '1')
    original = documents.os.fsync
    def cancel(_):
        raise asyncio.CancelledError()
    monkeypatch.setattr(documents.os, 'fsync', cancel)
    with pytest.raises(BaseException):
        upload(client)
    assert list((accounts.DB.parent / 'documents').iterdir()) == []
    monkeypatch.setattr(documents.os, 'fsync', original)
    assert upload(client).status_code == 201


@pytest.mark.parametrize('boundary,state,record_present,original_present,tombstone_present', [
    ('intent', 'pending', True, True, False),
    ('linked', 'pending', True, True, True),
    ('unlinked', 'pending', True, False, True),
    ('committed', 'committed', False, False, True),
    ('cleaned', 'committed', False, False, False),
])
def test_delete_interruption_preserves_intent_and_blocks_access(client, monkeypatch, boundary, state, record_present, original_present, tombstone_present):
    signup(client, 'interrupted@example.com')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_COUNT', '1')
    doc = upload(client).json()['id']
    def interrupt(name):
        if name == boundary:
            raise OSError('injected interruption')
    monkeypatch.setattr(documents, 'delete_checkpoint', interrupt)
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    with accounts.connect() as db:
        intent = db.execute('SELECT version, owner_id, document_id, storage_name, tombstone, digest, byte_count, device, inode, state FROM delete_intents').fetchone()
        assert intent[0] == 1 and intent[2] == doc and intent[5] == hashlib.sha256(PDF).hexdigest()
        assert intent[6] == len(PDF) and intent[7] >= 0 and intent[8] > 0 and intent[9] == state
        assert bool(db.execute('SELECT 1 FROM documents WHERE id=?', (doc,)).fetchone()) == record_present
    directory = accounts.DB.parent / 'documents'
    assert (directory / intent[3]).exists() == original_present
    assert (directory / intent[4]).exists() == tombstone_present
    for method, suffix, kwargs in [('get', '', {}), ('get', '/download', {}),
                                    ('patch', '', {'json': {'filename': 'other.pdf'}}),
                                    ('put', '/session', {'json': {}}), ('delete', '', {})]:
        assert getattr(client, method)(f'/api/documents/{doc}' + suffix, headers=ORIGIN, **kwargs).status_code == 404
    assert client.get('/api/documents', headers=ORIGIN).json() == {'documents': []}
    assert upload(client).status_code == 409
    if state == 'pending':
        assert upload(client, PDF + b'other').status_code in (413, 500)
    from api import upload_recovery
    assert any('delete intents require manual investigation' in status for _, status in upload_recovery.reconcile())
    with accounts.connect() as db:
        assert db.execute('SELECT state FROM delete_intents').fetchone() == (state,)


def test_delete_tombstone_replacement_is_preserved(client, monkeypatch, tmp_path):
    signup(client, 'tombstone@example.com')
    doc = upload(client).json()['id']
    def replace(name):
        if name == 'committed':
            with accounts.connect() as db:
                tombstone = db.execute('SELECT tombstone FROM delete_intents').fetchone()[0]
            path = accounts.DB.parent / 'documents' / tombstone
            path.unlink()
            path.write_bytes(b'unknown')
    monkeypatch.setattr(documents, 'delete_checkpoint', replace)
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    with accounts.connect() as db:
        tombstone, state = db.execute('SELECT tombstone, state FROM delete_intents').fetchone()
    assert state == 'committed'
    assert (accounts.DB.parent / 'documents' / tombstone).read_bytes() == b'unknown'


def test_delete_database_failure_never_restores_original(client):
    signup(client, 'dbfailure@example.com')
    doc = upload(client).json()['id']
    with accounts.connect() as db:
        db.execute("CREATE TRIGGER deny_delete BEFORE DELETE ON documents BEGIN SELECT RAISE(ABORT, 'injected'); END")
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    with accounts.connect() as db:
        name, tombstone, state = db.execute('SELECT storage_name, tombstone, state FROM delete_intents').fetchone()
        assert state == 'pending'
        assert db.execute('SELECT 1 FROM documents WHERE id=?', (doc,)).fetchone()
    directory = accounts.DB.parent / 'documents'
    assert not (directory / name).exists()
    assert (directory / tombstone).read_bytes() == PDF


def test_committed_delete_releases_quota_before_cleanup(client, monkeypatch):
    signup(client, 'committed-quota@example.com')
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_COUNT', '1')
    doc = upload(client).json()['id']
    def fail_after_commit(name):
        if name == 'committed':
            raise OSError('injected')
    monkeypatch.setattr(documents, 'delete_checkpoint', fail_after_commit)
    assert client.delete(f'/api/documents/{doc}', headers=ORIGIN).status_code == 500
    assert upload(client, PDF + b'new').status_code == 201
    with accounts.connect() as db:
        assert db.execute('SELECT state FROM delete_intents').fetchone() == ('committed',)
