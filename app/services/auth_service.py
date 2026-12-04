from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import secrets
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.constants import VALID_ROLES
from app.models.user import User
from app.models.user_session import UserSession
from app.services.sla import ensure_utc

_PBKDF2_ITERATIONS = 600_000
_PBKDF2_ALGORITHM = "sha256"


class InactiveUserError(PermissionError):
    """Raised when valid credentials belong to a deactivated account."""


class DuplicateUsernameError(ValueError):
    """Raised when attempting to create a staff account with an existing username."""


class StaffNotFoundError(LookupError):
    """Raised when a referenced staff account does not exist."""


class ProtectedAccountError(PermissionError):
    """Raised when trying to disable or reset a protected administrator account."""


class InvalidCurrentPasswordError(PermissionError):
    """Raised when a staff user enters an incorrect current password."""


def hash_password(password: str) -> str:
    """Hash a password using PBKDF2-HMAC-SHA256 with a random 16-byte salt."""
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac(
        _PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        _PBKDF2_ITERATIONS,
    )
    return f"pbkdf2_sha256${_PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    """Verify a plaintext password against a stored PBKDF2 hash in constant time."""
    try:
        scheme, iter_str, salt_hex, expected_hex = stored_hash.split("$", 3)
        if scheme != "pbkdf2_sha256":
            return False
        iterations = int(iter_str)
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(expected_hex)
    except (ValueError, TypeError):
        return False

    computed = hashlib.pbkdf2_hmac(
        _PBKDF2_ALGORITHM,
        password.encode("utf-8"),
        salt,
        iterations,
    )
    return hmac.compare_digest(computed, expected)


_DUMMY_PASSWORD_HASH = hash_password("dummy-timing-guard-value")


def hash_session_token(raw_token: str) -> str:
    """Return the SHA-256 hex digest stored server-side for a session cookie."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def authenticate_user(db: Session, username: str, password: str) -> User | None:
    """Verify credentials without leaking whether a username exists."""
    cleaned_user = username.strip()
    user = db.scalar(select(User).where(User.username == cleaned_user))
    if user is None:
        verify_password(password, _DUMMY_PASSWORD_HASH)
        return None
    if not verify_password(password, user.password_hash):
        return None
    if not user.is_active:
        raise InactiveUserError("This account is inactive. Contact an administrator.")
    return user


