from datetime import datetime
from pydantic import BaseModel, ConfigDict, EmailStr, field_validator

from app.config import get_settings


class TicketCreate(BaseModel):
    """Validated public ticket submission payload."""

    customer_name: str
    customer_email: EmailStr
    subject: str
    message: str

    @field_validator("customer_name")
    @classmethod
    def validate_customer_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Customer name cannot be empty.")
        if len(cleaned) > 120:
            raise ValueError("Customer name cannot exceed 120 characters.")
        return cleaned

    @field_validator("subject")
    @classmethod
    def validate_subject(cls, value: str) -> str:
        cleaned = value.strip()
        max_len = get_settings().max_subject_length
        if not cleaned:
            raise ValueError("Subject cannot be empty.")
        if len(cleaned) > max_len:
            raise ValueError(f"Subject cannot exceed {max_len} characters.")
        return cleaned

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        cleaned = value.strip()
        max_len = get_settings().max_message_length
        if not cleaned:
            raise ValueError("Message cannot be empty.")
        if len(cleaned) > max_len:
            raise ValueError(f"Message cannot exceed {max_len} characters.")
        return cleaned


class TicketRead(BaseModel):
    """Serialized ticket representation."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    ticket_number: str
    subject: str
    status: str
    customer_name: str
    customer_email: str
    message: str
    language: str
    script: str
    category: str
    urgency: str
    confidence: float
    category_confidence: float | None = None
    urgency_confidence: float | None = None
    predicted_category: str | None = None
    predicted_urgency: str | None = None
    predicted_queue: str | None = None
    queue: str
    assigned_agent: str | None = None
    sla_due_at: datetime | None = None
    first_response_at: datetime | None = None
    created_at: datetime
    updated_at: datetime
