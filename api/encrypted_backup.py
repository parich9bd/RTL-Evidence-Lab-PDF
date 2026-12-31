"""Opt-in encrypted packages for verified local snapshots; synthetic use only."""
import argparse
import base64
import binascii
import io
import os
import re
import stat
import sys
import tempfile
import zipfile
from contextlib import contextmanager
from pathlib import Path

from cryptography.fernet import Fernet, InvalidToken

from api import accounts, backup, documents, restore

# Fernet holds both plaintext and ciphertext in memory. Do not silently truncate.
MAX_PLAINTEXT = 64 * 1024 * 1024
MAX_TOKEN = ((MAX_PLAINTEXT + 128) * 4 // 3) + 128


def checkpoint(_name):
    """Fault-injection boundary."""


def private_directory(path):
    fd = backup.directory(path)
    info = os.fstat(fd)
    if info.st_uid != os.getuid() or info.st_mode & 0o077:
        os.close(fd)
        raise ValueError('Directory must be operator-owned and private')
    return fd


def key_from_file(path):
    path = Path(path)
    parent = private_directory(path.parent)
    try:
        fd = os.open(path.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=parent)
        try:
            info = os.fstat(fd)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_mode & 0o077 or info.st_nlink != 1 or info.st_size != 44:
                raise ValueError('Unsafe key file')
            value = os.read(fd, 45)
            if len(value) != 44 or not re.fullmatch(rb'[A-Za-z0-9_-]{43}=', value):
                raise ValueError('Invalid key file')
            return Fernet(value)
        finally:
            os.close(fd)
    finally:
        os.close(parent)


def snapshot_bytes(path):
    backup.verify(path)
    root = backup.directory(path)
    try:
        docs = os.open('documents', os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=root)
        try:
            names = sorted(backup.entries(docs))
            entries = [('accounts.sqlite3', root, backup.MAX_DB), ('manifest.json', root, backup.MAX_MANIFEST)]
            entries += [('documents/' + name, docs, documents.MAX_FILE) for name in names]
            output = io.BytesIO()
            with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_STORED) as archive:
                for name, fd, limit in entries:
                    if name.startswith('documents/') and not re.fullmatch(r'documents/[0-9a-f]{64}\.pdf', name):
                        raise ValueError('Invalid document name')
                    data = backup.read_file(fd, name.split('/')[-1], min(limit, MAX_PLAINTEXT))
                    if output.tell() + len(data) + 1024 > MAX_PLAINTEXT:
                        raise ValueError('Snapshot exceeds encrypted package limit')
                    archive.writestr(name, data)
            if output.tell() > MAX_PLAINTEXT:
                raise ValueError('Snapshot exceeds encrypted package limit')
            return output.getvalue()
        finally:
            os.close(docs)
    finally:
        os.close(root)


def create(source, destination, key):
    source, destination = Path(source), Path(destination)
    if not destination.is_absolute() or '..' in destination.parts or not destination.name:
        raise ValueError('Invalid destination')
    storage = Path(os.path.abspath(os.environ.get('RTL_DOCUMENT_DIR', str(accounts.DB.parent / 'documents'))))
    database = Path(os.path.abspath(accounts.DB))
    for path in (source, storage, database):
        if destination == path or path in destination.parents or destination in path.parents:
            raise ValueError('Destination overlaps source or live storage')
    parent = private_directory(destination.parent)
    try:
        data = snapshot_bytes(source)
        with payload_stage(data, destination.parent):
            pass
        token = key.encrypt(data)
        checkpoint('encrypted')
        fd = os.open(destination.name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=parent)
        identity = os.fstat(fd)
        try:
            with os.fdopen(fd, 'wb') as out:
                out.write(token)
                out.flush()
                os.fsync(out.fileno())
            os.fsync(parent)
        except BaseException:
            current = os.stat(destination.name, dir_fd=parent, follow_symlinks=False)
            if (identity.st_dev, identity.st_ino) == (current.st_dev, current.st_ino):
                os.unlink(destination.name, dir_fd=parent)
            raise
    finally:
        os.close(parent)