def create_user(
    db: Session,
    *,
    username: str,
    password: str,
    role: str,
    display_name: str | None = None,
    is_active: bool = True,
) -> User:
    """Create a new staff user with a hashed password."""
    if role not in VALID_ROLES:
        raise ValueError(f"Invalid role '{role}'.")
    user = User(
        username=username.strip(),
        display_name=display_name.strip() if display_name else None,
        password_hash=hash_password(password),
        role=role,
        is_active=is_active,
        created_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def ensure_sample_users(db: Session) -> int:
    """Idempotently create the default demo admin and agent users if missing."""
    settings = get_settings()
    demo_accounts = (
        (
            settings.demo_admin_username,
            settings.demo_admin_password,
            "admin",
            "Helpdesk Administrator",
        ),
        (
            settings.demo_agent_username,
            settings.demo_agent_password,
            "agent",
            "Support Agent",
        ),
    )
    created = 0
    updated = False
    for username, raw_password, role, default_display_name in demo_accounts:
        existing = db.scalar(select(User).where(User.username == username))
        if existing is None:
            db.add(
                User(
                    username=username,
                    display_name=default_display_name,
                    password_hash=hash_password(raw_password),
                    role=role,
                    is_active=True,
                    created_at=datetime.now(timezone.utc),
                )
            )
            created += 1
        elif not existing.display_name:
            existing.display_name = default_display_name
            updated = True
    if created > 0 or updated:
        db.commit()
    return created


def revoke_user_sessions(db: Session, user_id: int) -> None:
    """Delete all active server-side sessions belonging to a staff account."""
    db.execute(delete(UserSession).where(UserSession.user_id == user_id))


def list_staff_users(db: Session) -> list[User]:
    """List all staff accounts sorted with admins first, then newest accounts."""
    return list(
        db.scalars(
            select(User).order_by(User.role.asc(), User.created_at.desc(), User.id.desc())
        )
    )


def list_active_staff_usernames(db: Session) -> list[str]:
    """Return active staff usernames ordered alphabetically for assignment dropdowns."""
    return list(
        db.scalars(
            select(User.username)
            .where(User.is_active.is_(True))
            .order_by(User.username.asc())
        )
    )


def create_agent_user(
    db: Session,
    *,
    username: str,
    display_name: str,
    password: str,
) -> User:
    """Create an active Agent account; always enforces role='agent'."""
    cleaned_username = username.strip()
    existing = db.scalar(
        select(User).where(func.lower(User.username) == cleaned_username.lower())
    )
    if existing is not None:
        raise DuplicateUsernameError(
            f"A staff account with username '{cleaned_username}' already exists."
        )

    user = User(
        username=cleaned_username,
        display_name=display_name.strip(),
        password_hash=hash_password(password),
        role="agent",
        is_active=True,
        must_change_password=True,
        created_at=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateUsernameError(
            f"A staff account with username '{cleaned_username}' already exists."
        ) from exc
    db.refresh(user)
    return user


def toggle_agent_status(
    db: Session,
    user_id: int,
    *,
    acting_admin_id: int,
) -> User:
    """Enable or disable an Agent account and revoke sessions when disabled."""
    user = db.get(User, user_id)
    if user is None:
        raise StaffNotFoundError(f"No staff account exists with ID {user_id}.")
    if user.role != "agent" or user.id == acting_admin_id:
        raise ProtectedAccountError("Administrator accounts cannot be disabled here.")

    user.is_active = not user.is_active
    if not user.is_active:
        revoke_user_sessions(db, user.id)
    db.commit()
    db.refresh(user)
    return user


def reset_agent_password(
    db: Session,
    user_id: int,
    *,
    new_password: str,
    acting_admin_id: int,
) -> User:
    """Set a new hashed temporary password for an Agent and revoke prior sessions."""
    user = db.get(User, user_id)
    if user is None:
        raise StaffNotFoundError(f"No staff account exists with ID {user_id}.")
    if user.role != "agent" or user.id == acting_admin_id:
        raise ProtectedAccountError(
            "Administrator passwords cannot be reset from Agent management."
        )

    user.password_hash = hash_password(new_password)
    user.must_change_password = True
    revoke_user_sessions(db, user.id)
    db.commit()
    db.refresh(user)
    return user


def change_own_password(
    db: Session,
    user_id: int,
    *,
    current_password: str,
    new_password: str,
    current_token: str | None = None,
) -> User:
    """Verify current password, hash new password, clear temp flag, and revoke other sessions."""
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise StaffNotFoundError("Authenticated staff account not found or inactive.")
    if not verify_password(current_password, user.password_hash):
        raise InvalidCurrentPasswordError("Current password is incorrect.")

    user.password_hash = hash_password(new_password)
    user.must_change_password = False
    if current_token:
        current_digest = hash_session_token(current_token)
        db.execute(
            delete(UserSession).where(
                UserSession.user_id == user.id,
                UserSession.token_hash != current_digest,
            )
        )
    else:
        revoke_user_sessions(db, user.id)
    db.commit()
    db.refresh(user)
    return user


def create_session(db: Session, user: User) -> str:
    """Create a server-side session and return the raw cookie token."""
    settings = get_settings()
    now = datetime.now(timezone.utc)
    expires_at = now + timedelta(hours=settings.session_ttl_hours)
    raw_token = secrets.token_urlsafe(32)
    session_row = UserSession(
        user_id=user.id,
        token_hash=hash_session_token(raw_token),
        expires_at=expires_at,
        created_at=now,
    )
    db.add(session_row)
    db.commit()
    return raw_token


def get_user_by_session_token(db: Session, raw_token: str | None) -> User | None:
    """Look up an active user for a non-expired session token."""
    if not raw_token:
        return None
    token_digest = hash_session_token(raw_token)
    session_row = db.scalar(
        select(UserSession).where(UserSession.token_hash == token_digest)
    )
    if session_row is None:
        return None
    now = datetime.now(timezone.utc)
    if ensure_utc(session_row.expires_at) <= now:
        db.delete(session_row)
        db.commit()
        return None
    user = db.get(User, session_row.user_id)
    if user is None or not user.is_active:
        return None
    return user


def delete_session_by_token(db: Session, raw_token: str | None) -> None:
    """Delete a server-side session token on logout."""
    if not raw_token:
        return
    token_digest = hash_session_token(raw_token)
    db.execute(delete(UserSession).where(UserSession.token_hash == token_digest))
    db.commit()
