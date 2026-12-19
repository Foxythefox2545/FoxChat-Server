# FoxChat Server

Private backend foundation for **FoxChat**.

## Current foundation

- FastAPI application with interactive API docs.
- SQLite for local development and PostgreSQL support through `DATABASE_URL`.
- Initial relational schema for users, conversations, members, and messages.
- **FoxID-first sign-in scaffold** using OpenID Connect (OIDC).
- External provider identities are stored separately; FoxChat never stores provider passwords.
- Local database files, uploads, and environment secrets are excluded from Git.

## FoxID setup

FoxID is the first login provider. This integration expects FoxID to expose a standards-compatible OpenID Connect issuer.

1. Register FoxChat as an OIDC client in FoxID.
2. Allow this callback URL for local development: `http://localhost:8000/auth/foxid/callback`.
3. Copy the issuer URL, client ID, and client secret into your private `.env` file as `FOXID_ISSUER`, `FOXID_CLIENT_ID`, and `FOXID_CLIENT_SECRET`.
4. Set `SESSION_SECRET` to a long random secret.
5. Start the server and open `/auth/foxid/login`.

The exact issuer URL and client registration steps depend on the FoxID service configuration. The integration remains unavailable until those values are supplied.

## Run locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
pip install -r requirements.txt
```

Copy `.env.example` to `.env`, fill in the private FoxID settings, then run:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for API documentation and `http://127.0.0.1:8000/health` for the health check.

## Database configuration

For PostgreSQL, set `DATABASE_URL` to the private connection URL supplied by your database host. Never commit the real URL, passwords, API keys, client secrets, or tokens. Configure production secrets in the hosting provider's environment settings.

## Authentication order

1. FoxID (first).
2. VideoLand (to be integrated after FoxID is configured and tested).

A VideoLand identity must not be linked to an existing FoxChat account based only on matching email addresses. Account linking should require an authenticated confirmation flow.

## Important status

This is a development scaffold, not a production-ready messaging service. The FoxID code requires a real OIDC issuer and client registration. Production still needs HTTPS, database migrations, CSRF and session hardening, authorization, rate limits, tests, and deployment. The API does not become an always-on server merely by being stored on GitHub.


## Static web preview

A first FoxChat browser interface is available in `docs/`:
- Sign-in and create-account screen (visual preview only).
- Local chat-layout demo with messages kept only in the current page.
- VideoLand button marked as coming soon.

To publish it for free, open **Settings → Pages**, choose **Deploy from a branch**, select **main** and **/docs**, then save. GitHub will show the published URL in the Pages settings.

**Security note:** the preview does not connect to FoxID or the server. It does not submit or store credentials. Do not enter a real password. Real accounts and remote messaging require the backend to be deployed and configured separately.
