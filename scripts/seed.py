"""Initialize the SQLite database, create tables, and load the 600 sample tickets.

Run from the project root:
    python -m scripts.seed
    python -m scripts.seed --reset
"""

import argparse
from datetime import datetime, timedelta, timezone
import json
from pathlib import Path
import uuid
from sqlalchemy import func, select

from app.database import Base, SessionLocal, engine, init_db
from app.models.ticket import Ticket
from app.services.classifier import classify_ticket
from app.services.routing import select_queue

DATA_PATH = Path(__file__).resolve().parent.parent / "data" / "sample_tickets.json"


def seed_database(reset: bool = False) -> int:
    """Create tables and load the deterministic 600-ticket dataset.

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

    with SessionLocal() as db:
        existing = db.scalar(select(func.count(Ticket.id))) or 0
        if existing > 0:
            print(
                f"Database already contains {existing} tickets. "
                "Skipping seed (pass --reset to recreate)."
            )
            return 0

        # Place sample timestamps in the recent past so newly submitted live
        # tickets appear first in the newest-first agent queue.
        base_time = datetime(2026, 1, 1, 0, 0, tzinfo=timezone.utc)
        created_tickets: list[Ticket] = []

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
            created_at = base_time + timedelta(minutes=15 * idx)

            ticket = Ticket(
                ticket_number=f"PENDING-{uuid.uuid4().hex}",
                subject=item["subject"],
                status="open",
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
                created_at=created_at,
                updated_at=created_at,
            )
            db.add(ticket)
            created_tickets.append(ticket)

        db.flush()
        for ticket in created_tickets:
            ticket.ticket_number = f"TKT-{ticket.created_at.year}-{ticket.id:06d}"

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
