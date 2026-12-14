"""Initialize the SQLite database, create tables, and load the sample tickets.

Run from the project root:
    python -m scripts.seed
    python -m scripts.seed --reset
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import random
import uuid
from sqlalchemy import func, select

from app.constants import DEFAULT_INTERNAL_AGENT_ID
from app.database import Base, SessionLocal, engine, init_db
from app.models.message import Message
from app.models.ticket import Ticket
from app.models.ticket_activity import TicketActivity
from app.services.auth_service import ensure_sample_users
from app.services.classifier import classify_ticket
from app.services.routing import select_queue
from app.services.sla import calculate_sla_due_at, get_sla_target_hours

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_tickets.json"


def _deterministic_timeline_for_ticket(
    idx: int,
    urgency: str,
    reference_now: datetime,
    rng: random.Random,
) -> tuple[datetime, datetime, datetime | None, str]:
    """Return deterministic (created_at, sla_due_at, first_response_at, status).

    Distributes tickets realistically across recent and historical windows so demo
    dashboards display On track, Due soon, Currently overdue, Responded on time,
    and Responded late states without altering dataset labels.
    """
    target_secs = get_sla_target_hours(urgency) * 3600.0
    bucket = idx % 20

    if bucket in (0, 1, 2, 3):
        # Recent unresponded: On track
        age_secs = max(300.0, target_secs * rng.uniform(0.12, 0.55))
        created_at = reference_now - timedelta(seconds=int(age_secs))
        first_response_at = None
        status = "in_progress" if bucket == 3 else "open"
    elif bucket in (4, 5):
        # Recent unresponded: Due soon (within final 25% of SLA window)
        age_secs = target_secs * rng.uniform(0.80, 0.93)
        created_at = reference_now - timedelta(seconds=int(age_secs))
        first_response_at = None
        status = "in_progress" if bucket == 5 else "open"
    elif bucket in (6, 7):
        # Recent responded on time
        age_secs = max(600.0, target_secs * rng.uniform(0.60, 1.80))
        created_at = reference_now - timedelta(seconds=int(age_secs))
        resp_delay = min(age_secs - 120.0, target_secs * rng.uniform(0.25, 0.65))
        resp_delay = max(120.0, resp_delay)
        first_response_at = created_at + timedelta(seconds=int(resp_delay))
        status = "resolved" if bucket == 6 else "waiting_for_customer"
    elif bucket == 8:
        # Recent responded late
        age_secs = target_secs * rng.uniform(2.00, 3.80)
        created_at = reference_now - timedelta(seconds=int(age_secs))
        resp_delay = target_secs * rng.uniform(1.20, 1.80)
        first_response_at = created_at + timedelta(seconds=int(resp_delay))
        status = "resolved"
    elif bucket == 9:
        # Recent unresponded: Currently overdue
        age_secs = target_secs * rng.uniform(1.20, 2.20)
        created_at = reference_now - timedelta(seconds=int(age_secs))
        first_response_at = None
        status = "open"
    elif bucket in (10, 11, 12, 13, 14, 15, 16):
        # Historical (1-14 days ago): Responded on time
        age_days = rng.uniform(1.0, 14.0)
        created_at = reference_now - timedelta(seconds=int(age_days * 86400))
        resp_delay = target_secs * rng.uniform(0.15, 0.85)
        first_response_at = created_at + timedelta(seconds=int(resp_delay))
        status = ("resolved", "closed", "waiting_for_customer")[bucket % 3]
    elif bucket in (17, 18):
        # Historical (1-14 days ago): Responded late
        age_days = rng.uniform(1.0, 14.0)
        created_at = reference_now - timedelta(seconds=int(age_days * 86400))
        resp_delay = target_secs * rng.uniform(1.15, 1.95)
        first_response_at = created_at + timedelta(seconds=int(resp_delay))
        status = "closed" if bucket == 18 else "resolved"
    else:
        # Historical (1-7 days ago): Unresponded & overdue
        age_days = rng.uniform(1.0, 7.0)
        created_at = reference_now - timedelta(seconds=int(age_days * 86400))
        first_response_at = None
        status = "in_progress"

    sla_due_at = calculate_sla_due_at(created_at, urgency)
    return created_at, sla_due_at, first_response_at, status


def seed_database(
    reset: bool = False,
    reference_now: datetime | None = None,
) -> int:
    """Create tables and load the deterministic sample ticket dataset.

    Returns the number of inserted tickets.
    """
    if reset:
        Base.metadata.drop_all(bind=engine)

    init_db()

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Sample dataset not found at {DATA_PATH}. "
            "Run `python -m scripts.generate_sample_data` first."
        )

    records = json.loads(DATA_PATH.read_text(encoding="utf-8"))
    anchor_now = (
        reference_now
        if reference_now is not None
        else datetime.now(timezone.utc).replace(second=0, microsecond=0)
    )
    rng = random.Random(2026)

    with SessionLocal() as db:
        users_created = ensure_sample_users(db)
        if users_created > 0:
            print(f"Created {users_created} sample staff user(s).")

        existing = db.scalar(select(func.count(Ticket.id))) or 0
        if existing > 0:
            print(
                f"Database already contains {existing} tickets. "
                "Skipping ticket seed (pass --reset to recreate)."
            )
            return 0

        created_tickets: list[tuple[Ticket, datetime | None]] = []

        for idx, item in enumerate(records):
            cls_result = classify_ticket(item["subject"], item["message"])
            confidence = cls_result.confidence
            queue = select_queue(
                item["category"],
                confidence,
                urgency=item["urgency"],
                language=item["language"],
                is_critical_security=(
                    item["category"] == "security_incident"
                    and cls_result.is_critical_security
                ),
            )
            created_at, sla_due_at, first_response_at, status = (
                _deterministic_timeline_for_ticket(
                    idx, item["urgency"], anchor_now, rng
                )
            )
            updated_at = first_response_at or created_at

            ticket = Ticket(
                ticket_number=f"PENDING-{uuid.uuid4().hex[:24]}",
                subject=item["subject"],
                status=status,
                customer_name=item["customer_name"],
                customer_email=item["customer_email"],
                message=item["message"],
                language=item["language"],
                script=item["script"],
                category=item["category"],
                urgency=item["urgency"],
                confidence=confidence,
                category_confidence=cls_result.category_confidence,
                urgency_confidence=cls_result.urgency_confidence,
                predicted_category=item["category"],
                predicted_urgency=item["urgency"],
                predicted_queue=queue,
                queue=queue,
                sla_due_at=sla_due_at,
                first_response_at=first_response_at,
                created_at=created_at,
                updated_at=updated_at,
            )
            db.add(ticket)
            created_tickets.append((ticket, first_response_at))

        db.flush()
        for ticket, first_resp in created_tickets:
            ticket.ticket_number = f"TKT-{ticket.created_at.year}-{ticket.id:06d}"
            db.add(
                Message(
                    ticket_id=ticket.id,
                    sender_type="customer",
                    author_id=ticket.customer_email,
                    content=ticket.message,
                    is_internal=False,
                    created_at=ticket.created_at,
                )
            )
            db.add(
                TicketActivity(
                    ticket_id=ticket.id,
                    event_type="ticket_created",
                    actor_id=ticket.customer_email,
                    summary=f"Ticket {ticket.ticket_number} created",
                    created_at=ticket.created_at,
                )
            )
            if first_resp is not None:
                db.add(
                    Message(
                        ticket_id=ticket.id,
                        sender_type="agent",
                        author_id=DEFAULT_INTERNAL_AGENT_ID,
                        content="Thank you for contacting support. Our team is assisting you with this request.",
                        is_internal=False,
                        created_at=first_resp,
                    )
                )
                db.add(
                    TicketActivity(
                        ticket_id=ticket.id,
                        event_type="reply_sent",
                        actor_id=DEFAULT_INTERNAL_AGENT_ID,
                        summary="First customer-facing reply sent (simulated)",
                        created_at=first_resp,
                    )
                )

        db.commit()
        print(f"Seeded {len(created_tickets)} sample tickets into the database.")
        return len(created_tickets)


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize and seed the helpdesk DB.")
    parser.add_argument(
        "--reset",
        action="store_true",
        help="Drop and recreate tables before loading sample data.",
    )
    args = parser.parse_args()
    seed_database(reset=args.reset)


if __name__ == "__main__":
    main()
