from datetime import datetime
from typing import TYPE_CHECKING
from sqlalchemy import DateTime, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.ticket import utc_now

if TYPE_CHECKING:
    from app.models.ticket import Ticket


class TicketCorrection(Base):
    """Durable audit record of an agent's classification/routing correction."""

    __tablename__ = "ticket_corrections"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    agent_id: Mapped[str] = mapped_column(String(64), nullable=False)
    original_category: Mapped[str] = mapped_column(String(32), nullable=False)
    corrected_category: Mapped[str] = mapped_column(String(32), nullable=False)
    original_urgency: Mapped[str] = mapped_column(String(16), nullable=False)
    corrected_urgency: Mapped[str] = mapped_column(String(16), nullable=False)
    original_queue: Mapped[str] = mapped_column(String(32), nullable=False)
    corrected_queue: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(back_populates="corrections")
