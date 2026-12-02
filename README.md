# Cehpoint Helpdesk (Day 1 – Day 3)

Installable multilingual helpdesk supporting English, Hindi (Devanagari and romanised Hinglish), and Bangla (Bengali and romanised Banglish).

## Project Overview

Days 1–3 deliver:

- Public ticket intake (`GET /submit`, `POST /tickets`, `GET /tickets/confirmation/{ticket_number}`)
- Input validation with Pydantic and friendly error pages without stack traces
- Deterministic language and script detection (`english`/`latin`, `hindi`/`devanagari`, `hindi`/`romanised`, `bangla`/`bengali`, `bangla`/`romanised`)
- Security-first keyword/rule classifier with separate `category_confidence` and `urgency_confidence`
- Editable priority-ordered routing rules (`RoutingRule`) and admin UI/API (`/admin/routing-rules`)
- Low-confidence `Triage` routing below `LOW_CONFIDENCE_THRESHOLD`
- Agent workspace (`GET /agent/queue`, `GET /agent/queues`) with queue tabs, quick filters, and SLA visibility
- Ticket conversation thread (`Message`: customer messages, simulated/internal agent replies, internal-only notes)
- Controlled ticket statuses (`open`, `in_progress`, `waiting_for_customer`, `resolved`, `closed`) and agent assignment
- Configurable SLA timers (`1h` high, `4h` medium, `24h` low) with server-authoritative `on_track`, `due_soon`, `breached`, and `responded` states
- Optional AI-assisted reply drafting in the customer's language/script via Groq (`ReplyDraftService`), always editable before simulated sending and never auto-sent
- Durable agent correction history (`TicketCorrection`), activity timeline (`TicketActivity`), and operational reports (`GET /agent/reports`)
- Deterministic 1000-ticket evaluation script (`python -m scripts.evaluate`)

## Architecture Overview

```text
app/
  main.py                         FastAPI app factory, static mount, exception handlers
  config.py                       Environment-backed settings via pydantic-settings
  constants.py                    Shared valid categories, urgencies, languages, queues
  database.py                     SQLAlchemy engine, SQLite foreign keys, schema upgrade helper
  web.py                          Jinja2 template setup and shared error rendering
  models/
    ticket.py                     Ticket ORM model (predicted_*, dual confidences, SLA & assignment)
    message.py                    Message ORM model (customer, agent, system, ai_draft)
    ticket_activity.py            TicketActivity audit timeline model
    routing_rule.py               RoutingRule ORM model
    ticket_correction.py          TicketCorrection durable audit model
  schemas/
    ticket.py                     Ticket validation and serialization schemas
    ticket_actions.py             Note, reply, status, assignment, and activity schemas
    routing_rule.py               Routing rule validation and serialization schemas
    ticket_correction.py          Correction validation and serialization schemas
  routers/
    public.py                     Customer submission and confirmation routes
    agent.py                      Workspace, ticket detail, thread, SLA, AI draft, reports
    admin.py                      Internal routing-rule UI and REST API routes
  services/
    language.py                   Script + romanised Hinglish/Banglish heuristic detector
    classifier.py                 Security-first baseline classifier (replaceable TicketClassifier)
    groq_client.py                Optional decoupled Groq SDK wrapper
    reply_draft_service.py        Customer-language AI reply drafting service
    sla.py                        Authoritative UTC SLA target and countdown calculator
    report_service.py             SQL-backed operational and AI reporting aggregations
    routing.py                    Precedence-ordered queue router
    routing_rule_service.py       Routing rule CRUD operations
    correction_service.py         Agent correction persistence and reviewed routing accuracy
    evaluation.py                 Dataset evaluation metrics service
    ticket_service.py             Ticket, thread, note, reply, status, and activity logic
  templates/                      Jinja2 HTML templates
  static/                         CSS stylesheet
data/sample_tickets.json          1000 deterministic labelled multilingual tickets
scripts/                          Dataset generator, DB seed script, and evaluation CLI
tests/                            pytest unit and integration tests
```

## Prerequisites

- Python 3.11 or newer
- `pip`

## Installation

1. Create and activate a virtual environment:

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

2. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

## Environment Setup

Copy `.env.example` to `.env` (optional; defaults are built in):

**Windows (PowerShell):**
```powershell
Copy-Item .env.example .env
```

**macOS / Linux:**
```bash
cp .env.example .env
```

Available settings:
- `APP_TITLE`: Display title in UI (default `Cehpoint Helpdesk`)
- `DATABASE_URL`: SQLAlchemy URL (default `sqlite:///./helpdesk.db`)
- `LOW_CONFIDENCE_THRESHOLD`: Confidence cutoff below which non-critical tickets route to `Triage` (default `0.60`)
- `MAX_SUBJECT_LENGTH`: Max allowed subject length (default `200`)
- `MAX_MESSAGE_LENGTH`: Max allowed message length (default `5000`)
- `SLA_HIGH_HOURS`: High-urgency first-response target in hours (default `1.0`)
- `SLA_MEDIUM_HOURS`: Medium-urgency first-response target in hours (default `4.0`)
- `SLA_LOW_HOURS`: Low-urgency first-response target in hours (default `24.0`)
- `SLA_DUE_SOON_RATIO`: Remaining time fraction triggering `Due soon` (default `0.25`)
- `GROQ_API_KEY`: Optional local Groq API key stored only in `.env` (leave empty to run without Groq)
- `GROQ_MODEL`: Groq model ID (default `openai/gpt-oss-20b`)
- `GROQ_TIMEOUT_SECONDS`: Groq request timeout in seconds (default `15.0`)

## Database Initialization and Sample Data

