from datetime import datetime, timezone
import uuid
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreate
from app.services.classifier import TicketClassifier, classify_ticket
from app.services.language import detect_language_and_script
from app.services.routing import select_queue


def create_ticket(
    db: Session,
    payload: TicketCreate,
    classifier: TicketClassifier | None = None,
) -> Ticket:
    """Run detection, classification, routing, and persist a new ticket."""
    combined_text = f"{payload.subject}\n{payload.message}"
    lang_result = detect_language_and_script(combined_text)
    cls_result = (
        classifier.classify(payload.subject, payload.message)
        if classifier is not None
        else classify_ticket(payload.subject, payload.message)
    )
    is_critical_sec = getattr(cls_result, "is_critical_security", False)
    cat_conf = getattr(cls_result, "category_confidence", cls_result.confidence)
    urg_conf = getattr(cls_result, "urgency_confidence", cls_result.confidence)

    queue = select_queue(
        cls_result.category,
        cls_result.confidence,
        urgency=cls_result.urgency,
        language=lang_result.language,
        is_critical_security=is_critical_sec,
        db=db,
    )

    now = datetime.now(timezone.utc)
    # Use a temporary unique placeholder so ticket_number stays NOT NULL UNIQUE
    # before SQLite assigns the monotonic primary key id.
    ticket = Ticket(
        ticket_number=f"PENDING-{uuid.uuid4().hex}",
        subject=payload.subject,
        status="open",
        customer_name=payload.customer_name,
        customer_email=str(payload.customer_email),
        message=payload.message,
        language=lang_result.language,
        script=lang_result.script,
        category=cls_result.category,
        urgency=cls_result.urgency,
        confidence=cls_result.confidence,
        category_confidence=cat_conf,
        urgency_confidence=urg_conf,
        predicted_category=cls_result.category,
        predicted_urgency=cls_result.urgency,
        predicted_queue=queue,
        queue=queue,
        created_at=now,
        updated_at=now,
    )
    db.add(ticket)
    db.flush()
    ticket.ticket_number = f"TKT-{now.year}-{ticket.id:06d}"
    db.commit()
    db.refresh(ticket)
    return ticket


def list_tickets(
    db: Session,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Ticket], int]:
    """Return paginated tickets (newest first) along with the total ticket count."""
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 200))
    offset = (safe_page - 1) * safe_size

    total = db.scalar(select(func.count(Ticket.id))) or 0
    rows = list(
        db.scalars(
            select(Ticket)
            .order_by(Ticket.created_at.desc(), Ticket.id.desc())
            .offset(offset)
            .limit(safe_size)
        )
    )
    return rows, total


def get_ticket_by_id(db: Session, ticket_id: int) -> Ticket | None:
    """Fetch a ticket by primary key ID."""
    return db.get(Ticket, ticket_id)


def get_ticket_by_number(db: Session, ticket_number: str) -> Ticket | None:
    """Fetch a ticket by its human-readable ticket number."""
    return db.scalar(select(Ticket).where(Ticket.ticket_number == ticket_number))
