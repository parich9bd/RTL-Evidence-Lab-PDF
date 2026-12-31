import os
import subprocess
import sys

import pytest
from cryptography.fernet import Fernet

from api import backup, backup_capacity, encrypted_backup


def test_default_capacity_is_unsupported(monkeypatch):
    for key in ('RTL_DOCUMENT_ACCOUNT_COUNT', 'RTL_DOCUMENT_ACCOUNT_BYTES',
                'RTL_DOCUMENT_GLOBAL_COUNT', 'RTL_DOCUMENT_GLOBAL_BYTES'):
        monkeypatch.delenv(key, raising=False)
    result = backup_capacity.report()
    assert result['global_pdf_bytes'] == 1024**3
    assert result['minimum_required_bytes_before_archive_overhead'] == 1024**3 + backup.MAX_DB + backup.MAX_MANIFEST
    assert not result['supported']


def test_small_quota_still_cannot_cover_database(monkeypatch):
    monkeypatch.setenv('RTL_DOCUMENT_ACCOUNT_BYTES', '1')
    monkeypatch.setenv('RTL_DOCUMENT_GLOBAL_BYTES', '1')
    assert not backup_capacity.report()['supported']


def test_invalid_configuration_fails_closed(monkeypatch, capsys):
    monkeypatch.setenv('RTL_DOCUMENT_GLOBAL_BYTES', 'invalid')
    assert backup_capacity.main() == 1
    assert 'UNSUPPORTED' in capsys.readouterr().err


def test_cli_blocks_readiness():
    env = os.environ.copy()
    for key in ('RTL_DOCUMENT_ACCOUNT_COUNT', 'RTL_DOCUMENT_ACCOUNT_BYTES',
                'RTL_DOCUMENT_GLOBAL_COUNT', 'RTL_DOCUMENT_GLOBAL_BYTES'):
        env.pop(key, None)
    result = subprocess.run([sys.executable, '-m', 'api.backup_capacity'], env=env, capture_output=True, text=True)
    assert result.returncode == 1
    assert 'production readiness BLOCKED' in result.stdout


def test_oversized_synthetic_archive_and_package_rejected(tmp_path):
    # Sparse package avoids allocating a token larger than the declared cap.
    package = tmp_path / 'oversized.enc'
    with package.open('wb') as stream:
        stream.truncate(encrypted_backup.MAX_TOKEN + 1)
    with pytest.raises(ValueError):
        with encrypted_backup.verified_stage(package, tmp_path, Fernet(Fernet.generate_key())):
            pass
    # This is deliberately not a valid archive: the size bound must reject it first.
    with pytest.raises(ValueError, match='plaintext limit'):
        encrypted_backup.unpack(b'\0' * (encrypted_backup.MAX_PLAINTEXT + 1), tmp_path, {})
    assert not list(tmp_path.glob('.rtl-decrypt-*'))


def test_snapshot_over_64_mib_is_refused(tmp_path, monkeypatch):
    # Isolate the archive capacity check; snapshot validity is covered separately.
    source = tmp_path / 'snapshot'
    source.mkdir()
    docs = source / 'documents'
    docs.mkdir()
    (source / 'accounts.sqlite3').write_bytes(b'database')
    (source / 'manifest.json').write_bytes(b'{}')
    for i in range(7):
        with (docs / (f'{i:064x}' + '.pdf')).open('wb') as stream:
            stream.truncate(10 * 1024 * 1024)
    monkeypatch.setattr(backup, 'verify', lambda path: None)
    with pytest.raises(ValueError, match='package limit'):
        encrypted_backup.snapshot_bytes(source)
