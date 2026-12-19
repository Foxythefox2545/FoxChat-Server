from fastapi import FastAPI
from .database import Base, engine
from . import models
from .routes import router

Base.metadata.create_all(bind=engine)
app = FastAPI(title='FoxID', version='0.1.0', description='Username-and-password identity service for Fox projects.')
app.include_router(router)

@app.get('/health', tags=['system'])
def health():
    return {'service': 'FoxID', 'status': 'ok', 'version': '0.1.0'}
