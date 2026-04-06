# KBOS CLI <-> KBOS Cloud Integration

KBOS CLI is designed to be local-first. Cloud is a control-plane only.

## 1) Key Rule: Snippets-Only + No Content Upload

- Do NOT upload any user local documents or full text.
- Events are summaries only.

## 2) Client Configuration

Cloud base url:
- KBOS_CLOUD_BASE_URL=https://kbox.pengip.com

LLM (optional; only sends retrieved snippets):
- KBOS_LLM_BASE_URL
- KBOS_LLM_API_KEY

Session storage:
- <workdir>/.kbos/session.json

## 3) Commands

Auth:
- kbos auth register --email <...> --password <...>
- kbos auth login --email <...> --password <...>
- kbos auth whoami
- kbos auth logout

Device:
- kbos device register --id <device_id> [--name <name>]

## 4) Event Reporting

On run finish, the CLI performs a best-effort notification:
- kind: run_finished
- payload: { run_id, status, out_rel_dir }

If offline or any error occurs, the run must still be considered successful locally.

## 5) Office Formats

Supported:
- .docx
- .pptx
- .xlsx

Not supported (MVP):
- .doc / .ppt / .xls

Recommendation: convert to the modern formats before ingest.
