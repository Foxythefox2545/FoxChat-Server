# FoxChat Server

Private backend foundation for **FoxChat**.

## Current foundation

- FastAPI application with interactive API docs.
- SQLite database for local development.
- PostgreSQL connection support through `DATABASE_URL`.
- Initial relational schema for users, conversations, conversation members, and messages.
- Local database files, uploads, and environment secrets are excluded from Git.

## Run locally

Requires Python 3.10 or newer.

```bash
python -m venv .venv
```

Activate the environment, then install dependencies:

```bash
pip install -r requirements.txt
```

Copy `.env.example` to `.env` if you want to configure the database. The default is SQLite at `data/foxchat.db`.

Start the API:

```bash
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API documentation and `http://127.0.0.1:8000/health` for the health check.

## Database configuration

For PostgreSQL, set `DATABASE_URL` to the private connection URL supplied by your database host. Never commit the real URL, passwords, API keys, or tokens. Configure production secrets in the hosting provider's secret/environment settings.

## Important status

This is an initial backend scaffold, not a production-ready messaging service yet. Authentication (FoxID and VideoLand), authorization, message endpoints, media storage, WebSocket chat, voice/video calling, rate limits, database migrations, and deployment still need to be implemented and tested before real users can use it.

GitHub stores this source code; it does not run the API as an always-on server.
