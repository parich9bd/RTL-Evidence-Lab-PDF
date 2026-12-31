import io
import os
import zipfile

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from api import account_recovery, accounts, backup, encrypted_backup as encrypted, restore
from api.main import app
from tests.test_restore import snapshot, ORIGIN, PASSWORD, PDFS


def test_encrypted_restore_and_recovery(snapshot, monkeypatch):
    tmp, source, ids, tokens = snapshot
    key = Fernet(Fernet.generate_key())
    package = tmp / 'snapshot.enc'
    encrypted.create(source, package, key)
    ciphertext = package.read_bytes()
    assert b'synthetic' not in ciphertext and b'accounts.sqlite3' not in ciphertext
    with encrypted.verified_stage(package, tmp, key) as stage:
        backup.verify(stage)
        restore.restore(stage, tmp / 'restored')
    dest = tmp / 'restored'
    account_recovery.recover(dest, 2, 'synthetic1@example.com', 'fresh synthetic password')
    monkeypatch.setattr(accounts, 'DB', dest / 'accounts.sqlite3')
    monkeypatch.setenv('RTL_DOCUMENT_DIR', str(dest / 'documents'))
    with TestClient(app, base_url='http://127.0.0.1:8000') as client:
        client.cookies.set(accounts.COOKIE, tokens[1], domain='127.0.0.1', path='/')
        assert client.get('/api/documents', headers=ORIGIN).status_code == 401
        for email in ('synthetic0@example.com', 'synthetic1@example.com'):
            assert client.post('/api/account/login', headers=ORIGIN, json={'email': email, 'password': PASSWORD}).status_code == 400
        assert client.post('/api/account/login', headers=ORIGIN, json={'email': 'synthetic1@example.com', 'password': 'fresh synthetic password'}).status_code == 200
        assert client.get('/api/documents/' + ids[0], headers=ORIGIN).status_code == 404
        assert client.get('/api/documents/' + ids[1] + '/download', headers=ORIGIN).content == PDFS[1]
    assert package.read_bytes() == ciphertext


def test_wrong_key_damage_collisions_and_interruption(snapshot, monkeypatch):
    tmp, source, _, _ = snapshot
    key = Fernet(Fernet.generate_key())
    package = tmp / 'snapshot.enc'
    encrypted.create(source, package, key)
    original = package.read_bytes()
    with pytest.raises(FileExistsError): encrypted.create(source, package, key)
    for value, wrong in [(original, Fernet(Fernet.generate_key())), (original[:-10], key), (original[:20] + b'!' + original[21:], key)]:
        package.write_bytes(value)
        with pytest.raises(ValueError):
            with encrypted.verified_stage(package, tmp, wrong): pass
        assert not list(tmp.glob('.rtl-decrypt-*'))
    package.write_bytes(original)
    def fail(point):
        if point == 'verified': raise RuntimeError('interrupted')
    monkeypatch.setattr(encrypted, 'checkpoint', fail)
    with pytest.raises(RuntimeError):
        with encrypted.verified_stage(package, tmp, key): pass
    assert not list(tmp.glob('.rtl-decrypt-*'))
    assert package.read_bytes() == original


@pytest.mark.parametrize('name', ['../escape', 'documents/evil.pdf', 'unexpected', 'documents/' + 'a' * 64 + '.pdf'])
def test_invalid_archive_refused(snapshot, name):
    tmp, _, _, _ = snapshot
    key = Fernet(Fernet.generate_key())
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w') as archive:
        archive.writestr(name, b'test')
    package = tmp / 'bad.enc'
    package.write_bytes(key.encrypt(out.getvalue()))
    with pytest.raises(ValueError):
        with encrypted.verified_stage(package, tmp, key): pass
    assert not list(tmp.glob('.rtl-decrypt-*'))


