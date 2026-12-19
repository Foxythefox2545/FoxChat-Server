from app.database import SessionLocal
from app.models import Account


def credentials(username='fox_tester', password='Correct-Horse-123'):
    return {'username': username, 'password': password}


def test_health_endpoint(client):
    response = client.get('/health')
    assert response.status_code == 200
    assert response.json()['status'] == 'ok'


def test_register_account(client):
    response = client.post('/api/v1/accounts/register', json=credentials())
    assert response.status_code == 201
    assert response.json()['username'] == 'fox_tester'
    assert 'password' not in response.json()
    assert 'password_hash' not in response.json()


def test_duplicate_username_is_rejected(client):
    first = client.post('/api/v1/accounts/register', json=credentials())
    second = client.post('/api/v1/accounts/register', json=credentials())
    assert first.status_code == 201
    assert second.status_code == 409


def test_password_is_hashed_in_database(client):
    client.post('/api/v1/accounts/register', json=credentials())
    db = SessionLocal()
    try:
        account = db.query(Account).filter_by(username='fox_tester').first()
        assert account is not None
        assert account.password_hash != 'Correct-Horse-123'
        assert account.password_hash.startswith('$argon2')
    finally:
        db.close()


def test_login_and_authenticated_me(client):
    client.post('/api/v1/accounts/register', json=credentials())
    login = client.post('/api/v1/accounts/login', json=credentials())
    assert login.status_code == 200
    token_data = login.json()
    assert token_data['token_type'] == 'bearer'
    assert token_data['access_token']

    me = client.get('/api/v1/accounts/me', headers={
        'Authorization': 'Bearer ' + token_data['access_token']
    })
    assert me.status_code == 200
    assert me.json()['username'] == 'fox_tester'


def test_wrong_password_is_rejected(client):
    client.post('/api/v1/accounts/register', json=credentials())
    response = client.post('/api/v1/accounts/login', json=credentials(password='Wrong-Password-123'))
    assert response.status_code == 401


def test_me_requires_token(client):
    response = client.get('/api/v1/accounts/me')
    assert response.status_code == 401


def test_short_password_is_rejected(client):
    response = client.post('/api/v1/accounts/register', json=credentials(password='short'))
    assert response.status_code == 422
