import time
import sqlite3

import pytest
from fastapi.testclient import TestClient
from api import accounts
from api.main import app

ORIGIN = {'Origin': 'http://127.0.0.1:3000'}
PASSWORD = 'correct horse battery staple'


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(accounts, 'DB', tmp_path / 'accounts.db')
    with TestClient(app, base_url='http://127.0.0.1:8000') as client:
        yield client


def post(client, action, email='one@example.com', password=PASSWORD, headers=ORIGIN):
    return client.post('/api/account/' + action, json={'email': email, 'password': password}, headers=headers)


def test_signup_login_logout_and_duplicate(client):
    assert post(client, 'signup').status_code == 200
    assert client.get('/api/account/status').json()['email'] == 'one@example.com'
    assert post(client, 'signup').status_code == 400
    assert post(client, 'logout').status_code == 200
    assert client.get('/api/account/status').json()['email'] is None
    assert post(client, 'login', password='wrong password here').status_code == 400
    assert post(client, 'login').status_code == 200


def test_expiry_revocation_and_separate_users(client):
    post(client, 'signup')
    token = client.cookies.get(accounts.COOKIE)
    post(client, 'signup', email='two@example.com')
    assert client.get('/api/account/status').json()['email'] == 'two@example.com'
    client.cookies.set(accounts.COOKIE, token, domain='127.0.0.1', path='/')
    assert client.get('/api/account/status').json()['email'] == 'one@example.com'
    with accounts.connect() as db:
        db.execute('UPDATE sessions SET expires=? WHERE token_hash=?', (int(time.time()) - 1, accounts.digest(token)))
    assert client.get('/api/account/status').json()['email'] is None
    post(client, 'login')
    token = client.cookies.get(accounts.COOKIE)
    post(client, 'logout')
    client.cookies.set(accounts.COOKIE, token, domain='127.0.0.1', path='/')
    assert client.get('/api/account/status').json()['email'] is None


def test_origin_and_throttle(client):
    assert post(client, 'signup', headers={'Origin': 'http://evil.example'}).status_code == 403
    assert post(client, 'signup', headers={}).status_code == 403
    for _ in range(10):
        assert post(client, 'login').status_code == 400
    assert post(client, 'login').status_code == 429


def test_v1_database_migrates_without_losing_accounts(tmp_path, monkeypatch):
    path = tmp_path / 'accounts.db'
    monkeypatch.setattr(accounts, 'DB', path)
    with sqlite3.connect(path) as db:
        db.executescript('''
            CREATE TABLE users (id INTEGER PRIMARY KEY, email TEXT NOT NULL UNIQUE, password TEXT NOT NULL);
            CREATE TABLE sessions (token_hash TEXT PRIMARY KEY, user_id INTEGER NOT NULL REFERENCES users(id), expires INTEGER NOT NULL);
            CREATE TABLE attempts (ip TEXT NOT NULL, created INTEGER NOT NULL);
            CREATE INDEX attempts_ip_time ON attempts(ip, created);
            INSERT INTO users VALUES (42, 'existing@example.com', 'existing-hash');
            PRAGMA user_version=1;
        ''')
    accounts.migrate()
    accounts.migrate()  # Running the migration again must be harmless.
    with accounts.connect() as db:
        assert db.execute('PRAGMA user_version').fetchone()[0] == 4
        assert db.execute('SELECT id, email, password FROM users').fetchone() == (42, 'existing@example.com', 'existing-hash')
        assert db.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='documents'").fetchone()
        with pytest.raises(sqlite3.IntegrityError):
            db.execute('INSERT INTO documents VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)',
                       ('id', 999, 'a.pdf', 'storage', 'hash', 1, 'now', 'now', '{}'))


@pytest.mark.parametrize('payload', [
    b'{"email":"\\ud800@example.com","password":"valid password"}',
    b'{"email":"valid@example.com","password":"valid password\\ud800"}',
    b'[' * 1100 + b'0' + b']' * 1100,
])
def test_malformed_unicode_and_nested_json_are_rejected(client, payload):
    response = client.post('/api/account/signup', content=payload,
                           headers={**ORIGIN, 'Content-Type': 'application/json'})
    assert response.status_code == 400
    assert response.json() == {'error': 'Unable to authenticate'}


def test_account_responses_are_not_cacheable(client):
    response = post(client, 'signup')
    assert response.headers['cache-control'] == 'no-store'
    assert 'httponly' in response.headers['set-cookie'].lower()
    assert 'samesite=strict' in response.headers['set-cookie'].lower()
    assert client.get('/api/account/status').headers['cache-control'] == 'no-store'
    assert post(client, 'logout').headers['cache-control'] == 'no-store'
