from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.models.ticket import Ticket
from app.schemas.ticket import TicketCreate
from app.services.sla import calculate_sla_due_at, get_sla_status
from app.services.ticket_service import (
    add_internal_note,
    create_ticket,
    send_agent_reply,
)


def test_sla_targets_and_dynamic_states(db_session: Session):
    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)

    high_due = calculate_sla_due_at(now, "high")
    med_due = calculate_sla_due_at(now, "medium")
    low_due = calculate_sla_due_at(now, "low")

    assert (high_due - now) == timedelta(hours=1)
    assert (med_due - now) == timedelta(hours=4)
    assert (low_due - now) == timedelta(hours=24)

    ticket = Ticket(
        ticket_number="TKT-2026-999001",
        subject="Server down",
        status="open",
        customer_name="Tester",
        customer_email="tester@example.com",
        message="Server error 500",
        language="english",
        script="latin",
        category="technical",
        urgency="high",
        confidence=0.9,
        queue="Technical",
        sla_due_at=high_due,
        created_at=now,
        updated_at=now,
    )
    db_session.add(ticket)
    db_session.commit()

    # 10 min elapsed -> 50 min remaining -> on_track
    s_on = get_sla_status(ticket, now=now + timedelta(minutes=10))
    assert s_on.state == "on_track"
    assert s_on.display_text == "00:50:00 remaining"

    # 50 min elapsed -> 10 min remaining (<= 25% of 60m) -> due_soon
    s_soon = get_sla_status(ticket, now=now + timedelta(minutes=50))
    assert s_soon.state == "due_soon"
    assert s_soon.display_text == "00:10:00 remaining"

    # 75 min elapsed -> 15 min overdue -> breached
    s_breached = get_sla_status(ticket, now=now + timedelta(minutes=75))
    assert s_breached.state == "breached"
    assert s_breached.display_text == "Breached by 00:15:00"

    # First response before deadline -> responded on time
    ticket.first_response_at = now + timedelta(minutes=20)
    s_resp = get_sla_status(ticket, now=now + timedelta(minutes=90))
    assert s_resp.state == "responded"
    assert s_resp.sla_met is True
    assert s_resp.label == "Responded on time"
    assert s_resp.display_text == "Responded in 00:20:00"

    # First response after deadline -> responded late (SLA breached)
    ticket.first_response_at = now + timedelta(minutes=75)
    s_late = get_sla_status(ticket, now=now + timedelta(minutes=90))
    assert s_late.state == "responded_late"
    assert s_late.sla_met is False
    assert s_late.label == "Responded late"
    assert "late by 00:15:00" in s_late.display_text


def test_internal_notes_do_not_stop_sla_but_agent_reply_does(db_session: Session):
    ticket = create_ticket(
        db_session,
        TicketCreate(
            customer_name="Priya Verma",
            customer_email="priya@example.com",
            subject="Payment failed",
            message="My UPI payment failed for order 55.",
        ),
    )
    assert ticket.first_response_at is None

    add_internal_note(
        db_session,
        ticket.id,
        "Internal check: verifying payment gateway log.",
    )
    db_session.refresh(ticket)
    assert ticket.first_response_at is None
    assert get_sla_status(ticket).state != "responded"

    reply1 = send_agent_reply(
        db_session,
        ticket.id,
        "We are checking your UPI payment and will update you shortly.",
    )
    db_session.refresh(ticket)
    first_ts = ticket.first_response_at
    assert first_ts is not None
    assert reply1.is_internal is False
    assert get_sla_status(ticket).state == "responded"

    # Subsequent reply preserves original first_response_at
    send_agent_reply(db_session, ticket.id, "Follow-up message.")
    db_session.refresh(ticket)
    assert ticket.first_response_at == first_ts