def unpack(data, stage, created):
    if len(data) > MAX_PLAINTEXT:
        raise ValueError('Package exceeds plaintext limit')
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        members = archive.infolist()
        if len(members) > backup.MAX_FILES + 2:
            raise ValueError('Too many entries')
        names = set()
        for item in members:
            name = item.filename
            if (name in names or item.is_dir() or item.compress_type != zipfile.ZIP_STORED
                    or item.flag_bits & 1 or stat.S_ISLNK(item.external_attr >> 16)):
                raise ValueError('Invalid archive entry')
            names.add(name)
            if name in ('accounts.sqlite3', 'manifest.json'):
                limit = backup.MAX_DB if name == 'accounts.sqlite3' else backup.MAX_MANIFEST
            elif re.fullmatch(r'documents/[0-9a-f]{64}\.pdf', name):
                limit = documents.MAX_FILE
            else:
                raise ValueError('Unexpected archive entry')
            if item.file_size > limit or item.compress_size != item.file_size:
                raise ValueError('Invalid archive entry size')
        if not {'accounts.sqlite3', 'manifest.json'} <= names or sum(i.file_size for i in members) > MAX_PLAINTEXT:
            raise ValueError('Incomplete or oversized archive')
        (stage / 'documents').mkdir(mode=0o700)
        created['documents'] = os.lstat(stage / 'documents')
        for item in members:
            content = archive.read(item)
            if len(content) != item.file_size:
                raise ValueError('Invalid archive content')
            target = stage / item.filename
            fd = os.open(target, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
            created[item.filename] = os.fstat(fd)
            with os.fdopen(fd, 'wb') as out:
                out.write(content)
    backup.verify(stage)


@contextmanager
def payload_stage(data, staging_parent):
    staging_parent = Path(staging_parent)
    storage = Path(os.path.abspath(os.environ.get('RTL_DOCUMENT_DIR', str(accounts.DB.parent / 'documents'))))
    if staging_parent == storage or storage in staging_parent.parents:
        raise ValueError('Staging overlaps live document storage')
    parent = private_directory(staging_parent)
    try:
        if {'accounts.sqlite3', 'manifest.json', 'documents'} <= backup.entries(parent):
            raise ValueError('Staging parent is a snapshot')
    finally:
        os.close(parent)
    stage = Path(tempfile.mkdtemp(prefix='.rtl-decrypt-', dir=staging_parent))
    created = {}
    try:
        checkpoint('staging-created')
        unpack(data, stage, created)
        checkpoint('verified')
        yield stage
    finally:
        # Remove only entries created by this invocation that still have their original identity.
        try:
            for name, original in reversed(list(created.items())):
                item = stage / name
                try:
                    current = os.lstat(item)
                    if (current.st_dev, current.st_ino) != (original.st_dev, original.st_ino):
                        continue
                    if stat.S_ISDIR(original.st_mode):
                        item.rmdir()
                    elif stat.S_ISREG(current.st_mode) and current.st_nlink == 1:
                        item.unlink()
                except OSError:
                    pass
            stage.rmdir()
        except OSError:
            print(f'Plaintext staging retained for inspection: {stage}', file=sys.stderr)


@contextmanager
def verified_stage(package, staging_parent, key):
    package, staging_parent = Path(package), Path(staging_parent)
    parent = private_directory(package.parent)
    try:
        token = backup.read_file(parent, package.name, MAX_TOKEN)
    finally:
        os.close(parent)
    try:
        raw = base64.b64decode(token, altchars=b'-_', validate=True)
        if base64.urlsafe_b64encode(raw) != token:
            raise ValueError('Non-canonical package')
        data = key.decrypt(token)
    except (InvalidToken, binascii.Error):
        raise ValueError('Package authentication failed') from None
    with payload_stage(data, staging_parent) as stage:
        yield stage


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=('create', 'verify', 'restore'))
    parser.add_argument('source', type=Path, help='snapshot for create; encrypted package otherwise')
    parser.add_argument('--key-file', type=Path, required=True)
    parser.add_argument('--destination', type=Path, help='new package or restore destination')
    parser.add_argument('--staging-parent', type=Path, help='private directory for temporary plaintext')
    args = parser.parse_args()
    if (args.action in ('create', 'restore')) != (args.destination is not None):
        parser.error('create and restore require --destination; verify does not')
    if (args.action in ('verify', 'restore')) != (args.staging_parent is not None):
        parser.error('verify and restore require --staging-parent')
    try:
        key = key_from_file(args.key_file)
        if args.action == 'create':
            create(args.source, args.destination, key)
        else:
            if args.action == 'restore':
                destination = args.destination
                if destination == args.source or args.source in destination.parents or destination in args.source.parents:
                    raise ValueError('Destination overlaps package')
            with verified_stage(args.source, args.staging_parent, key) as stage:
                if args.action == 'restore':
                    restore.restore(stage, args.destination)
        print('Encrypted backup ' + {'create': 'created', 'verify': 'verified', 'restore': 'restored'}[args.action])
    except (ValueError, OSError, zipfile.BadZipFile):
        parser.exit(1, 'Encrypted backup operation failed; inspect inputs and paths.\n')


if __name__ == '__main__':
    main()
