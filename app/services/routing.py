from collections.abc import Sequence
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.constants import CATEGORY_TO_QUEUE, VALID_QUEUES
from app.models.routing_rule import RoutingRule


def _rule_matches(
    rule: RoutingRule,
    category: str,
    urgency: str | None,
    language: str | None,
) -> bool:
    if not rule.enabled:
        return False
    if rule.category is not None and rule.category != category:
        return False
    if rule.urgency is not None and rule.urgency != urgency:
        return False
    if rule.language is not None and rule.language != language:
        return False
    return True


def select_queue(
    category: str,
    confidence: float,
    threshold: float | None = None,
    *,
    urgency: str | None = None,
    language: str | None = None,
    is_critical_security: bool = False,
    db: Session | None = None,
    rules: Sequence[RoutingRule] | None = None,
) -> str:
    """Determine target queue using Day 2 routing precedence.

    Precedence:
      1. Critical security detection -> Security
      2. Enabled custom routing rules (priority DESC, id ASC)
      3. Low-confidence triage (< LOW_CONFIDENCE_THRESHOLD) -> Triage
      4. Default category-to-queue mapping
      5. Other fallback
    """
    if is_critical_security:
        return "Security"

    candidate_rules: Sequence[RoutingRule] = ()
    if rules is not None:
        candidate_rules = sorted(
            (r for r in rules if r.enabled),
            key=lambda r: (-r.priority, r.id or 0),
        )
    elif db is not None:
        candidate_rules = list(
            db.scalars(
                select(RoutingRule)
                .where(RoutingRule.enabled.is_(True))
                .order_by(RoutingRule.priority.desc(), RoutingRule.id.asc())
            )
        )

    for rule in candidate_rules:
        if _rule_matches(rule, category=category, urgency=urgency, language=language):
            return rule.target_queue

    effective_threshold = (
        get_settings().low_confidence_threshold if threshold is None else threshold
    )
    if confidence < effective_threshold:
        return "Triage"

    return CATEGORY_TO_QUEUE.get(category, "Other")


__all__ = ["VALID_QUEUES", "CATEGORY_TO_QUEUE", "select_queue"]
