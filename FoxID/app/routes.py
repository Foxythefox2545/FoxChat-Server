from fastapi import APIRouter, Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session
import jwt
from .database import get_db
from .models import Account
from .schemas import Credentials, TokenView, AccountView
from .security import hash_password, verify_password, create_access_token, decode_access_token

router = APIRouter(prefix='/api/v1/accounts', tags=['accounts'])

@router.post('/register', response_model=AccountView, status_code=status.HTTP_201_CREATED)
def register(payload: Credentials, db: Session = Depends(get_db)):
    username = payload.username.strip()
    existing = db.scalar(select(Account).where(Account.username == username))
    if existing:
        raise HTTPException(status_code=409, detail='Username is already taken.')
    account = Account(username=username, password_hash=hash_password(payload.password))
    db.add(account)
    db.commit()
    db.refresh(account)
    return account

@router.post('/login', response_model=TokenView)
def login(payload: Credentials, db: Session = Depends(get_db)):
    account = db.scalar(select(Account).where(Account.username == payload.username.strip()))
    if account is None or not verify_password(payload.password, account.password_hash):
        raise HTTPException(status_code=401, detail='Invalid username or password.')
    from .config import TOKEN_MINUTES\n    lifetime = 30 * 24 * 60 if payload.remember_me else TOKEN_MINUTES\n    token = create_access_token(account.id, lifetime)\n    return TokenView(access_token=token, expires_in=lifetime * 60)

@router.get('/me', response_model=AccountView)
def me(authorization: str | None = Header(default=None), db: Session = Depends(get_db)):
    if not authorization or not authorization.startswith('Bearer '):
        raise HTTPException(status_code=401, detail='Bearer token required.')
    token = authorization[7:].strip()
    try:
        claims = decode_access_token(token)
        account_id = int(claims['sub'])
    except (jwt.PyJWTError, KeyError, ValueError):
        raise HTTPException(status_code=401, detail='Invalid or expired token.')
    account = db.get(Account, account_id)
    if account is None:
        raise HTTPException(status_code=401, detail='Account not found.')
    return account
