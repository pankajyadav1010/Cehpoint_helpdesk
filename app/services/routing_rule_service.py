from datetime import datetime, timezone
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.routing_rule import RoutingRule
from app.schemas.routing_rule import RoutingRuleCreate, RoutingRuleUpdate


class DuplicateRuleError(ValueError):
    """Raised when a routing rule name already exists."""


class RuleNotFoundError(LookupError):
    """Raised when a routing rule cannot be found."""


def list_routing_rules(db: Session) -> list[RoutingRule]:
    """Return all routing rules ordered by highest priority first."""
    return list(
        db.scalars(
            select(RoutingRule).order_by(RoutingRule.priority.desc(), RoutingRule.id.asc())
        )
    )


def get_routing_rule(db: Session, rule_id: int) -> RoutingRule | None:
    """Fetch a routing rule by primary key ID."""
    return db.get(RoutingRule, rule_id)


def create_routing_rule(db: Session, payload: RoutingRuleCreate) -> RoutingRule:
    """Persist a new editable routing rule."""
    now = datetime.now(timezone.utc)
    rule = RoutingRule(
        name=payload.name,
        category=payload.category,
        urgency=payload.urgency,
        language=payload.language,
        target_queue=payload.target_queue,
        priority=payload.priority,
        enabled=payload.enabled,
        created_at=now,
        updated_at=now,
    )
    db.add(rule)
    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateRuleError(
            f"A routing rule named '{payload.name}' already exists."
        ) from exc
    db.refresh(rule)
    return rule


def update_routing_rule(
    db: Session,
    rule_id: int,
    payload: RoutingRuleUpdate,
) -> RoutingRule:
    """Update an existing routing rule."""
    rule = db.get(RoutingRule, rule_id)
    if rule is None:
        raise RuleNotFoundError(f"Routing rule {rule_id} not found.")

    rule.name = payload.name
    rule.category = payload.category
    rule.urgency = payload.urgency
    rule.language = payload.language
    rule.target_queue = payload.target_queue
    rule.priority = payload.priority
    rule.enabled = payload.enabled
    rule.updated_at = datetime.now(timezone.utc)

    try:
        db.commit()
    except IntegrityError as exc:
        db.rollback()
        raise DuplicateRuleError(
            f"A routing rule named '{payload.name}' already exists."
        ) from exc
    db.refresh(rule)
    return rule


def set_routing_rule_status(db: Session, rule_id: int, enabled: bool) -> RoutingRule:
    """Enable or disable a routing rule."""
    rule = db.get(RoutingRule, rule_id)
    if rule is None:
        raise RuleNotFoundError(f"Routing rule {rule_id} not found.")

    rule.enabled = enabled
    rule.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(rule)
    return rule
