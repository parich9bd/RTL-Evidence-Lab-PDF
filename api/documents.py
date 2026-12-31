"""Local authenticated document storage; review data remains untrusted on restore."""
import hashlib
import json
import os
import re
import secrets
import sqlite3
import stat
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote_to_bytes

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from api import accounts
from api.pdf_backend import run_pdf
from api.pdf_process import PDFError

router = APIRouter(prefix='/api/documents')
MAX_FILE = 10 * 1024 * 1024
MAX_SESSION = 2 * 1024 * 1024

# Limits are deliberately bounded even when an operator configures them.
def quota_configuration():
    settings = (
        ('RTL_DOCUMENT_ACCOUNT_COUNT', 100, 10000),
        ('RTL_DOCUMENT_ACCOUNT_BYTES', 100 * 1024 * 1024, 10 * 1024**3),
        ('RTL_DOCUMENT_GLOBAL_COUNT', 1000, 10000),
        ('RTL_DOCUMENT_GLOBAL_BYTES', 1024**3, 10 * 1024**3),
    )
    values = []
    for name, default, maximum in settings:
        raw = os.environ.get(name, str(default))
        if not re.fullmatch(r'[0-9]{1,11}', raw) or not 1 <= int(raw) <= maximum:
            raise ValueError(f'Invalid {name}')
        values.append(int(raw))
    if values[0] > values[2] or values[1] > values[3]:
        raise ValueError('Account quota cannot exceed global quota')
    return tuple(values)


def quota_usage(db, directory, user):
    account_count = account_bytes = global_count = global_bytes = 0
    records = db.execute('SELECT id, filename, storage_name, source_sha256, page_count, created_at, updated_at, session_json, owner_id FROM documents')
    for record in records:
        size = len(read_verified(directory, record)[0])
        global_count += 1
        global_bytes += size
        if record[8] == user:
            account_count += 1
            account_bytes += size
    return account_count, account_bytes, global_count, global_bytes


def error(message, status):
    return JSONResponse({'error': message}, status_code=status)


