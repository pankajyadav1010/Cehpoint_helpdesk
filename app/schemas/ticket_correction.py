from datetime import datetime
from pydantic import BaseModel, ConfigDict, field_validator

from app.constants import VALID_CATEGORIES, VALID_QUEUES, VALID_URGENCIES


class TicketCorrectionCreate(BaseModel):
    """Validated agent correction payload for category, urgency, and queue."""

    category: str
    urgency: str
    queue: str
    agent_id: str = "agent-internal"
    reason: str | None = None

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in VALID_CATEGORIES:
            raise ValueError(
                f"Invalid category '{cleaned}'. Expected one of: {', '.join(VALID_CATEGORIES)}."
            )
        return cleaned

    @field_validator("urgency")
    @classmethod
    def validate_urgency(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in VALID_URGENCIES:
            raise ValueError(
                f"Invalid urgency '{cleaned}'. Expected one of: {', '.join(VALID_URGENCIES)}."
            )
        return cleaned

    @field_validator("queue")
    @classmethod
    def validate_queue(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned not in VALID_QUEUES:
            raise ValueError(
                f"Invalid queue '{cleaned}'. Expected one of: {', '.join(VALID_QUEUES)}."
            )
        return cleaned

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, value: str) -> str:
        cleaned = value.strip() or "agent-internal"
        if len(cleaned) > 64:
            raise ValueError("Agent ID cannot exceed 64 characters.")
        return cleaned

    @field_validator("reason")
    @classmethod
    def validate_reason(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 255:
            raise ValueError("Reason cannot exceed 255 characters.")
        return cleaned


class TicketCorrectionRead(BaseModel):
    """Serialized agent correction audit entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    agent_id: str
    original_category: str
    corrected_category: str
    original_urgency: str
    corrected_urgency: str
    original_queue: str
    corrected_queue: str
    reason: str | None
    created_at: datetime
