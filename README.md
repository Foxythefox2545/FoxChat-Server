# FoxChat

FoxChat is a chat project with a static GitHub Pages interface and a separately hosted FastAPI backend.

## Current status

- **Website:** static interface in `docs/index.html`; GitHub Pages should publish from `main /docs`.
- **FoxID API:** separate FastAPI service under `FoxID/`; username-and-password registration and login endpoints are implemented.
- **Database:** FoxID is configured to use PostgreSQL in the hosted environment. Local development defaults to SQLite.
- **Chat API:** authenticated direct conversations and persisted text messages are implemented in `app/chat.py`; the web client refreshes messages periodically. This is not WebSocket real-time yet.
- **Stories:** text stories with automatic 24-hour expiry are implemented. Image/video story upload is not yet provided.
- **Reels:** feed metadata and external video URL publishing are implemented. Video upload, transcoding, moderation and recommendations are not yet provided.
- **PWA:** `docs/manifest.webmanifest`, `docs/sw.js` and `docs/icon.svg` make the site installable on supported browsers and provide an offline app shell. On iOS, use Safari → Share → Add to Home Screen.
- **Remember me:** the login form can persist the FoxID access token on this device. The access token still expires; when it does, sign in again.
- **VideoLand:** login provider is not connected.
- **FoxChat OIDC login:** the older `app/auth/foxid.py` module expects FoxID to be a standards-compatible OIDC issuer. Current FoxID is not yet a full OIDC provider, so this older flow is not ready.

## Website

GitHub Pages is a static host. The site source is `docs/index.html` and it calls the FoxID API at:

`https://foxid-api.onrender.com/api/v1`

For GitHub Pages, configure **Settings → Pages → Deploy from a branch → main → /docs**.

The page supports FoxID account registration and login. Use a unique test password; never reuse a password from another service. The demo-entry button only opens local sample content and does not create an account.

## FoxID API

Source folder: `FoxID/`

Endpoints:

- `GET /health`
- `POST /api/v1/accounts/register` — username and password only
- `POST /api/v1/accounts/login`
- `GET /api/v1/accounts/me` — requires a Bearer access token

Account rules:

- Username: 3–32 characters; English letters, numbers, dot, underscore, and hyphen.
- Password: 10–128 characters.
- No email address or phone number is collected.
- Passwords are stored as Argon2 hashes.

The service needs the following environment configuration in its host: `FOXID_SECRET`, `FOXID_TOKEN_ISSUER`, `FOXID_TOKEN_AUDIENCE`, `FOXID_ALLOWED_ORIGINS`, and `FOXID_DATABASE_URL`. Keep all secret values private and never commit them.

## Older FoxChat backend

The `app/` folder contains an early FastAPI backend and an OIDC sign-in scaffold. It is not yet connected to the FoxID username/password API. Its database schema includes users, external identities, conversations, members, and messages, but there are no working messaging endpoints yet.

## Tests

FoxID tests run through GitHub Actions when files under `FoxID/` change. The latest recorded test run passed. A documentation-only change does not run that test workflow.

## Local development

FoxID:

```bash
cd FoxID
python -m venv .venv
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Older FoxChat backend:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Do not commit `.env`, database files, passwords, API keys, access tokens, or connection URLs.
