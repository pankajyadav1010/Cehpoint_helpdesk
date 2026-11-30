import math
from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.database import get_db
from app.services.ticket_service import get_ticket_by_id, list_tickets
from app.web import render_error, templates

router = APIRouter(prefix="/agent")

_PAGE_SIZE = 50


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

    return templates.TemplateResponse(
        request=request,
        name="agent_queue.html",
        context={
            "tickets": tickets,
            "total_count": total_count,
            "current_page": current_page,
            "total_pages": total_pages,
        },
    )


@router.get("/tickets/{ticket_id}")
def agent_ticket_detail(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
):
    try:
        parsed_id = int(ticket_id)
    except ValueError:
        parsed_id = -1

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

    return templates.TemplateResponse(
        request=request,
        name="ticket_detail.html",
        context={"ticket": ticket},
    )
