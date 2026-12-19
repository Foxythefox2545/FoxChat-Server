# FoxChat

FoxChat is a social messaging project with a static Progressive Web App (PWA) frontend, a FastAPI chat backend, and a separate FoxID identity service.

## Current implementation

- **FoxID:** username/password registration and login; no email or phone is required.
- **Remember me:** the login form sends the remember-me choice to FoxID. When selected, the access token is stored on that device and issued with a 30-day lifetime; without it, the normal short-lived token is used. Logging out clears the local token.
- **Direct chat:** authenticated one-to-one conversations and persisted text messages. The browser refreshes open conversations periodically; this is polling, not WebSocket push.
- **Attachments:** image, GIF, video and audio uploads are stored in the database. Current per-file limits are 8 MB for images/GIFs, 8 MB for audio and 20 MB for video.
- **Stories:** text, image and video stories can be published; they expire after 24 hours.
- **Reels:** users can upload a video or publish a direct video URL. Uploads are limited to 20 MB. There is no transcoding, recommendation engine or moderation pipeline yet.
- **Calls:** one-to-one audio/video calling uses WebRTC with backend signalling. It currently uses a public STUN server only; some networks may require TURN, so successful calling is not guaranteed on every network.
- **Reports and moderation:** users can report accounts, stories and reels; admins can review report queues, change report status, remove reported stories/reels and disable or reactivate accounts. Admin actions are recorded in an audit log. Private message text is not exposed in the admin dashboard.
- **Sticker/GIF studio:** the frontend can create a PNG sticker and make a GIF from selected images. GIF creation loads gifshot from a CDN, so it needs an internet connection.
- **Desktop layout:** a responsive wider layout is provided for desktop browsers; mobile layout remains supported.
- **PWA:** `docs/manifest.webmanifest`, `docs/sw.js` and `docs/icon.svg` support installation on compatible browsers and cache the app shell. On iOS, use Safari's Add to Home Screen option.

## Hosting and services

- **Website:** GitHub Pages should publish from `main /docs`.
- **FoxID API:** `https://foxid-api.onrender.com`
- **FoxChat API:** `https://foxchat-core-api.onrender.com`
- **Chat database:** the Render service is configured with a `DATABASE_URL` environment variable. Keep its value private.
- **VideoLand:** deliberately not connected yet. It will be considered after its real API/authentication documentation is supplied and verified.

The backend uses `APP_ENV`, `CORS_ORIGINS`, `DATABASE_URL` and `FOXID_ME_URL` environment variables. Never commit secrets, database URLs, passwords or access tokens.

## Important limitations

This is a beta project, not a production-ready messenger. The free hosting/database resources have limits and may sleep or expire. Database-backed media can consume storage quickly. Test with non-sensitive sample accounts and files. Chat updates are periodic polling, not true real-time WebSockets. Calls may fail on networks that need a TURN relay. There is no end-to-end encryption, message search, group chat UI, automated content moderation, media transcoding or account recovery flow yet. Reports currently cover accounts, stories and reels; message-content review is intentionally not exposed to admins.

## Run locally

Install dependencies and run the API:

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

For FoxID, use the separate `FoxID/` folder and configure its environment variables as described in `FoxID/README.md`.

Never commit `.env`, database files, passwords, API keys, access tokens, or connection URLs.
