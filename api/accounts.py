"""Local-only account store. Run `python -m api.accounts` to bootstrap/migrate."""
import hashlib
import hmac
import os
import secrets
import sqlite3
import time
from pathlib import Path

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

DB = Path(os.environ.get('RTL_ACCOUNT_DB', 'var/accounts.sqlite3'))
ORIGINS = {f'http://{host}:{port}' for host in ('localhost', '127.0.0.1') for port in (os.environ.get('RTL_FRONTEND_PORT', '3000'), '13000')}
COOKIE = 'rtl_session'
LIFETIME = 60 * 60 * 24
router = APIRouter(prefix='/api/account')


def connect(path=None):
    db = sqlite3.connect(path if path is not None else DB, timeout=10, uri=path is not None)
    db.execute('PRAGMA foreign_keys=ON')
    mode = db.execute('PRAGMA journal_mode').fetchone()[0].lower()
    if mode not in ('delete', 'wal'):
        db.close()
        raise RuntimeError('Unsupported SQLite journal mode')
    db.execute('PRAGMA synchronous=EXTRA')
    if db.execute('PRAGMA synchronous').fetchone()[0] != 3:
        db.close()
        raise RuntimeError('SQLite durability setting unavailable')
    return db


def migrate():
    DB.parent.mkdir(parents=True, exist_ok=True)
    with connect() as db:
        # Read and migrate under the same cross-process write lock.
        db.execute('BEGIN IMMEDIATE')
        version = db.execute('PRAGMA user_version').fetchone()[0]
        if version > 4:
            raise RuntimeError('Account database is newer than this application')
        if version == 0:
            db.execute('CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL)')
            db.execute('CREATE TABLE sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires INTEGER NOT NULL)')
            db.execute('CREATE TABLE attempts (ip TEXT NOT NULL, created INTEGER NOT NULL)')
            db.execute('CREATE INDEX attempts_ip_time ON attempts(ip, created)')
            db.execute('PRAGMA user_version=1')
            version = 1
        if version == 1:
            db.execute('''CREATE TABLE documents (
                    id TEXT PRIMARY KEY,
                    owner_id INTEGER NOT NULL REFERENCES users(id),
                    filename TEXT NOT NULL,
                    storage_name TEXT NOT NULL UNIQUE,
                    source_sha256 TEXT NOT NULL,
                    page_count INTEGER NOT NULL CHECK (page_count BETWEEN 1 AND 30),
                    created_at TEXT NOT NULL,
                    updated_at TEXT NOT NULL,
                    session_json TEXT NOT NULL,
                    UNIQUE(owner_id, source_sha256)
                )''')
            db.execute('CREATE INDEX documents_owner ON documents(owner_id)')
            db.execute('PRAGMA user_version=2')
            version = 2
        if version == 2:
            db.execute('''CREATE TABLE upload_intents (
                    op_id TEXT PRIMARY KEY, owner_id INTEGER NOT NULL REFERENCES users(id),
                    document_id TEXT NOT NULL UNIQUE, storage_name TEXT NOT NULL UNIQUE,
                    digest TEXT NOT NULL, byte_count INTEGER NOT NULL,
                    state TEXT NOT NULL, device INTEGER, inode INTEGER
                )''')
            db.execute('PRAGMA user_version=3')
            version = 3
        if version == 3:
            db.execute('''CREATE TABLE delete_intents (
                    op_id TEXT PRIMARY KEY, version INTEGER NOT NULL,
                    owner_id INTEGER NOT NULL REFERENCES users(id), document_id TEXT NOT NULL UNIQUE,
                    storage_name TEXT NOT NULL UNIQUE, tombstone TEXT NOT NULL UNIQUE,
                    digest TEXT NOT NULL, byte_count INTEGER NOT NULL,
                    device INTEGER NOT NULL, inode INTEGER NOT NULL, state TEXT NOT NULL
                )''')
            db.execute('PRAGMA user_version=4')
    os.chmod(DB, 0o600)


