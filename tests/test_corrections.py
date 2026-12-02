from pathlib import Path
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from app.database import _ensure_ticket_day2_columns
from app.services.correction_service import calculate_routing_accuracy
from app.services.evaluation import evaluate_dataset


def test_routing_accuracy_reports_no_corrections_when_empty(db_session: Session):
    report = calculate_routing_accuracy(db_session)
    assert report.has_corrections is False
    assert report.message == "No agent corrections recorded yet."
    assert report.routing_accuracy is None


def test_agent_correction_preserves_original_prediction_and_history(
    client, tmp_path: Path
):
    # Submit a billing ticket
    post_resp = client.post(
        "/tickets",
        data={
            "customer_name": "Arjun Roy",
            "customer_email": "arjun@example.com",
            "subject": "Payment failed on invoice",
            "message": "My payment failed but the amount was deducted.",
        },
        follow_redirects=False,
    )
    assert post_resp.status_code == 303

    # Before corrections, queue page reports no corrections recorded yet
    queue_before = client.get("/agent/queue")
    assert "No agent corrections recorded yet." in queue_before.text

    # No-op correction (same values) -> 422
    noop_resp = client.post(
        "/agent/tickets/1/correction",
        json={
            "category": "billing",
            "urgency": "medium",
            "queue": "Billing",
        },
    )
    assert noop_resp.status_code == 422

    # Invalid correction values -> 422
    bad_resp = client.post(
        "/agent/tickets/1/correction",
        json={
            "category": "not_a_category",
            "urgency": "high",
            "queue": "Billing",
        },
    )
    assert bad_resp.status_code == 422

    # Valid correction via HTML form: billing/Billing -> account/Account
    corr_resp = client.post(
        "/agent/tickets/1/correction",
        data={
            "category": "account",
            "urgency": "high",
            "queue": "Account",
            "reason": "Customer actually needs account unlock after chargeback",
        },
        follow_redirects=False,
    )
    assert corr_resp.status_code == 303

    # Ticket detail preserves original AI prediction AND shows correction history
    detail = client.get("/agent/tickets/1")
    assert detail.status_code == 200
    assert "Corrected by Agent" in detail.text
    assert "Original AI Prediction" in detail.text
    assert "billing" in detail.text
    assert "account" in detail.text
    assert "Customer actually needs account unlock after chargeback" in detail.text

    # Correction history JSON endpoint
    hist_resp = client.get("/agent/tickets/1/corrections")
    assert hist_resp.status_code == 200
    history = hist_resp.json()
    assert len(history) == 1
    assert history[0]["original_category"] == "billing"
    assert history[0]["corrected_category"] == "account"
    assert history[0]["original_queue"] == "Billing"
    assert history[0]["corrected_queue"] == "Account"

    # Routing accuracy endpoint now calculates real metric (0/1 without override = 0.0)
    acc_resp = client.get("/agent/routing-accuracy")
    assert acc_resp.status_code == 200
    acc = acc_resp.json()
    assert acc["has_corrections"] is True
    assert acc["total_tickets"] == 1
    assert acc["queue_corrected_count"] == 1
    assert acc["routing_accuracy"] == 0.0


def test_low_confidence_ticket_routes_to_triage_and_renders_distinctly(client):
    post_resp = client.post(
        "/tickets",
        data={
            "customer_name": "Kabir Nair",
            "customer_email": "kabir@example.com",
            "subject": "Hello",
            "message": "Please call me back regarding yesterday.",
        },
        follow_redirects=False,
    )
    assert post_resp.status_code == 303

    queue_resp = client.get("/agent/queue")
    assert queue_resp.status_code == 200
    assert "row-triage" in queue_resp.text
    assert "badge-queue-triage" in queue_resp.text
    assert "Triage" in queue_resp.text


def test_1000_ticket_evaluation_metrics():
    report = evaluate_dataset()
    assert report["total_tickets"] == 1000
    assert set(report["by_language"].keys()) == {"bangla", "english", "hindi"}
    assert len(report["by_script_form"]) == 5
    overall = report["overall"]
    assert overall["language_accuracy"] == overall["language_correct"] / 1000
    assert overall["category_accuracy"] == overall["category_correct"] / 1000
    assert overall["urgency_accuracy"] == overall["urgency_correct"] / 1000


def test_day1_schema_upgrades_cleanly(tmp_path: Path):
    db_file = tmp_path / "legacy_day1.db"
    eng = create_engine(f"sqlite:///{db_file}")
    with eng.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE tickets (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ticket_number VARCHAR(32) NOT NULL UNIQUE,
                    subject VARCHAR(200) NOT NULL,
                    status VARCHAR(32) NOT NULL,
                    customer_name VARCHAR(120) NOT NULL,
                    customer_email VARCHAR(254) NOT NULL,
                    message TEXT NOT NULL,
                    language VARCHAR(32) NOT NULL,
                    script VARCHAR(32) NOT NULL,
                    category VARCHAR(32) NOT NULL,
                    urgency VARCHAR(16) NOT NULL,
                    confidence FLOAT NOT NULL,
                    queue VARCHAR(32) NOT NULL,
                    created_at DATETIME NOT NULL,
                    updated_at DATETIME NOT NULL
                )
                """
            )
        )

    _ensure_ticket_day2_columns(eng)
    col_names = {c["name"] for c in inspect(eng).get_columns("tickets")}
    assert {
        "category_confidence",
        "urgency_confidence",
        "predicted_category",
        "predicted_urgency",
        "predicted_queue",
    }.issubset(col_names)
    eng.dispose()
