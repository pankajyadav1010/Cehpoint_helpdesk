from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas.ticket import TicketCreate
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


@router.get("/", include_in_schema=False)
def root() -> RedirectResponse:
    return RedirectResponse(url="/submit", status_code=302)


@router.get("/submit")
def show_submit_form(request: Request):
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
):
    raw_form = {
        "customer_name": customer_name,
        "customer_email": customer_email,
        "subject": subject,
        "message": message,
    }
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
