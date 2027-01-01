import os
import subprocess
import sys

import pytest
from fastapi.testclient import TestClient

from api import account_recovery, accounts, backup_capacity, release_preflight
from api.main import app


@pytest.mark.parametrize('value', ['1', 'true', 'TRUE', 'yes', 'unexpected', ' false '])
def test_hosted_startup_is_blocked_even_with_claimed_evidence(tmp_path, monkeypatch, value):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.sqlite3')
    monkeypatch.setenv('RTL_HOSTED_MODE', value)
    for variable in release_preflight.EVIDENCE.values():
        monkeypatch.setenv(variable, '/claimed/evidence')
    monkeypatch.setattr(backup_capacity, 'report', lambda: {'supported': True})
    with pytest.raises(RuntimeError, match='Hosted mode is disabled'):
        with TestClient(app):
            pass
    assert not accounts.DB.exists()
    assert all(release_preflight.report()['evidence_' + name] == 'unverified' for name in release_preflight.EVIDENCE)
    with pytest.raises(ValueError, match='Hosted mode'):
        account_recovery.recover(tmp_path, 1, 'user@example.com', 'long enough password')


@pytest.mark.parametrize('value', ['', '0', 'false', 'FALSE'])
def test_local_mode_remains_available(tmp_path, monkeypatch, value):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.sqlite3')
    monkeypatch.setenv('RTL_HOSTED_MODE', value)
    with TestClient(app, base_url='http://127.0.0.1:8000') as client:
        assert client.get('/api/health').status_code == 200


def test_preflight_invalid_configuration_and_absent_evidence(monkeypatch):
    monkeypatch.setenv('RTL_DOCUMENT_GLOBAL_BYTES', 'invalid')
    monkeypatch.setenv('RTL_PDF_MODE', 'unknown')
    for variable in release_preflight.EVIDENCE.values():
        monkeypatch.delenv(variable, raising=False)
    gates = release_preflight.report()
    assert gates['storage_quota_configuration'] == 'invalid'
    assert gates['pdf_backend_configuration'] == 'invalid'
    assert gates['encrypted_backup_capacity'] == 'invalid or unknown'
    assert all(gates['evidence_' + name] == 'missing' for name in release_preflight.EVIDENCE)


def test_preflight_cli_never_treats_evidence_as_verified():
    env = os.environ.copy()
    env.update({key: '/some/path' for key in release_preflight.EVIDENCE.values()})
    result = subprocess.run([sys.executable, '-m', 'api.release_preflight'], env=env, capture_output=True, text=True)
    assert result.returncode == 1
    assert 'Hosted release: BLOCKED' in result.stdout
    assert '/some/path' not in result.stdout