def test_key_file_permissions_and_symlinks(tmp_path):
    path = tmp_path / 'key'
    path.write_bytes(Fernet.generate_key())
    path.chmod(0o600)
    assert isinstance(encrypted.key_from_file(path), Fernet)
    path.chmod(0o644)
    with pytest.raises(ValueError): encrypted.key_from_file(path)
    path.chmod(0o600)
    link = tmp_path / 'link'
    link.symlink_to(path)
    with pytest.raises(OSError): encrypted.key_from_file(link)


def test_missing_source_and_unexpected_compression(snapshot):
    tmp, source, _, _ = snapshot
    key = Fernet(Fernet.generate_key())
    (source / 'manifest.json').unlink()
    with pytest.raises((ValueError, OSError)): encrypted.create(source, tmp / 'missing.enc', key)
    assert not (tmp / 'missing.enc').exists()
    out = io.BytesIO()
    with zipfile.ZipFile(out, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        archive.writestr('manifest.json', b'{}')
    package = tmp / 'bad.enc'
    package.write_bytes(key.encrypt(out.getvalue()))
    with pytest.raises(ValueError):
        with encrypted.verified_stage(package, tmp, key): pass


def test_interrupted_process_preserves_package_and_plaintext_stage(snapshot):
    import subprocess
    import sys
    tmp, source, _, _ = snapshot
    key_bytes = Fernet.generate_key()
    keyfile = tmp / 'key'
    keyfile.write_bytes(key_bytes)
    keyfile.chmod(0o600)
    package = tmp / 'snapshot.enc'
    encrypted.create(source, package, Fernet(key_bytes))
    original = package.read_bytes()
    script = '''
import os, signal, sys
from api import encrypted_backup as e
e.checkpoint = lambda point: os.kill(os.getpid(), signal.SIGKILL) if point == 'verified' else None
with e.verified_stage(sys.argv[1], sys.argv[2], e.key_from_file(sys.argv[3])):
    pass
'''
    result = subprocess.run([sys.executable, '-c', script, str(package), str(tmp), str(keyfile)], timeout=20)
    assert result.returncode != 0
    stages = list(tmp.glob('.rtl-decrypt-*'))
    assert len(stages) == 1 and (stages[0] / 'accounts.sqlite3').exists()
    assert package.read_bytes() == original


def test_cleanup_preserves_unknown_file(snapshot, monkeypatch, capsys):
    tmp, source, _, _ = snapshot
    key = Fernet(Fernet.generate_key())
    package = tmp / 'snapshot.enc'
    encrypted.create(source, package, key)
    with encrypted.verified_stage(package, tmp, key) as stage:
        (stage / 'unknown').write_text('preserve')
    assert (stage / 'unknown').read_text() == 'preserve'
    assert 'staging retained' in capsys.readouterr().err


def test_cli_create_verify_restore(snapshot):
    import subprocess
    import sys
    tmp, source, _, _ = snapshot
    keyfile = tmp / 'key'
    keyfile.write_bytes(Fernet.generate_key())
    keyfile.chmod(0o600)
    package = tmp / 'package.enc'
    destination = tmp / 'restore-cli'
    base = [sys.executable, '-m', 'api.encrypted_backup']
    env = os.environ.copy()
    env['RTL_ACCOUNT_DB'] = str(tmp / 'live.sqlite3')
    env['RTL_DOCUMENT_DIR'] = str(tmp / 'documents')
    commands = [
        ['create', str(source), '--key-file', str(keyfile), '--destination', str(package)],
        ['verify', str(package), '--key-file', str(keyfile), '--staging-parent', str(tmp)],
        ['restore', str(package), '--key-file', str(keyfile), '--staging-parent', str(tmp), '--destination', str(destination)],
    ]
    for command in commands:
        result = subprocess.run(base + command, env=env, capture_output=True, timeout=30)
        assert result.returncode == 0, result.stderr
        assert keyfile.read_bytes() not in result.stdout + result.stderr
    assert (destination / 'accounts.sqlite3').exists()
    with pytest.raises(ValueError):
        with encrypted.verified_stage(package, source, Fernet(keyfile.read_bytes())): pass
