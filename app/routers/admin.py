"""Internal routing-rule administration UI and REST endpoints (Admin role required)."""

from fastapi import APIRouter, Depends, HTTPException, Request
from fastapi.responses import JSONResponse, RedirectResponse
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.constants import (
    VALID_CATEGORIES,
    VALID_LANGUAGES,
    VALID_QUEUES,
    VALID_URGENCIES,
)
from app.database import get_db
from app.dependencies.auth import require_admin
from app.schemas.routing_rule import (
    RoutingRuleCreate,
    RoutingRuleRead,
    RoutingRuleStatusUpdate,
    RoutingRuleUpdate,
)
from app.services.routing_rule_service import (
    DuplicateRuleError,
    RuleNotFoundError,
    create_routing_rule,
    get_routing_rule,
    list_routing_rules,
    set_routing_rule_status,
    update_routing_rule,
)
from app.web import render_error, templates

router = APIRouter(
    prefix="/admin/routing-rules",
    dependencies=[Depends(require_admin)],
)


def _wants_json(request: Request) -> bool:
    accept = request.headers.get("accept", "")
    return "application/json" in accept and "text/html" not in accept


def _extract_errors(exc: ValidationError) -> list[str]:
    messages: list[str] = []
    for err in exc.errors():
        msg = err.get("msg", "Invalid routing rule.")
        if msg.startswith("Value error, "):
            msg = msg[len("Value error, ") :]
        messages.append(msg)
    return messages


def _rule_form_context(
    *,
    rules=None,
    form_data: dict | None = None,
    errors: list[str] | None = None,
    rule=None,
) -> dict:
    return {
        "rules": rules if rules is not None else [],
        "rule": rule,
        "form_data": form_data
        or {
            "name": "",
            "category": "",
            "urgency": "",
            "language": "",
            "target_queue": "Billing",
            "priority": "100",
            "enabled": True,
        },
        "errors": errors or [],
        "valid_categories": VALID_CATEGORIES,
        "valid_urgencies": VALID_URGENCIES,
        "valid_languages": VALID_LANGUAGES,
        "valid_queues": VALID_QUEUES,
    }


def _parse_rule_id(rule_id: str) -> int:
    try:
        parsed = int(rule_id)
    except ValueError:
        parsed = -1
    if parsed <= 0:
        raise HTTPException(
            status_code=400,
            detail="Rule ID must be a positive whole number.",
        )
    return parsed


@router.get("")
def list_rules_view(request: Request, db: Session = Depends(get_db)):
    rules = list_routing_rules(db)
    if _wants_json(request):
        return [RoutingRuleRead.model_validate(r).model_dump(mode="json") for r in rules]
    return templates.TemplateResponse(
        request=request,
        name="admin_routing_rules.html",
        context=_rule_form_context(rules=rules),
    )


@router.post("")
async def create_rule_endpoint(request: Request, db: Session = Depends(get_db)):
    content_type = request.headers.get("content-type", "")
    is_json = "application/json" in content_type

    if is_json:
        try:
            body = await request.json()
        except ValueError as exc:
            raise HTTPException(status_code=400, detail="Malformed JSON request body.") from exc
        if not isinstance(body, dict):
            raise HTTPException(status_code=400, detail="Request body must be a JSON object.")
        try:
            payload = RoutingRuleCreate(**body)
        except ValidationError as exc:
            return JSONResponse(
                status_code=422,
                content={"detail": _extract_errors(exc)},
            )
        try:
            rule = create_routing_rule(db, payload)
        except DuplicateRuleError as exc:
            return JSONResponse(status_code=409, content={"detail": str(exc)})
        return JSONResponse(
            status_code=201,
            content=RoutingRuleRead.model_validate(rule).model_dump(mode="json"),
        )

    form = await request.form()
    raw_form = {
        "name": str(form.get("name", "")),
        "category": str(form.get("category", "")),
        "urgency": str(form.get("urgency", "")),
        "language": str(form.get("language", "")),
        "target_queue": str(form.get("target_queue", "")),
        "priority": str(form.get("priority", "100")),
        "enabled": form.get("enabled") in ("on", "true", "True", "1"),
    }
    try:
        payload = RoutingRuleCreate(**raw_form)
    except ValidationError as exc:
        rules = list_routing_rules(db)
        return templates.TemplateResponse(
            request=request,
            name="admin_routing_rules.html",
            context=_rule_form_context(
                rules=rules, form_data=raw_form, errors=_extract_errors(exc)
            ),
            status_code=422,
        )

    try:
        create_routing_rule(db, payload)
    except DuplicateRuleError as exc:
        rules = list_routing_rules(db)
        return templates.TemplateResponse(
            request=request,
            name="admin_routing_rules.html",
            context=_rule_form_context(
                rules=rules, form_data=raw_form, errors=[str(exc)]
            ),
            status_code=409,
        )

    return RedirectResponse(url="/admin/routing-rules", status_code=303)


