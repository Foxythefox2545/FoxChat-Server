import os
from pathlib import Path

# Isolated test database; never use real account data in CI.
data_dir = Path('data')
data_dir.mkdir(exist_ok=True)
test_db = data_dir / 'foxid-tests.db'
if test_db.exists():
    test_db.unlink()

os.environ['FOXID_DATABASE_URL'] = 'sqlite:///./data/foxid-tests.db'
os.environ['FOXID_SECRET'] = 'test-only-secret-key-with-at-least-32-characters'
os.environ['FOXID_TOKEN_ISSUER'] = 'http://testserver'
os.environ['FOXID_TOKEN_AUDIENCE'] = 'foxid-test-suite'

import pytest
from fastapi.testclient import TestClient
from app.main import app
from app.database import SessionLocal
from app.models import Account

@pytest.fixture
def client():
    # Keep each test independent while reusing the isolated test database.
    db = SessionLocal()
    try:
        db.query(Account).delete()
        db.commit()
    finally:
        db.close()
    with TestClient(app) as test_client:
        yield test_client
