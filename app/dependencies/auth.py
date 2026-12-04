from urllib.parse import quote
from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models.user import User
from app.services.auth_service import get_user_by_session_token


class AuthRedirectException(Exception):
    """Raised when an unauthenticated HTML request must redirect to /login."""

    def __init__(self, login_url: str) -> None:
        self.login_url = login_url


def _wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    content_type = request.headers.get("content-type", "")
    return (
        ("application/json" in accept and "text/html" not in accept)
        or "application/json" in content_type
    )


def get_current_user_optional(
    request: Request,
    db: Session = Depends(get_db),
) -> User | None:
    """Resolve the current authenticated user if a valid session cookie is present."""
    if hasattr(request.state, "current_user"):
        return request.state.current_user
    cookie_name = get_settings().session_cookie_name
    raw_token = request.cookies.get(cookie_name)
    user = get_user_by_session_token(db, raw_token)
    request.state.current_user = user
    return user


def require_authenticated_user(
    request: Request,
    user: User | None = Depends(get_current_user_optional),
) -> User:
    """Require any active authenticated user (agent or admin)."""
    if user is None:
        if _wants_json(request) or request.method in ("PUT", "PATCH", "DELETE"):
            raise HTTPException(status_code=401, detail="Authentication required.")
        next_target = request.url.path
        if request.url.query:
            next_target = f"{next_target}?{request.url.query}"
        raise AuthRedirectException(f"/login?next={quote(next_target, safe='/?=&')}")
    return user


def require_admin(
    user: User = Depends(require_authenticated_user),
) -> User:
    """Require an active authenticated user with the 'admin' role."""
    if user.role != "admin":
        raise HTTPException(
            status_code=403,
            detail="Administrator access is required for this page.",
        )
    return user
