import os
from dotenv import load_dotenv

load_dotenv()

SECRET = os.getenv('FOXID_SECRET', '')
DATABASE_URL = os.getenv('FOXID_DATABASE_URL', 'sqlite:///./data/foxid.db')
ISSUER = os.getenv('FOXID_TOKEN_ISSUER', 'http://localhost:8001')
AUDIENCE = os.getenv('FOXID_TOKEN_AUDIENCE', 'foxid-api')
TOKEN_MINUTES = int(os.getenv('FOXID_TOKEN_MINUTES', '30'))
