from dataclasses import asdict
import math
from urllib.parse import urlencode
from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.constants import (
    INTERNAL_AGENT_IDS,
    STATUS_LABELS,
    VALID_CATEGORIES,
    VALID_QUEUES,
    VALID_STATUSES,
    VALID_URGENCIES,
)
from app.database import get_db
from app.dependencies.auth import require_authenticated_user
from app.models.user import User
from app.schemas.ticket_actions import (
    MessageRead,
    NoteCreate,
    ReplyCreate,
    TicketActivityRead,
    TicketAssignUpdate,
    TicketStatusUpdate,
)
from app.schemas.ticket_correction import TicketCorrectionCreate, TicketCorrectionRead
from app.services.auth_service import list_active_staff_usernames
from app.services.correction_service import (
    NoCorrectionChangeError,
    TicketNotFoundError as CorrectionTicketNotFoundError,
    apply_ticket_correction,
    calculate_routing_accuracy,
    list_ticket_corrections,
)
from app.services.reply_draft_service import ReplyDraftError, ReplyDraftService
from app.services.report_service import generate_helpdesk_report
from app.services.sla import get_sla_status
from app.services.ticket_service import (
    InvalidStatusTransitionError,
    add_internal_note,
    assign_ticket,
    discard_ai_draft,
    get_pending_ai_draft,
    get_queue_counts,
    get_ticket_by_id,
    get_ticket_thread,
    list_ticket_activities,
    list_workspace_tickets,
    send_agent_reply,
    update_ticket_status,
)
from app.web import render_error, templates

router = APIRouter(
    prefix="/agent",
    dependencies=[Depends(require_authenticated_user)],
)

_PAGE_SIZE = 50

_QUICK_FILTERS: tuple[tuple[str, str], ...] = (
    ("all", "All"),
    ("open", "Open"),
    ("in_progress", "In Progress"),
    ("waiting_for_customer", "Waiting for Customer"),
    ("resolved", "Resolved"),
    ("closed", "Closed"),
    ("high_urgency", "High Urgency"),
    ("triage", "Triage"),
    ("sla_breached", "SLA Breached"),
    ("my_tickets", "My Tickets"),
)


def get_reply_draft_service() -> ReplyDraftService:
    """Dependency factory for ReplyDraftService (easily overridden in tests)."""
    return ReplyDraftService()


def _wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    return "application/json" in accept and "text/html" not in accept


def _parse_ticket_id(ticket_id: str) -> int:
    try:
        parsed_id = int(ticket_id)
    except ValueError:
        parsed_id = -1
    return parsed_id


