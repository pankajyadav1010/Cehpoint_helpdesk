"""Shared domain constants for categories, urgencies, languages, and queues."""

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
