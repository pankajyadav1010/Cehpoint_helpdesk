from sqlalchemy.orm import Session

from app.schemas.ticket import TicketCreate
from app.services.ticket_service import create_ticket, get_ticket_by_id


def test_create_ticket_generates_unique_sequential_numbers(db_session: Session):
    t1 = create_ticket(
        db_session,
        TicketCreate(
            customer_name="Aarav Sharma",
            customer_email="aarav@example.com",
            subject="Payment failed",
            message="My UPI payment failed for invoice 101.",
        ),
    )
    t2 = create_ticket(
        db_session,
        TicketCreate(
            customer_name="Priya Verma",
            customer_email="priya@example.com",
            subject="Account hacked",
            message="Unauthorized login detected on my account.",
        ),
    )

    assert t1.ticket_number != t2.ticket_number
    assert t1.ticket_number.startswith("TKT-")
    assert t1.ticket_number.endswith("-000001")
    assert t2.ticket_number.endswith("-000002")
    assert t1.queue == "Billing"
    assert t2.queue == "Security"
    assert get_ticket_by_id(db_session, t1.id) is not None


def test_end_to_end_submission_queue_and_detail(client):
    submit_page = client.get("/submit")
    assert submit_page.status_code == 200
    assert "Submit a Support Ticket" in submit_page.text

    post_resp = client.post(
        "/tickets",
        data={
            "customer_name": "Rohan Das",
            "customer_email": "rohan.das@example.com",
            "subject": "Mera password reset nahi ho raha",
            "message": "Login karte waqt OTP nahi aa raha hai, please madad karein.",
        },
        follow_redirects=False,
    )
    assert post_resp.status_code == 303
    location = post_resp.headers["location"]
    assert location.startswith("/tickets/confirmation/TKT-")
    ticket_number = location.rsplit("/", 1)[-1]

    confirm_resp = client.get(location)
    assert confirm_resp.status_code == 200
    assert "Ticket submitted successfully." in confirm_resp.text
    assert ticket_number in confirm_resp.text
    # Ensure internal classification details are not leaked on the customer page.
    assert "confidence" not in confirm_resp.text.lower()
    assert "romanised" not in confirm_resp.text.lower()

    queue_resp = client.get("/agent/queue")
    assert queue_resp.status_code == 200
    assert ticket_number in queue_resp.text
    assert "Mera password reset nahi ho raha" in queue_resp.text
    assert "Account" in queue_resp.text

    detail_resp = client.get("/agent/tickets/1")
    assert detail_resp.status_code == 200
    assert ticket_number in detail_resp.text
    assert "Rohan Das" in detail_resp.text
    assert "rohan.das@example.com" in detail_resp.text
    assert "Hindi" in detail_resp.text
    assert "Romanised" in detail_resp.text


def test_invalid_ticket_submissions_return_422_and_clear_errors(client):
    cases = [
        (
            {
                "customer_name": "Test User",
                "customer_email": "test@example.com",
                "subject": "   ",
                "message": "Valid message",
            },
            "Subject cannot be empty.",
        ),
        (
            {
                "customer_name": "Test User",
                "customer_email": "test@example.com",
                "subject": "Valid subject",
                "message": "",
            },
            "Message cannot be empty.",
        ),
        (
            {
                "customer_name": "Test User",
                "customer_email": "not-an-email",
                "subject": "Valid subject",
                "message": "Valid message",
            },
            "email",
        ),
        (
            {
                "customer_name": "Test User",
                "customer_email": "test@example.com",
                "subject": "Too long",
                "message": "x" * 5001,
            },
            "5000 characters",
        ),
    ]

    for form_data, expected_text in cases:
        resp = client.post("/tickets", data=form_data)
        assert resp.status_code == 422
        assert expected_text.lower() in resp.text.lower()

    queue_resp = client.get("/agent/queue")
    assert "Total tickets: 0" in queue_resp.text


def test_invalid_and_missing_ticket_id_handling(client):
    bad_id = client.get("/agent/tickets/abc")
    assert bad_id.status_code == 400
    assert "Invalid Ticket ID" in bad_id.text
    assert "Traceback" not in bad_id.text

    zero_id = client.get("/agent/tickets/0")
    assert zero_id.status_code == 400
    assert "Invalid Ticket ID" in zero_id.text

    missing = client.get("/agent/tickets/99999")
    assert missing.status_code == 404
    assert "Ticket Not Found" in missing.text
