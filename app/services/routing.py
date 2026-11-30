from app.config import get_settings

VALID_QUEUES: tuple[str, ...] = (
    "Billing",
    "Technical",
    "Security",
    "Account",
    "Other",
    "Triage",
)

CATEGORY_TO_QUEUE: dict[str, str] = {
    "billing": "Billing",
    "technical": "Technical",
    "security_incident": "Security",
    "account": "Account",
    "other": "Other",
}


def select_queue(
    category: str,
    confidence: float,
    threshold: float | None = None,
) -> str:
    """Route low-confidence tickets to Triage, otherwise map category to queue."""
    effective_threshold = (
        get_settings().low_confidence_threshold if threshold is None else threshold
    )
    if confidence < effective_threshold:
        return "Triage"
    return CATEGORY_TO_QUEUE.get(category, "Other")
