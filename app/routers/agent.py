from dataclasses import asdict
import math
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.constants import VALID_CATEGORIES, VALID_QUEUES, VALID_URGENCIES
from app.database import get_db
from app.schemas.ticket_correction import TicketCorrectionCreate, TicketCorrectionRead
from app.services.correction_service import (
    NoCorrectionChangeError,
    TicketNotFoundError,
    apply_ticket_correction,
    calculate_routing_accuracy,
    list_ticket_corrections,
)
from app.services.ticket_service import get_ticket_by_id, list_tickets
from app.web import render_error, templates

router = APIRouter(prefix="/agent")

_PAGE_SIZE = 50


def _parse_ticket_id(ticket_id: str) -> int:
    try:
        parsed_id = int(ticket_id)
    except ValueError:
        parsed_id = -1
    return parsed_id


def _extract_errors(exc: ValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        msg = err.get("msg", "Invalid correction.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        messages.append(msg)
    return messages


def _ticket_detail_context(
    ticket,
    corrections,
    accuracy_report,
    *,
    correction_errors: list[str] | None = None,
    correction_form: dict | None = None,
) -> dict:
    return {
        "ticket": ticket,
        "corrections": corrections,
        "accuracy_report": accuracy_report,
        "correction_errors": correction_errors or [],
        "correction_form": correction_form
        or {
            "category": ticket.category,
            "urgency": ticket.urgency,
            "queue": ticket.queue,
            "reason": "",
        },
        "valid_categories": VALID_CATEGORIES,
        "valid_urgencies": VALID_URGENCIES,
        "valid_queues": VALID_QUEUES,
    }


@router.get("/queue")
def agent_queue(
    request: Request,
    page: int = 1,
    db: Session = Depends(get_db),
):
    current_page = max(1, page)
    tickets, total_count = list_tickets(db, page=current_page, page_size=_PAGE_SIZE)
    total_pages = max(1, math.ceil(total_count / _PAGE_SIZE))
    if current_page > total_pages and total_count > 0:
        current_page = total_pages
        tickets, total_count = list_tickets(db, page=current_page, page_size=_PAGE_SIZE)

    accuracy_report = calculate_routing_accuracy(db)

    return templates.TemplateResponse(
        request=request,
        name="agent_queue.html",
        context={
            "tickets": tickets,
            "total_count": total_count,
            "current_page": current_page,
            "total_pages": total_pages,
            "accuracy_report": accuracy_report,
        },
    )


@router.get("/routing-accuracy")
def routing_accuracy_api(db: Session = Depends(get_db)):
    return asdict(calculate_routing_accuracy(db))


@router.get("/tickets/{ticket_id}")
def agent_ticket_detail(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
):
    parsed_id = _parse_ticket_id(ticket_id)
    if parsed_id <= 0:
        return render_error(
            request=request,
            status_code=400,
            title="Invalid Ticket ID",
            message="The ticket ID must be a positive whole number.",
        )

    ticket = get_ticket_by_id(db, parsed_id)
    if ticket is None:
        return render_error(
            request=request,
            status_code=404,
            title="Ticket Not Found",
            message=f"No ticket exists with ID {parsed_id}.",
        )

    corrections = list_ticket_corrections(db, parsed_id)
    accuracy_report = calculate_routing_accuracy(db)

    return templates.TemplateResponse(
        request=request,
        name="ticket_detail.html",
        context=_ticket_detail_context(ticket, corrections, accuracy_report),
    )


@router.get("/tickets/{ticket_id}/corrections")
def get_ticket_corrections_api(ticket_id: str, db: Session = Depends(get_db)):
    parsed_id = _parse_ticket_id(ticket_id)
    if parsed_id <= 0:
        raise HTTPException(
            status_code=400, detail="The ticket ID must be a positive whole number."
        )

    ticket = get_ticket_by_id(db, parsed_id)
    if ticket is None:
        raise HTTPException(
            status_code=404, detail=f"No ticket exists with ID {parsed_id}."
        )

    corrections = list_ticket_corrections(db, parsed_id)
    return [
        TicketCorrectionRead.model_validate(item).model_dump(mode="json")
        for item in corrections
    ]


@router.post("/tickets/{ticket_id}/correction")
async def submit_ticket_correction(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
):
    content_type = request.headers.get("content-type", "")
    is_json = "application/json" in content_type

    parsed_id = _parse_ticket_id(ticket_id)
    if parsed_id <= 0:
        if is_json:
            raise HTTPException(
                status_code=400, detail="The ticket ID must be a positive whole number."
            )
        return render_error(
            request=request,
            status_code=400,
            title="Invalid Ticket ID",
            message="The ticket ID must be a positive whole number.",
        )

    ticket = get_ticket_by_id(db, parsed_id)
    if ticket is None:
        if is_json:
            raise HTTPException(
                status_code=404, detail=f"No ticket exists with ID {parsed_id}."
            )
        return render_error(
            request=request,
            status_code=404,
            title="Ticket Not Found",
            message=f"No ticket exists with ID {parsed_id}.",
        )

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
        try:
            payload = TicketCorrectionCreate(**body)
        except ValidationError as exc:
            return JSONResponse(status_code=422, content={"detail": _extract_errors(exc)})

        try:
            correction = apply_ticket_correction(db, parsed_id, payload)
        except NoCorrectionChangeError as exc:
            return JSONResponse(status_code=422, content={"detail": str(exc)})
        except TicketNotFoundError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc

        return JSONResponse(
            status_code=201,
            content=TicketCorrectionRead.model_validate(correction).model_dump(
                mode="json"
            ),
        )

    form = await request.form()
    raw_form = {
        "category": str(form.get("category", "")),
        "urgency": str(form.get("urgency", "")),
        "queue": str(form.get("queue", "")),
        "agent_id": str(form.get("agent_id", "agent-internal")),
        "reason": str(form.get("reason", "")),
    }

    try:
        payload = TicketCorrectionCreate(**raw_form)
    except ValidationError as exc:
        corrections = list_ticket_corrections(db, parsed_id)
        accuracy_report = calculate_routing_accuracy(db)
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(
                ticket,
                corrections,
                accuracy_report,
                correction_errors=_extract_errors(exc),
                correction_form=raw_form,
            ),
            status_code=422,
        )

    try:
        apply_ticket_correction(db, parsed_id, payload)
    except NoCorrectionChangeError as exc:
        corrections = list_ticket_corrections(db, parsed_id)
        accuracy_report = calculate_routing_accuracy(db)
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(
                ticket,
                corrections,
                accuracy_report,
                correction_errors=[str(exc)],
                correction_form=raw_form,
            ),
            status_code=422,
        )

    return RedirectResponse(url=f"/agent/tickets/{parsed_id}", status_code=303)
