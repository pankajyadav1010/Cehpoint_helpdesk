from types import SimpleNamespace

from app.config import Settings
from app.routers.agent import get_reply_draft_service
from app.services.groq_client import GroqClientError, GroqService
from app.services.reply_draft_service import ReplyDraftService


def test_ai_reply_draft_respects_customer_language_and_never_auto_sends(client):
    captured_prompts: list[list[dict[str, str]]] = []

    class _FakeCompletions:
        def create(self, **kwargs):
            captured_prompts.append(kwargs["messages"])
            return SimpleNamespace(
                model="openai/gpt-oss-20b",
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content="আমরা আপনার অ্যাকাউন্টের সমস্যাটি দেখছি এবং দ্রুত সহায়তা করছি।"
                        )
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=40, completion_tokens=18),
            )

    fake_groq = GroqService(
        api_key="gsk_dummy_test_key_0001",
        model="openai/gpt-oss-20b",
        client=SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions())),
    )
    app = client.app
    app.dependency_overrides[get_reply_draft_service] = lambda: ReplyDraftService(
        groq_service=fake_groq
    )

    try:
        # Submit Bengali-script Bangla ticket
        client.post(
            "/tickets",
            data={
                "customer_name": "Nadia Islam",
                "customer_email": "nadia@example.com",
                "subject": "লগইন সমস্যা",
                "message": "আমার অ্যাকাউন্টে লগইন করতে পারছি না।",
            },
            follow_redirects=False,
        )
        # Add an internal note and ensure it is NEVER sent into the AI prompt
        client.post(
            "/agent/tickets/1/notes",
            data={"content": "SECRET_INTERNAL_NOTE_DO_NOT_LEAK"},
            follow_redirects=False,
        )

        # Generate AI draft (does NOT auto-send or set first_response_at)
        draft_resp = client.post(
            "/agent/tickets/1/draft-reply",
            follow_redirects=False,
        )
        assert draft_resp.status_code == 303

        assert len(captured_prompts) == 1
        system_msg = captured_prompts[0][0]["content"]
        user_msg = captured_prompts[0][1]["content"]
        assert "Bengali script" in system_msg
        assert "SECRET_INTERNAL_NOTE_DO_NOT_LEAK" not in system_msg
        assert "SECRET_INTERNAL_NOTE_DO_NOT_LEAK" not in user_msg

        detail = client.get("/agent/tickets/1").text
        assert "AI Draft" in detail
        assert "Review before sending" in detail
        assert "আমরা আপনার অ্যাকাউন্টের সমস্যাটি দেখছি" in detail
        # Draft does NOT stop SLA (no first_response_at yet)
        assert "Responded in" not in detail

        # Agent edits and sends the reply
        send_resp = client.post(
            "/agent/tickets/1/reply",
            data={"content": "আমরা আপনার অ্যাকাউন্ট যাচাই করছি, অনুগ্রহ করে কিছুক্ষণ অপেক্ষা করুন।"},
            follow_redirects=False,
        )
        assert send_resp.status_code == 303

        after_send = client.get("/agent/tickets/1").text
        assert "Responded in" in after_send
        assert "আমরা আপনার অ্যাকাউন্ট যাচাই করছি" in after_send
        assert "No AI draft has been generated." in after_send
    finally:
        app.dependency_overrides.pop(get_reply_draft_service, None)