def _extract_errors(exc: ValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        msg = err.get("msg", "Invalid request.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        messages.append(msg)
    return messages


def _ticket_detail_context(
    db: Session,
    ticket,
    *,
    correction_errors: list[str] | None = None,
    correction_form: dict | None = None,
    note_errors: list[str] | None = None,
    note_text: str = "",
    reply_errors: list[str] | None = None,
    reply_text: str | None = None,
    draft_error: str | None = None,
    status_error: str | None = None,
) -> dict:
    corrections = list_ticket_corrections(db, ticket.id)
    accuracy_report = calculate_routing_accuracy(db)
    thread = get_ticket_thread(db, ticket)
    pending_draft = get_pending_ai_draft(db, ticket.id)
    activities = list_ticket_activities(db, ticket.id)
    sla = get_sla_status(ticket)

    effective_reply_text = (
        reply_text
        if reply_text is not None
        else (pending_draft.content if pending_draft is not None else "")
    )

    active_usernames = list_active_staff_usernames(db)
    agent_ids = tuple(dict.fromkeys([*active_usernames, *INTERNAL_AGENT_IDS]))

    return {
        "ticket": ticket,
        "sla": sla,
        "thread": thread,
        "pending_draft": pending_draft,
        "activities": activities,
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
        "note_errors": note_errors or [],
        "note_text": note_text,
        "reply_errors": reply_errors or [],
        "reply_text": effective_reply_text,
        "draft_error": draft_error,
        "status_error": status_error,
        "valid_categories": VALID_CATEGORIES,
        "valid_urgencies": VALID_URGENCIES,
        "valid_queues": VALID_QUEUES,
        "valid_statuses": VALID_STATUSES,
        "status_labels": STATUS_LABELS,
        "agent_ids": agent_ids,
    }


def _render_workspace(
    request: Request,
    db: Session,
    current_user: User,
    queue: str = "All",
    quick_filter: str = "all",
    page: int = 1,
):
    selected_queue = queue if queue in VALID_QUEUES else "All"
    valid_filter_keys = {k for k, _ in _QUICK_FILTERS}
    selected_filter = quick_filter if quick_filter in valid_filter_keys else "all"

    current_page = max(1, page)
    tickets, total_count = list_workspace_tickets(
        db,
        queue=selected_queue,
        quick_filter=selected_filter,
        agent_id=current_user.username,
        page=current_page,
        page_size=_PAGE_SIZE,
    )
    total_pages = max(1, math.ceil(total_count / _PAGE_SIZE))
    if current_page > total_pages and total_count > 0:
        current_page = total_pages
        tickets, total_count = list_workspace_tickets(
            db,
            queue=selected_queue,
            quick_filter=selected_filter,
            agent_id=current_user.username,
            page=current_page,
            page_size=_PAGE_SIZE,
        )

    ticket_rows = [
        {"ticket": t, "sla": get_sla_status(t)}
        for t in tickets
    ]
    queue_counts = get_queue_counts(db)
    accuracy_report = calculate_routing_accuracy(db)

    def _build_url(*, q: str | None = None, f: str | None = None, p: int = 1) -> str:
        params = {}
        eff_q = selected_queue if q is None else q
        eff_f = selected_filter if f is None else f
        if eff_q != "All":
            params["queue"] = eff_q
        if eff_f != "all":
            params["filter"] = eff_f
        if p > 1:
            params["page"] = str(p)
        qs = urlencode(params)
        return f"/agent/queue?{qs}" if qs else "/agent/queue"

    return templates.TemplateResponse(
        request=request,
        name="agent_queue.html",
        context={
            "ticket_rows": ticket_rows,
            "tickets": tickets,
            "total_count": total_count,
            "current_page": current_page,
            "total_pages": total_pages,
            "accuracy_report": accuracy_report,
            "queue_counts": queue_counts,
            "valid_queues": VALID_QUEUES,
            "selected_queue": selected_queue,
            "quick_filters": _QUICK_FILTERS,
            "selected_filter": selected_filter,
            "status_labels": STATUS_LABELS,
            "build_url": _build_url,
        },
    )


@router.get("/queue")
@router.get("/queues")
def agent_queue(
    request: Request,
    queue: str = "All",
    filter: str = "all",
    page: int = 1,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
):
    return _render_workspace(
        request,
        db,
        current_user,
        queue=queue,
        quick_filter=filter,
        page=page,
    )


@router.get("/reports")
def agent_reports(request: Request, db: Session = Depends(get_db)):
    report = generate_helpdesk_report(db)
    if _wants_json(request):
        return asdict(report)
    return templates.TemplateResponse(
        request=request,
        name="agent_reports.html",
        context={
            "report": report,
            "status_labels": STATUS_LABELS,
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

    return templates.TemplateResponse(
        request=request,
        name="ticket_detail.html",
        context=_ticket_detail_context(db, ticket),
    )


def _resolve_ticket_or_error(request: Request, ticket_id: str, db: Session, is_json: bool):
    parsed_id = _parse_ticket_id(ticket_id)
    if parsed_id <= 0:
        if is_json:
            raise HTTPException(
                status_code=400, detail="The ticket ID must be a positive whole number."
            )
        return None, render_error(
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
        return None, render_error(
            request=request,
            status_code=404,
            title="Ticket Not Found",
            message=f"No ticket exists with ID {parsed_id}.",
        )
    return ticket, None


async def _read_payload_dict(request: Request, is_json: bool) -> dict:
    if is_json:
        try:
            body = await request.json()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Malformed JSON request body.") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Request body must be a JSON object.")
        return body
    form = await request.form()
    return {k: str(v) for k, v in form.items()}


@router.get("/tickets/{ticket_id}/activity")
def get_ticket_activity_api(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
):
    ticket, _ = _resolve_ticket_or_error(request, ticket_id, db, is_json=True)
    activities = list_ticket_activities(db, ticket.id)
    return [
        TicketActivityRead.model_validate(item).model_dump(mode="json")
        for item in activities
    ]


@router.post("/tickets/{ticket_id}/notes")
async def create_internal_note(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
):
    is_json = "application/json" in request.headers.get("content-type", "")
    ticket, err_resp = _resolve_ticket_or_error(request, ticket_id, db, is_json)
    if err_resp is not None:
        return err_resp

    raw = await _read_payload_dict(request, is_json)
    try:
        payload = NoteCreate(
            content=raw.get("content", ""),
            agent_id=raw.get("agent_id") or current_user.username,
        )
    except ValidationError as exc:
        errors = _extract_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(
                db,
                ticket,
                note_errors=errors,
                note_text=raw.get("content", ""),
            ),
            status_code=422,
        )

    note = add_internal_note(db, ticket.id, payload.content, actor_id=payload.agent_id)
    if is_json:
        return JSONResponse(
            status_code=201,
            content=MessageRead.model_validate(note).model_dump(mode="json"),
        )
    return RedirectResponse(url=f"/agent/tickets/{ticket.id}", status_code=303)


@router.post("/tickets/{ticket_id}/status")
@router.patch("/tickets/{ticket_id}/status")
async def change_ticket_status(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
):
    is_json = (
        request.method == "PATCH"
        or "application/json" in request.headers.get("content-type", "")
    )
    ticket, err_resp = _resolve_ticket_or_error(request, ticket_id, db, is_json)
    if err_resp is not None:
        return err_resp

    raw = await _read_payload_dict(request, is_json)
    try:
        payload = TicketStatusUpdate(
            status=raw.get("status", ""),
            agent_id=raw.get("agent_id") or current_user.username,
        )
    except ValidationError as exc:
        errors = _extract_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(db, ticket, status_error=errors[0]),
            status_code=422,
        )

    try:
        updated = update_ticket_status(
            db, ticket.id, payload.status, actor_id=payload.agent_id
        )
    except InvalidStatusTransitionError as exc:
        if is_json:
            return JSONResponse(status_code=422, content={"detail": str(exc)})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(db, ticket, status_error=str(exc)),
            status_code=422,
        )

    if is_json:
        return {"id": updated.id, "status": updated.status}
    return RedirectResponse(url=f"/agent/tickets/{ticket.id}", status_code=303)


@router.post("/tickets/{ticket_id}/assign")
async def assign_ticket_endpoint(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
):
    is_json = "application/json" in request.headers.get("content-type", "")
    ticket, err_resp = _resolve_ticket_or_error(request, ticket_id, db, is_json)
    if err_resp is not None:
        return err_resp

    raw = await _read_payload_dict(request, is_json)
    try:
        payload = TicketAssignUpdate(
            assigned_agent=raw.get("assigned_agent"),
            actor_id=raw.get("actor_id") or current_user.username,
        )
    except ValidationError as exc:
        errors = _extract_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(db, ticket, status_error=errors[0]),
            status_code=422,
        )

    updated = assign_ticket(
        db, ticket.id, payload.assigned_agent, actor_id=payload.actor_id
    )
    if is_json:
        return {"id": updated.id, "assigned_agent": updated.assigned_agent}
    return RedirectResponse(url=f"/agent/tickets/{ticket.id}", status_code=303)


