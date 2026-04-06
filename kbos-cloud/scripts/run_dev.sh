#!/usr/bin/env bash
set -euo pipefail

# Dev runner. Requires env vars:
# - KBOS_PASSWORD_SALT
# - KBOS_PUBLIC_BASE_URL
# - KBOS_SMTP_HOST/PORT/USER/PASS/FROM/STARTTLS

python3 -m kboscloud.main
