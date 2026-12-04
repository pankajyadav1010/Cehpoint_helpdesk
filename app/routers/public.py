from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies.auth import get_current_user_optional
from app.models.user import User
from app.schemas.ticket import TicketCreate
from app.services.rate_limiter import public_ticket_rate_limiter
from app.services.ticket_service import create_ticket, get_ticket_by_number
from app.web import render_error, templates

router = APIRouter()


def _extract_validation_errors(exc: ValidationError) -> tuple[dict[str, str], list[str]]:
    """Convert Pydantic validation errors into per-field and summary messages."""
    field_errors: dict[str, str] = {}
    summary: list[str] = []
    for err in exc.errors():
        loc = err.get("loc", ())
        field = str(loc[0]) if loc else "form"
        msg = err.get("msg", "Invalid input.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        if field not in field_errors:
            field_errors[field] = msg
        summary.append(msg)
    return field_errors, summary


def _client_ip(request: Request) -> str:
    if request.client and request.client.host:
        return request.client.host
    return "unknown"


@router.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/submit", status_code=302)


@router.get("/health")
def health_check(db: Session = Depends(get_db)):
    """Lightweight health endpoint without exposing credentials or secrets."""
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "degraded", "database": "unavailable"},
        )
    return {"status": "ok", "database": "ok"}


@router.get("/submit")
def show_submit_form(
    request: Request,
    _user: User | None = Depends(get_current_user_optional),
):
    return templates.TemplateResponse(
        request=request,
        name="submit.html",
        context={
            "form_data": {
                "customer_name": "",
                "customer_email": "",
                "subject": "",
                "message": "",
            },
            "field_errors": {},
            "errors": [],
        },
    )


@router.post("/tickets")
def submit_ticket(
    request: Request,
    customer_name: str = Form(default=""),
    customer_email: str = Form(default=""),
    subject: str = Form(default=""),
    message: str = Form(default=""),
    db: Session = Depends(get_db),
    _user: User | None = Depends(get_current_user_optional),
):
    raw_form = {
        "customer_name": customer_name,
        "customer_email": customer_email,
        "subject": subject,
        "message": message,
    }

    allowed, retry_after = public_ticket_rate_limiter.check_and_record(
        _client_ip(request)
    )
    if not allowed:
        return templates.TemplateResponse(
            request=request,
            name="submit.html",
            context={
                "form_data": raw_form,
                "field_errors": {},
                "errors": [
                    "Too many ticket submissions from your connection. "
                    "Please wait a few minutes before submitting again."
                ],
            },
            status_code=429,
            headers={"Retry-After": str(retry_after)},
        )

    try:
        payload = TicketCreate(**raw_form)
    except ValidationError as exc:
        field_errors, errors = _extract_validation_errors(exc)
        return templates.TemplateResponse(
            request=request,
            name="submit.html",
            context={
                "form_data": raw_form,
                "field_errors": field_errors,
                "errors": errors,
            },
            status_code=422,
        )

    ticket = create_ticket(db, payload)
    return RedirectResponse(
        url=f"/tickets/confirmation/{ticket.ticket_number}",
        status_code=303,
    )


@router.get("/tickets/confirmation/{ticket_number}")
def ticket_confirmation(
    request: Request,
    ticket_number: str,
    db: Session = Depends(get_db),
    _user: User | None = Depends(get_current_user_optional),
):
    ticket = get_ticket_by_number(db, ticket_number)
    if ticket is None:
        return render_error(
            request=request,
            status_code=404,
            title="Ticket Not Found",
            message="We could not find a ticket with that confirmation number.",
        )
    return templates.TemplateResponse(
        request=request,
        name="confirmation.html",
        context={"ticket_number": ticket.ticket_number},
    )
