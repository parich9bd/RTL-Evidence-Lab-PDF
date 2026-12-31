"""Upload intent coordination and explicit, conservative local recovery."""
import argparse
import fcntl
import os
import re
import sqlite3
import stat
from contextlib import contextmanager

from api import accounts

HEX32 = re.compile(r'[0-9a-f]{32}\Z')
HEX64 = re.compile(r'[0-9a-f]{64}\Z')
MAX_REPORT = 10000


@contextmanager
def upload_lock():
    # The database parent and storage directory must be operator-controlled.
    parent = os.open(accounts.DB.parent, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    fd = -1
    try:
        name = accounts.DB.name + '.upload-lock'
        try:
            fd = os.open(name, os.O_RDWR | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        except FileExistsError:
            fd = os.open(name, os.O_RDWR | os.O_NOFOLLOW, dir_fd=parent)
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1:
            raise ValueError('Invalid upload lock')
        fcntl.flock(fd, fcntl.LOCK_EX)
        current = os.stat(name, dir_fd=parent, follow_symlinks=False)
        if not stat.S_ISREG(current.st_mode) or (current.st_dev, current.st_ino) != (info.st_dev, info.st_ino):
            raise ValueError('Upload lock replaced')
        os.fsync(parent)
        yield
    finally:
        if fd != -1:
            os.close(fd)
        os.close(parent)


def valid_intent(intent):
    op, owner, doc, name, digest, size, state, dev, ino = intent
    return (isinstance(op, str) and HEX32.fullmatch(op)
            and type(owner) is int and owner > 0
            and isinstance(doc, str) and HEX32.fullmatch(doc)
            and isinstance(name, str) and name.endswith('.pdf') and HEX64.fullmatch(name[:-4])
            and isinstance(digest, str) and HEX64.fullmatch(digest)
            and type(size) is int and 1 <= size <= 10 * 1024 * 1024
            and state in ('reserved', 'committed')
            and ((dev is None and ino is None and state == 'reserved')
                 or (type(dev) is int and dev >= 0 and type(ino) is int and ino > 0)))


def pending_usage(db, owner):
    counts = [0, 0, 0, 0]
    for intent in db.execute('SELECT * FROM upload_intents'):
        if not valid_intent(intent):
            raise ValueError('Invalid upload intent')
        if not db.execute('SELECT 1 FROM users WHERE id=?', (intent[1],)).fetchone():
            raise ValueError('Invalid upload owner')
        record = db.execute('SELECT owner_id, storage_name, source_sha256 FROM documents WHERE id=?', (intent[2],)).fetchone()
        if intent[6] == 'committed':
            if record != (intent[1], intent[3], intent[4]):
                raise ValueError('Inconsistent committed upload')
        elif record is not None or db.execute('SELECT 1 FROM documents WHERE storage_name=?', (intent[3],)).fetchone():
            raise ValueError('Conflicting upload intent')
        if intent[6] == 'reserved':
            counts[2] += 1
            counts[3] += intent[5]
            if intent[1] == owner:
                counts[0] += 1
                counts[1] += intent[5]
    return counts


def entry(directory, name):
    try:
        return os.stat(name, dir_fd=directory, follow_symlinks=False)
    except FileNotFoundError:
        return None


def matches(info, dev, ino):
    return info is not None and stat.S_ISREG(info.st_mode) and (info.st_dev, info.st_ino) == (dev, ino)


def reconcile_one(db, directory, intent):
    from api import documents
    if not valid_intent(intent):
        return 'unresolved: invalid intent'
    op, owner, doc, name, digest, size, state, dev, ino = intent
    stage = op + '.upload'
    stage_info, final_info = entry(directory, stage), entry(directory, name)
    record = db.execute('SELECT id, filename, storage_name, source_sha256, page_count, created_at, updated_at, session_json FROM documents WHERE id=? AND owner_id=?', (doc, owner)).fetchone()
    conflict = db.execute('SELECT 1 FROM documents WHERE (id=? OR storage_name=?) AND NOT (id=? AND owner_id=?)', (doc, name, doc, owner)).fetchone()
    if not db.execute('SELECT 1 FROM users WHERE id=?', (owner,)).fetchone():
        return 'unresolved: missing account'
    if conflict:
        return 'unresolved: conflicting document record'
    if dev is None:
        if stage_info is not None or final_info is not None or record is not None:
            return 'unresolved: file identity was not recorded'
    else:
        if any(info is not None and not matches(info, dev, ino) for info in (stage_info, final_info)):
            return 'unresolved: file identity conflict'
        if state == 'committed':
            if not record or record[2:4] != (name, digest) or not final_info:
                return 'unresolved: committed document missing or inconsistent'
        elif record is not None:
            return 'unresolved: uncommitted intent has document record'
        # A complete digest proves content integrity; incomplete files remain for review.
        for filename, info in ((stage, stage_info), (name, final_info)):
            if info is not None:
                try:
                    data, opened = documents.read_verified(directory, (doc, '', filename if filename == name else name, digest)) if filename == name else read_stage(directory, filename, digest)
                except (OSError, ValueError):
                    return 'unresolved: file integrity check failed'
                if len(data) != size or not matches(opened, dev, ino):
                    return 'unresolved: file size or identity mismatch'
        if state == 'reserved' and final_info is not None:
            os.unlink(name, dir_fd=directory)
        if stage_info is not None:
            os.unlink(stage, dir_fd=directory)
        os.fsync(directory)
    db.execute('DELETE FROM upload_intents WHERE op_id=?', (op,))
    return 'completed' if state == 'committed' else 'aborted'


def read_stage(directory, name, digest):
    from api import documents
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Invalid staging file')
        with os.fdopen(fd, 'rb') as file:
            fd = -1
            data = file.read(10 * 1024 * 1024 + 1)
        import hashlib
        if len(data) > 10 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != digest or not documents.current_file(directory, name, info):
            raise ValueError('Invalid staging file')
        return data, info
    finally:
        if fd != -1:
            os.close(fd)


def reconcile(limit=100):
    from api import documents
    if not 1 <= limit <= 1000:
        raise ValueError('Limit must be between 1 and 1000')
    report = []
    # Recovery must not create an empty database when an operator mistypes its path.
    db_fd = os.open(accounts.DB, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        if not stat.S_ISREG(os.fstat(db_fd).st_mode):
            raise ValueError('Invalid account database')
    finally:
        os.close(db_fd)
    with upload_lock(), documents.storage_directory() as directory, accounts.connect() as db:
        db.execute('BEGIN IMMEDIATE')
        intents = db.execute('SELECT * FROM upload_intents ORDER BY op_id LIMIT ?', (limit,)).fetchall()
        for intent in intents:
            try:
                status = reconcile_one(db, directory, intent)
            except (OSError, ValueError, sqlite3.Error):
                status = 'unresolved: filesystem or database error'
            report.append((str(intent[0]), status))
        db.commit()
        # Only report unknown names, never mutate them. Do not expose contents.
        known = {r[0] for r in db.execute('SELECT storage_name FROM documents LIMIT ?', (MAX_REPORT + 1,))}
        if len(known) > MAX_REPORT:
            report.append(('', 'unresolved: document scan limit reached'))
            return report
        journal = db.execute('SELECT op_id, storage_name FROM upload_intents LIMIT ?', (MAX_REPORT + 1,)).fetchall()
        if len(journal) > MAX_REPORT:
            report.append(('', 'unresolved: intent scan limit reached'))
            return report
        for row in journal:
            if isinstance(row[0], str) and HEX32.fullmatch(row[0]): known.add(row[0] + '.upload')
            if isinstance(row[1], str): known.add(row[1])
        count = 0
        with os.scandir(directory) as entries:
            for item in entries:
                count += 1
                if count > MAX_REPORT:
                    report.append(('', 'unresolved: directory scan limit reached'))
                    break
                if item.name not in known:
                    report.append((item.name, 'unattributed: preserved'))
        if db.execute('SELECT 1 FROM delete_intents LIMIT 1').fetchone():
            report.append(('', 'unresolved: delete intents require manual investigation'))
        if db.execute('SELECT count(*) FROM upload_intents').fetchone()[0] > 0:
            report.append(('', 'unresolved intents remain; review and repeat'))
    return report


def main():
    parser = argparse.ArgumentParser(description='Explicit upload-only reconciliation')
    parser.add_argument('--limit', type=int, default=100)
    args = parser.parse_args()
    report = reconcile(args.limit)
    for identifier, status in report:
        print(f'{identifier!r}: {status}')
    if any(status.startswith(('unresolved', 'unattributed')) for _, status in report):
        print('Preserve the database and storage directory; investigate the reported entries before retrying.')
        raise SystemExit(1)


if __name__ == '__main__':
    main()


def checkpoint(_name):
    """Named transition boundary for fault-injection tests."""


class QuotaExceeded(Exception):
    pass


class DuplicateDocument(Exception):
    pass


def store(db, owner, name, data, pages, digest, document_id, storage_name, now, session):
    """Persist an upload while holding the lock, with a quota reservation."""
    from api import documents
    import secrets
    op = secrets.token_hex(16)
    stage = op + '.upload'
    created = None
    committed = False
    reserved = False
    with documents.storage_directory() as directory, upload_lock():
        try:
            db.execute('BEGIN IMMEDIATE')
            if db.execute('SELECT 1 FROM documents WHERE owner_id=? AND source_sha256=?', (owner, digest)).fetchone():
                raise DuplicateDocument
            if db.execute('SELECT 1 FROM delete_intents WHERE owner_id=? AND digest=?', (owner, digest)).fetchone():
                raise DuplicateDocument
            if db.execute('SELECT 1 FROM upload_intents WHERE owner_id=? AND digest=?', (owner, digest)).fetchone():
                raise DuplicateDocument
            limits = documents.quota_configuration()
            used = documents.quota_usage(db, directory, owner)
            pending = pending_usage(db, owner)
            if any(used[i] + pending[i] + (1 if i in (0, 2) else len(data)) > limits[i] for i in range(4)):
                raise QuotaExceeded
            db.execute('INSERT INTO upload_intents VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL)',
                       (op, owner, document_id, storage_name, digest, len(data), 'reserved'))
            db.commit()
            reserved = True
            checkpoint('reserved')
            fd = os.open(stage, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
            try:
                created = os.fstat(fd)
                checkpoint('created')
                os.fsync(directory)
                db.execute('BEGIN IMMEDIATE')
                db.execute('UPDATE upload_intents SET device=?, inode=? WHERE op_id=?', (created.st_dev, created.st_ino, op))
                db.commit()
                checkpoint('identity')
                with os.fdopen(fd, 'wb') as file:
                    fd = -1
                    file.write(data)
                    file.flush()
                    os.fsync(file.fileno())
                saved, info = read_stage(directory, stage, digest)
                if len(saved) != len(data) or not documents.same_file(info, created):
                    raise ValueError('Staging verification failed')
                os.link(stage, storage_name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
                if not documents.current_file(directory, storage_name, created):
                    raise ValueError('Published file replaced')
                os.fsync(directory)
                checkpoint('published')
                db.execute('BEGIN IMMEDIATE')
                db.execute('INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                           (document_id, owner, name, storage_name, digest, pages, now, now, session))
                db.execute("UPDATE upload_intents SET state='committed' WHERE op_id=?", (op,))
                db.commit()
                committed = True
                checkpoint('committed')
                if not documents.current_file(directory, stage, created):
                    raise ValueError('Staging file replaced')
                os.unlink(stage, dir_fd=directory)
                os.fsync(directory)
                checkpoint('cleaned')
                db.execute('BEGIN IMMEDIATE')
                db.execute('DELETE FROM upload_intents WHERE op_id=?', (op,))
                db.commit()
            finally:
                if fd != -1:
                    os.close(fd)
        except BaseException:
            db.rollback()
            status = db.execute('SELECT state FROM upload_intents WHERE op_id=?', (op,)).fetchone() if reserved and not committed else None
            existing = db.execute('SELECT 1 FROM documents WHERE id=? OR storage_name=?', (document_id, storage_name)).fetchone() if status else None
            if status == ('reserved',) and existing is None and created is not None:
                # The live creator holds the identity even if its journal update failed.
                # Preserve conflicts and leave the reservation for explicit recovery.
                try:
                    for filename in (stage, storage_name):
                        info = entry(directory, filename)
                        if info is not None:
                            if not matches(info, created.st_dev, created.st_ino):
                                raise ValueError('File identity conflict')
                            os.unlink(filename, dir_fd=directory)
                    os.fsync(directory)
                    db.execute('BEGIN IMMEDIATE')
                    db.execute('DELETE FROM upload_intents WHERE op_id=?', (op,))
                    db.commit()
                except (OSError, ValueError, sqlite3.Error):
                    db.rollback()
            raise


if __name__ == '__main__':
    main()
