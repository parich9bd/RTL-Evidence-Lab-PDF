"""Restore a verified local snapshot into a new isolated directory."""
import argparse
import os
import re
import secrets
import sqlite3
from pathlib import Path

from api import accounts, backup, documents


def checkpoint(_name):
    """Fault-injection boundary for restore tests."""


def write_file(directory, name, data):
    fd = os.open(name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
    with os.fdopen(fd, 'wb') as out:
        out.write(data)
        out.flush()
        os.fsync(out.fileno())


def restore(source, destination):
    source, destination = Path(source), Path(destination)
    if (not source.is_absolute() or '..' in source.parts or not destination.is_absolute()
            or '..' in destination.parts or not destination.name):
        raise ValueError('Absolute paths without .. are required')
    storage = Path(os.path.abspath(os.environ.get('RTL_DOCUMENT_DIR', str(accounts.DB.parent / 'documents'))))
    database = Path(os.path.abspath(accounts.DB))
    for path in (source, storage, database):
        if destination == path or path in destination.parents or destination in path.parents:
            raise ValueError('Destination overlaps backup or active storage')
    parent = backup.directory(destination.parent)
    try:
        info = os.fstat(parent)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('Destination parent must be operator-owned and private')
        # Do not reserve a destination for an already invalid backup.
        backup.verify(source)
        os.mkdir(destination.name, 0o700, dir_fd=parent)
        root = os.open(destination.name, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=parent)
        try:
            # Every failure after this point preserves the reserved destination.
            os.mkdir('.staging', 0o700, dir_fd=root)
            stage = os.open('.staging', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
            src = backup.directory(source)
            try:
                os.mkdir('documents', 0o700, dir_fd=stage)
                pdf_in = os.open('documents', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=src)
                pdf_out = os.open('documents', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=stage)
                try:
                    for name in backup.entries(pdf_in):
                        if not re.fullmatch(r'[0-9a-f]{64}\.pdf', name):
                            raise ValueError('Invalid document name')
                        write_file(pdf_out, name, backup.read_file(pdf_in, name, documents.MAX_FILE))
                    os.fsync(pdf_out)
                finally:
                    os.close(pdf_out)
                    os.close(pdf_in)
                write_file(stage, 'accounts.sqlite3', backup.read_file(src, 'accounts.sqlite3', backup.MAX_DB))
                write_file(stage, 'manifest.json', backup.read_file(src, 'manifest.json', backup.MAX_MANIFEST))
            finally:
                os.close(src)
                os.close(stage)
            checkpoint('copied')
            # Validate the actual copied bytes, independently of the earlier source check.
            stage_path = destination / '.staging'
            backup.verify(stage_path)
            checkpoint('verified')
            db_path = stage_path / 'accounts.sqlite3'
            with sqlite3.connect(db_path) as db:
                db.execute('PRAGMA foreign_keys=ON')
                db.execute('BEGIN IMMEDIATE')
                db.execute('DELETE FROM sessions')
                # Random invalidation hashes ensure old passwords cannot regain access.
                for (user_id,) in db.execute('SELECT id FROM users').fetchall():
                    db.execute('UPDATE users SET password=? WHERE id=?', (secrets.token_hex(16) + ':' + secrets.token_hex(32), user_id))
                db.commit()
                pdf_fd = backup.directory(stage_path / 'documents')
                try:
                    backup.validate(db, pdf_fd)
                finally:
                    os.close(pdf_fd)
            with open(db_path, 'rb') as db_file:
                os.fsync(db_file.fileno())
            os.unlink(stage_path / 'manifest.json')
            checkpoint('revoked')
            # Hard links and mkdir are exclusive: no existing entry can be replaced.
            os.link('.staging/accounts.sqlite3', 'accounts.sqlite3', src_dir_fd=root, dst_dir_fd=root, follow_symlinks=False)
            checkpoint('database-published')
            os.mkdir('documents', 0o700, dir_fd=root)
            stage_pdfs = backup.directory(stage_path / 'documents')
            output_pdfs = os.open('documents', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
            try:
                for name in backup.entries(stage_pdfs):
                    os.link(name, name, src_dir_fd=stage_pdfs, dst_dir_fd=output_pdfs, follow_symlinks=False)
                os.fsync(output_pdfs)
                for name in backup.entries(stage_pdfs):
                    os.unlink(name, dir_fd=stage_pdfs)
                os.fsync(stage_pdfs)
            finally:
                os.close(output_pdfs)
                os.close(stage_pdfs)
            os.unlink('.staging/accounts.sqlite3', dir_fd=root)
            os.rmdir('.staging/documents', dir_fd=root)
            os.rmdir('.staging', dir_fd=root)
            os.fsync(root)
            os.fsync(parent)
        finally:
            os.close(root)
    finally:
        os.close(parent)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('source', type=Path, help='absolute path to verified backup')
    parser.add_argument('destination', type=Path, help='new isolated directory')
    args = parser.parse_args()
    restore(args.source, args.destination)
    print('Restore completed; sessions revoked and passwords disabled. Account recovery is required.')


if __name__ == '__main__':
    main()