@contextmanager
def storage_directory():
    """Walk the configured path without following symlinks and pin the directory."""
    if not all(hasattr(os, flag) for flag in ('O_DIRECTORY', 'O_NOFOLLOW')):
        raise OSError('Secure directory access is unavailable')
    path = Path(os.environ.get('RTL_DOCUMENT_DIR', str(accounts.DB.parent / 'documents')))
    if '..' in path.parts or not path.parts or os.path.abspath(path) == '/':
        raise ValueError('Invalid storage directory')
    path = Path(os.path.abspath(path))
    flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    fd = os.open('/', flags)
    try:
        for part in path.parts[1:]:
            try:
                child = os.open(part, flags, dir_fd=fd)
            except FileNotFoundError:
                try:
                    os.mkdir(part, 0o700, dir_fd=fd)
                except FileExistsError:
                    pass
                child = os.open(part, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        os.fchmod(fd, 0o700)
        yield fd
    finally:
        os.close(fd)


def same_file(a, b):
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


def current_file(directory, name, opened):
    current = os.stat(name, dir_fd=directory, follow_symlinks=False)
    return stat.S_ISREG(current.st_mode) and same_file(current, opened)


def owner(request, db):
    token = request.cookies.get(accounts.COOKIE, '')
    if not token or len(token) > 256:
        return None
    import time
    return db.execute('SELECT user_id FROM sessions WHERE token_hash=? AND expires>?',
                      (accounts.digest(token), int(time.time()))).fetchone()


def check(request, db):
    if request.headers.get('origin') not in accounts.ORIGINS:
        return error('Invalid origin', 403)
    user = owner(request, db)
    return user[0] if user else error('Authentication required', 401)


def row(db, user, document_id):
    if not re.fullmatch(r'[0-9a-f]{32}', document_id):
        return None
    return db.execute('SELECT id, filename, storage_name, source_sha256, page_count, created_at, updated_at, session_json FROM documents WHERE id=? AND owner_id=?', (document_id, user)).fetchone()


def read_verified(directory, record):
    name, expected = record[2], record[3]
    if not isinstance(name, str) or not re.fullmatch(r'[0-9a-f]{64}\.pdf', name):
        raise ValueError('Invalid storage name')
    if not isinstance(expected, str) or not re.fullmatch(r'[0-9a-f]{64}', expected):
        raise ValueError('Invalid digest')
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        info = os.fstat(fd)
        if not stat.S_ISREG(info.st_mode):
            raise ValueError('Invalid storage file')
        with os.fdopen(fd, 'rb') as file:
            fd = -1
            data = file.read(10 * 1024 * 1024 + 1)
        if (len(data) > 10 * 1024 * 1024 or hashlib.sha256(data).hexdigest() != expected
                or not current_file(directory, name, info)):
            raise ValueError('Document integrity check failed')
        return data, info
    finally:
        if fd != -1:
            os.close(fd)


def verified_bytes(record):
    with storage_directory() as directory:
        return read_verified(directory, record)[0]


def integrity_error(record):
    try:
        verified_bytes(record)
    except (OSError, ValueError):
        return error('Document unavailable or integrity check failed', 500)
    return None

def metadata(record):
    return dict(zip(('id', 'filename', 'storage_name', 'source_sha256', 'page_count', 'created_at', 'updated_at', 'session_json'), record))


def public(record):
    data = metadata(record)
    del data['storage_name']
    del data['session_json']
    return data


def filename(value):
    return isinstance(value, str) and 0 < len(value) <= 255 and value not in ('.', '..') and not any(c in value for c in '/\\\x00') and not any(ord(c) < 32 for c in value)


async def body(request, limit):
    result = bytearray()
    async for chunk in request.stream():
        result.extend(chunk)
        if len(result) > limit:
            raise OverflowError
    return bytes(result)


def session_data(raw, source, pages):
    def invalid_constant(_):
        raise ValueError('Invalid JSON number')
    data = json.loads(raw, parse_constant=invalid_constant)
    if (not isinstance(data, dict) or set(data) != {'schema', 'version', 'source_sha256', 'page_count', 'groups'}
            or data['schema'] != 'rtl-evidence-review-session' or type(data['version']) is not int or data['version'] != 1
            or data['source_sha256'] != source or type(data['page_count']) is not int or data['page_count'] != pages
            or not isinstance(data['groups'], list) or len(data['groups']) > 500):
        raise ValueError('Invalid session')
    for group in data['groups']:
        if (not isinstance(group, dict) or set(group) != {'id', 'page', 'glyphs', 'original', 'value', 'header', 'assertions', 'decision', 'history', 'imported', 'proposed_header', 'uncertainty'}
                or type(group['page']) is not int or not 1 <= group['page'] <= pages
                or group['decision'] not in ('unreviewed', 'approved', 'rejected')
                or type(group['assertions']) is not bool or type(group['imported']) is not bool
                or not isinstance(group['history'], list) or len(group['history']) > 200
                or any(not isinstance(group[k], str) or len(group[k]) > 10000 for k in ('id', 'original', 'value', 'proposed_header', 'uncertainty'))
                or any(not isinstance(group[k], list) or len(group[k]) > 1000 for k in ('glyphs', 'header'))):
            raise ValueError('Invalid session group')
        if not re.fullmatch(r'[0-9a-fA-F-]{36}', group['id']) or group['uncertainty'] not in ('reviewer_asserted', 'unresolved'):
            raise ValueError('Invalid group')
        for glyph in group['glyphs'] + group['header']:
            if (not isinstance(glyph, dict) or set(glyph) != {'id', 'text', 'bbox', 'provenance'}
                    or not isinstance(glyph['id'], str) or len(glyph['id']) > 160
                    or not isinstance(glyph['text'], str) or len(glyph['text']) > 10000
                    or not isinstance(glyph['bbox'], list) or len(glyph['bbox']) != 4
                    or any(type(n) not in (int, float) for n in glyph['bbox'])
                    or not isinstance(glyph['provenance'], dict)
                    or set(glyph['provenance']) != {'engine', 'object_index'}
                    or not isinstance(glyph['provenance']['engine'], str)
                    or type(glyph['provenance']['object_index']) is not int):
                raise ValueError('Invalid glyph')
        for event in group['history']:
            if (not isinstance(event, dict) or set(event) != {'at', 'action', 'decision', 'value', 'header_ids', 'assertions'}
                    or not isinstance(event['at'], str) or len(event['at']) > 40
                    or event['action'] not in ('proposed', 'edited', 'linked_header', 'asserted', 'accepted', 'rejected', 'restored', 'imported_snapshot')
                    or event['decision'] not in ('unreviewed', 'approved', 'rejected')
                    or not isinstance(event['value'], str) or len(event['value']) > 10000
                    or type(event['assertions']) is not bool or not isinstance(event['header_ids'], list)
                    or len(event['header_ids']) > 1000 or any(not isinstance(i, str) or len(i) > 160 for i in event['header_ids'])):
                raise ValueError('Invalid history')
        # The client must additionally verify all evidence against freshly extracted PDF glyphs.
    return data


@router.get('')
def list_documents(request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        records = db.execute('SELECT id, filename, storage_name, source_sha256, page_count, created_at, updated_at, session_json FROM documents WHERE owner_id=? ORDER BY updated_at DESC', (user,)).fetchall()
        for record in records:
            failure = integrity_error(record)
            if failure: return failure
        return {'documents': [public(record) for record in records]}


@router.post('')
async def upload(request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        encoded = request.headers.get('x-filename-encoded')
        try:
            if encoded is not None:
                if re.search(r'%(?![0-9A-Fa-f]{2})', encoded): raise ValueError()
                name = unquote_to_bytes(encoded).decode('utf-8', errors='strict')
            else:
                name = request.headers.get('x-filename', '')
        except (ValueError, UnicodeDecodeError):
            return error('Invalid filename encoding', 400)
        if not filename(name) or request.headers.get('content-type', '').split(';')[0] != 'application/pdf':
            return error('Invalid filename or content type', 400)
        try:
            data = await body(request, MAX_FILE)
        except OverflowError:
            return error('PDF exceeds 10 MiB', 413)
        if not data.startswith(b'%PDF-'): return error('Invalid PDF', 400)
        try:
            pages = (await run_pdf(data, 'count'))['page_count']
        except PDFError:
            return error('Invalid PDF or page count', 400)
        source = hashlib.sha256(data).hexdigest()
        document_id, storage_name = secrets.token_hex(16), secrets.token_hex(32) + '.pdf'
        now = datetime.now(timezone.utc).isoformat()
        session = json.dumps({'schema': 'rtl-evidence-review-session', 'version': 1, 'source_sha256': source, 'page_count': pages, 'groups': []}, separators=(',', ':'))
        try:
            limits = quota_configuration()
            db.execute('BEGIN IMMEDIATE')
            # Preserve the existing duplicate-upload response, even when a file is damaged.
            if db.execute('SELECT 1 FROM documents WHERE owner_id=? AND source_sha256=?', (user, source)).fetchone():
                return error('Document already saved', 409)
            with storage_directory() as directory:
                usage = quota_usage(db, directory, user)
                if (usage[0] + 1 > limits[0] or usage[1] + len(data) > limits[1]
                        or usage[2] + 1 > limits[2] or usage[3] + len(data) > limits[3]):
                    return error('Document storage quota exceeded', 413)
                fd = os.open(storage_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600, dir_fd=directory)
                try:
                    info = os.fstat(fd)
                except BaseException:
                    os.close(fd)
                    os.unlink(storage_name, dir_fd=directory)
                    raise
                try:
                    with os.fdopen(fd, 'wb') as file:
                        file.write(data)
                        file.flush()
                        os.fsync(file.fileno())
                    if not current_file(directory, storage_name, info):
                        raise ValueError('Document file replaced')
                    saved, _ = read_verified(directory, (document_id, name, storage_name, source))
                    if len(saved) != len(data):
                        raise ValueError('Document size mismatch')
                    db.execute('INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (document_id, user, name, storage_name, source, pages, now, now, session))
                    db.commit()
                except BaseException:
                    try:
                        if current_file(directory, storage_name, info):
                            os.unlink(storage_name, dir_fd=directory)
                    except OSError:
                        pass
                    raise
        except sqlite3.IntegrityError:
            return error('Document already saved', 409)
        except (OSError, ValueError, sqlite3.Error):
            return error('Unable to save document', 500)
        return JSONResponse(public(row(db, user, document_id)), status_code=201)


@router.get('/{document_id}')
def get_document(document_id: str, request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        record = row(db, user, document_id)
        if not record: return error('Not found', 404)
        failure = integrity_error(record)
        if failure: return failure
        data = public(record)
        session = json.loads(record[7])
        for group in session['groups']:
            # Preserve the original decision in history; only a fresh review can approve it.
            group['history'] = (group['history'] + [{'at': datetime.now(timezone.utc).isoformat(), 'action': 'imported_snapshot', 'decision': group['decision'], 'value': group['value'], 'header_ids': [g['id'] for g in group['header']], 'assertions': group['assertions']}])[-200:]
            group['decision'] = 'rejected' if group['decision'] == 'rejected' else 'unreviewed'
            group['assertions'] = False
            group['uncertainty'] = 'unresolved'
            group['imported'] = True
        data['session'] = session
        return data


@router.get('/{document_id}/download')
def download(document_id: str, request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        record = row(db, user, document_id)
        if not record: return error('Not found', 404)
        try:
            data = verified_bytes(record)
        except (OSError, ValueError):
            return error('Document unavailable or integrity check failed', 500)
        return Response(data, media_type='application/pdf', headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="document.pdf"'})


@router.put('/{document_id}/session')
async def save_session(document_id: str, request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        record = row(db, user, document_id)
        if not record: return error('Not found', 404)
        failure = integrity_error(record)
        if failure: return failure
        if request.headers.get('content-type', '').split(';')[0] != 'application/json': return error('Invalid content type', 400)
        try:
            raw = await body(request, MAX_SESSION)
            data = session_data(raw, record[3], record[4])
        except OverflowError: return error('Session exceeds 2 MiB', 413)
        except (ValueError, TypeError, UnicodeError, RecursionError): return error('Invalid session', 400)
        db.execute('UPDATE documents SET session_json=?, updated_at=? WHERE id=? AND owner_id=?', (json.dumps(data, ensure_ascii=True, allow_nan=False), datetime.now(timezone.utc).isoformat(), document_id, user))
        return {'ok': True}


@router.patch('/{document_id}')
async def rename(document_id: str, request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        record = row(db, user, document_id)
        if not record: return error('Not found', 404)
        failure = integrity_error(record)
        if failure: return failure
        if request.headers.get('content-type', '').split(';')[0] != 'application/json': return error('Invalid content type', 400)
        try:
            data = json.loads(await body(request, 4096))
            if not isinstance(data, dict) or set(data) != {'filename'} or not filename(data['filename']): raise ValueError()
        except (ValueError, UnicodeError, OverflowError, RecursionError): return error('Invalid filename', 400)
        db.execute('UPDATE documents SET filename=?, updated_at=? WHERE id=? AND owner_id=?', (data['filename'], datetime.now(timezone.utc).isoformat(), document_id, user))
        return public(row(db, user, document_id))


@router.delete('/{document_id}')
def delete(document_id: str, request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        db.execute('BEGIN IMMEDIATE')
        record = row(db, user, document_id)
        if not record: return error('Not found', 404)
        try:
            with storage_directory() as directory:
                _, info = read_verified(directory, record)
                name = record[2]
                tombstone = secrets.token_hex(32) + '.deleting'
                # The directory must be private to the service identity. Identity checks
                # also detect replacement by cooperating callers and accidental changes.
                if not current_file(directory, name, info):
                    raise ValueError('Document file replaced')
                # link() fails if the destination exists, unlike portable rename().
                os.link(name, tombstone, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
                if not current_file(directory, tombstone, info) or not current_file(directory, name, info):
                    raise ValueError('Document file replaced during deletion')
                os.unlink(name, dir_fd=directory)
                try:
                    db.execute('DELETE FROM documents WHERE id=? AND owner_id=?', (document_id, user))
                    db.commit()
                except sqlite3.Error:
                    db.rollback()
                    # Do not overwrite another entry during rollback.
                    try:
                        os.link(tombstone, name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
                        os.unlink(tombstone, dir_fd=directory)
                    except OSError:
                        pass
                    raise
                if not current_file(directory, tombstone, info):
                    raise ValueError('Document file replaced during cleanup')
                os.unlink(tombstone, dir_fd=directory)
        except (OSError, ValueError, sqlite3.Error):
            return error('Unable to delete document', 500)
        return {'ok': True}