def test_thread_status_assignment_and_workspace_filters(client):
    resp = client.post(
        "/tickets",
        data={
            "customer_name": "Arif Hossain",
            "customer_email": "arif@example.com",
            "subject": "Account hacked",
            "message": "Someone unauthorized logged into my account!",
        },
        follow_redirects=False,
    )
    assert resp.status_code == 303
    tnum = resp.headers["location"].rsplit("/", 1)[-1]

    # Public confirmation must not expose internal notes or AI config
    confirm_html = client.get(f"/tickets/confirmation/{tnum}").text
    assert "Internal Note" not in confirm_html

    # Valid status transition
    st_ok = client.patch(
        "/agent/tickets/1/status",
        json={"status": "in_progress"},
    )
    assert st_ok.status_code == 200
    assert st_ok.json()["status"] == "in_progress"

    # Invalid status rejected
    st_bad = client.patch(
        "/agent/tickets/1/status",
        json={"status": "made_up_status"},
    )
    assert st_bad.status_code == 422

    # Assign ticket to logged-in user (admin)
    assign_resp = client.post(
        "/agent/tickets/1/assign",
        data={"assigned_agent": "admin"},
        follow_redirects=False,
    )
    assert assign_resp.status_code == 303

    # Internal note validation + persistence
    empty_note = client.post("/agent/tickets/1/notes", json={"content": "   "})
    assert empty_note.status_code == 422

    note_ok = client.post(
        "/agent/tickets/1/notes",
        data={"content": "Customer appears to have lost access after suspicious login."},
        follow_redirects=False,
    )
    assert note_ok.status_code == 303

    # Detail page shows thread, note, and activity timeline
    detail = client.get("/agent/tickets/1").text
    assert "Someone unauthorized logged into my account!" in detail
    assert "Customer appears to have lost access after suspicious login." in detail
    assert "Internal Note (Internal Only)" in detail
    assert "Status changed: open -&gt; in_progress" in detail

    # Activity API returns timeline events
    act_resp = client.get("/agent/tickets/1/activity")
    assert act_resp.status_code == 200
    event_types = {a["event_type"] for a in act_resp.json()}
    assert {"ticket_created", "ticket_routed", "status_changed", "internal_note_added", "assignment_changed"}.issubset(
        event_types
    )

    # Workspace queue & quick filters
    sec_queue = client.get("/agent/queues?queue=Security&filter=my_tickets")
    assert sec_queue.status_code == 200
    assert tnum in sec_queue.text

    empty_queue = client.get("/agent/queue?queue=Billing")
    assert empty_queue.status_code == 200
    assert "No tickets are waiting in this queue." in empty_queue.text


def test_reports_distinguish_sla_states_and_late_responses(db_session: Session):
    from app.services.report_service import generate_helpdesk_report

    now = datetime(2026, 6, 1, 12, 0, tzinfo=timezone.utc)
    tickets = [
        # 1. On track (high: 1h, created 15m ago)
        Ticket(
            ticket_number="TKT-2026-900001",
            subject="On track",
            status="open",
            customer_name="A",
            customer_email="a@example.com",
            message="m",
            language="english",
            script="latin",
            category="technical",
            urgency="high",
            confidence=0.9,
            queue="Technical",
            created_at=now - timedelta(minutes=15),
            sla_due_at=now + timedelta(minutes=45),
            updated_at=now,
        ),
        # 2. Due soon (high: 1h, created 50m ago)
        Ticket(
            ticket_number="TKT-2026-900002",
            subject="Due soon",
            status="in_progress",
            customer_name="B",
            customer_email="b@example.com",
            message="m",
            language="english",
            script="latin",
            category="technical",
            urgency="high",
            confidence=0.9,
            queue="Technical",
            created_at=now - timedelta(minutes=50),
            sla_due_at=now + timedelta(minutes=10),
            updated_at=now,
        ),
        # 3. Currently overdue (medium: 4h, created 6h ago, no response)
        Ticket(
            ticket_number="TKT-2026-900003",
            subject="Overdue",
            status="open",
            customer_name="C",
            customer_email="c@example.com",
            message="m",
            language="english",
            script="latin",
            category="billing",
            urgency="medium",
            confidence=0.9,
            queue="Billing",
            created_at=now - timedelta(hours=6),
            sla_due_at=now - timedelta(hours=2),
            updated_at=now,
        ),
        # 4. Responded on time (low: 24h, created 30h ago, replied in 2h)
        Ticket(
            ticket_number="TKT-2026-900004",
            subject="Responded on time",
            status="resolved",
            customer_name="D",
            customer_email="d@example.com",
            message="m",
            language="english",
            script="latin",
            category="other",
            urgency="low",
            confidence=0.8,
            queue="Other",
            created_at=now - timedelta(hours=30),
            sla_due_at=now - timedelta(hours=6),
            first_response_at=now - timedelta(hours=28),
            updated_at=now,
        ),
        # 5. Responded late (high: 1h, created 5h ago, replied in 2h)
        Ticket(
            ticket_number="TKT-2026-900005",
            subject="Responded late",
            status="resolved",
            customer_name="E",
            customer_email="e@example.com",
            message="m",
            language="english",
            script="latin",
            category="account",
            urgency="high",
            confidence=0.9,
            queue="Account",
            created_at=now - timedelta(hours=5),
            sla_due_at=now - timedelta(hours=4),
            first_response_at=now - timedelta(hours=3),
            updated_at=now,
        ),
    ]
    db_session.add_all(tickets)
    db_session.commit()

    rpt = generate_helpdesk_report(db_session, now=now)
    assert rpt.total_tickets == 5
    assert rpt.currently_on_track_count == 1
    assert rpt.due_soon_count == 1
    assert rpt.currently_overdue_count == 1
    assert rpt.responded_on_time_count == 1
    assert rpt.responded_late_count == 1
    assert rpt.responded_count == 2
    assert rpt.sla_breached_count == 2  # 1 overdue + 1 responded late


