# KBOS Cloud Handoff

This repo contains the control-plane ("kbos-cloud") for KBOS.

Core rule: cloud is *management plane only*. It must NOT receive/store any user local file content.

## Repos

- Server: /root/.openclaw/workspace/kbos-cloud
- Client: /root/.openclaw/workspace/kbos-cli

## What Exists Today (MVP)

FastAPI + SQLite (no ORM).

API:
- POST /v1/auth/register
- POST /v1/auth/login
- GET  /v1/auth/me
- POST /v1/devices/register
- POST /v1/events (insert event + best-effort email notify)
- GET  /runs/{run_id} (simple HTML console page; currently requires Bearer token)
- GET  /health

DB:
- users, sessions (opaque tokens), devices, events

Email:
- SMTP via smtplib; failures must NOT block event ingest.

## Environment Variables

Required (app will refuse to start without these):
- KBOS_PASSWORD_SALT
- KBOS_PUBLIC_BASE_URL (for links in email, e.g. https://kbox.pengip.com)
- KBOS_SMTP_HOST
- KBOS_SMTP_USER
- KBOS_SMTP_PASS

Optional:
- KBOS_SMTP_PORT (default 587)
- KBOS_SMTP_FROM (default = KBOS_SMTP_USER)
- KBOS_SMTP_STARTTLS (default true)
- KBOS_CLOUD_HOST (default 127.0.0.1)
- KBOS_CLOUD_PORT (default 8099)
- KBOS_CLOUD_DATA_DIR (default /var/lib/kbos-cloud)
- KBOS_AUTH_TOKEN_TTL_SECONDS

## Privacy / Audit Constraints (Non-Negotiable)

- /v1/events payload must only be "summary" fields.
- Never accept uploads.
- Never store: full text, chunks, embeddings, absolute file paths.
- Email templates must not leak user content.

## Deployment Plan (Production)

Assumptions:
- Domain: kbox.pengip.com
- Host: 43.153.209.145
- Service binds to loopback only: 127.0.0.1:8099
- Nginx terminates TLS and proxies to the service.

Steps:
1) DNS
   - Add A record: kbox.pengip.com -> 43.153.209.145
   - Wait until public resolvers can resolve it.

2) Service runtime
   - Recommended: systemd (or pm2). Keep it simple.
   - Create an env file (NOT in git) with the variables above.

3) Nginx
   - Add a new vhost dedicated to kbox.pengip.com.
   - proxy_pass http://127.0.0.1:8099
   - Run: nginx -t, then reload.

4) HTTPS
   - certbot --nginx -d kbox.pengip.com

## Known Gap: "Clickable Console Link" Auth

Current /runs/{run_id} requires Bearer token, so email links will 401.

MVP fix (recommended): magic link / one-time token.
- Create a table magic_links(token, user_id, run_id, expires_at, used_at)
- Email link: https://kbox.pengip.com/runs/{run_id}?t={token}
- Consume token once; short TTL (e.g. 15-60 minutes).

Alternative: require login UI (cookie-based) before viewing runs.

## Client Integration Notes

kbos-cli already has:
- kbos auth register/login/logout/whoami
- kbos device register
- best-effort event notify on run finish (no content upload)

Client base url comes from:
- KBOS_CLOUD_BASE_URL
