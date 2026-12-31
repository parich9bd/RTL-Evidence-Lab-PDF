import os
import signal
import subprocess
import sys

import pytest

from api import accounts, documents, upload_recovery

DATA = b'%PDF-synthetic upload intent test'


@pytest.fixture
def setup(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    monkeypatch.setenv('RTL_ACCOUNT_DB', str(accounts.DB))
    monkeypatch.setenv('RTL_DOCUMENT_DIR', str(tmp_path / 'documents'))
    accounts.migrate()
    with accounts.connect() as db:
        db.execute("INSERT INTO users VALUES (1, 'one@example.com', 'test')")
        db.execute("INSERT INTO users VALUES (2, 'two@example.com', 'test')")
    return tmp_path


def crash_at(boundary):
    script = '''
import hashlib, os, signal, sys
from api import accounts, upload_recovery
point = sys.argv[1]
upload_recovery.checkpoint = lambda name: os.kill(os.getpid(), signal.SIGKILL) if name == point else None
data = b'%PDF-synthetic upload intent test'
with accounts.connect() as db:
    upload_recovery.store(db, 1, 'synthetic.pdf', data, 1, hashlib.sha256(data).hexdigest(), 'a'*32, 'b'*64+'.pdf', 'now', '{}')
'''
    result = subprocess.run([sys.executable, '-c', script, boundary], env=os.environ.copy(), timeout=20)
    assert result.returncode == -signal.SIGKILL


@pytest.mark.parametrize('boundary,expected', [
    ('reserved', 'aborted'), ('created', 'unresolved: file identity was not recorded'),
    ('identity', 'unresolved: file integrity check failed'), ('published', 'aborted'),
    ('committed', 'completed'), ('cleaned', 'completed'),
])
def test_subprocess_crash_and_repeated_recovery(setup, boundary, expected):
    crash_at(boundary)
    with accounts.connect() as db:
        state = db.execute('SELECT state FROM upload_intents').fetchone()[0]
        assert state == ('committed' if boundary in ('committed', 'cleaned') else 'reserved')
        assert db.execute('SELECT count(*) FROM documents').fetchone()[0] == (1 if boundary in ('committed', 'cleaned') else 0)
    result = upload_recovery.reconcile()
    assert any(status == expected for _, status in result)
    repeat = upload_recovery.reconcile()
    if expected.startswith('unresolved'):
        assert any(status == expected for _, status in repeat)
    else:
        assert repeat == []
    with accounts.connect() as db:
        assert db.execute('SELECT count(*) FROM documents').fetchone()[0] == (1 if boundary in ('committed', 'cleaned') else 0)


def test_unknown_files_and_corrupt_intents_are_preserved(setup):
    with documents.storage_directory():
        pass
    unknown = setup / 'documents' / 'unknown.pdf'
    unknown.write_bytes(b'leave alone')
    with accounts.connect() as db:
        db.execute("INSERT INTO upload_intents VALUES ('bad', 1, ?, ?, ?, 12, 'reserved', NULL, NULL)", ('a'*32, 'b'*64+'.pdf', 'c'*64))
    report = upload_recovery.reconcile()
    assert ('bad', 'unresolved: invalid intent') in report
    assert ('unknown.pdf', 'unattributed: preserved') in report
    assert unknown.read_bytes() == b'leave alone'
    with accounts.connect() as db:
        with pytest.raises(ValueError): upload_recovery.pending_usage(db, 2)


def test_unrecorded_identity_reserves_quota_for_owner_and_global(setup):
    crash_at('created')
    with accounts.connect() as db:
        assert upload_recovery.pending_usage(db, 1) == [1, len(DATA), 1, len(DATA)]
        assert upload_recovery.pending_usage(db, 2) == [0, 0, 1, len(DATA)]


def test_recovery_rejects_symlink_and_leaves_target(setup):
    crash_at('published')
    with accounts.connect() as db:
        op, name = db.execute('SELECT op_id, storage_name FROM upload_intents').fetchone()
    directory = setup / 'documents'
    target = setup / 'outside'
    target.write_bytes(b'unrelated')
    (directory / name).unlink()
    (directory / name).symlink_to(target)
    assert any('identity conflict' in status for _, status in upload_recovery.reconcile())
    assert target.read_bytes() == b'unrelated'
    assert (directory / (op + '.upload')).exists()


def test_reconciler_waits_for_active_cross_process_lock(setup):
    script = '''
import sys
from api import upload_recovery
with upload_recovery.upload_lock():
    print('locked', flush=True)
    sys.stdin.read(1)
'''
    process = subprocess.Popen([sys.executable, '-c', script], env=os.environ.copy(), stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    try:
        assert process.stdout.readline().strip() == 'locked'
        recovery = subprocess.Popen([sys.executable, '-m', 'api.upload_recovery'], env=os.environ.copy(), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
        try:
            with pytest.raises(subprocess.TimeoutExpired):
                recovery.communicate(timeout=.3)
            process.stdin.write('x')
            process.stdin.flush()
            stdout, stderr = recovery.communicate(timeout=10)
            assert recovery.returncode == 0, stderr
        finally:
            if recovery.poll() is None:
                recovery.kill()
                recovery.wait()
    finally:
        if process.poll() is None:
            process.kill()
        process.wait()


def test_bad_committed_intent_blocks_quota(setup):
    with accounts.connect() as db:
        db.execute("INSERT INTO upload_intents VALUES (?, 1, ?, ?, ?, 12, 'committed', 1, 1)", ('d'*32, 'a'*32, 'b'*64+'.pdf', 'c'*64))
        with pytest.raises(ValueError):
            upload_recovery.pending_usage(db, 2)
    assert any('committed document missing' in status for _, status in upload_recovery.reconcile())


def test_sqlite_durability_and_unsupported_mode(setup, monkeypatch):
    import sqlite3
    with accounts.connect() as db:
        assert db.execute('PRAGMA synchronous').fetchone()[0] == 3
    with sqlite3.connect(accounts.DB) as db:
        assert db.execute('PRAGMA journal_mode=WAL').fetchone()[0] == 'wal'
    with accounts.connect() as db:
        assert db.execute('PRAGMA synchronous').fetchone()[0] == 3
    from pathlib import Path
    monkeypatch.setattr(accounts, 'DB', Path(':memory:'))
    with pytest.raises(RuntimeError, match='journal mode'):
        accounts.connect()


def test_missing_database_is_not_created(tmp_path, monkeypatch):
    path = tmp_path / 'missing.db'
    monkeypatch.setattr(accounts, 'DB', path)
    with pytest.raises(FileNotFoundError):
        upload_recovery.reconcile()
    assert not path.exists()


def test_publish_collision_preserves_unrelated_file(setup):
    import hashlib
    directory = setup / 'documents'
    directory.mkdir()
    collision = directory / ('b' * 64 + '.pdf')
    collision.write_bytes(b'unrelated')
    with accounts.connect() as db:
        with pytest.raises(FileExistsError):
            upload_recovery.store(db, 1, 'test.pdf', DATA, 1, hashlib.sha256(DATA).hexdigest(),
                                  'a'*32, collision.name, 'now', '{}')
    assert collision.read_bytes() == b'unrelated'
    assert any('identity conflict' in status for _, status in upload_recovery.reconcile())
    assert collision.read_bytes() == b'unrelated'


def test_concurrent_schema_migration(tmp_path):
    path = tmp_path / 'new.sqlite3'
    env = dict(os.environ, RTL_ACCOUNT_DB=str(path))
    command = [sys.executable, '-c', 'from api import accounts; accounts.migrate()']
    processes = [subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True) for _ in range(4)]
    for process in processes:
        stdout, stderr = process.communicate(timeout=15)
        assert process.returncode == 0, stderr
    import sqlite3
    with sqlite3.connect(path) as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 3
        assert db.execute("SELECT count(*) FROM sqlite_master WHERE name='upload_intents'").fetchone()[0] == 1
