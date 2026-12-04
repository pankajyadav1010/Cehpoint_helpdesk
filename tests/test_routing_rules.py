from sqlalchemy.orm import Session

from app.models.routing_rule import RoutingRule
from app.schemas.routing_rule import RoutingRuleCreate
from app.schemas.ticket import TicketCreate
from app.services.routing import select_queue
from app.services.routing_rule_service import create_routing_rule
from app.services.ticket_service import create_ticket


def test_priority_order_and_disabled_rules(db_session: Session):
    low_prio = RoutingRule(
        name="Low priority Hindi rule",
        language="hindi",
        target_queue="Other",
        priority=50,
        enabled=True,
    )
    high_prio = RoutingRule(
        name="High priority Hindi Billing rule",
        category="billing",
        language="hindi",
        target_queue="Account",
        priority=200,
        enabled=True,
    )
    disabled_top = RoutingRule(
        name="Disabled top rule",
        category="billing",
        target_queue="Triage",
        priority=999,
        enabled=False,
    )
    db_session.add_all([low_prio, high_prio, disabled_top])
    db_session.commit()

    queue = select_queue(
        "billing",
        0.85,
        urgency="medium",
        language="hindi",
        db=db_session,
    )
    assert queue == "Account"


def test_critical_security_precedence_over_custom_rules(db_session: Session):
    create_routing_rule(
        db_session,
        RoutingRuleCreate(
            name="All high urgency to Technical",
            urgency="high",
            target_queue="Technical",
            priority=900,
            enabled=True,
        ),
    )

    ticket = create_ticket(
        db_session,
        TicketCreate(
            customer_name="Neha Gupta",
            customer_email="neha@example.com",
            subject="Mera account hack ho gaya hai",
            message="Kisi ne unauthorized login karke password badal diya.",
        ),
    )
    assert ticket.category == "security_incident"
    assert ticket.urgency == "high"
    assert ticket.queue == "Security"

    for customer_name, subject, message in (
        ("Alice", "Help", "My account has been hacked."),
        ("Bob", "Critical", "Ransomware has infected my computer."),
        ("Ravi", "तुरंत मदद", "रैनसमवेयर ने मेरे कंप्यूटर और बिलिंग डेटा को लॉक कर दिया है।"),
        ("Tania", "জরুরি সাহায্য", "আমার অ্যাকাউন্ট হ্যাক হয়ে গেছে এবং পেমেন্ট কার্ড পরিবর্তন হয়েছে।"),
    ):
        sec_ticket = create_ticket(
            db_session,
            TicketCreate(
                customer_name=customer_name,
                customer_email=f"{customer_name.lower()}@example.com",
                subject=subject,
                message=message,
            ),
        )
        assert sec_ticket.category == "security_incident"
        assert sec_ticket.urgency == "high"
        assert sec_ticket.queue == "Security"


def test_admin_routing_rules_ui_and_rest_api(client):
    # Create rule via JSON API
    resp = client.post(
        "/admin/routing-rules",
        json={
            "name": "Bangla Billing Escalation",
            "category": "billing",
            "language": "bangla",
            "target_queue": "Triage",
            "priority": 300,
            "enabled": True,
        },
    )
    assert resp.status_code == 201
    created = resp.json()
    rule_id = created["id"]
    assert created["target_queue"] == "Triage"

    # Duplicate rule name -> 409
    dup = client.post(
        "/admin/routing-rules",
        json={
            "name": "Bangla Billing Escalation",
            "category": "billing",
            "target_queue": "Billing",
            "priority": 100,
        },
    )
    assert dup.status_code == 409

    # Invalid rule (no conditions) -> 422
    invalid = client.post(
        "/admin/routing-rules",
        json={
            "name": "Empty conditions",
            "target_queue": "Billing",
            "priority": 100,
        },
    )
    assert invalid.status_code == 422

    # Submit matching Banglish billing ticket -> routes to Triage via custom rule
    post_resp = client.post(
        "/tickets",
        data={
            "customer_name": "Sajib Rahman",
            "customer_email": "sajib@example.com",
            "subject": "Payment problem hocche",
            "message": "Amar card theke taka kete geche, invoice pacchina.",
        },
        follow_redirects=False,
    )
    assert post_resp.status_code == 303
    queue_html = client.get("/agent/queue").text
    assert "Triage" in queue_html

    # Update rule via PUT API to route to Account
    put_resp = client.put(
        f"/admin/routing-rules/{rule_id}",
        json={
            "name": "Bangla Billing to Account",
            "category": "billing",
            "language": "bangla",
            "target_queue": "Account",
            "priority": 350,
            "enabled": True,
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["target_queue"] == "Account"

    # Disable rule via PATCH API
    patch_resp = client.patch(
        f"/admin/routing-rules/{rule_id}/status",
        json={"enabled": False},
    )
    assert patch_resp.status_code == 200
    assert patch_resp.json()["enabled"] is False

    # HTML admin page lists rule and allows UI creation
    admin_html = client.get("/admin/routing-rules")
    assert admin_html.status_code == 200
    assert "Bangla Billing to Account" in admin_html.text

    # Missing rule returns 404
    missing = client.patch("/admin/routing-rules/99999/status", json={"enabled": True})
    assert missing.status_code == 404


def test_urgency_and_language_specific_rules_and_invalid_queue_rejected(db_session: Session, client):
    # Urgency-specific rule
    create_routing_rule(
        db_session,
        RoutingRuleCreate(
            name="Low urgency technical to Other",
            category="technical",
            urgency="low",
            target_queue="Other",
            priority=150,
            enabled=True,
        ),
    )
    # Language-specific rule
    create_routing_rule(
        db_session,
        RoutingRuleCreate(
            name="Hindi account to Triage",
            category="account",
            language="hindi",
            target_queue="Triage",
            priority=160,
            enabled=True,
        ),
    )

    assert (
        select_queue("technical", 0.85, urgency="low", language="english", db=db_session)
        == "Other"
    )
    assert (
        select_queue("technical", 0.85, urgency="medium", language="english", db=db_session)
        == "Technical"
    )
    assert (
        select_queue("account", 0.90, urgency="medium", language="hindi", db=db_session)
        == "Triage"
    )

    # Invalid target queue rejected via API
    bad_queue = client.post(
        "/admin/routing-rules",
        json={
            "name": "Bad Queue Rule",
            "category": "billing",
            "target_queue": "NonExistentQueue",
            "priority": 100,
        },
    )
    assert bad_queue.status_code == 422