def test_ai_draft_handles_missing_key_and_groq_failure_gracefully(client):
    # 1. Missing API key
    unconfigured_groq = GroqService(
        settings=Settings(_env_file=None, groq_api_key=None)
    )
    app = client.app
    app.dependency_overrides[get_reply_draft_service] = lambda: ReplyDraftService(
        groq_service=unconfigured_groq
    )

    try:
        client.post(
            "/tickets",
            data={
                "customer_name": "Test User",
                "customer_email": "test@example.com",
                "subject": "Payment failed",
                "message": "My card payment failed on invoice 202.",
            },
            follow_redirects=False,
        )

        missing_resp = client.post("/agent/tickets/1/draft-reply")
        assert missing_resp.status_code == 503
        assert "GROQ_API_KEY" in missing_resp.text
        assert "manual reply" in missing_resp.text.lower()

        # 2. Groq timeout/API failure
        class _FailingCompletions:
            def create(self, **_kwargs):
                raise GroqClientError("simulated failure")

        failing_groq = GroqService(
            api_key="gsk_dummy_test_key_0002",
            client=SimpleNamespace(
                chat=SimpleNamespace(completions=_FailingCompletions())
            ),
        )
        app.dependency_overrides[get_reply_draft_service] = lambda: ReplyDraftService(
            groq_service=failing_groq
        )
        fail_resp = client.post(
            "/agent/tickets/1/draft-reply",
            headers={"Accept": "application/json"},
        )
        assert fail_resp.status_code == 503
        assert "gsk_dummy_test_key_0002" not in fail_resp.text

        # 3. Empty/invalid AI response -> safe 503 error banner, secret scrubbed
        class _EmptyCompletions:
            def create(self, **_kwargs):
                return SimpleNamespace(
                    model="openai/gpt-oss-20b",
                    choices=[SimpleNamespace(message=SimpleNamespace(content="   "))],
                    usage=None,
                )

        empty_groq = GroqService(
            api_key="gsk_dummy_test_key_0003",
            client=SimpleNamespace(
                chat=SimpleNamespace(completions=_EmptyCompletions())
            ),
        )
        app.dependency_overrides[get_reply_draft_service] = lambda: ReplyDraftService(
            groq_service=empty_groq
        )
        empty_resp = client.post("/agent/tickets/1/draft-reply")
        assert empty_resp.status_code == 503
        assert "empty reply draft" in empty_resp.text.lower()
        assert "gsk_dummy_test_key_0003" not in empty_resp.text

        # Agent can still write and send a manual reply
        manual_resp = client.post(
            "/agent/tickets/1/reply",
            data={"content": "Please retry your card payment or try UPI."},
            follow_redirects=False,
        )
        assert manual_resp.status_code == 303
        detail = client.get("/agent/tickets/1").text
        assert "Responded in" in detail
        assert "Please retry your card payment or try UPI." in detail
    finally:
        app.dependency_overrides.pop(get_reply_draft_service, None)


def test_reports_empty_and_populated_metrics(client):
    empty_html = client.get("/agent/reports")
    assert empty_html.status_code == 200
    assert "No data available yet." in empty_html.text
    assert "No routing corrections have been recorded yet." in empty_html.text
    assert "No response-time data is available yet." in empty_html.text

    # Create 2 tickets (1 English billing, 1 Hinglish security)
    client.post(
        "/tickets",
        data={
            "customer_name": "Alice",
            "customer_email": "alice@example.com",
            "subject": "Payment failed",
            "message": "My payment failed on invoice 11.",
        },
        follow_redirects=False,
    )
    client.post(
        "/tickets",
        data={
            "customer_name": "Rahul",
            "customer_email": "rahul@example.com",
            "subject": "Account hacked",
            "message": "Mera account hack ho gaya hai, please madad karo!",
        },
        follow_redirects=False,
    )

    # Reply to ticket 1 (sets first_response_at) and correct ticket 1's category only (keeping queue)
    client.post(
        "/agent/tickets/1/reply",
        data={"content": "Checking your invoice now."},
        follow_redirects=False,
    )
    client.post(
        "/agent/tickets/1/correction",
        data={"category": "account", "urgency": "medium", "queue": "Billing"},
        follow_redirects=False,
    )

    rpt_resp = client.get("/agent/reports", headers={"Accept": "application/json"})
    assert rpt_resp.status_code == 200
    rpt = rpt_resp.json()

    assert rpt["total_tickets"] == 2
    assert rpt["by_language"]["english"] == 1
    assert rpt["by_language"]["hindi"] == 1
    assert rpt["by_urgency"]["high"] == 1
    assert rpt["responded_count"] == 1
    assert rpt["unresponded_count"] == 1
    assert rpt["avg_first_response_seconds"] is not None
    # 1 ticket reviewed, 0 queue overrides -> 100% reviewed routing accuracy (distinct from total=2)
    assert rpt["routing_accuracy"]["corrected_ticket_count"] == 1
    assert rpt["routing_accuracy"]["queue_corrected_count"] == 0
    assert rpt["routing_accuracy"]["routing_accuracy"] == 1.0

    html_rpt = client.get("/agent/reports")
    assert html_rpt.status_code == 200
    assert "Reviewed Tickets" in html_rpt.text
    assert "100.00%" in html_rpt.text
