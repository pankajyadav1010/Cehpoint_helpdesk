# Changelog

## Day 1

- Initialized FastAPI + SQLAlchemy + SQLite + Jinja2 application structure.
- Added `Ticket` database model with UTC timestamps and unique sequential `TKT-YYYY-NNNNNN` ticket numbers.
- Implemented baseline language/script detection for English, Hindi (Devanagari/Hinglish), and Bangla (Bengali/Banglish).
- Implemented replaceable `TicketClassifier` interface and deterministic `BaselineClassifier` for category, urgency, and rule-based confidence.
- Implemented basic queue routing (`Billing`, `Technical`, `Security`, `Account`, `Other`, `Triage`).
- Built public submission/confirmation flow (`/submit`, `/tickets`, `/tickets/confirmation/{ticket_number}`) and internal agent pages (`/agent/queue`, `/agent/tickets/{ticket_id}`).
- Generated 600 deterministic labelled multilingual sample tickets and added `scripts.seed` to initialize and seed SQLite.
- Added `pytest` suite covering language detection, classification, routing, ticket creation, validation, and error handling.
