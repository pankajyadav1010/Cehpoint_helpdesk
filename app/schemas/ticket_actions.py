from datetime import datetime
from pydantic import BaseModel, ConfigDict, field_validator

from app.config import get_settings
from app.constants import DEFAULT_INTERNAL_AGENT_ID, VALID_STATUSES


class NoteCreate(BaseModel):
    """Validated internal note payload."""

    content: str
    agent_id: str = DEFAULT_INTERNAL_AGENT_ID

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        cleaned = value.strip()
        max_len = get_settings().max_message_length
        if not cleaned:
            raise ValueError("Internal note cannot be empty.")
        if len(cleaned) > max_len:
            raise ValueError(f"Internal note cannot exceed {max_len} characters.")
        return cleaned

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, value: str) -> str:
        cleaned = value.strip() or DEFAULT_INTERNAL_AGENT_ID
        if len(cleaned) > 64:
            raise ValueError("Agent ID cannot exceed 64 characters.")
        return cleaned


class ReplyCreate(BaseModel):
    """Validated customer-facing agent reply payload."""

    content: str
    agent_id: str = DEFAULT_INTERNAL_AGENT_ID

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        cleaned = value.strip()
        max_len = get_settings().max_message_length
        if not cleaned:
            raise ValueError("Reply cannot be empty.")
        if len(cleaned) > max_len:
            raise ValueError(f"Reply cannot exceed {max_len} characters.")
        return cleaned

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, value: str) -> str:
        cleaned = value.strip() or DEFAULT_INTERNAL_AGENT_ID
        if len(cleaned) > 64:
            raise ValueError("Agent ID cannot exceed 64 characters.")
        return cleaned


class TicketStatusUpdate(BaseModel):
    """Validated ticket status transition payload."""

    status: str
    agent_id: str = DEFAULT_INTERNAL_AGENT_ID

    @field_validator("status")
    @classmethod
    def validate_status(cls, value: str) -> str:
        cleaned = value.strip().lower()
        if cleaned not in VALID_STATUSES:
            raise ValueError(
                f"Invalid status '{cleaned}'. Expected one of: {', '.join(VALID_STATUSES)}."
            )
        return cleaned

    @field_validator("agent_id")
    @classmethod
    def validate_agent_id(cls, value: str) -> str:
        cleaned = value.strip() or DEFAULT_INTERNAL_AGENT_ID
        if len(cleaned) > 64:
            raise ValueError("Agent ID cannot exceed 64 characters.")
        return cleaned


class TicketAssignUpdate(BaseModel):
    """Validated ticket assignment payload."""

    assigned_agent: str | None = None
    actor_id: str = DEFAULT_INTERNAL_AGENT_ID

    @field_validator("assigned_agent")
    @classmethod
    def validate_assigned_agent(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            return None
        if len(cleaned) > 64:
            raise ValueError("Assigned agent ID cannot exceed 64 characters.")
        return cleaned

    @field_validator("actor_id")
    @classmethod
    def validate_actor_id(cls, value: str) -> str:
        cleaned = value.strip() or DEFAULT_INTERNAL_AGENT_ID
        if len(cleaned) > 64:
            raise ValueError("Actor ID cannot exceed 64 characters.")
        return cleaned


class MessageRead(BaseModel):
    """Serialized ticket message."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    sender_type: str
    author_id: str | None
    content: str
    is_internal: bool
    created_at: datetime


class TicketActivityRead(BaseModel):
    """Serialized ticket activity timeline entry."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_id: int
    event_type: str
    actor_id: str | None
    summary: str
    details: str | None
    created_at: datetime