@router.post("/tickets/{ticket_id}/draft-reply")
def generate_ai_reply_draft(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
    draft_service: ReplyDraftService = Depends(get_reply_draft_service),
):
    is_json = (
        "application/json" in request.headers.get("accept", "")
        and "text/html" not in request.headers.get("accept", "")
    ) or "application/json" in request.headers.get("content-type", "")
    ticket, err_resp = _resolve_ticket_or_error(request, ticket_id, db, is_json)
    if err_resp is not None:
        return err_resp

    try:
        draft = draft_service.generate_draft(
            db, ticket, actor_id=current_user.username
        )
    except ReplyDraftError as exc:
        if is_json:
            return JSONResponse(status_code=503, content={"detail": str(exc)})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(db, ticket, draft_error=str(exc)),
            status_code=503,
        )

    if is_json:
        return JSONResponse(
            status_code=201,
            content=MessageRead.model_validate(draft).model_dump(mode="json"),
        )
    return RedirectResponse(url=f"/agent/tickets/{ticket.id}", status_code=303)


@router.post("/tickets/{ticket_id}/discard-draft")
def discard_ai_reply_draft(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
):
    is_json = "application/json" in request.headers.get("content-type", "")
    ticket, err_resp = _resolve_ticket_or_error(request, ticket_id, db, is_json)
    if err_resp is not None:
        return err_resp

    discarded = discard_ai_draft(db, ticket.id, actor_id=current_user.username)
    if is_json:
        return {"discarded": discarded}
    return RedirectResponse(url=f"/agent/tickets/{ticket.id}", status_code=303)


