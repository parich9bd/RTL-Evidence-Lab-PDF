"""Offline, trusted-operator recovery of one disabled account in a local restore."""
import argparse
import getpass
import os
import re
import stat
import sqlite3
import sys
import warnings
from pathlib import Path

from api import accounts, backup, release_preflight


def recover(root, user_id, email, password):
    if release_preflight.hosted_requested():
        raise ValueError('Hosted mode is not supported')
    if type(user_id) is not int or user_id <= 0 or not isinstance(email, str) or not accounts.valid_password(password):
        raise ValueError('Invalid recovery input')
    root = Path(root)
    directory = backup.directory(root)
    try:
        info = os.fstat(directory)
        if info.st_uid != os.getuid() or info.st_mode & 0o077:
            raise ValueError('Restore directory must be operator-owned and private')
        if backup.entries(directory) != {'accounts.sqlite3', 'documents'}:
            raise ValueError('Restore directory is incomplete or has unexpected entries')
        docs = os.open('documents', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
        try:
            doc_info = os.fstat(docs)
            if doc_info.st_uid != os.getuid() or doc_info.st_mode & 0o077:
                raise ValueError('Document directory must be operator-owned and private')
        finally:
            os.close(docs)
        fd = os.open('accounts.sqlite3', os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
        try:
            db_info = os.fstat(fd)
            if (not stat.S_ISREG(db_info.st_mode) or db_info.st_uid != os.getuid()
                    or db_info.st_mode & 0o077 or db_info.st_nlink != 1):
                raise ValueError('Unsafe database file')
            uri = (root / 'accounts.sqlite3').as_uri() + '?mode=rw'
            with accounts.connect(uri) as db:
                db.execute('BEGIN IMMEDIATE')
                current = os.stat('accounts.sqlite3', dir_fd=directory, follow_symlinks=False)
                if (current.st_dev, current.st_ino) != (db_info.st_dev, db_info.st_ino):
                    raise ValueError('Database changed')
                rows = db.execute('SELECT id, email, password FROM users WHERE id=? OR email=?', (user_id, email)).fetchall()
                if (len(rows) != 1 or rows[0][0] != user_id or rows[0][1] != email
                        or not isinstance(rows[0][2], str)
                        or not re.fullmatch(r'disabled:[0-9a-f]{64}', rows[0][2])):
                    raise ValueError('Account is missing, ambiguous or not disabled by restore')
                encoded = accounts.password_hash(password)
                db.execute('UPDATE users SET password=? WHERE id=?', (encoded, user_id))
                db.execute('DELETE FROM sessions WHERE user_id=?', (user_id,))
        finally:
            os.close(fd)
    finally:
        os.close(directory)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('restore_directory', type=Path, help='absolute path to completed isolated restore')
    parser.add_argument('--user-id', type=int, required=True)
    parser.add_argument('--email', required=True, help='exact stored email')
    parser.add_argument('--identity-verified', action='store_true', required=True,
                        help='attest that identity was verified outside this tool')
    args = parser.parse_args()
    if not sys.stdin.isatty():
        parser.error('An interactive terminal is required')
    try:
        with warnings.catch_warnings():
            warnings.simplefilter('error', getpass.GetPassWarning)
            password = getpass.getpass('New password: ')
            confirmation = getpass.getpass('Confirm new password: ')
        if password != confirmation:
            raise ValueError('Passwords do not match')
        recover(args.restore_directory, args.user_id, args.email, password)
    except (ValueError, OSError, sqlite3.Error, getpass.GetPassWarning):
        print('Recovery failed; check the inputs and restore directory.', file=sys.stderr)
        return 1
    print('Account recovered. Sign in with the new password.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
