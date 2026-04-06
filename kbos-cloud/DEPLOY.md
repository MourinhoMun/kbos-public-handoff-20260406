# Deploy kbos-cloud (Production Notes)

This document is intentionally minimal and conservative.

## Principles

- Bind app to 127.0.0.1 only.
- Expose via Nginx reverse proxy.
- Secrets live in an env file outside git.
- Do not store user local content.

## 1) Prepare Environment

- Python: 3.10+
- Create a dedicated user (optional) and data dir:
  - /var/lib/kbos-cloud (owner writable by the service user)

## 2) Configure Environment Variables

Create a file, for example:
- /etc/kbos-cloud.env

Put:
- KBOS_PASSWORD_SALT=...
- KBOS_PUBLIC_BASE_URL=https://kbox.pengip.com
- KBOS_SMTP_HOST=...
- KBOS_SMTP_USER=...
- KBOS_SMTP_PASS=...
- KBOS_SMTP_FROM=...
- KBOS_SMTP_STARTTLS=true
- KBOS_SMTP_PORT=587
- KBOS_CLOUD_HOST=127.0.0.1
- KBOS_CLOUD_PORT=8099
- KBOS_CLOUD_DATA_DIR=/var/lib/kbos-cloud

## 3) Run the Service

Dev helper:
- scripts/run_dev.sh

Production (example uvicorn command):
- python -m kboscloud.main

Recommended: systemd unit that loads /etc/kbos-cloud.env.

## 4) Nginx Reverse Proxy

Create a dedicated vhost for kbox.pengip.com and proxy to 127.0.0.1:8099.

Then:
- nginx -t
- reload nginx

## 5) HTTPS

After DNS is ready:
- certbot --nginx -d kbox.pengip.com

## 6) Smoke Test

- GET /health
- Register + login
- Register a device
- Ingest an event; confirm email send
