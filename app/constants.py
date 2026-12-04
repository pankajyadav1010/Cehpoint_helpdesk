"""Shared domain constants for categories, urgencies, languages, queues, statuses, and roles."""

VALID_CATEGORIES: tuple[str, ...] = (
    "billing",
    "technical",
    "security_incident",
    "account",
    "other",
)

VALID_URGENCIES: tuple[str, ...] = ("low", "medium", "high")

VALID_LANGUAGES: tuple[str, ...] = ("english", "hindi", "bangla")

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

VALID_STATUSES: tuple[str, ...] = (
    "open",
    "in_progress",
    "waiting_for_customer",
    "resolved",
    "closed",
)

STATUS_LABELS: dict[str, str] = {
    "open": "Open",
    "in_progress": "In Progress",
    "waiting_for_customer": "Waiting for Customer",
    "resolved": "Resolved",
    "closed": "Closed",
}

VALID_SENDER_TYPES: tuple[str, ...] = ("customer", "agent", "system", "ai_draft")

VALID_ROLES: tuple[str, ...] = ("admin", "agent")

DEFAULT_INTERNAL_AGENT_ID: str = "agent-internal"

INTERNAL_AGENT_IDS: tuple[str, ...] = (
    "admin",
    "agent",
    "agent-internal",
    "agent-billing",
    "agent-tech",
    "agent-security",
    "agent-triage",
)
