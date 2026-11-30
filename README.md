# Cehpoint Helpdesk (Day 1)

Installable multilingual helpdesk foundation supporting English, Hindi (Devanagari and romanised Hinglish), and Bangla (Bengali and romanised Banglish).

## Project Purpose

Day 1 delivers the core vertical slice:

- Public ticket intake (`GET /submit`, `POST /tickets`, `GET /tickets/confirmation/{ticket_number}`)
- Input validation with Pydantic
- Deterministic language and script detection (`english`/`latin`, `hindi`/`devanagari`, `hindi`/`romanised`, `bangla`/`bengali`, `bangla`/`romanised`)
- Baseline keyword/rule classification for category and urgency with rule-derived confidence scores
- Queue routing (`Billing`, `Technical`, `Security`, `Account`, `Other`, `Triage`)
- Unique sequential human-readable ticket numbers (`TKT-YYYY-NNNNNN`)
- Internal agent queue (`GET /agent/queue`) and ticket detail view (`GET /agent/tickets/{ticket_id}`)
- Deterministic 600-ticket synthetic labelled dataset and database seed script

## Architecture Overview

```text
app/
  main.py                  FastAPI app factory, static mount, exception handlers
  config.py                Environment-backed settings via pydantic-settings
  database.py              SQLAlchemy engine, session dependency, table creation
  web.py                   Jinja2 template setup and shared error rendering
  models/ticket.py         Ticket SQLAlchemy ORM model
  schemas/ticket.py        Pydantic validation and read schemas
  routers/public.py        Customer submission and confirmation routes
  routers/agent.py         Internal agent queue and ticket detail routes
  services/language.py     Script + romanised Hinglish/Banglish heuristic detector
  services/classifier.py   Baseline category/urgency classifier (replaceable interface)
  services/routing.py      Category-to-queue and low-confidence Triage routing
  services/ticket_service.py  Ticket persistence and query operations
  templates/               Jinja2 HTML templates
  static/                  CSS stylesheet
data/sample_tickets.json   600 deterministic labelled multilingual tickets
scripts/                   Dataset generator and database seed script
tests/                     pytest unit and integration tests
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

Copy `.env.example` to `.env` (optional; sensible defaults are built in):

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
- `LOW_CONFIDENCE_THRESHOLD`: Confidence cutoff below which tickets route to `Triage` (default `0.60`)
- `MAX_SUBJECT_LENGTH`: Max allowed subject length (default `200`)
- `MAX_MESSAGE_LENGTH`: Max allowed message length (default `5000`)

## Database Initialization and Sample Data

Run the seed script to create the SQLite database (`helpdesk.db`), create tables, and load the 600 deterministic sample tickets:

```bash
python -m scripts.seed
```

To wipe and re-seed the database from scratch:

```bash
python -m scripts.seed --reset
```

To regenerate `data/sample_tickets.json` deterministically:

```bash
python -m scripts.generate_sample_data
```

## Start the Server

```bash
uvicorn app.main:app --reload
```

## Open the Application

- Public ticket form: http://127.0.0.1:8000/submit
- Agent queue: http://127.0.0.1:8000/agent/queue

## Run Tests

With the virtual environment activated:

```bash
pytest
```

Or without activating `.venv` on Windows (PowerShell):

```powershell
.\.venv\Scripts\python.exe -m pytest
```
# Cehpoint_helpdesk
