# FoxID

FoxID is the identity service for Fox projects.

## Account rules
- Registration uses only a unique username and password.
- No email address or phone number is collected.
- Passwords are stored as Argon2 hashes, never as plaintext.
- Username: 3-32 characters; letters, numbers, dot, underscore and hyphen.
- Password: 10-128 characters.

## Run locally
1. Create a virtual environment.
2. Install dependencies with `pip install -r requirements.txt`.
3. Copy `.env.example` to `.env` and set a long random `FOXID_SECRET`.
4. Run `uvicorn app.main:app --reload` from this folder.
5. Open `/docs` for the API documentation.

## API
- `GET /health`
- `POST /api/v1/accounts/register` with `{ "username": "...", "password": "..." }`
- `POST /api/v1/accounts/login` with the same fields
- `GET /api/v1/accounts/me` with `Authorization: Bearer <token>`

This is the first account-service milestone, not yet a complete OpenID Connect provider. FoxChat must not collect or store FoxID passwords. OIDC authorization-code + PKCE, refresh-token rotation, recovery codes, rate limiting, database migrations, HTTPS and production deployment are future milestones.

GitHub stores this source code; it does not run the API or provide a live database. Use a persistent database and secure hosting for production. Never commit `.env` or real credentials.