@router.post("/tickets/{ticket_id}/reply")
async def send_reply_endpoint(
    request: Request,
    ticket_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_authenticated_user),
):
    is_json = "application/json" in request.headers.get("content-type", "")
    ticket, err_resp = _resolve_ticket_or_error(request, ticket_id, db, is_json)
    if err_resp is not None:
        return err_resp

    raw = await _read_payload_dict(request, is_json)
    try:
        payload = ReplyCreate(
            content=raw.get("content", ""),
            agent_id=raw.get("agent_id") or current_user.username,
        )
    except ValidationError as exc:
        errors = _extract_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(
                db,
                ticket,
                reply_errors=errors,
                reply_text=raw.get("content", ""),
            ),
            status_code=422,
        )

    reply = send_agent_reply(db, ticket.id, payload.content, actor_id=payload.agent_id)
    if is_json:
        return JSONResponse(
            status_code=201,
            content=MessageRead.model_validate(reply).model_dump(mode="json"),
        )
    return RedirectResponse(url=f"/agent/tickets/{ticket.id}", status_code=303)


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
    current_user: User = Depends(require_authenticated_user),
):
    is_json = "application/json" in request.headers.get("content-type", "")
    ticket, err_resp = _resolve_ticket_or_error(request, ticket_id, db, is_json)
    if err_resp is not None:
        return err_resp

    raw = await _read_payload_dict(request, is_json)
    raw_form = {
        "category": raw.get("category", ""),
        "urgency": raw.get("urgency", ""),
        "queue": raw.get("queue", ""),
        "agent_id": raw.get("agent_id") or current_user.username,
        "reason": raw.get("reason", ""),
    }

    try:
        payload = TicketCorrectionCreate(**raw_form)
    except ValidationError as exc:
        errors = _extract_errors(exc)
        if is_json:
            return JSONResponse(status_code=422, content={"detail": errors})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(
                db,
                ticket,
                correction_errors=errors,
                correction_form=raw_form,
            ),
            status_code=422,
        )

    try:
        correction = apply_ticket_correction(db, ticket.id, payload)
    except NoCorrectionChangeError as exc:
        if is_json:
            return JSONResponse(status_code=422, content={"detail": str(exc)})
        return templates.TemplateResponse(
            request=request,
            name="ticket_detail.html",
            context=_ticket_detail_context(
                db,
                ticket,
                correction_errors=[str(exc)],
                correction_form=raw_form,
            ),
            status_code=422,
        )
    except CorrectionTicketNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    if is_json:
        return JSONResponse(
            status_code=201,
            content=TicketCorrectionRead.model_validate(correction).model_dump(
                mode="json"
            ),
        )
    return RedirectResponse(url=f"/agent/tickets/{ticket.id}", status_code=303)
