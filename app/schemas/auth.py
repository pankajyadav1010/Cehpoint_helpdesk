from datetime import datetime
import re
from pydantic import BaseModel, ConfigDict, field_validator, model_validator

_USERNAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]{2,31}$")


def _validate_strong_password(value: str) -> str:
    if not value or not value.strip():
        raise ValueError("Password cannot be empty.")
    if len(value) < 8 or len(value) > 128:
        raise ValueError("Password must be between 8 and 128 characters.")
    has_upper = any(ch.isupper() for ch in value)
    has_lower = any(ch.islower() for ch in value)
    has_digit = any(ch.isdigit() for ch in value)
    if not (has_upper and has_lower and has_digit):
        raise ValueError(
            "Password must include at least one uppercase letter, one lowercase letter, and one digit."
        )
    return value


class LoginRequest(BaseModel):
    """Validated login form/API credentials."""

    username: str
    password: str

    @field_validator("username")
    @classmethod
    def validate_username(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Username cannot be empty.")
        if len(cleaned) > 64:
            raise ValueError("Username cannot exceed 64 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_password(cls, value: str) -> str:
        if not value:
            raise ValueError("Password cannot be empty.")
        if len(value) > 256:
            raise ValueError("Password cannot exceed 256 characters.")
        return value


class AgentCreateRequest(BaseModel):
    """Validated payload for Admin creation of a new Agent account."""

    username: str
    display_name: str
    password: str

    @field_validator("username")
    @classmethod
    def validate_agent_username(cls, value: str) -> str:
        cleaned = value.strip()
        if not _USERNAME_RE.match(cleaned):
            raise ValueError(
                "Username must be 3-32 characters, start with a letter or digit, "
                "and contain only letters, digits, '.', '_', or '-'."
            )
        return cleaned

    @field_validator("display_name")
    @classmethod
    def validate_display_name(cls, value: str) -> str:
        cleaned = value.strip()
        if len(cleaned) < 2 or len(cleaned) > 100:
            raise ValueError("Display name must be between 2 and 100 characters.")
        return cleaned

    @field_validator("password")
    @classmethod
    def validate_agent_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class AgentPasswordResetRequest(BaseModel):
    """Validated payload for Admin temporary password reset on an Agent."""

    password: str

    @field_validator("password")
    @classmethod
    def validate_reset_password(cls, value: str) -> str:
        return _validate_strong_password(value)


class ChangePasswordRequest(BaseModel):
    """Validated self-service password change request for authenticated staff."""

    current_password: str
    new_password: str
    confirm_password: str

    @field_validator("current_password")
    @classmethod
    def validate_current_password(cls, value: str) -> str:
        if not value:
            raise ValueError("Current password cannot be empty.")
        if len(value) > 256:
            raise ValueError("Current password cannot exceed 256 characters.")
        return value

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str) -> str:
        return _validate_strong_password(value)

    @field_validator("confirm_password")
    @classmethod
    def validate_confirm_password(cls, value: str) -> str:
        if not value:
            raise ValueError("Password confirmation cannot be empty.")
        return value

    @model_validator(mode="after")
    def validate_passwords_match(self):
        if self.new_password != self.confirm_password:
            raise ValueError("New password and confirmation do not match.")
        return self


class StaffUserRead(BaseModel):
    """Public-safe staff projection excluding all credential hashes."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str | None
    role: str
    is_active: bool
    must_change_password: bool
    created_at: datetime
