"""Operator-only local snapshots. Backups contain sensitive account data."""
import argparse
import hashlib
import json
import os
import re
import shutil
import sqlite3
import stat
import tempfile
import time
from collections import Counter
from pathlib import Path

from api import accounts, documents, upload_recovery

MAX_DB = 128 * 1024 * 1024
MAX_MANIFEST = 2 * 1024 * 1024
MAX_FILES = 10000
SCHEMA = 4
TABLES = {
    'users': ('id', 'email', 'password'),
    'sessions': ('token_hash', 'user_id', 'expires'),
    'attempts': ('ip', 'created'),
    'documents': ('id', 'owner_id', 'filename', 'storage_name', 'source_sha256', 'page_count', 'created_at', 'updated_at', 'session_json'),
    'upload_intents': ('op_id', 'owner_id', 'document_id', 'storage_name', 'digest', 'byte_count', 'state', 'device', 'inode'),
    'delete_intents': ('op_id', 'version', 'owner_id', 'document_id', 'storage_name', 'tombstone', 'digest', 'byte_count', 'device', 'inode', 'state'),
}


def directory(path):
    """Open an existing directory, rejecting symlinks in every component."""
    path = Path(path)
    if '..' in path.parts or not path.is_absolute():
        raise ValueError('An absolute path without .. is required')
    fd = os.open('/', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        for part in path.parts[1:]:
            child = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def read_file(fd, name, limit):
    f = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
    try:
        info = os.fstat(f)
        if not stat.S_ISREG(info.st_mode) or info.st_size > limit or info.st_nlink != 1:
            raise ValueError('Invalid file')
        with os.fdopen(f, 'rb') as stream:
            f = -1
            data = stream.read(limit + 1)
        if len(data) > limit or len(data) != info.st_size or not documents.current_file(fd, name, info):
            raise ValueError('File changed or too large')
        return data
    finally:
        if f != -1:
            os.close(f)


def entries(fd):
    names = set()
    with os.scandir(fd) as scan:
        for item in scan:
            names.add(item.name)
            if len(names) > MAX_FILES + 3:
                raise ValueError('Directory entry limit exceeded')
    return names


def digest(data):
    return {'sha256': hashlib.sha256(data).hexdigest(), 'size': len(data)}


def validate(db, pdf_fd):
    if db.execute('PRAGMA user_version').fetchone() != (SCHEMA,):
        raise ValueError('Unsupported database schema')
    if db.execute('PRAGMA integrity_check').fetchall() != [('ok',)] or db.execute('PRAGMA foreign_key_check').fetchone():
        raise ValueError('Database integrity check failed')
    tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if tables != set(TABLES):
        raise ValueError('Unexpected database tables')
    for table, columns in TABLES.items():
        if tuple(r[1] for r in db.execute(f'PRAGMA table_info({table})')) != columns:
            raise ValueError('Unexpected database columns')
    if any(db.execute(f'SELECT 1 FROM {table} LIMIT 1').fetchone() for table in ('upload_intents', 'delete_intents')):
        raise ValueError('Pending operations require recovery')
    for ident, email, password in db.execute('SELECT id, email, password FROM users'):
        if (type(ident) is not int or ident <= 0 or not isinstance(email, str) or not 3 <= len(email) <= 254
                or email != email.strip().lower() or email.count('@') != 1 or any(c.isspace() for c in email)
                or not isinstance(password, str) or not re.fullmatch(r'(?:[0-9a-f]{32}:[0-9a-f]{64}|disabled:[0-9a-f]{64})', password)):
            raise ValueError('Invalid account record')
    rows = db.execute('SELECT id, filename, storage_name, source_sha256, page_count, created_at, updated_at, session_json, owner_id FROM documents LIMIT ?', (MAX_FILES + 1,)).fetchall()
    if len(rows) > MAX_FILES:
        raise ValueError('Document limit exceeded')
    files = {}
    counts, sizes = Counter(), Counter()
    limits = documents.quota_configuration()
    for row in rows:
        ident, name, storage, sha, pages, created, updated, session, owner = row
        if (not isinstance(ident, str) or not re.fullmatch(r'[0-9a-f]{32}', ident)
                or not documents.filename(name) or type(owner) is not int or owner <= 0
                or type(pages) is not int or not 1 <= pages <= 30
                or not isinstance(created, str) or not isinstance(updated, str)
                or not isinstance(session, str) or len(session.encode('utf-8')) > documents.MAX_SESSION):
            raise ValueError('Invalid document record')
        documents.session_data(session, sha, pages)
        data, _ = documents.read_verified(pdf_fd, row)
        if not data or storage in files:
            raise ValueError('Invalid document content')
        files[storage] = digest(data)
        counts[owner] += 1
        sizes[owner] += len(data)
    if (sum(counts.values()) > limits[2] or sum(sizes.values()) > limits[3]
            or any(v > limits[0] for v in counts.values()) or any(v > limits[1] for v in sizes.values())):
        raise ValueError('Document quota exceeded')
    return files


def verify(path):
    root = directory(path)
    try:
        info = os.fstat(root)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('Backup directory must be private')
        if entries(root) != {'manifest.json', 'accounts.sqlite3', 'documents'}:
            raise ValueError('Unexpected backup contents')
        def unique_pairs(pairs):
            result = {}
            for key, value in pairs:
                if key in result:
                    raise ValueError('Duplicate manifest key')
                result[key] = value
            return result
        manifest = json.loads(read_file(root, 'manifest.json', MAX_MANIFEST), object_pairs_hook=unique_pairs)
        if not isinstance(manifest, dict) or set(manifest) != {'format', 'version', 'schema', 'files'} or manifest['format'] != 'rtl-local-backup' or manifest['version'] != 1 or manifest['schema'] != SCHEMA or not isinstance(manifest['files'], dict):
            raise ValueError('Invalid manifest')
        database = read_file(root, 'accounts.sqlite3', MAX_DB)
        pdf_fd = os.open('documents', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
        try:
            # immutable avoids creating sidecars in the backup directory.
            uri = Path(path, 'accounts.sqlite3').as_uri() + '?mode=ro&immutable=1'
            with sqlite3.connect(uri, uri=True) as db:
                db.execute('PRAGMA foreign_keys=ON')
                files = validate(db, pdf_fd)
            if entries(pdf_fd) != set(files):
                raise ValueError('Unexpected document files')
            expected = {'accounts.sqlite3': digest(database), **{'documents/' + k: v for k, v in files.items()}}
            if manifest['files'] != expected:
                raise ValueError('Manifest mismatch')
        finally:
            os.close(pdf_fd)
    finally:
        os.close(root)


def create(destination):
    destination = Path(destination)
    if not destination.is_absolute() or '..' in destination.parts or destination.name in ('', '.', '..'):
        raise ValueError('Invalid destination')
    storage = Path(os.path.abspath(os.environ.get('RTL_DOCUMENT_DIR', str(accounts.DB.parent / 'documents'))))
    dbpath = Path(os.path.abspath(accounts.DB))
    if destination == storage or storage in destination.parents or destination in storage.parents or destination == dbpath or destination in dbpath.parents:
        raise ValueError('Destination overlaps active storage')
    parent = directory(destination.parent)
    created = False
    try:
        parent_info = os.fstat(parent)
        if parent_info.st_uid != os.getuid() or parent_info.st_mode & 0o077:
            raise ValueError('Destination parent must be operator-owned and private')
        # Refuse absent or symlinked active paths rather than creating storage.
        source_parent = directory(dbpath.parent)
        os.close(source_parent)
        existing_storage = directory(storage)
        os.close(existing_storage)
        # Reserve the destination exclusively before creating private staging inside it.
        os.mkdir(destination.name, 0o700, dir_fd=parent)
        created = True
        root = os.open(destination.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
        try:
            with upload_recovery.upload_lock(), documents.storage_directory() as source:
                db_fd = os.open(dbpath, os.O_RDONLY | os.O_NOFOLLOW)
                try:
                    if not stat.S_ISREG(os.fstat(db_fd).st_mode):
                        raise ValueError('Invalid database')
                finally:
                    os.close(db_fd)
                stage = Path(tempfile.mkdtemp(prefix='.staging-', dir=destination))
                os.chmod(stage, 0o700)
                (stage / 'documents').mkdir(mode=0o700)
                snapshot = stage / 'accounts.sqlite3'
                source_uri = dbpath.as_uri() + '?mode=ro'
                fd = os.open(snapshot, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                os.close(fd)
                with sqlite3.connect(source_uri, uri=True) as src, sqlite3.connect(snapshot) as dst:
                    page_size = src.execute('PRAGMA page_size').fetchone()[0]
                    deadline = time.monotonic() + 60
                    def progress(_status, _remaining, total):
                        if total * page_size > MAX_DB or time.monotonic() > deadline:
                            raise ValueError('Database backup limit exceeded')
                    src.backup(dst, pages=128, progress=progress, sleep=0.05)
                if snapshot.stat().st_size > MAX_DB:
                    raise ValueError('Database exceeds backup limit')
                pdf_fd = directory(stage / 'documents')
                try:
                    with sqlite3.connect(snapshot) as db:
                        db.execute('PRAGMA foreign_keys=ON')
                        files = validate(db, source)
                    if entries(source) != set(files):
                        raise ValueError('Unattributed storage entries')
                    for name in files:
                        data = read_file(source, name, documents.MAX_FILE)
                        if digest(data) != files[name]:
                            raise ValueError('Document changed')
                        fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=pdf_fd)
                        with os.fdopen(fd, 'wb') as out:
                            out.write(data)
                            out.flush()
                            os.fsync(out.fileno())
                    os.fsync(pdf_fd)
                finally:
                    os.close(pdf_fd)
                manifest = {'format': 'rtl-local-backup', 'version': 1, 'schema': SCHEMA, 'files': {'accounts.sqlite3': digest(snapshot.read_bytes()), **{'documents/' + k: v for k, v in files.items()}}}
                manifest_bytes = json.dumps(manifest, sort_keys=True, separators=(',', ':')).encode()
                if len(manifest_bytes) > MAX_MANIFEST:
                    raise ValueError('Manifest too large')
                with open(stage / 'manifest.json', 'xb') as out:
                    os.chmod(stage / 'manifest.json', 0o600)
                    out.write(manifest_bytes)
                    out.flush()
                    os.fsync(out.fileno())
                with open(snapshot, 'rb') as f:
                    os.fsync(f.fileno())
                verify(stage)
                for name in ('accounts.sqlite3', 'documents', 'manifest.json'):
                    os.rename(stage / name, destination / name)
                stage.rmdir()
                os.fsync(root)
                os.fsync(parent)
        finally:
            os.close(root)
    except BaseException:
        if created:
            shutil.rmtree(destination)
        raise
    finally:
        os.close(parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('create', 'verify'))
    parser.add_argument('path', type=Path, help='absolute path to backup directory')
    args = parser.parse_args()
    (create if args.action == 'create' else verify)(args.path)
    print('Backup ' + ('created and verified' if args.action == 'create' else 'verified'))


if __name__ == '__main__':
    main()
