"""Explicit, conservative recovery of interrupted local document deletions."""
import argparse
import os
import sqlite3
import stat

from api import accounts, documents, upload_recovery as common


def valid(intent):
    op, version, owner, doc, name, tomb, digest, size, dev, ino, state = intent
    return (isinstance(op, str) and common.HEX32.fullmatch(op)
            and type(version) is int and version == 1
            and type(owner) is int and owner > 0
            and isinstance(doc, str) and common.HEX32.fullmatch(doc)
            and isinstance(name, str) and name.endswith('.pdf') and common.HEX64.fullmatch(name[:-4])
            and isinstance(tomb, str) and tomb.endswith('.deleting') and common.HEX64.fullmatch(tomb[:-9])
            and isinstance(digest, str) and common.HEX64.fullmatch(digest)
            and type(size) is int and 1 <= size <= 10 * 1024 * 1024
            and type(dev) is int and dev >= 0 and type(ino) is int and ino > 0
            and state in ('pending', 'committed'))


def checkpoint(_name):
    """Named recovery boundaries for interruption tests."""


def recover_one(db, directory, intent):
    if not valid(intent):
        return 'unresolved: invalid intent'
    op, _, owner, doc, name, tomb, digest, size, dev, ino, state = intent
    record = db.execute('SELECT owner_id, storage_name, source_sha256 FROM documents WHERE id=?', (doc,)).fetchone()
    if not db.execute('SELECT 1 FROM users WHERE id=?', (owner,)).fetchone():
        return 'unresolved: missing account'
    if db.execute('SELECT 1 FROM documents WHERE storage_name=? AND id<>?', (name, doc)).fetchone() or db.execute(
        'SELECT 1 FROM upload_intents WHERE document_id=? OR storage_name=? OR (owner_id=? AND digest=?)',
        (doc, name, owner, digest)).fetchone() or db.execute(
        'SELECT 1 FROM delete_intents WHERE op_id<>? AND (document_id=? OR storage_name=? OR tombstone=? OR (owner_id=? AND digest=?))',
        (op, doc, name, tomb, owner, digest)).fetchone():
        return 'unresolved: conflicting record'
    if (state == 'pending' and record != (owner, name, digest)) or (state == 'committed' and record is not None):
        return 'unresolved: inconsistent document record'
    original, deleted = common.entry(directory, name), common.entry(directory, tomb)
    if state == 'committed' and original is not None:
        return 'unresolved: original exists after commit'
    if state == 'pending' and original is None and deleted is None:
        return 'unresolved: required file missing'
    for filename, info in ((name, original), (tomb, deleted)):
        if info is not None:
            if not common.matches(info, dev, ino):
                return 'unresolved: file identity conflict'
            data, opened = common.read_stage(directory, filename, digest)
            if len(data) != size or not common.matches(opened, dev, ino):
                return 'unresolved: file integrity conflict'
    if state == 'pending':
        if deleted is None:
            os.link(name, tomb, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
            if not common.matches(common.entry(directory, tomb), dev, ino):
                raise ValueError('Tombstone changed')
        os.fsync(directory)
        checkpoint('linked')
        if original is not None:
            if not common.matches(common.entry(directory, name), dev, ino) or not common.matches(common.entry(directory, tomb), dev, ino):
                raise ValueError('File changed')
            os.unlink(name, dir_fd=directory)
            os.fsync(directory)
        checkpoint('unlinked')
        db.execute('BEGIN IMMEDIATE')
        if db.execute('DELETE FROM documents WHERE id=? AND owner_id=? AND storage_name=? AND source_sha256=?', (doc, owner, name, digest)).rowcount != 1:
            raise ValueError('Document changed')
        db.execute("UPDATE delete_intents SET state='committed' WHERE op_id=? AND state='pending'", (op,))
        db.commit()
        checkpoint('committed')
        deleted = common.entry(directory, tomb)
    if deleted is not None:
        data, opened = common.read_stage(directory, tomb, digest)
        if len(data) != size or not common.matches(opened, dev, ino):
            return 'unresolved: tombstone integrity conflict'
        os.unlink(tomb, dir_fd=directory)
    os.fsync(directory)
    checkpoint('cleaned')
    db.execute('BEGIN IMMEDIATE')
    db.execute("DELETE FROM delete_intents WHERE op_id=? AND state='committed'", (op,))
    db.commit()
    return 'completed'


def reconcile(limit=100):
    if not 1 <= limit <= 1000:
        raise ValueError('Limit must be between 1 and 1000')
    fd = os.open(accounts.DB, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat.S_ISREG(os.fstat(fd).st_mode):
            raise ValueError('Invalid account database')
    finally:
        os.close(fd)
    report = []
    with common.upload_lock(), documents.storage_directory() as directory, accounts.connect() as db:
        intents = db.execute('SELECT * FROM delete_intents ORDER BY op_id LIMIT ?', (limit,)).fetchall()
        for intent in intents:
            try:
                status = recover_one(db, directory, intent)
            except (OSError, ValueError, sqlite3.Error):
                db.rollback()
                status = 'unresolved: filesystem or database error'
            report.append((str(intent[0]), status))
        if db.execute('SELECT 1 FROM delete_intents LIMIT 1').fetchone():
            report.append(('', 'unresolved intents remain; review and repeat'))
    return report


def main():
    parser = argparse.ArgumentParser(description='Explicit delete intent recovery')
    parser.add_argument('--limit', type=int, default=100)
    args = parser.parse_args()
    report = reconcile(args.limit)
    for identifier, status in report:
        print(f'{identifier!r}: {status}')
    if any(status.startswith('unresolved') for _, status in report):
        print('Preserve the database and storage directory; investigate before retrying.')
        raise SystemExit(1)


if __name__ == '__main__':
    main()