def valid_password(password):
    if not isinstance(password, str) or not 12 <= len(password) <= 128:
        return False
    try:
        password.encode('utf-8')
    except UnicodeEncodeError:
        return False
    return True


def password_hash(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    value = hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)
    return f'{salt.hex()}:{value.hex()}'


def verify(password, encoded):
    try:
        salt, _ = encoded.split(':')
        return hmac.compare_digest(password_hash(password, bytes.fromhex(salt)), encoded)
    except (ValueError, TypeError):
        return False


def digest(token):
    return hashlib.sha256(token.encode()).hexdigest()


def reject():
    return JSONResponse({'error': 'Unable to authenticate'}, status_code=400)


def allowed(request):
    return request.headers.get('origin') in ORIGINS and request.headers.get('content-type', '').split(';')[0] == 'application/json'


def current(request, db):
    token = request.cookies.get(COOKIE, '')
    if not token or len(token) > 256:
        return None
    return db.execute('SELECT users.email FROM sessions JOIN users ON users.id=sessions.user_id WHERE token_hash=? AND expires>?', (digest(token), int(time.time()))).fetchone()


@router.get('/status')
def status(request: Request):
    with connect() as db:
        user = current(request, db)
    return {'email': user[0] if user else None, 'plan': 'free' if user else None}


@router.post('/{action}')
async def account(action: str, request: Request):
    if action not in ('signup', 'login', 'logout'):
        return JSONResponse({'error': 'Not found'}, status_code=404)
    if not allowed(request):
        return JSONResponse({'error': 'Invalid origin or content type'}, status_code=403)
    if action == 'logout':
        with connect() as db:
            token = request.cookies.get(COOKIE, '')
            if len(token) <= 256:
                db.execute('DELETE FROM sessions WHERE token_hash=?', (digest(token),))
        response = JSONResponse({'ok': True})
        response.delete_cookie(COOKIE, httponly=True, samesite='strict')
        return response
    # Bound request size before JSON parsing.
    body = bytearray()
    async for chunk in request.stream():
        body.extend(chunk)
        if len(body) > 4096:
            return reject()
    try:
        import json
        data = json.loads(body)
        email = data['email'].strip().lower()
        password = data['password']
        if not isinstance(email, str) or not isinstance(password, str) or not 3 <= len(email) <= 254 or email.count('@') != 1 or any(c.isspace() for c in email) or not valid_password(password):
            return reject()
        email.encode('utf-8')
    except (ValueError, KeyError, TypeError, AttributeError, RecursionError):
        return reject()
    now = int(time.time())
    ip = request.client.host if request.client else 'unknown'
    with connect() as db:
        db.execute('BEGIN IMMEDIATE')
        db.execute('DELETE FROM attempts WHERE created < ?', (now - 900,))
        count = db.execute('SELECT COUNT(*) FROM attempts WHERE ip=?', (ip,)).fetchone()[0]
        if count >= 10:
            return JSONResponse({'error': 'Too many attempts. Try again in 15 minutes.'}, status_code=429)
        db.execute('INSERT INTO attempts VALUES (?, ?)', (ip, now))
        row = db.execute('SELECT id, password FROM users WHERE email=?', (email,)).fetchone()
        if action == 'signup':
            hashed = password_hash(password)
            if row:
                return reject()
            cursor = db.execute('INSERT INTO users(email, password) VALUES (?, ?)', (email, hashed))
            user_id = cursor.lastrowid
        else:
            encoded = row[1] if row else '00000000000000000000000000000000:' + '00' * 32
            if not verify(password, encoded) or not row:
                return reject()
            user_id = row[0]
        token = secrets.token_urlsafe(32)
        db.execute('DELETE FROM sessions WHERE expires <= ?', (now,))
        db.execute('INSERT INTO sessions VALUES (?, ?, ?)', (digest(token), user_id, now + LIFETIME))
    response = JSONResponse({'email': email, 'plan': 'free'})
    response.set_cookie(COOKIE, token, max_age=LIFETIME, httponly=True, samesite='strict', secure=False, path='/')
    return response


if __name__ == '__main__':
    migrate()
    print(f'Account database ready: {DB}')
