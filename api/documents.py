"""Local authenticated document storage; review data remains untrusted on restore."""
import hashlib
import json
import os
import re
import secrets
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import unquote_to_bytes

import pypdfium2 as pdfium
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response

from api import accounts

router = APIRouter(prefix='/api/documents')
MAX_FILE = 10 * 1024 * 1024
MAX_SESSION = 2 * 1024 * 1024


def error(message, status):
    return JSONResponse({'error': message}, status_code=status)


def storage():
    # The database and files share a private, configurable local data directory.
    path = Path(os.environ.get('RTL_DOCUMENT_DIR', str(accounts.DB.parent / 'documents')))
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path, 0o700)
    return path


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
    return db.execute('SELECT id, filename, storage_name, source_sha256, page_count, created_at, updated_at, session_json FROM documents WHERE id=? AND owner_id=?', (document_id, user)).fetchone()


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
            pdf = pdfium.PdfDocument(data)
            try: pages = len(pdf)
            finally: pdf.close()
            if not 1 <= pages <= 30: raise ValueError()
        except Exception:
            return error('Invalid PDF or page count', 400)
        source = hashlib.sha256(data).hexdigest()
        document_id, storage_name = secrets.token_hex(16), secrets.token_hex(32) + '.pdf'
        now = datetime.now(timezone.utc).isoformat()
        session = json.dumps({'schema': 'rtl-evidence-review-session', 'version': 1, 'source_sha256': source, 'page_count': pages, 'groups': []}, separators=(',', ':'))
        path = storage() / storage_name
        created = False
        try:
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            created = True
            with os.fdopen(fd, 'wb') as file:
                file.write(data)
                file.flush()
                os.fsync(file.fileno())
            db.execute('INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)', (document_id, user, name, storage_name, source, pages, now, now, session))
            db.commit()
        except sqlite3.IntegrityError:
            if created: path.unlink(missing_ok=True)
            return error('Document already saved', 409)
        except Exception:
            if created: path.unlink(missing_ok=True)
            raise
        return JSONResponse(public(row(db, user, document_id)), status_code=201)


@router.get('/{document_id}')
def get_document(document_id: str, request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        record = row(db, user, document_id)
        if not record: return error('Not found', 404)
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
            data = (storage() / record[2]).read_bytes()
        except OSError:
            return error('Document unavailable', 500)
        if hashlib.sha256(data).hexdigest() != record[3]: return error('Document integrity check failed', 500)
        return Response(data, media_type='application/pdf', headers={'Cache-Control': 'no-store', 'Content-Disposition': 'attachment; filename="document.pdf"'})


@router.put('/{document_id}/session')
async def save_session(document_id: str, request: Request):
    with accounts.connect() as db:
        user = check(request, db)
        if not isinstance(user, int): return user
        record = row(db, user, document_id)
        if not record: return error('Not found', 404)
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
        if not row(db, user, document_id): return error('Not found', 404)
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
        path = storage() / record[2]
        tombstone = path.with_suffix('.deleting')
        moved = False
        try:
            if path.exists():
                path.rename(tombstone)
                moved = True
            db.execute('DELETE FROM documents WHERE id=? AND owner_id=?', (document_id, user))
            db.commit()
        except (OSError, sqlite3.Error):
            db.rollback()
            if moved:
                tombstone.rename(path)
            return error('Unable to delete document', 500)
        if moved:
            try:
                tombstone.unlink()
            except OSError:
                # The account no longer references the file; an operator must remove it.
                return error('Document removed; file cleanup failed', 500)
        return {'ok': True}
