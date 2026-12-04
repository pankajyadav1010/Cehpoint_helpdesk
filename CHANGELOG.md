# Changelog

## [v1.0.0] - 2026-12-04

Final release packaging all Cehpoint Helpdesk functionality cleanly for clean-machine deployment and review.

### Added & Verified
- **Multilingual Ticket Intake**: Public ticket submission (`GET /submit`, `POST /tickets`) with confirmation numbers (`TKT-YYYY-NNNNNN`) across English, Hindi (Devanagari & Hinglish), and Bangla (Bengali script & Banglish).
- **Language/Script Detection & Classification**: Deterministic detection (`100.00%` language and script accuracy on 1000 synthetic tickets) and lexicon-based classification (`92.80%` category accuracy, `79.40%` urgency accuracy) with Security-first precedence across English, Hindi/Hinglish, and Bangla/Banglish security indicators.
- **Security Routing, Custom Rules & Triage**: Server-side routing precedence (`Critical Security -> Enabled Custom RoutingRule -> Low-Confidence Triage (< 0.60) -> Category Default -> Other fallback`), Admin routing rules UI/API (`/admin/routing-rules`), and agent feedback corrections with preserved original predictions.
- **Agent Workspace, Thread, Notes & Statuses**: Paginated queue/filter workspace (`/agent/queue`), customer conversation thread, protected internal-only notes, controlled ticket status transitions, assignment, and unified activity timeline.
- **SLA Timers & Operational Reports**: Configurable UTC first-response targets (`1h` High, `4h` Medium, `24h` Low) distinguishing `On track`, `Due soon`, `Currently overdue`, `Responded on time`, and `Responded late`, plus `/agent/reports` dashboard (HTML & JSON).
- **Optional Groq AI Reply Drafting**: Editable human-in-the-loop reply drafting (`ReplyDraftService` + `GroqService`, `max_tokens=1024`) in the customer's language and script with graceful fallback when unconfigured or unavailable; never sends replies automatically.
- **Staff Authentication, RBAC & Account Management**: Salted PBKDF2-HMAC-SHA256 authentication, `HttpOnly` SHA-256 sessions, `/login`, `/logout`, `/account/password` self-service rotation, `must_change_password` support, Admin `/admin/staff` (Agent creation, enable/disable with session revocation, temporary password reset), strict `admin` vs `agent` authorization, and no public staff signup.
- **Rate Limiting, Validation, Installer & Packaging**: Process-local sliding-window IP rate limiter on `POST /tickets` (`HTTP 429` + `Retry-After`), `GET /health`, one-command Windows installation (`scripts/install.ps1`, `scripts/verify_install.ps1`, `scripts/start.ps1`), 1000-ticket deterministic dataset + `scripts/evaluate.py`, 69 passing `pytest` tests, `RELEASE.md`, and complete 24-section `README.md`.

## Day 4

- Added session-based authentication (`User`, `UserSession` models, `display_name` and `must_change_password` with in-place SQLite column migration, PBKDF2-HMAC-SHA256 password hashing, SHA-256 hashed server-side session tokens, `HttpOnly` cookies, `/login`, `/logout`).
- Added self-service Change Password (`/account/password`) for authenticated `admin` and `agent` users with current-password check, policy validation, confirmation check, old-password invalidation, and automatic prompt redirect when `must_change_password` is set on newly created Agents or Admin temporary password resets.
- Enforced server-side role-based authorization (`admin` for `/admin/routing-rules` and `/admin/staff`, authenticated `admin`/`agent` for `/agent/*` and `/agent/reports`, keeping `/submit`, `/tickets`, `/health`, and `/login` public with no public staff signup).
- Added Admin Staff Management (`GET /admin/staff`, `POST /admin/staff` to create Agent accounts only, `POST /admin/staff/{id}/toggle` to enable/disable Agents with immediate session revocation, and `POST /admin/staff/{id}/reset-password`) plus role-aware navigation.
- Seeded demo staff accounts (`admin`, `agent`) via `scripts/seed.py` without storing plaintext passwords, and documented them under `Demo Staff Accounts` in `README.md`.
- Added configurable process-local sliding-window rate limiting on `POST /tickets` (`PUBLIC_TICKET_RATE_LIMIT=5`, `PUBLIC_TICKET_RATE_WINDOW_SECONDS=600`) returning HTTP 429 cleanly.
- Added `GET /health` endpoint checking database connectivity without exposing secrets.
- Added one-command PowerShell installer (`scripts/install.ps1` printing clear development/demo login info once on install), verification script (`scripts/verify_install.ps1`), and start script (`scripts/start.ps1`).
- Updated `scripts/evaluate.py` to print a per-language accuracy table (`English`, `Hindi`, `Bangla`, `Overall`) alongside the script/form breakdown.
- Expanded `pytest` suite to 68 tests covering password rotation, auth, staff management, RBAC, rate limiting, XSS escaping, secret safety, detection, routing rules, SLA states, AI drafts, and reports.

