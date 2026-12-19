from datetime import datetime, timedelta, timezone
import jwt
from pwdlib import PasswordHash
from .config import SECRET, ISSUER, AUDIENCE, TOKEN_MINUTES

password_hasher = PasswordHash.recommended()

def hash_password(password: str) -> str:
    return password_hasher.hash(password)

def verify_password(password: str, password_hash: str) -> bool:
    return password_hasher.verify(password, password_hash)

def create_access_token(account_id: int, token_minutes: int | None = None) -> str:
    if len(SECRET) < 32:
        raise RuntimeError('FOXID_SECRET must contain at least 32 characters.')
    now = datetime.now(timezone.utc)
    lifetime = token_minutes if token_minutes is not None else TOKEN_MINUTES
    payload = {
        'sub': str(account_id),
        'iss': ISSUER,
        'aud': AUDIENCE,
        'iat': now,
        'exp': now + timedelta(minutes=lifetime),
    }
    return jwt.encode(payload, SECRET, algorithm='HS256')

def decode_access_token(token: str) -> dict:
    if len(SECRET) < 32:
        raise RuntimeError('FOXID_SECRET must contain at least 32 characters.')
    return jwt.decode(token, SECRET, algorithms=['HS256'], issuer=ISSUER, audience=AUDIENCE)