`data/sample_tickets.json` contains **1000 total tickets** covering English, Hindi, Bangla, Hinglish, and Banglish (the original 600 baseline tickets plus 400 additional Bangla-focused tickets: 200 Bengali-script Bangla and 200 Romanised Banglish).

Run the seed script to create/upgrade the SQLite database (`helpdesk.db`) and load the 1000 deterministic sample tickets:

```bash
python -m scripts.seed
```

To wipe and re-seed from scratch:

```bash
python -m scripts.seed --reset
```

To deterministically re-apply the 400-ticket Bangla/Banglish expansion on top of the 600 baseline tickets:

```bash
python -m scripts.generate_bangla_extension
```

## Start the Server

```bash
uvicorn app.main:app --reload
```

Or without activating `.venv` on Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

## Open the Application

- Public ticket form: `http://127.0.0.1:8000/submit`
- Agent workspace: `http://127.0.0.1:8000/agent/queue` (also `/agent/queues`)
- Operational reports: `http://127.0.0.1:8000/agent/reports`
- Internal routing rules admin: `http://127.0.0.1:8000/admin/routing-rules` *(authentication/role checks are deferred to Day 4)*

## Routing Precedence and Triage

Queue selection evaluates in strict order:
1. **Critical security detection** (e.g., hacked account, ransomware, data breach, unauthorized login across English/Hindi/Hinglish/Bangla/Banglish) &rarr; `Security`
2. **Enabled custom routing rules** ordered by `priority DESC, id ASC` matching optional `category`, `urgency`, and `language` &rarr; rule `target_queue`
3. **Low-confidence triage** when `confidence < LOW_CONFIDENCE_THRESHOLD` &rarr; `Triage`
4. **Default category routing** (`billing` &rarr; `Billing`, `technical` &rarr; `Technical`, `security_incident` &rarr; `Security`, `account` &rarr; `Account`, `other` &rarr; `Other`)
5. **Fallback** &rarr; `Other`

## Agent Corrections and Routing Accuracy

On `GET /agent/tickets/{ticket_id}`, agents can submit corrections to `category`, `urgency`, and `queue` (plus an optional note). Every correction creates an immutable `ticket_corrections` row while keeping the original AI prediction visible in `predicted_category`, `predicted_urgency`, and `predicted_queue`.

- When no corrections exist: `"No agent corrections recorded yet."`
- Once corrections exist: `reviewed_routing_accuracy = (reviewed_tickets - reviewed_tickets_with_queue_override) / reviewed_tickets` (reported strictly over reviewed/corrected tickets, separated from total unreviewed volume)

## SLA, Replies, and AI Drafting

- **SLA Targets**: Configurable via `SLA_HIGH_HOURS` (`1h`), `SLA_MEDIUM_HOURS` (`4h`), and `SLA_LOW_HOURS` (`24h`). States (`on_track`, `due_soon`, `breached`, `responded`) are computed authoritatively on the server in UTC.
- **First Response**: Only a customer-facing agent reply (`POST /agent/tickets/{ticket_id}/reply`) sets `first_response_at`; internal notes and AI drafts do not stop SLA timers.
- **Simulated Sending**: Customer replies are stored in the ticket thread (`messages` table) as simulated/internal sending; no real outbound emails are sent.
- **AI Reply Drafting**: `ReplyDraftService` uses the optional `GroqService` to draft a reply in the customer's detected language/script without exposing internal notes or auto-sending. If `GROQ_API_KEY` is missing or Groq fails, the workspace displays a safe error and lets the agent send a manual reply.

## Classification Evaluation

Run the 1000-ticket evaluation against `data/sample_tickets.json`:

```bash
python -m scripts.evaluate
```

For machine-readable JSON output:

```bash
python -m scripts.evaluate --json
```

Accuracy definition: `accuracy = correct_predictions / total_evaluated_predictions` (computed directly against the dataset labels without altering labels).

Observed output on `data/sample_tickets.json` (1000 tickets):

```text
Slice                    Total   Language     Script   Category    Urgency
--------------------------------------------------------------------------
Overall                   1000    100.00%    100.00%     92.80%     79.40%

Per-Language Accuracy:
Slice                    Total   Language     Script   Category    Urgency
--------------------------------------------------------------------------
bangla                     640    100.00%    100.00%     88.75%     74.38%
english                    120    100.00%    100.00%    100.00%     90.00%
hindi                      240    100.00%    100.00%    100.00%     87.50%

Per-Script/Form Accuracy:
Slice                    Total   Language     Script   Category    Urgency
--------------------------------------------------------------------------
bangla / bengali           320    100.00%    100.00%     85.00%     75.00%
bangla / romanised         320    100.00%    100.00%     92.50%     73.75%
english / latin            120    100.00%    100.00%    100.00%     90.00%
hindi / devanagari         120    100.00%    100.00%    100.00%     90.00%
hindi / romanised          120    100.00%    100.00%    100.00%     85.00%
```

## Run Tests

With the virtual environment activated:

```bash
pytest
```

Or without activating `.venv` on Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Known Limitations

- Language detection and classification use deterministic rule/lexicon baselines; unseen romanised slang or subtle phrasing can still miss or fall back to `Triage`.
- The 1000-ticket dataset is synthetic; real production tickets will have broader phrasing and noise.
- Security-first urgency classifies suspicious/unknown login alerts as `high`, which differs from some `medium`-labelled samples in the synthetic dataset.
- `/admin/routing-rules`, `/agent/*`, and `/agent/reports` do not yet enforce user authentication or role-based access control (planned for Day 4).
- Customer-facing replies are simulated/stored internally in SQLite rather than dispatched via SMTP/email.