def test_seed_timeline_distribution_is_deterministic_and_balanced():
    from collections import Counter
    import json
    from pathlib import Path
    import random
    from types import SimpleNamespace
    from scripts.seed import _deterministic_timeline_for_ticket

    data_path = Path(__file__).resolve().parent.parent / "data" / "sample_tickets.json"
    records = json.loads(data_path.read_text(encoding="utf-8"))
    anchor = datetime(2026, 12, 2, 13, 0, tzinfo=timezone.utc)
    rng = random.Random(2026)

    states = Counter()
    for idx, item in enumerate(records):
        created_at, sla_due_at, first_response_at, status = (
            _deterministic_timeline_for_ticket(idx, item["urgency"], anchor, rng)
        )
        snap = SimpleNamespace(
            created_at=created_at,
            sla_due_at=sla_due_at,
            first_response_at=first_response_at,
            status=status,
            urgency=item["urgency"],
        )
        states[get_sla_status(snap, now=anchor).state] += 1

    assert sum(states.values()) == 1000
    assert states["on_track"] > 0
    assert states["due_soon"] > 0
    assert states["breached"] > 0
    assert states["responded"] > 0
    assert states["responded_late"] > 0
    assert states["breached"] < 1000


def test_customer_message_and_ai_draft_do_not_count_as_first_response(db_session: Session):
    from app.models.message import Message

    fixed_now = datetime(2026, 6, 1, 10, 0, tzinfo=timezone.utc)
    ticket = Ticket(
        ticket_number="TKT-2026-888001",
        subject="Medium billing check",
        status="open",
        customer_name="Sam",
        customer_email="sam@example.com",
        message="Invoice question",
        language="english",
        script="latin",
        category="billing",
        urgency="medium",
        confidence=0.85,
        queue="Billing",
        sla_due_at=calculate_sla_due_at(fixed_now, "medium"),
        created_at=fixed_now,
        updated_at=fixed_now,
    )
    db_session.add(ticket)
    db_session.flush()

    # Customer follow-up and AI draft do not populate first_response_at
    db_session.add(
        Message(
            ticket_id=ticket.id,
            sender_type="customer",
            author_id="sam@example.com",
            content="Any update?",
            is_internal=False,
            created_at=fixed_now + timedelta(minutes=30),
        )
    )
    db_session.add(
        Message(
            ticket_id=ticket.id,
            sender_type="ai_draft",
            author_id="agent",
            content="Draft reply not sent yet",
            is_internal=True,
            created_at=fixed_now + timedelta(minutes=45),
        )
    )
    db_session.commit()
    db_session.refresh(ticket)

    assert ticket.first_response_at is None
    assert get_sla_status(ticket, now=fixed_now + timedelta(hours=2)).state == "on_track"
    assert get_sla_status(ticket, now=fixed_now + timedelta(hours=5)).state == "breached"

    # Actual customer-facing agent reply stops SLA
    send_agent_reply(db_session, ticket.id, "Sent your updated PDF invoice.")
    db_session.refresh(ticket)
    assert ticket.first_response_at is not None
