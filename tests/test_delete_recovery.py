import hashlib
import os
import signal
import subprocess
import sys

import pytest

from api import accounts, delete_recovery, documents

DATA = b'%PDF-delete recovery test'
DOC = 'a' * 32
NAME = 'b' * 64 + '.pdf'
DIGEST = hashlib.sha256(DATA).hexdigest()


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    monkeypatch.setenv('RTL_ACCOUNT_DB', str(accounts.DB))
    monkeypatch.setenv('RTL_DOCUMENT_DIR', str(tmp_path / 'documents'))
    accounts.migrate()
    with accounts.connect() as db:
        db.execute("INSERT INTO users VALUES (1, 'one@example.com', 'test')")
        db.execute("INSERT INTO users VALUES (2, 'two@example.com', 'test')")
        db.execute('INSERT INTO documents VALUES (?, 1, ?, ?, ?, 1, ?, ?, ?)',
                   (DOC, 'test.pdf', NAME, DIGEST, 'now', 'now', '{}'))
    with documents.storage_directory():
        pass
    (tmp_path / 'documents' / NAME).write_bytes(DATA)
    return tmp_path


def crash(point):
    script = '''
import os, signal, sys
from api import documents
documents.check = lambda request, db: 1
documents.delete_checkpoint = lambda name: os.kill(os.getpid(), signal.SIGKILL) if name == sys.argv[1] else None
documents.delete('a'*32, None)
'''
    result = subprocess.run([sys.executable, '-c', script, point], timeout=20)
    assert result.returncode == -signal.SIGKILL


@pytest.mark.parametrize('point', ['intent', 'linked', 'unlinked', 'committed', 'cleaned'])
def test_killed_delete_restart_and_idempotence(setup, point):
    crash(point)
    with accounts.connect() as db:
        assert db.execute('SELECT state FROM delete_intents').fetchone()[0] == ('committed' if point in ('committed', 'cleaned') else 'pending')
        assert db.execute('SELECT count(*) FROM documents').fetchone()[0] == (0 if point in ('committed', 'cleaned') else 1)
        assert documents.row(db, 1, DOC) is None
        assert documents.row(db, 2, DOC) is None
    result = subprocess.run([sys.executable, '-m', 'api.delete_recovery', '--limit', '1'], capture_output=True, text=True, timeout=20)
    assert result.returncode == 0, result.stdout + result.stderr
    assert 'completed' in result.stdout
    assert delete_recovery.reconcile() == []
    with accounts.connect() as db:
        assert db.execute('SELECT count(*) FROM documents').fetchone()[0] == 0
        assert db.execute('SELECT count(*) FROM delete_intents').fetchone()[0] == 0
    assert list((setup / 'documents').iterdir()) == []


@pytest.mark.parametrize('problem', ['collision', 'symlink', 'corrupt', 'content', 'missing'])
def test_preserves_uncertain_artifacts(setup, problem):
    crash('intent')
    with accounts.connect() as db:
        tomb = db.execute('SELECT tombstone FROM delete_intents').fetchone()[0]
        if problem == 'corrupt':
            db.execute("UPDATE delete_intents SET version=99")
    original = setup / 'documents' / NAME
    target = setup / 'documents' / tomb
    if problem == 'collision': target.write_bytes(b'unknown')
    if problem == 'symlink': target.symlink_to(original)
    if problem == 'content': original.write_bytes(b'altered')
    if problem == 'missing': original.unlink()
    before = sorted(p.name for p in (setup / 'documents').iterdir())
    assert any(s.startswith('unresolved') for _, s in delete_recovery.reconcile())
    assert sorted(p.name for p in (setup / 'documents').iterdir()) == before
    with accounts.connect() as db:
        assert db.execute('SELECT count(*) FROM documents').fetchone()[0] == 1
        assert db.execute('SELECT count(*) FROM delete_intents').fetchone()[0] == 1


@pytest.mark.parametrize('point', ['linked', 'unlinked', 'committed', 'cleaned'])
def test_killed_recovery_can_restart(setup, point):
    crash('intent')
    script = '''
import os, signal, sys
from api import delete_recovery
delete_recovery.checkpoint = lambda name: os.kill(os.getpid(), signal.SIGKILL) if name == sys.argv[1] else None
delete_recovery.reconcile()
'''
    result = subprocess.run([sys.executable, '-c', script, point], timeout=20)
    assert result.returncode == -signal.SIGKILL
    assert any(s == 'completed' for _, s in delete_recovery.reconcile())
    assert delete_recovery.reconcile() == []


def test_concurrent_recovery_serialises(setup):
    crash('linked')
    command = [sys.executable, '-m', 'api.delete_recovery']
    processes = [subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(2)]
    outputs = [p.communicate(timeout=20) for p in processes]
    assert all(p.returncode == 0 for p in processes), outputs
    assert sum('completed' in out for out, _ in outputs) == 1
    assert delete_recovery.reconcile() == []


def test_quota_released_only_at_metadata_commit(setup, monkeypatch):
    crash('linked')
    with accounts.connect() as db, documents.storage_directory() as directory:
        assert documents.quota_usage(db, directory, 1) == (1, len(DATA), 1, len(DATA))
    def fail_before_commit(name):
        if name == 'unlinked':
            raise ValueError('injected')
    monkeypatch.setattr(delete_recovery, 'checkpoint', fail_before_commit)
    assert any(s.startswith('unresolved') for _, s in delete_recovery.reconcile())
    with accounts.connect() as db:
        assert db.execute('SELECT count(*) FROM documents').fetchone()[0] == 1
    monkeypatch.setattr(delete_recovery, 'checkpoint', lambda _: None)
    assert any(s == 'completed' for _, s in delete_recovery.reconcile())
    with accounts.connect() as db, documents.storage_directory() as directory:
        assert documents.quota_usage(db, directory, 1) == (0, 0, 0, 0)
