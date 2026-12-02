from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from app.config import get_settings


@dataclass(frozen=True)
class SlaInfo:
    """Authoritative server-side SLA state and human-readable countdown."""

    state: str  # on_track | due_soon | breached | responded | responded_late | closed
    label: str
    display_text: str
    due_at: datetime
    remaining_seconds: int | None
    breached_by_seconds: int | None
    response_seconds: int | None
    sla_met: bool | None = None


def ensure_utc(dt: datetime) -> datetime:
    """Normalize naive datetimes (e.g. from SQLite readback) to UTC."""
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_sla_target_hours(urgency: str) -> float:
    """Return configured SLA first-response target in hours for an urgency level."""
    settings = get_settings()
    targets = {
        "high": settings.sla_high_hours,
        "medium": settings.sla_medium_hours,
        "low": settings.sla_low_hours,
    }
    return targets.get(urgency, settings.sla_medium_hours)


def calculate_sla_due_at(created_at: datetime, urgency: str) -> datetime:
    """Calculate the UTC SLA first-response deadline from creation time and urgency."""
    utc_created = ensure_utc(created_at)
    return utc_created + timedelta(hours=get_sla_target_hours(urgency))


def format_duration(seconds: int) -> str:
    """Format non-negative seconds as HH:MM:SS."""
    total = max(0, int(seconds))
    hours, rem = divmod(total, 3600)
    minutes, secs = divmod(rem, 60)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}"


def get_sla_status(ticket, now: datetime | None = None) -> SlaInfo:
    """Compute current SLA state dynamically from UTC timestamps."""
    current_time = ensure_utc(now or datetime.now(timezone.utc))
    created_utc = ensure_utc(ticket.created_at)
    due_at = (
        ensure_utc(ticket.sla_due_at)
        if getattr(ticket, "sla_due_at", None) is not None
        else calculate_sla_due_at(created_utc, ticket.urgency)
    )

    first_response_raw = getattr(ticket, "first_response_at", None)
    if first_response_raw is not None:
        first_resp_utc = ensure_utc(first_response_raw)
        resp_secs = max(0, int((first_resp_utc - created_utc).total_seconds()))
        if first_resp_utc <= due_at:
            return SlaInfo(
                state="responded",
                label="Responded on time",
                display_text=f"Responded in {format_duration(resp_secs)}",
                due_at=due_at,
                remaining_seconds=None,
                breached_by_seconds=None,
                response_seconds=resp_secs,
                sla_met=True,
            )
        late_secs = max(1, int((first_resp_utc - due_at).total_seconds()))
        return SlaInfo(
            state="responded_late",
            label="Responded late",
            display_text=(
                f"Responded in {format_duration(resp_secs)} "
                f"(late by {format_duration(late_secs)})"
            ),
            due_at=due_at,
            remaining_seconds=None,
            breached_by_seconds=late_secs,
            response_seconds=resp_secs,
            sla_met=False,
        )

    ticket_status = getattr(ticket, "status", "open")
    if ticket_status in ("resolved", "closed"):
        return SlaInfo(
            state="closed",
            label="Closed (no reply)",
            display_text="Closed without customer reply",
            due_at=due_at,
            remaining_seconds=None,
            breached_by_seconds=None,
            response_seconds=None,
            sla_met=None,
        )

    delta_seconds = int((due_at - current_time).total_seconds())
    if delta_seconds <= 0:
        overdue = abs(delta_seconds)
        return SlaInfo(
            state="breached",
            label="Breached",
            display_text=f"Breached by {format_duration(overdue)}",
            due_at=due_at,
            remaining_seconds=0,
            breached_by_seconds=overdue,
            response_seconds=None,
            sla_met=False,
        )

    total_window_secs = max(1.0, (due_at - created_utc).total_seconds())
    due_soon_ratio = get_settings().sla_due_soon_ratio
    if delta_seconds <= total_window_secs * due_soon_ratio:
        return SlaInfo(
            state="due_soon",
            label="Due soon",
            display_text=f"{format_duration(delta_seconds)} remaining",
            due_at=due_at,
            remaining_seconds=delta_seconds,
            breached_by_seconds=None,
            response_seconds=None,
            sla_met=None,
        )

    return SlaInfo(
        state="on_track",
        label="On track",
        display_text=f"{format_duration(delta_seconds)} remaining",
        due_at=due_at,
        remaining_seconds=delta_seconds,
        breached_by_seconds=None,
        response_seconds=None,
        sla_met=None,
    )
