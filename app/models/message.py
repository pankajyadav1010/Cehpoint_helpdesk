from datetime import datetime
from typing import TYPE_CHECKING
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.ticket import utc_now

if TYPE_CHECKING:
    from app.models.ticket import Ticket


class Message(Base):
    """Ticket conversation entry: customer message, agent reply, AI draft, or internal note."""

    __tablename__ = "messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ticket_id: Mapped[int] = mapped_column(
        ForeignKey("tickets.id", ondelete="CASCADE"), index=True, nullable=False
    )
    sender_type: Mapped[str] = mapped_column(String(24), index=True, nullable=False)
    author_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    is_internal: Mapped[bool] = mapped_column(
        Boolean, default=False, index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now, index=True, nullable=False
    )

    ticket: Mapped["Ticket"] = relationship(back_populates="messages")

    __table_args__ = (
        Index("ix_messages_ticket_internal_created", "ticket_id", "is_internal", "created_at"),
    )
