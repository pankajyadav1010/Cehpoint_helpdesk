from datetime import datetime, timezone
import uuid
from sqlalchemy import and_, delete, func, or_, select
from sqlalchemy.orm import Session

from app.constants import DEFAULT_INTERNAL_AGENT_ID, VALID_QUEUES, VALID_STATUSES
from app.models.message import Message
from app.models.ticket import Ticket
from app.models.ticket_activity import TicketActivity
from app.schemas.ticket import TicketCreate
from app.services.classifier import TicketClassifier, classify_ticket
from app.services.language import detect_language_and_script
from app.services.routing import select_queue
from app.services.sla import calculate_sla_due_at


class TicketNotFoundError(LookupError):
    """Raised when a ticket does not exist."""


class InvalidStatusTransitionError(ValueError):
    """Raised when a status change is invalid or unchanged."""


def create_ticket(
    db: Session,
    payload: TicketCreate,
    classifier: TicketClassifier | None = None,
) -> Ticket:
    """Run detection, classification, routing, SLA setup, and persist a new ticket."""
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
    sla_due_at = calculate_sla_due_at(now, cls_result.urgency)

    ticket = Ticket(
        ticket_number=f"PENDING-{uuid.uuid4().hex[:24]}",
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
        sla_due_at=sla_due_at,
        created_at=now,
        updated_at=now,
    )
    db.add(ticket)
    db.flush()
    ticket.ticket_number = f"TKT-{now.year}-{ticket.id:06d}"

    db.add(
        Message(
            ticket_id=ticket.id,
            sender_type="customer",
            author_id=str(payload.customer_email),
            content=payload.message,
            is_internal=False,
            created_at=now,
        )
    )
    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            event_type="ticket_created",
            actor_id=str(payload.customer_email),
            summary=f"Ticket {ticket.ticket_number} created",
            details=f"Language: {lang_result.language} ({lang_result.script}), Urgency: {cls_result.urgency}",
            created_at=now,
        )
    )
    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            event_type="ticket_routed",
            actor_id="system",
            summary=f"Routed to {queue} queue",
            details=f"Category: {cls_result.category}, Confidence: {cls_result.confidence:.2f}",
            created_at=now,
        )
    )

    db.commit()
    db.refresh(ticket)
    return ticket


def list_tickets(
    db: Session,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Ticket], int]:
    """Return paginated tickets (newest first) along with the total ticket count."""
    return list_workspace_tickets(db, page=page, page_size=page_size)


def list_workspace_tickets(
    db: Session,
    *,
    queue: str | None = None,
    quick_filter: str | None = None,
    agent_id: str = DEFAULT_INTERNAL_AGENT_ID,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[Ticket], int]:
    """Return filtered, paginated tickets for the agent workspace."""
    safe_page = max(1, page)
    safe_size = max(1, min(page_size, 200))
    offset = (safe_page - 1) * safe_size

    conditions = []
    if queue and queue != "All" and queue in VALID_QUEUES:
        conditions.append(Ticket.queue == queue)

    if quick_filter in VALID_STATUSES:
        conditions.append(Ticket.status == quick_filter)
    elif quick_filter == "high_urgency":
        conditions.append(Ticket.urgency == "high")
    elif quick_filter == "triage":
        conditions.append(Ticket.queue == "Triage")
    elif quick_filter == "sla_breached":
        now = datetime.now(timezone.utc)
        conditions.append(
            or_(
                and_(
                    Ticket.first_response_at.is_(None),
                    Ticket.status.notin_(("resolved", "closed")),
                    Ticket.sla_due_at.is_not(None),
                    Ticket.sla_due_at < now,
                ),
                and_(
                    Ticket.first_response_at.is_not(None),
                    Ticket.sla_due_at.is_not(None),
                    Ticket.first_response_at > Ticket.sla_due_at,
                ),
            )
        )
    elif quick_filter == "my_tickets":
        conditions.append(Ticket.assigned_agent == agent_id)

    count_stmt = select(func.count(Ticket.id))
    rows_stmt = select(Ticket)
    if conditions:
        count_stmt = count_stmt.where(*conditions)
        rows_stmt = rows_stmt.where(*conditions)

    total = db.scalar(count_stmt) or 0
    rows = list(
        db.scalars(
            rows_stmt.order_by(Ticket.created_at.desc(), Ticket.id.desc())
            .offset(offset)
            .limit(safe_size)
        )
    )
    return rows, total


def get_queue_counts(db: Session) -> dict[str, int]:
    """Return ticket counts keyed by queue plus 'All'."""
    counts = {q: 0 for q in VALID_QUEUES}
    rows = db.execute(
        select(Ticket.queue, func.count(Ticket.id)).group_by(Ticket.queue)
    ).all()
    total = 0
    for q_name, cnt in rows:
        counts[q_name] = int(cnt)
        total += int(cnt)
    counts["All"] = total
    return counts


def get_ticket_by_id(db: Session, ticket_id: int) -> Ticket | None:
    """Fetch a ticket by primary key ID."""
    return db.get(Ticket, ticket_id)


def get_ticket_by_number(db: Session, ticket_number: str) -> Ticket | None:
    """Fetch a ticket by its human-readable ticket number."""
    return db.scalar(select(Ticket).where(Ticket.ticket_number == ticket_number))


