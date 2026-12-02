from datetime import datetime, timezone
from typing import TYPE_CHECKING
from sqlalchemy import DateTime, Float, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.message import Message
    from app.models.ticket_activity import TicketActivity
    from app.models.ticket_correction import TicketCorrection


def utc_now() -> datetime:
    """Return the current timezone-aware UTC timestamp."""
    return datetime.now(timezone.utc)


class Ticket(Base):
    """Support ticket persisted in SQLite."""

    __tablename__ = "tickets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_number: Mapped[str] = mapped_column(
        String(32), unique=True, index=True, nullable=False
    )
    subject: Mapped[str] = mapped_column(String(200), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32), default="open", index=True, nullable=False
    )
    customer_name: Mapped[str] = mapped_column(String(120), nullable=False)
    customer_email: Mapped[str] = mapped_column(
        String(254), index=True, nullable=False
    )
    message: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    script: Mapped[str] = mapped_column(String(32), nullable=False)
    category: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    urgency: Mapped[str] = mapped_column(String(16), index=True, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, nullable=False)
    category_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    urgency_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    predicted_category: Mapped[str | None] = mapped_column(String(32), nullable=True)
    predicted_urgency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    predicted_queue: Mapped[str | None] = mapped_column(String(32), nullable=True)
    queue: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    assigned_agent: Mapped[str | None] = mapped_column(
        String(64), index=True, nullable=True
    )
    sla_due_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    first_response_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), index=True, nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False
    )

    corrections: Mapped[list["TicketCorrection"]] = relationship(
        back_populates="ticket",
        order_by="TicketCorrection.created_at.desc(), TicketCorrection.id.desc()",
        cascade="all, delete-orphan",
    )
    messages: Mapped[list["Message"]] = relationship(
        back_populates="ticket",
        order_by="Message.created_at.asc(), Message.id.asc()",
        cascade="all, delete-orphan",
    )
    activities: Mapped[list["TicketActivity"]] = relationship(
        back_populates="ticket",
        order_by="TicketActivity.created_at.desc(), TicketActivity.id.desc()",
        cascade="all, delete-orphan",
    )

    __table_args__ = (
        Index("ix_tickets_queue_status_created", "queue", "status", "created_at"),
    )
