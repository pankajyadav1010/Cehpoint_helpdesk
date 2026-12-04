from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.dependencies.auth import get_current_user_optional, require_authenticated_user
from app.models.user import User
from app.schemas.auth import ChangePasswordRequest, LoginRequest
from app.services.auth_service import (
    InactiveUserError,
    InvalidCurrentPasswordError,
    authenticate_user,
    change_own_password,
    create_session,
    delete_session_by_token,
)
from app.web import templates

router = APIRouter()


def _safe_next_url(raw_next: str | None) -> str:
    if not raw_next:
        return "/agent/queue"
    cleaned = raw_next.strip()
    if cleaned.startswith("/") and not cleaned.startswith("//"):
        return cleaned
    return "/agent/queue"


@router.get("/login")
def show_login(
    request: Request,
    next: str = "/agent/queue",
    current_user: User | None = Depends(get_current_user_optional),
):
    safe_next = _safe_next_url(next)
    if current_user is not None:
        return RedirectResponse(url=safe_next, status_code=303)
    return templates.TemplateResponse(
        request=request,
        name="login.html",
        context={
            "username": "",
            "next_url": safe_next,
            "error": None,
        },
    )


@router.post("/login")
def login_submit(
    request: Request,
    username: str = Form(default=""),
    password: str = Form(default=""),
    next: str = Form(default="/agent/queue"),
    db: Session = Depends(get_db),
):
    safe_next = _safe_next_url(next)
    try:
        payload = LoginRequest(username=username, password=password)
    except ValidationError as exc:
        err_msg = exc.errors()[0].get("msg", "Invalid credentials.")
        if err_msg.startswith("Value error, "):
            err_msg = err_msg[len("Value error, ") :]
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"username": username, "next_url": safe_next, "error": err_msg},
            status_code=422,
        )

    try:
        user = authenticate_user(db, payload.username, payload.password)
    except InactiveUserError as exc:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={"username": payload.username, "next_url": safe_next, "error": str(exc)},
            status_code=403,
        )

    if user is None:
        return templates.TemplateResponse(
            request=request,
            name="login.html",
            context={
                "username": payload.username,
                "next_url": safe_next,
                "error": "Invalid username or password.",
            },
            status_code=401,
        )

    settings = get_settings()
    raw_token = create_session(db, user)
    redirect_target = (
        "/account/password?prompt=temporary" if user.must_change_password else safe_next
    )
    response = RedirectResponse(url=redirect_target, status_code=303)
    response.set_cookie(
        key=settings.session_cookie_name,
        value=raw_token,
        httponly=True,
        samesite="lax",
        secure=settings.session_cookie_secure,
        max_age=settings.session_ttl_hours * 3600,
    )
    return response


@router.post("/logout")
def logout_submit(request: Request, db: Session = Depends(get_db)):
    settings = get_settings()
    raw_token = request.cookies.get(settings.session_cookie_name)
    delete_session_by_token(db, raw_token)
    response = RedirectResponse(url="/login", status_code=303)
    response.delete_cookie(key=settings.session_cookie_name)
    return response


def _wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    content_type = request.headers.get("content-type", "")
    return (
        ("application/json" in accept and "text/html" not in accept)
        or "application/json" in content_type
    )


def _extract_validation_errors(exc: ValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        msg = err.get("msg", "Invalid input.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        messages.append(msg)
    return messages


@router.get("/account/password")
def show_change_password(
    request: Request,
    updated: str | None = None,
    prompt: str | None = None,
    current_user: User = Depends(require_authenticated_user),
):
    success_message = (
        "Your password has been updated. Your old password is no longer valid."
        if updated == "1"
        else None
    )
    notice_message = (
        "You signed in with a temporary password. Please set a new personal password below."
        if prompt == "temporary" or current_user.must_change_password
        else None
    )
    return templates.TemplateResponse(
        request=request,
        name="change_password.html",
        context={
            "errors": [],
            "success_message": success_message,
            "notice_message": notice_message,
        },
    )


@router.post("/account/password")
async def change_password_submit(
    request: Request,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
):
    is_json = _wants_json(request)
    if is_json:
        try:
            body = await request.json()
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail="Malformed JSON request body."
            ) from exc
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=400, detail="Request body must be a JSON object."
            )
        raw = body
    else:
        form = await request.form()
        raw = dict(form)

    try:
        payload = ChangePasswordRequest(
            current_password=str(raw.get("current_password", "")),
            new_password=str(raw.get("new_password", "")),
            confirm_password=str(raw.get("confirm_password", "")),
        )
    except ValidationError as exc:
        errors = _extract_validation_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="change_password.html",
            context={
                "errors": errors,
                "success_message": None,
                "notice_message": (
                    "You signed in with a temporary password. Please set a new personal password below."
                    if current_user.must_change_password
                    else None
                ),
            },
            status_code=422,
        )

    settings = get_settings()
    current_token = request.cookies.get(settings.session_cookie_name)
    try:
        change_own_password(
            db,
            current_user.id,
            current_password=payload.current_password,
            new_password=payload.new_password,
            current_token=current_token,
        )
    except InvalidCurrentPasswordError as exc:
        if is_json:
            return JSONResponse(status_code=422, content={"detail": [str(exc)]})
        return templates.TemplateResponse(
            request=request,
            name="change_password.html",
            context={
                "errors": [str(exc)],
                "success_message": None,
                "notice_message": (
                    "You signed in with a temporary password. Please set a new personal password below."
                    if current_user.must_change_password
                    else None
                ),
            },
            status_code=422,
        )

    if is_json:
        return {"status": "password_changed"}
    return RedirectResponse(url="/account/password?updated=1", status_code=303)