## SLA & Sample Data Distribution Fix

- Updated `app/services/sla.py` to distinguish `responded` (on time: `first_response_at <= sla_due_at`), `responded_late` (late: `first_response_at > sla_due_at`), `breached` (unresolved/unresponded past deadline), `due_soon`, `on_track`, and `closed` without counting timely historical responses as breached.
- Updated `app/services/report_service.py`, `app/services/ticket_service.py`, and `app/templates/agent_reports.html` to report `currently_on_track_count`, `due_soon_count`, `currently_overdue_count`, `responded_on_time_count`, `responded_late_count`, and `sla_breached_count` (`overdue + responded_late`).
- Updated `scripts/seed.py` deterministic timestamp/response distribution over recent and 1–14 day windows without altering `data/sample_tickets.json`.
- Expanded `tests/test_workspace_sla.py` with full SLA state, late-response, and 1000-ticket distribution coverage.

## Day 3

- Added `Message` and `TicketActivity` models plus `assigned_agent`, `sla_due_at`, and `first_response_at` fields on `Ticket` with in-place SQLite migration and backfill.
- Upgraded `/agent/queue` (and `/agent/queues`) into an Agent Workspace with queue navigation tabs, ticket counts, status/urgency/SLA/My Tickets filters, and SLA status badges.
- Implemented server-authoritative SLA calculation (`app/services/sla.py`) with configurable `1h`/`4h`/`24h` targets (`on_track`, `due_soon`, `breached`, `responded`) and optional progressive-enhancement countdown ticker.
- Added ticket conversation thread (customer messages, simulated agent replies, internal-only notes), controlled status workflow (`open`, `in_progress`, `waiting_for_customer`, `resolved`, `closed`), agent assignment, and unified activity timeline.
- Added `ReplyDraftService` (`app/services/reply_draft_service.py`) reusing `GroqService` for customer-language reply drafting (`Generate AI Reply`, edit, regenerate, discard, send) with graceful fallback when Groq is unconfigured or fails.
- Added `GET /agent/reports` (`app/services/report_service.py`) covering volume, language/script, category/urgency, status, SLA/first-response, AI draft metrics, and reviewed-ticket routing accuracy separated from unreviewed volume.
- Added Day 3 automated tests (`tests/test_workspace_sla.py`, `tests/test_ai_reply_and_reports.py`).

## Pre-Day 3 (Groq Provider Foundation)

- Added optional `groq` SDK dependency (`groq>=1.0.0,<2.0.0`) and environment settings (`GROQ_API_KEY`, `GROQ_MODEL`, `GROQ_TIMEOUT_SECONDS`) in `.env.example` and `app/config.py` using `SecretStr`.
- Added decoupled, lazy-initialized `GroqService` in `app/services/groq_client.py` with safe timeout/error handling and secret scrubbing.
- Added unit tests in `tests/test_groq_client.py` verifying optional startup, configuration masking, SDK initialization, error handling, and log safety.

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
