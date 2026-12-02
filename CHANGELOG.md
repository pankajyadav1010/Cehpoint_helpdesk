# Changelog

## Dataset Expansion (Bangla / Banglish)

- Expanded `data/sample_tickets.json` from 600 to 1000 deterministic labelled tickets via `scripts/generate_bangla_extension.py`, preserving the original 600 records unchanged and adding 200 Bengali-script Bangla and 200 Romanised Banglish tickets.
- Updated `tests/test_corrections.py` dataset-size assertion (`600` -> `1000`) and `README.md` dataset/evaluation documentation.

## Day 2

- Enhanced `BaselineClassifier` with security-first precedence across English, Hindi (Devanagari/Hinglish), and Bangla (Bengali/Banglish), plus separate `category_confidence` and `urgency_confidence`.
- Expanded romanised Banglish and Hinglish lexicons in `app/services/language.py`.
- Added `RoutingRule` model, CRUD service, priority-ordered rule evaluation, and `/admin/routing-rules` HTML UI + REST endpoints (`GET`/`POST`/`PUT`/`PATCH`).
- Added `TicketCorrection` model, correction service, durable audit history, original AI prediction preservation (`predicted_*`), and correction-based routing accuracy metric.
- Added in-place Day 1 -> Day 2 SQLite column upgrade helper in `app/database.py`.
- Updated agent queue to visually distinguish `Triage` tickets and display routing accuracy status.
- Added 600-ticket evaluation service (`app/services/evaluation.py`) and CLI (`scripts/evaluate.py`).
- Switched `httpx` to `httpx2` in `requirements.txt` to resolve Starlette 1.10.0 `TestClient` deprecation warning.
- Expanded `pytest` suite covering Day 1 + Day 2 classification, routing rules, triage, corrections, schema upgrade, and evaluation.

## Day 1

- Initialized FastAPI + SQLAlchemy + SQLite + Jinja2 application structure.
- Added `Ticket` database model with UTC timestamps and unique sequential `TKT-YYYY-NNNNNN` ticket numbers.
- Implemented baseline language/script detection for English, Hindi (Devanagari/Hinglish), and Bangla (Bengali/Banglish).
- Implemented replaceable `TicketClassifier` interface and deterministic `BaselineClassifier` for category, urgency, and rule-based confidence.
- Implemented basic queue routing (`Billing`, `Technical`, `Security`, `Account`, `Other`, `Triage`).
- Built public submission/confirmation flow (`/submit`, `/tickets`, `/tickets/confirmation/{ticket_number}`) and internal agent pages (`/agent/queue`, `/agent/tickets/{ticket_id}`).
- Generated 600 deterministic labelled multilingual sample tickets and added `scripts.seed` to initialize and seed SQLite.
- Added `pytest` suite covering language detection, classification, routing, ticket creation, validation, and error handling.