def get_ticket_thread(db: Session, ticket: Ticket) -> list[Message]:
    """Return conversation thread (customer messages, agent replies, internal notes)."""
    messages = list(
        db.scalars(
            select(Message)
            .where(
                Message.ticket_id == ticket.id,
                Message.sender_type != "ai_draft",
            )
            .order_by(Message.created_at.asc(), Message.id.asc())
        )
    )
    if not messages:
        # Backfill initial customer message for tickets created before Day 3.
        initial = Message(
            ticket_id=ticket.id,
            sender_type="customer",
            author_id=ticket.customer_email,
            content=ticket.message,
            is_internal=False,
            created_at=ticket.created_at,
        )
        db.add(initial)
        db.commit()
        db.refresh(initial)
        return [initial]
    return messages


def get_pending_ai_draft(db: Session, ticket_id: int) -> Message | None:
    """Return the current unsent AI reply draft for a ticket if one exists."""
    return db.scalar(
        select(Message)
        .where(
            Message.ticket_id == ticket_id,
            Message.sender_type == "ai_draft",
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
    )


def discard_ai_draft(
    db: Session,
    ticket_id: int,
    *,
    actor_id: str = DEFAULT_INTERNAL_AGENT_ID,
) -> bool:
    """Delete any pending AI draft for a ticket and record activity if removed."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    result = db.execute(
        delete(Message).where(
            Message.ticket_id == ticket_id,
            Message.sender_type == "ai_draft",
        )
    )
    if result.rowcount and result.rowcount > 0:
        db.add(
            TicketActivity(
                ticket_id=ticket_id,
                event_type="ai_draft_discarded",
                actor_id=actor_id,
                summary="AI reply draft discarded",
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
        return True
    db.commit()
    return False


def add_internal_note(
    db: Session,
    ticket_id: int,
    content: str,
    *,
    actor_id: str = DEFAULT_INTERNAL_AGENT_ID,
) -> Message:
    """Persist an internal agent note without affecting SLA or customer thread."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    now = datetime.now(timezone.utc)
    note = Message(
        ticket_id=ticket.id,
        sender_type="agent",
        author_id=actor_id,
        content=content,
        is_internal=True,
        created_at=now,
    )
    ticket.updated_at = now
    db.add(note)
    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            event_type="internal_note_added",
            actor_id=actor_id,
            summary="Internal note added",
            details=content[:140],
            created_at=now,
        )
    )
    db.commit()
    db.refresh(note)
    return note


def send_agent_reply(
    db: Session,
    ticket_id: int,
    content: str,
    *,
    actor_id: str = DEFAULT_INTERNAL_AGENT_ID,
) -> Message:
    """Store a simulated/internal customer-facing reply and update first_response_at."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    now = datetime.now(timezone.utc)
    reply = Message(
        ticket_id=ticket.id,
        sender_type="agent",
        author_id=actor_id,
        content=content,
        is_internal=False,
        created_at=now,
    )
    db.add(reply)

    # Clear any pending AI draft once the reply has been sent.
    db.execute(
        delete(Message).where(
            Message.ticket_id == ticket.id,
            Message.sender_type == "ai_draft",
        )
    )

    is_first_response = ticket.first_response_at is None
    if is_first_response:
        ticket.first_response_at = now

    if ticket.status == "open":
        ticket.status = "waiting_for_customer"
    ticket.updated_at = now

    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            event_type="reply_sent",
            actor_id=actor_id,
            summary=(
                "First customer-facing reply sent (simulated)"
                if is_first_response
                else "Customer-facing reply sent (simulated)"
            ),
            details=content[:140],
            created_at=now,
        )
    )
    db.commit()
    db.refresh(reply)
    return reply


def update_ticket_status(
    db: Session,
    ticket_id: int,
    new_status: str,
    *,
    actor_id: str = DEFAULT_INTERNAL_AGENT_ID,
) -> Ticket:
    """Update a ticket's status within the controlled status set and log activity."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")
    if new_status not in VALID_STATUSES:
        raise InvalidStatusTransitionError(f"Invalid status '{new_status}'.")
    if ticket.status == new_status:
        raise InvalidStatusTransitionError(f"Ticket is already in '{new_status}' status.")

    previous = ticket.status
    now = datetime.now(timezone.utc)
    ticket.status = new_status
    ticket.updated_at = now

    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            event_type="status_changed",
            actor_id=actor_id,
            summary=f"Status changed: {previous} -> {new_status}",
            created_at=now,
        )
    )
    db.commit()
    db.refresh(ticket)
    return ticket


def assign_ticket(
    db: Session,
    ticket_id: int,
    assigned_agent: str | None,
    *,
    actor_id: str = DEFAULT_INTERNAL_AGENT_ID,
) -> Ticket:
    """Assign or unassign a ticket to an internal agent identifier."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    previous = ticket.assigned_agent
    if previous == assigned_agent:
        return ticket

    now = datetime.now(timezone.utc)
    ticket.assigned_agent = assigned_agent
    ticket.updated_at = now

    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            event_type="assignment_changed",
            actor_id=actor_id,
            summary=(
                f"Assigned to {assigned_agent}"
                if assigned_agent
                else f"Unassigned from {previous}"
            ),
            created_at=now,
        )
    )
    db.commit()
    db.refresh(ticket)
    return ticket


def list_ticket_activities(db: Session, ticket_id: int) -> list[TicketActivity]:
    """Return internal activity timeline events for a ticket, newest first."""
    return list(
        db.scalars(
            select(TicketActivity)
            .where(TicketActivity.ticket_id == ticket_id)
            .order_by(TicketActivity.created_at.desc(), TicketActivity.id.desc())
        )
    )
