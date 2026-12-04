<div align="center">

<img src="docs/logo.jpg" width="130" alt="Cehpoint Helpdesk Logo" />

# Cehpoint Helpdesk

### Multilingual Customer Support Intake, Security-First Routing & Agent Workspace

Fast, deterministic ticket triage across **English**, **Hindi / Hinglish**, and **Bangla / Banglish** with SLA tracking, role-based staff workspace, operational reports, and optional Groq AI reply drafting.

![Version](https://img.shields.io/badge/Version-v1.0.0-1d4ed8?style=flat-square)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776ab?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/Backend-FastAPI%20%7C%20Uvicorn-059669?style=flat-square&logo=fastapi&logoColor=white)
![Database](https://img.shields.io/badge/Database-SQLAlchemy%20%7C%20SQLite-0f766e?style=flat-square&logo=sqlite&logoColor=white)
![AI](https://img.shields.io/badge/AI%20Drafting-Groq%20Optional-7c3aed?style=flat-square)

![Languages](https://img.shields.io/badge/Languages-English%20%7C%20Hindi%20%7C%20Bangla-0284c7?style=flat-square)
![Dataset](https://img.shields.io/badge/Dataset-1000%20Synthetic%20Tickets-4f46e5?style=flat-square)
![Tests](https://img.shields.io/badge/Tests-69%20Passing-16a34a?style=flat-square&logo=pytest&logoColor=white)

<br/>

[🚀 Quick Install](#-6-installation) •
[🔑 Demo Accounts](#-demo-staff-accounts) •
[✨ Features](#-2-features) •
[🏗️ Architecture](#️-3-architecture) •
[🌍 Languages](#-4-supported-languages) •
[📖 Usage Guide](#-9-customer-usage) •
[📊 Evaluation](#-16-evaluation) •
[🛠️ Troubleshooting](#️-19-troubleshooting)

</div>

---

> [!IMPORTANT]
> ### Evaluator Quick Login Credentials *(Development / Evaluation Only)*
>
> | Portal / Role | URL | Username | Password | Notes |
> |---|---|---|---|---|
> | **Admin (Full Access)** | `http://127.0.0.1:8000/login` | `admin` | `AdminDemo!2026` | Work queues, reports, routing rules (`/admin/routing-rules`), staff management (`/admin/staff`) |
> | **Agent (Workspace)** | `http://127.0.0.1:8000/login` | `agent` | `AgentDemo!2026` | Work queues, notes, replies, AI drafts, corrections, reports (`/agent/*`) |
> | **Customer (Public)** | `http://127.0.0.1:8000/submit` | *No login required* | *No password* | Submit multilingual support tickets directly |
>
> Created automatically when you run `.\scripts\install.ps1` (or `python -m scripts.seed`). **Change before any production deployment.**

---

## 1. Overview

**Cehpoint Helpdesk** is a full-stack web application built with **FastAPI**, **SQLAlchemy**, **SQLite**, and **Jinja2**.

- **Customers** open `/submit` without creating an account, describe their issue in English, Hindi, Hinglish, Bangla, or Banglish, and receive a confirmation number (`TKT-YYYY-NNNNNN`).
- **Support Agents** log in at `/login` to work queues, track SLA deadlines, record internal notes, draft replies (manually or via optional Groq AI), apply status updates, and correct classifications.
- **Administrators** manage staff accounts, configure priority routing rules, and review system reports.

---

## 2. Features

| Area | Capabilities |
|---|---|
| **Public Ticket Intake** | Customer form (`/submit`, `POST /tickets`), Pydantic validation, IP sliding-window rate limiting (`429` + `Retry-After`), instant ticket confirmation numbers |
| **Multilingual Detection** | Deterministic language & script detection (`100.00%` accuracy on 1000 synthetic tickets) across English, Hindi (Devanagari & Hinglish), and Bangla (Bengali & Banglish) |
| **Classification & Security** | Category (`billing`, `technical`, `security_incident`, `account`, `other`), urgency (`low`, `medium`, `high`), separate confidences, and immediate `Security` escalation for hacked/ransomware threats |
| **Routing Rules & Triage** | Strict precedence (`Security > Custom Rules > Triage < 0.60 > Category Default > Other`), Admin rule editor (`/admin/routing-rules`), and Agent overrides preserving original predictions |
| **Agent Workspace & SLA** | Queue tabs (`All`, `Billing`, `Technical`, `Security`, `Account`, `Other`, `Triage`), quick filters, conversation thread, protected internal notes, audit timeline, and UTC SLA timers (`1h` / `4h` / `24h`) |
| **Groq AI Reply Drafting** | Optional customer-language draft generator (`ReplyDraftService` -> Agent review/edit -> simulated send). Never auto-sends; falls back cleanly to manual replies if Groq is unconfigured or unavailable |
| **Auth & Staff Management** | PBKDF2-HMAC-SHA256 password hashing, `HttpOnly` SHA-256 sessions, `/login`, `/account/password`, Admin `/admin/staff` (Agent creation, enable/disable, password reset), strict server-side RBAC |
| **Reports & Evaluation** | Live `/agent/reports` dashboard (HTML & JSON) plus `scripts.evaluate` per-language & per-script accuracy runner |

---

## 3. Architecture

```mermaid
flowchart TD
    C["Customer Browser (/submit, POST /tickets)"] --> RL["IP Rate Limiter (5 / 600s)"]
    RL --> VAL["Pydantic Input Validation"]
    VAL --> LANG["Language & Script Detector"]
    LANG --> CLS["Category & Urgency Classifier"]
    CLS --> RTE["Routing Engine (Security > Rules > Triage > Default)"]
    RTE --> DB[("SQLite + SQLAlchemy")]

    S["Staff Browser (/login -> /agent/* or /admin/*)"] --> AUTH["Session Cookie + Server-Side RBAC"]
    AUTH --> WS["Agent Workspace, SLA & Reports"]
    WS <--> DB
    WS -. "Optional Human-in-the-Loop Draft" .-> GROQ["GroqService (Safe Fallback)"]
```

---

## 4. Supported Languages

| Language | Scripts Supported | Status |
|---|---|---|
| **English** | `latin` | Supported |
| **Hindi** | `devanagari` (`हिंदी`) & `romanised` (`Hinglish`) | Supported |
| **Bangla** | `bengali` (`বাংলা`) & `romanised` (`Banglish`) | Supported |
| Other languages (Tamil, Telugu, etc.) | — | Out of scope |

---

## 5. Prerequisites

- **Python**: `3.11+` on `PATH` (tested on Windows with Python `3.13.6`)
- **Operating Systems**: Windows 10/11 PowerShell (automated one-command installer); macOS / Linux supported via standard `venv`
- **Package Manager**: `pip` (included with Python)

---

## 6. Installation

Follow **either** the Windows one-command installer or the manual setup below. No manual SQL or hidden steps are required.

### Option A — Windows PowerShell (1-Command Clean Install)

Open PowerShell inside the extracted `cehpoint-helpdesk-v1.0.0` folder and run:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1
```

**What this command does automatically:**
1. Checks Python `3.11+`
2. Creates a local `.venv` virtual environment
3. Installs dependencies from `requirements.txt`
4. Copies `.env.example` to `.env` if `.env` does not exist yet
5. Initializes SQLite (`helpdesk.db`), loads `1000` sample tickets, and creates the demo `admin` and `agent` accounts
6. Runs `.\scripts\verify_install.ps1` and prints the demo login details

Then start the server:

```powershell
.\scripts\start.ps1
```

---

### Option B — Manual Installation (macOS / Linux / Custom Shell)

```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Create local environment file (optional Groq key stays empty by default)
cp .env.example .env

# 4. Initialize database, seed 1000 sample tickets & demo users
python -m scripts.seed

# 5. Start the application
uvicorn app.main:app --reload
```

Open your browser at **`http://127.0.0.1:8000`** (`/submit` for customers, `/login` for staff).

---

## 7. Configuration

Settings are read from `.env` (copied from [`.env.example`](.env.example)). Never commit `.env` or share API keys.

<details>
<summary><strong>View all environment variables (.env.example defaults)</strong></summary>

| Variable | Default | Description |
|---|---|---|
| `APP_TITLE` | `Cehpoint Helpdesk` | UI application title |
| `DATABASE_URL` | `sqlite:///./helpdesk.db` | SQLAlchemy database connection URL |
| `LOW_CONFIDENCE_THRESHOLD` | `0.60` | Confidence cutoff routing non-critical tickets to `Triage` |
| `MAX_SUBJECT_LENGTH` | `200` | Maximum allowed subject length |
| `MAX_MESSAGE_LENGTH` | `5000` | Maximum allowed ticket message length |
| `SLA_HIGH_HOURS` / `MEDIUM` / `LOW` | `1.0` / `4.0` / `24.0` | First-response SLA targets in hours |
| `SLA_DUE_SOON_RATIO` | `0.25` | Remaining SLA fraction marking ticket `Due soon` |
| `PUBLIC_TICKET_RATE_LIMIT` | `5` | Max public ticket submissions per IP window |
| `PUBLIC_TICKET_RATE_WINDOW_SECONDS` | `600` | Sliding window duration in seconds |
| `SESSION_TTL_HOURS` | `12` | Staff session expiration time in hours |
| `SESSION_COOKIE_SECURE` | `false` | Set `true` behind HTTPS in production |
| `GROQ_API_KEY` | *(empty)* | Optional Groq API key; leave empty to run without AI drafting |
| `GROQ_MODEL` | `openai/gpt-oss-20b` | Configurable Groq chat model ID |
| `GROQ_TIMEOUT_SECONDS` | `15.0` | Groq API request timeout |

</details>

---

## 8. First Run & Demo Staff Accounts

After running `.\scripts\install.ps1` and `.\scripts\start.ps1`:

1. Visit **`http://127.0.0.1:8000/login`**
2. Sign in with either demo account below
3. Change your password anytime via **Change Password** (`/account/password`)
4. As **Admin**, manage staff accounts at **Staff Management** (`/admin/staff`)

### Demo Staff Accounts

> [!WARNING]
> **DEVELOPMENT / EVALUATION ONLY**: These seeded accounts exist strictly for local evaluation and review. Change these passwords (via `/account/password` or `DEMO_ADMIN_PASSWORD` / `DEMO_AGENT_PASSWORD`) before any real or shared deployment. Public staff signup is disabled.

| Role | Username | Password | Allowed Access |
|---|---|---|---|
| **Admin** | `admin` | `AdminDemo!2026` | Queues (`/agent/queue`), Tickets (`/agent/tickets/{id}`), Reports (`/agent/reports`), Routing Rules (`/admin/routing-rules`), Staff Management (`/admin/staff`), Change Password (`/account/password`) |
| **Agent** | `agent` | `AgentDemo!2026` | Queues (`/agent/queue`), Tickets (`/agent/tickets/{id}`), Reports (`/agent/reports`), Change Password (`/account/password`). Denied `/admin/*` (`403`) |

---

## 9. Customer Usage

Customers require **no account or login**:
1. Open **`http://127.0.0.1:8000/submit`**
2. Fill in Name, Email, Subject, and Message (English, Hindi, Hinglish, Bangla, or Banglish)
3. Submit and save the generated confirmation ticket number (`TKT-YYYY-NNNNNN`)

---

## 10. Agent Usage

Sign in at `/login` as `agent` (or any Admin-provisioned Agent):
- **Queues**: Switch between `All`, `Billing`, `Technical`, `Security`, `Account`, `Other`, and `Triage` tabs plus quick filters (`Open`, `High Urgency`, `SLA Breached`, `My Tickets`).
- **Thread & Internal Notes**: View customer messages and post staff-only internal notes (never visible to customers or included in AI prompts).
- **Status, Assignment & Corrections**: Move status (`open`, `in_progress`, `waiting_for_customer`, `resolved`, `closed`), assign an agent, or override category/urgency/queue with a reason while preserving the original prediction.
- **SLA & Replies**: Only customer-facing replies stop the first-response SLA clock. Draft via **Generate AI Reply**, edit as needed, and send — or write a manual reply directly.

---

## 11. Admin Usage

Sign in at `/login` as `admin`:
- **Staff Management (`/admin/staff`)**: List staff accounts, create new `agent` accounts (role fixed to `agent`), enable/disable Agents (revokes active sessions immediately), and reset temporary passwords (`must_change_password=True`).
- **Routing Rules (`/admin/routing-rules`)**: Create, edit, and enable/disable priority rules matching category, urgency, and/or language.
- **Reports (`/agent/reports`)**: Review operational KPIs, SLA health, AI draft outcomes, and reviewed correction accuracy.
- **Configuration**: Customize thresholds, SLA windows, rate limits, and optional Groq settings in `.env`.

---

## 12. AI Reply Drafting

- **Optional Provider**: Uses the official `groq` Python SDK ([`app/services/groq_client.py`](app/services/groq_client.py)). The application starts and handles tickets normally even when `GROQ_API_KEY` is blank.
- **Human-in-the-Loop Flow**: `Generate AI Reply` -> saved internally as editable draft -> Agent reviews & edits -> Agent sends customer reply.
- **Guardrails**: Never auto-sends; excludes internal notes; fails gracefully (`503` banner) on missing key, timeout, or empty response while manual replies always remain available.

---

## 13. Routing

Tickets route in strict server-side precedence:

```text
1. Critical Security Detection   -> Security (always high urgency)
2. Enabled Custom Routing Rules  -> Priority DESC, ID ASC
3. Low-Confidence Triage         -> Triage (confidence < 0.60)
4. Default Category Mapping      -> Billing / Technical / Security / Account / Other
5. Fallback                      -> Other
```

---

## 14. SLA

Measured in UTC from ticket `created_at`:
- **High urgency**: `1 hour`
- **Medium urgency**: `4 hours`
- **Low urgency**: `24 hours`

Tracked SLA states: **On track**, **Due soon** (`<= 25%` remaining), **Currently overdue / Breached**, **Responded on time**, and **Responded late**.

---

## 15. Reports

`/agent/reports` (supports HTML and `Accept: application/json`) computes live SQLite metrics:
- Total volume, open tickets, high-urgency count, currently overdue count, Triage count, average first-response duration
- Breakdowns by queue, status, language/script, category, and urgency
- SLA breakdown (`On track`, `Due soon`, `Currently overdue`, `Responded on time`, `Responded late`, `Total SLA breached`)
- AI draft stats and reviewed-ticket routing accuracy separated from unreviewed tickets

---

## 16. Evaluation

`1000` synthetic tickets are included in [`data/sample_tickets.json`](data/sample_tickets.json): the original `600`-ticket assessment dataset plus `400` additional Bangla/Banglish stress-test tickets.

Run the deterministic evaluator:

```powershell
.\.venv\Scripts\python.exe -m scripts.evaluate
```

Measured baseline accuracy (`accuracy = correct_predictions / total_evaluated_predictions`):

| Language | Total | Language Accuracy | Script Accuracy | Category Accuracy | Urgency Accuracy |
|---|---:|---:|---:|---:|---:|
| **English** | 120 | 100.00% | 100.00% | 100.00% | 90.00% |
| **Hindi** | 240 | 100.00% | 100.00% | 100.00% | 87.50% |
| **Bangla** | 640 | 100.00% | 100.00% | 88.75% | 74.38% |
| **Overall** | **1000** | **100.00%** | **100.00%** | **92.80%** | **79.40%** |

<details>
<summary><strong>View Per-Script / Form Breakdown (5 forms)</strong></summary>

| Language / Script | Total | Language Accuracy | Script Accuracy | Category Accuracy | Urgency Accuracy |
|---|---:|---:|---:|---:|---:|
| Bangla / Bengali | 320 | 100.00% | 100.00% | 85.00% | 75.00% |
| Bangla / Romanised | 320 | 100.00% | 100.00% | 92.50% | 73.75% |
| English / Latin | 120 | 100.00% | 100.00% | 100.00% | 90.00% |
| Hindi / Devanagari | 120 | 100.00% | 100.00% | 100.00% | 90.00% |
| Hindi / Romanised | 120 | 100.00% | 100.00% | 100.00% | 85.00% |

</details>

> Note: Metrics reflect the synthetic evaluation dataset and do not represent unseen production traffic.

---

## 17. Tests

Run the full automated suite (`69` tests):

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Verify installation health at any time (Windows PowerShell):

```powershell
.\scripts\verify_install.ps1
```

---

## 18. Health Check

- **Endpoint**: `GET /health`
- **Response**: `200 OK` with `{"status": "ok", "database": "ok"}` when SQLite is reachable (`503` if unavailable). Exposes no credentials or secrets.

---

## 19. Troubleshooting

| Issue | Solution |
|---|---|
| **Python not found** | Install Python `3.11+` with **Add python.exe to PATH** enabled and reopen terminal |
| **PowerShell blocks `.ps1` scripts** | Run `powershell -ExecutionPolicy Bypass -File .\scripts\install.ps1` |
| **`email-validator` / import errors** | Use `.venv` (`.\scripts\start.ps1` or `.\.venv\Scripts\python.exe`), not global Python |
| **Dependency install fails** | Check network access and run `.\.venv\Scripts\python.exe -m pip install -r requirements.txt` |
| **Database missing tables/columns** | Run `.\.venv\Scripts\python.exe -m scripts.seed` |
| **Port `8000` already in use** | Start on another port: `.\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8001` |
| **`Groq API key is not configured`** | Set `GROQ_API_KEY=...` in your local `.env` (never `.env.example`), or continue using manual replies |
| **Groq unavailable / rate limit** | Wait a moment and retry, or send a manual reply directly |
| **Login issues** | Verify username/password on `/login` (`admin` / `AdminDemo!2026`, `agent` / `AgentDemo!2026`); check Admin hasn't disabled the Agent |
| **Reset sample tickets/users** | Run `.\.venv\Scripts\python.exe -m scripts.seed --reset` |

---

## 20. Uninstall

> **Warning**: Deleting `.venv` and `helpdesk.db` permanently removes local runtime packages and all tickets/edits stored in SQLite.

Stop the running server, then remove the project folder (or selectively remove `.venv/`, `helpdesk.db`, `.pytest_cache/`, `__pycache__/`, and `.env`).

---

## 21. Security Notes

- Passwords stored solely as salted PBKDF2-HMAC-SHA256 hashes (`600,000` iterations); plaintext passwords and hashes are never returned in APIs, HTML templates, logs, or JS.
- `.env` is ignored by `.gitignore`; `GROQ_API_KEY` is wrapped in `SecretStr`.
- Public `POST /tickets` enforces sliding-window IP rate limiting (`HTTP 429` + `Retry-After`).
- Internal `/agent/*` and `/admin/*` endpoints enforce `HttpOnly` server-side SHA-256 sessions and role permissions (`403` for Agents on `/admin/*`). Public staff signup is disabled.
- Jinja2 HTML autoescaping mitigates XSS in customer submissions, threads, and internal notes.

---

## 22. Limitations

- Evaluated against `1000` deterministic synthetic tickets rather than live production traffic.
- Baseline classifier uses deterministic rules/lexicons rather than a trained ML model (unfamiliar phrasing routes to `Triage`).
- Customer replies are simulated in SQLite threads (no SMTP/email server, WhatsApp, or voice channel).
- Customers have no account/login portal beyond confirmation numbers.
- Rate limiting is process-local (single-worker memory).
- Human native-speaker review remains a final external validation step for Hindi/Bangla AI draft phrasing.

---

## 23. Project Structure

```text
cehpoint-helpdesk-v1.0.0/
├── app/
│   ├── dependencies/   # Session auth & Admin RBAC guards
│   ├── models/         # SQLAlchemy ORM models (Ticket, Message, RoutingRule, User, UserSession, ...)
│   ├── routers/        # HTTP routes (public, auth, agent, admin, admin_staff)
│   ├── schemas/        # Pydantic validation & public-safe response schemas
│   ├── services/       # Language, classifier, routing, SLA, Groq, drafts, reports, auth, rate_limiter
│   ├── static/         # CSS styles
│   └── templates/      # Jinja2 server-rendered templates
├── data/
│   └── sample_tickets.json   # 1000 deterministic labelled synthetic tickets
├── docs/
│   └── logo.jpg              # Project emblem displayed in README
├── scripts/
│   ├── install.ps1 / start.ps1 / verify_install.ps1
│   ├── seed.py               # DB schema init/upgrade + 1000 tickets + demo staff seeding
│   └── evaluate.py           # Per-language & per-script evaluation runner
├── tests/                    # 69 automated pytest unit, integration, RBAC & security tests
├── .env.example
├── .gitignore
├── CHANGELOG.md
├── RELEASE.md
├── pytest.ini
└── requirements.txt
```

---

## 24. Assessment Note

Built as the **Cehpoint Helpdesk v1.0.0** practical assessment deliverable. Review and replace all development/demo passwords and deployment settings before any non-local deployment.
