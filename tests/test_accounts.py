import time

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
