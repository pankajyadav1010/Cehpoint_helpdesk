from app.services.routing import select_queue


def test_category_to_queue_mapping():
    assert select_queue("billing", 0.85) == "Billing"
    assert select_queue("technical", 0.85) == "Technical"
    assert select_queue("security_incident", 0.90) == "Security"
    assert select_queue("account", 0.80) == "Account"
    assert select_queue("other", 0.70) == "Other"


def test_low_confidence_routes_to_triage():
    assert select_queue("billing", 0.45, threshold=0.60) == "Triage"
    assert select_queue("security_incident", 0.59, threshold=0.60) == "Triage"
    assert select_queue("billing", 0.60, threshold=0.60) == "Billing"
