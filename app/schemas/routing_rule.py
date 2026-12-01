from datetime import datetime
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.constants import (
    VALID_CATEGORIES,
    VALID_LANGUAGES,
    VALID_QUEUES,
    VALID_URGENCIES,
)


def _normalize_optional(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower()
    return cleaned or None


class RoutingRuleBase(BaseModel):
    """Shared validation for creating and updating routing rules."""

    name: str
    category: str | None = None
    urgency: str | None = None
    language: str | None = None
    target_queue: str
    priority: int = Field(default=100, ge=1, le=1000)
    enabled: bool = True

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Rule name cannot be empty.")
        if len(cleaned) > 120:
            raise ValueError("Rule name cannot exceed 120 characters.")
        return cleaned

    @field_validator("category")
    @classmethod
    def validate_category(cls, value: str | None) -> str | None:
        cleaned = _normalize_optional(value)
        if cleaned is not None and cleaned not in VALID_CATEGORIES:
            raise ValueError(
                f"Invalid category '{cleaned}'. Expected one of: {', '.join(VALID_CATEGORIES)}."
            )
        return cleaned

    @field_validator("urgency")
    @classmethod
    def validate_urgency(cls, value: str | None) -> str | None:
        cleaned = _normalize_optional(value)
        if cleaned is not None and cleaned not in VALID_URGENCIES:
            raise ValueError(
                f"Invalid urgency '{cleaned}'. Expected one of: {', '.join(VALID_URGENCIES)}."
            )
        return cleaned

    @field_validator("language")
    @classmethod
    def validate_language(cls, value: str | None) -> str | None:
        cleaned = _normalize_optional(value)
        if cleaned is not None and cleaned not in VALID_LANGUAGES:
            raise ValueError(
                f"Invalid language '{cleaned}'. Expected one of: {', '.join(VALID_LANGUAGES)}."
            )
        return cleaned

    @field_validator("target_queue")
    @classmethod
    def validate_target_queue(cls, value: str) -> str:
        cleaned = value.strip()
        if cleaned not in VALID_QUEUES:
            raise ValueError(
                f"Invalid target queue '{cleaned}'. Expected one of: {', '.join(VALID_QUEUES)}."
            )
        return cleaned

    @model_validator(mode="after")
    def validate_has_condition(self):
        if self.category is None and self.urgency is None and self.language is None:
            raise ValueError(
                "Specify at least one condition (category, urgency, or language)."
            )
        return self


class RoutingRuleCreate(RoutingRuleBase):
    """Payload to create a new routing rule."""


class RoutingRuleUpdate(RoutingRuleBase):
    """Payload to update an existing routing rule."""


class RoutingRuleStatusUpdate(BaseModel):
    """Payload to enable or disable a routing rule."""

    enabled: bool


class RoutingRuleRead(BaseModel):
    """Serialized routing rule."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    category: str | None
    urgency: str | None
    language: str | None
    target_queue: str
    priority: int
    enabled: bool
    created_at: datetime
    updated_at: datetime
