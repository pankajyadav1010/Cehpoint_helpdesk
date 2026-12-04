"""Admin-only Staff Management routes (view staff, create Agent, enable/disable, reset password)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import require_admin
from app.models.user import User
from app.schemas.auth import (
    AgentCreateRequest,
    AgentPasswordResetRequest,
    StaffUserRead,
)
from app.services.auth_service import (
    DuplicateUsernameError,
    ProtectedAccountError,
    StaffNotFoundError,
    create_agent_user,
    list_staff_users,
    reset_agent_password,
    toggle_agent_status,
)
from app.web import render_error, templates

router = APIRouter(
    prefix="/admin/staff",
    dependencies=[Depends(require_admin)],
)

_NOTICE_MESSAGES: dict[str, str] = {
    "created": "New Agent account created. Share the temporary credentials securely out-of-band.",
    "toggled": "Agent account status updated.",
    "password_reset": "Agent temporary password updated and prior active sessions revoked.",
}


def _wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    content_type = request.headers.get("content-type", "")
    return (
        ("application/json" in accept and "text/html" not in accept)
        or "application/json" in content_type
    )


def _extract_errors(exc: ValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        msg = err.get("msg", "Invalid input.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        messages.append(msg)
    return messages


def _parse_user_id(user_id: str) -> int:
    try:
        parsed = int(user_id)
    except ValueError:
        parsed = -1
    if parsed <= 0:
        raise HTTPException(
            status_code=400,
            detail="Staff user ID must be a positive whole number.",
        )
    return parsed


def _staff_page_context(
    db: Session,
    *,
    form_data: dict | None = None,
    errors: list[str] | None = None,
    notice: str | None = None,
    reset_errors: list[str] | None = None,
    reset_user_id: int | None = None,
) -> dict:
    return {
        "users": list_staff_users(db),
        "form_data": form_data or {"username": "", "display_name": ""},
        "errors": errors or [],
        "success_message": _NOTICE_MESSAGES.get(notice or ""),
        "reset_errors": reset_errors or [],
        "reset_user_id": reset_user_id,
    }


async def _read_payload_dict(request: Request, is_json: bool) -> dict:
    if is_json:
        try:
            body = await request.json()
        except ValueError as exc:
            raise HTTPException(
                status_code=400, detail="Malformed JSON request body."
            ) from exc
        if not isinstance(body, dict):
            raise HTTPException(
                status_code=400, detail="Request JSON body must be an object."
            )
        return body
    form = await request.form()
    return dict(form)


@router.get("")
def list_staff_view(
    request: Request,
    notice: str | None = None,
    db: Session = Depends(get_db),
):
    users = list_staff_users(db)
    if _wants_json(request):
        return [StaffUserRead.model_validate(u).model_dump(mode="json") for u in users]
    return templates.TemplateResponse(
        request=request,
        name="admin_staff.html",
        context=_staff_page_context(db, notice=notice),
    )


@router.post("")
async def create_agent_endpoint(
    request: Request,
    db: Session = Depends(get_db),
):
    is_json = _wants_json(request)
    raw = await _read_payload_dict(request, is_json)

    requested_role = str(raw.get("role") or "").strip().lower()
    if requested_role and requested_role != "agent":
        raise HTTPException(
            status_code=403,
            detail="Only Agent accounts can be created from Staff Management.",
        )

    form_data = {
        "username": str(raw.get("username", "")),
        "display_name": str(raw.get("display_name", "")),
    }
    try:
        payload = AgentCreateRequest(
            username=form_data["username"],
            display_name=form_data["display_name"],
            password=str(raw.get("password", "")),
        )
    except ValidationError as exc:
        errors = _extract_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="admin_staff.html",
            context=_staff_page_context(db, form_data=form_data, errors=errors),
            status_code=422,
        )

    try:
        created = create_agent_user(
            db,
            username=payload.username,
            display_name=payload.display_name,
            password=payload.password,
        )
    except DuplicateUsernameError as exc:
        if is_json:
            return JSONResponse(status_code=422, content={"detail": [str(exc)]})
        return templates.TemplateResponse(
            request=request,
            name="admin_staff.html",
            context=_staff_page_context(db, form_data=form_data, errors=[str(exc)]),
            status_code=422,
        )

    if is_json:
        return JSONResponse(
            status_code=201,
            content=StaffUserRead.model_validate(created).model_dump(mode="json"),
        )
    return RedirectResponse(url="/admin/staff?notice=created", status_code=303)


@router.post("/{user_id}/toggle")
def toggle_agent_status_endpoint(
    request: Request,
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    parsed_id = _parse_user_id(user_id)
    is_json = _wants_json(request)
    try:
        updated = toggle_agent_status(
            db, parsed_id, acting_admin_id=current_user.id
        )
    except StaffNotFoundError as exc:
        if is_json:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return render_error(request, 404, "Staff Account Not Found", str(exc))
    except ProtectedAccountError as exc:
        if is_json:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return render_error(request, 403, "Protected Account", str(exc))

    if is_json:
        return StaffUserRead.model_validate(updated).model_dump(mode="json")
    return RedirectResponse(url="/admin/staff?notice=toggled", status_code=303)


@router.post("/{user_id}/reset-password")
async def reset_agent_password_endpoint(
    request: Request,
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_admin),
):
    parsed_id = _parse_user_id(user_id)
    is_json = _wants_json(request)
    raw = await _read_payload_dict(request, is_json)

    try:
        payload = AgentPasswordResetRequest(password=str(raw.get("password", "")))
    except ValidationError as exc:
        errors = _extract_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="admin_staff.html",
            context=_staff_page_context(
                db, reset_errors=errors, reset_user_id=parsed_id
            ),
            status_code=422,
        )

    try:
        updated = reset_agent_password(
            db,
            parsed_id,
            new_password=payload.password,
            acting_admin_id=current_user.id,
        )
    except StaffNotFoundError as exc:
        if is_json:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        return render_error(request, 404, "Staff Account Not Found", str(exc))
    except ProtectedAccountError as exc:
        if is_json:
            raise HTTPException(status_code=403, detail=str(exc)) from exc
        return render_error(request, 403, "Protected Account", str(exc))

    if is_json:
        return {
            "id": updated.id,
            "username": updated.username,
            "status": "password_reset",
        }
    return RedirectResponse(url="/admin/staff?notice=password_reset", status_code=303)
