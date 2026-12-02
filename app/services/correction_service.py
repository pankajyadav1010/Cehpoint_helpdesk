from dataclasses import dataclass
from datetime import datetime, timezone
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.models.ticket_activity import TicketActivity
from app.models.ticket_correction import TicketCorrection
from app.schemas.ticket_correction import TicketCorrectionCreate


class TicketNotFoundError(LookupError):
    """Raised when a ticket ID does not exist."""


class NoCorrectionChangeError(ValueError):
    """Raised when submitted correction values match the current ticket state."""


@dataclass(frozen=True)
class RoutingAccuracyReport:
    """Correction-based routing accuracy over reviewed/corrected tickets."""

    has_corrections: bool
    message: str
    total_tickets: int
    total_corrections: int
    corrected_ticket_count: int
    queue_corrected_count: int
    category_corrected_count: int
    urgency_corrected_count: int
    routing_accuracy: float | None
    formula: str


def apply_ticket_correction(
    db: Session,
    ticket_id: int,
    payload: TicketCorrectionCreate,
) -> TicketCorrection:
    """Record a durable correction, update active ticket fields, and log activity."""
    ticket = db.get(Ticket, ticket_id)
    if ticket is None:
        raise TicketNotFoundError(f"Ticket {ticket_id} not found.")

    if (
        payload.category == ticket.category
        and payload.urgency == ticket.urgency
        and payload.queue == ticket.queue
    ):
        raise NoCorrectionChangeError(
            "No changes detected: select at least one different category, urgency, or queue."
        )

    if ticket.predicted_category is None:
        ticket.predicted_category = ticket.category
    if ticket.predicted_urgency is None:
        ticket.predicted_urgency = ticket.urgency
    if ticket.predicted_queue is None:
        ticket.predicted_queue = ticket.queue

    now = datetime.now(timezone.utc)
    prev_queue = ticket.queue
    correction = TicketCorrection(
        ticket_id=ticket.id,
        agent_id=payload.agent_id,
        original_category=ticket.category,
        corrected_category=payload.category,
        original_urgency=ticket.urgency,
        corrected_urgency=payload.urgency,
        original_queue=ticket.queue,
        corrected_queue=payload.queue,
        reason=payload.reason,
        created_at=now,
    )

    ticket.category = payload.category
    ticket.urgency = payload.urgency
    ticket.queue = payload.queue
    ticket.updated_at = now

    db.add(correction)
    db.add(
        TicketActivity(
            ticket_id=ticket.id,
            event_type="agent_correction",
            actor_id=payload.agent_id,
            summary=(
                f"Agent correction: category {correction.original_category} -> {payload.category}, "
                f"urgency {correction.original_urgency} -> {payload.urgency}, "
                f"queue {prev_queue} -> {payload.queue}"
            ),
            details=payload.reason,
            created_at=now,
        )
    )
    if prev_queue != payload.queue:
        db.add(
            TicketActivity(
                ticket_id=ticket.id,
                event_type="ticket_rerouted",
                actor_id=payload.agent_id,
                summary=f"Rerouted from {prev_queue} to {payload.queue}",
                created_at=now,
            )
        )

    db.commit()
    db.refresh(correction)
    return correction


def list_ticket_corrections(db: Session, ticket_id: int) -> list[TicketCorrection]:
    """Return correction history for a ticket, newest first."""
    return list(
        db.scalars(
            select(TicketCorrection)
            .where(TicketCorrection.ticket_id == ticket_id)
            .order_by(TicketCorrection.created_at.desc(), TicketCorrection.id.desc())
        )
    )


def calculate_routing_accuracy(db: Session) -> RoutingAccuracyReport:
    """Calculate routing accuracy strictly from reviewed/corrected tickets.

    Avoids assuming that unreviewed tickets were manually verified.
    """
    formula = "(reviewed_tickets - reviewed_tickets_with_queue_override) / reviewed_tickets"
    total_tickets = db.scalar(select(func.count(Ticket.id))) or 0
    total_corrections = db.scalar(select(func.count(TicketCorrection.id))) or 0

    if total_corrections == 0 or total_tickets == 0:
        return RoutingAccuracyReport(
            has_corrections=False,
            message="No agent corrections recorded yet.",
            total_tickets=total_tickets,
            total_corrections=0,
            corrected_ticket_count=0,
            queue_corrected_count=0,
            category_corrected_count=0,
            urgency_corrected_count=0,
            routing_accuracy=None,
            formula=formula,
        )

    corrected_tickets = list(
        db.scalars(
            select(Ticket).where(
                Ticket.id.in_(select(TicketCorrection.ticket_id).distinct())
            )
        )
    )
    corrected_ticket_count = len(corrected_tickets)
    queue_corrected_count = sum(
        1
        for t in corrected_tickets
        if t.predicted_queue is not None and t.queue != t.predicted_queue
    )
    category_corrected_count = sum(
        1
        for t in corrected_tickets
        if t.predicted_category is not None and t.category != t.predicted_category
    )
    urgency_corrected_count = sum(
        1
        for t in corrected_tickets
        if t.predicted_urgency is not None and t.urgency != t.predicted_urgency
    )

    reviewed_accuracy = (
        (corrected_ticket_count - queue_corrected_count) / corrected_ticket_count
    )
    kept_queue = corrected_ticket_count - queue_corrected_count
    return RoutingAccuracyReport(
        has_corrections=True,
        message=(
            f"Reviewed routing accuracy: {reviewed_accuracy * 100:.2f}% "
            f"({kept_queue}/{corrected_ticket_count} reviewed tickets kept predicted queue; "
            f"{total_corrections} total corrections across {total_tickets} tickets)"
        ),
        total_tickets=total_tickets,
        total_corrections=total_corrections,
        corrected_ticket_count=corrected_ticket_count,
        queue_corrected_count=queue_corrected_count,
        category_corrected_count=category_corrected_count,
        urgency_corrected_count=urgency_corrected_count,
        routing_accuracy=reviewed_accuracy,
        formula=formula,
    )