@router.get("/{rule_id}/edit")
def edit_rule_page(request: Request, rule_id: str, db: Session = Depends(get_db)):
    try:
        parsed_id = _parse_rule_id(rule_id)
    except HTTPException as exc:
        return render_error(request, exc.status_code, "Invalid Rule ID", str(exc.detail))

    rule = get_routing_rule(db, parsed_id)
    if rule is None:
        return render_error(
            request, 404, "Routing Rule Not Found", f"No routing rule exists with ID {parsed_id}."
        )

    form_data = {
        "name": rule.name,
        "category": rule.category or "",
        "urgency": rule.urgency or "",
        "language": rule.language or "",
        "target_queue": rule.target_queue,
        "priority": str(rule.priority),
        "enabled": rule.enabled,
    }
    return templates.TemplateResponse(
        request=request,
        name="admin_routing_rule_edit.html",
        context=_rule_form_context(rule=rule, form_data=form_data),
    )


@router.post("/{rule_id}/edit")
async def edit_rule_submit(
    request: Request,
    rule_id: str,
    db: Session = Depends(get_db),
):
    try:
        parsed_id = _parse_rule_id(rule_id)
    except HTTPException as exc:
        return render_error(request, exc.status_code, "Invalid Rule ID", str(exc.detail))

    rule = get_routing_rule(db, parsed_id)
    if rule is None:
        return render_error(
            request, 404, "Routing Rule Not Found", f"No routing rule exists with ID {parsed_id}."
        )

    form = await request.form()
    raw_form = {
        "name": str(form.get("name", "")),
        "category": str(form.get("category", "")),
        "urgency": str(form.get("urgency", "")),
        "language": str(form.get("language", "")),
        "target_queue": str(form.get("target_queue", "")),
        "priority": str(form.get("priority", "100")),
        "enabled": form.get("enabled") in ("on", "true", "True", "1"),
    }
    try:
        payload = RoutingRuleUpdate(**raw_form)
    except ValidationError as exc:
        return templates.TemplateResponse(
            request=request,
            name="admin_routing_rule_edit.html",
            context=_rule_form_context(
                rule=rule, form_data=raw_form, errors=_extract_errors(exc)
            ),
            status_code=422,
        )

    try:
        update_routing_rule(db, parsed_id, payload)
    except DuplicateRuleError as exc:
        return templates.TemplateResponse(
            request=request,
            name="admin_routing_rule_edit.html",
            context=_rule_form_context(
                rule=rule, form_data=raw_form, errors=[str(exc)]
            ),
            status_code=409,
        )

    return RedirectResponse(url="/admin/routing-rules", status_code=303)


@router.post("/{rule_id}/toggle")
def toggle_rule_form(request: Request, rule_id: str, db: Session = Depends(get_db)):
    try:
        parsed_id = _parse_rule_id(rule_id)
    except HTTPException as exc:
        return render_error(request, exc.status_code, "Invalid Rule ID", str(exc.detail))

    rule = get_routing_rule(db, parsed_id)
    if rule is None:
        return render_error(
            request, 404, "Routing Rule Not Found", f"No routing rule exists with ID {parsed_id}."
        )

    set_routing_rule_status(db, parsed_id, not rule.enabled)
    return RedirectResponse(url="/admin/routing-rules", status_code=303)


@router.put("/{rule_id}")
async def update_rule_api(
    request: Request,
    rule_id: str,
    db: Session = Depends(get_db),
):
    parsed_id = _parse_rule_id(rule_id)
    try:
        body = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Malformed JSON request body.") from exc
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object.")

    try:
        payload = RoutingRuleUpdate(**body)
    except ValidationError as exc:
        return JSONResponse(status_code=422, content={"detail": _extract_errors(exc)})

    try:
        rule = update_routing_rule(db, parsed_id, payload)
    except RuleNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except DuplicateRuleError as exc:
        return JSONResponse(status_code=409, content={"detail": str(exc)})

    return RoutingRuleRead.model_validate(rule).model_dump(mode="json")


@router.patch("/{rule_id}/status")
async def update_rule_status_api(
    request: Request,
    rule_id: str,
    db: Session = Depends(get_db),
):
    parsed_id = _parse_rule_id(rule_id)
    try:
        body = await request.json()
    except ValueError as exc:
        raise HTTPException(status_code=400, detail="Malformed JSON request body.") from exc
    if not isinstance(body, dict):
        raise HTTPException(status_code=400, detail="Request body must be a JSON object.")

    try:
        payload = RoutingRuleStatusUpdate(**body)
    except ValidationError as exc:
        return JSONResponse(status_code=422, content={"detail": _extract_errors(exc)})

    try:
        rule = set_routing_rule_status(db, parsed_id, payload.enabled)
    except RuleNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    return RoutingRuleRead.model_validate(rule).model_dump(mode="json")
