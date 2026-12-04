# Cehpoint Helpdesk — Release v1.0.0

- **Version**: `v1.0.0`
- **Release Date**: `2026-12-04`
- **Python Requirement**: Python `3.11+` (tested with Python `3.13.6` on Windows PowerShell)

## Major Features

- Public no-login customer ticket submission (`/submit`, `POST /tickets`) with IP rate limiting
- Multilingual support: English, Hindi (Devanagari & Hinglish), Bangla (Bengali & Banglish)
- Category, urgency, and confidence classification with Security-first escalation (`Security` queue, `high` urgency)
- Editable Admin routing rules (`/admin/routing-rules`), low-confidence `Triage`, and agent corrections
- Authenticated Agent Workspace (`/agent/queue`), ticket thread, internal notes, statuses, and activity timeline
- Server-computed UTC SLA timers (`1h` high / `4h` medium / `24h` low) and operational reports (`/agent/reports`)
- Optional Groq AI reply drafting in the customer's language/script (review & edit before sending; manual fallback always available)
- Staff authentication, server-side RBAC (`admin`, `agent`), `/admin/staff` management, `/account/password`, and `GET /health`
- One-command Windows installer (`.\scripts\install.ps1`), verifier (`.\scripts\verify_install.ps1`), and launcher (`.\scripts\start.ps1`)

## Dataset

- **Size**: `1000` deterministic synthetic tickets (`data/sample_tickets.json`): the original `600`-ticket baseline plus `400` Bangla/Banglish stress-test tickets.

## Automated Tests & Classification Evaluation

- **Test Suite** (`.\.venv\Scripts\python.exe -m pytest -v`): `69 passed` (`0` failed, `0` skipped)
- **Classification Evaluation** (`.\.venv\Scripts\python.exe -m scripts.evaluate`):
  - **English** (`120`): Language `100.00%`, Script `100.00%`, Category `100.00%`, Urgency `90.00%`
  - **Hindi** (`240`): Language `100.00%`, Script `100.00%`, Category `100.00%`, Urgency `87.50%`
  - **Bangla** (`640`): Language `100.00%`, Script `100.00%`, Category `88.75%`, Urgency `74.38%`
  - **Overall** (`1000`): Language `100.00%`, Script `100.00%`, Category `92.80%`, Urgency `79.40%`

## Installation Command (Windows PowerShell)

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
.\scripts\start.ps1
```

## Known Limitations

- Metrics reflect the deterministic 1000-ticket synthetic dataset, not unseen production traffic.
- Baseline classification uses rules/lexicons rather than a trained ML model.
- Customer replies are simulated inside the ticket thread (no real email/SMTP or voice integration).
- Customers do not have accounts/login portals.
- Public rate limiting is process-local (in-memory per Uvicorn worker).
- Human native-speaker review remains a final external validation step for Hindi/Bangla AI draft phrasing.
