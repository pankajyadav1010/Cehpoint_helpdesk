from dataclasses import dataclass
from datetime import datetime, timezone
from types import SimpleNamespace
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.constants import (
    VALID_CATEGORIES,
    VALID_LANGUAGES,
    VALID_QUEUES,
    VALID_STATUSES,
    VALID_URGENCIES,
)
from app.models.ticket import Ticket
from app.models.ticket_activity import TicketActivity
from app.services.correction_service import RoutingAccuracyReport, calculate_routing_accuracy
from app.services.sla import ensure_utc, format_duration, get_sla_status


@dataclass(frozen=True)
class HelpdeskReport:
    """Operational metrics computed from database aggregations."""

    total_tickets: int
    by_language: dict[str, int]
    by_script: dict[str, int]
    by_category: dict[str, int]
    by_urgency: dict[str, int]
    by_queue: dict[str, int]
    by_status: dict[str, int]
    triage_count: int
    routing_accuracy: RoutingAccuracyReport
    responded_count: int
    unresponded_count: int
    responded_on_time_count: int
    responded_late_count: int
    currently_overdue_count: int
    currently_on_track_count: int
    due_soon_count: int
    sla_breached_count: int
    avg_first_response_seconds: float | None
    avg_first_response_display: str
    ai_drafts_generated: int
    ai_draft_failures: int
    ai_provider: str


def _grouped_counts(db: Session, column, keys: tuple[str, ...] | None = None) -> dict[str, int]:
    counts: dict[str, int] = {k: 0 for k in keys} if keys else {}
    rows = db.execute(select(column, func.count(Ticket.id)).group_by(column)).all()
    for key, cnt in rows:
        counts[str(key)] = int(cnt)
    return counts


def generate_helpdesk_report(db: Session, now: datetime | None = None) -> HelpdeskReport:
    """Compute operational helpdesk metrics efficiently without fabricating data."""
    current_time = ensure_utc(now or datetime.now(timezone.utc))
    settings = get_settings()

    total_tickets = db.scalar(select(func.count(Ticket.id))) or 0
    by_language = _grouped_counts(db, Ticket.language, VALID_LANGUAGES)
    by_script = _grouped_counts(
        db, Ticket.script, ("latin", "devanagari", "bengali", "romanised")
    )
    by_category = _grouped_counts(db, Ticket.category, VALID_CATEGORIES)
    by_urgency = _grouped_counts(db, Ticket.urgency, VALID_URGENCIES)
    by_queue = _grouped_counts(db, Ticket.queue, VALID_QUEUES)
    by_status = _grouped_counts(db, Ticket.status, VALID_STATUSES)

    triage_count = by_queue.get("Triage", 0)
    routing_accuracy = calculate_routing_accuracy(db)

    # Fetch only lightweight SLA timestamp/status columns rather than full Ticket/Message blobs.
    sla_rows = db.execute(
        select(
            Ticket.created_at,
            Ticket.sla_due_at,
            Ticket.first_response_at,
            Ticket.status,
            Ticket.urgency,
        )
    ).all()

    responded_on_time_count = 0
    responded_late_count = 0
    currently_overdue_count = 0
    currently_on_track_count = 0
    due_soon_count = 0
    response_durations: list[float] = []

    for created_at, sla_due_at, first_response_at, status, urgency in sla_rows:
        snapshot = SimpleNamespace(
            created_at=created_at,
            sla_due_at=sla_due_at,
            first_response_at=first_response_at,
            status=status,
            urgency=urgency,
        )
        sla = get_sla_status(snapshot, now=current_time)
        if sla.state == "responded":
            responded_on_time_count += 1
            if sla.response_seconds is not None:
                response_durations.append(float(sla.response_seconds))
        elif sla.state == "responded_late":
            responded_late_count += 1
            if sla.response_seconds is not None:
                response_durations.append(float(sla.response_seconds))
        elif sla.state == "breached":
            currently_overdue_count += 1
        elif sla.state == "due_soon":
            due_soon_count += 1
        elif sla.state == "on_track":
            currently_on_track_count += 1

    responded_count = responded_on_time_count + responded_late_count
    unresponded_count = max(0, total_tickets - responded_count)
    sla_breached_count = currently_overdue_count + responded_late_count

    if responded_count > 0:
        avg_seconds = sum(response_durations) / responded_count
        avg_display = format_duration(int(round(avg_seconds)))
    else:
        avg_seconds = None
        avg_display = "No data available yet."

    activity_rows = db.execute(
        select(TicketActivity.event_type, func.count(TicketActivity.id))
        .where(TicketActivity.event_type.in_(("ai_draft_generated", "ai_draft_failed")))
        .group_by(TicketActivity.event_type)
    ).all()
    activity_counts = {event: int(cnt) for event, cnt in activity_rows}

    provider_status = (
        f"Groq ({settings.groq_model})"
        if settings.has_groq_api_key
        else f"Groq ({settings.groq_model}, key not configured)"
    )

    return HelpdeskReport(
        total_tickets=total_tickets,
        by_language=by_language,
        by_script=by_script,
        by_category=by_category,
        by_urgency=by_urgency,
        by_queue=by_queue,
        by_status=by_status,
        triage_count=triage_count,
        routing_accuracy=routing_accuracy,
        responded_count=responded_count,
        unresponded_count=unresponded_count,
        responded_on_time_count=responded_on_time_count,
        responded_late_count=responded_late_count,
        currently_overdue_count=currently_overdue_count,
        currently_on_track_count=currently_on_track_count,
        due_soon_count=due_soon_count,
        sla_breached_count=sla_breached_count,
        avg_first_response_seconds=avg_seconds,
        avg_first_response_display=avg_display,
        ai_drafts_generated=activity_counts.get("ai_draft_generated", 0),
        ai_draft_failures=activity_counts.get("ai_draft_failed", 0),
        ai_provider=provider_status,
    )
