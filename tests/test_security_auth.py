from app.config import Settings, get_settings
from app.models.user import User
from app.services.auth_service import hash_password
from app.services.rate_limiter import SlidingWindowRateLimiter


def test_public_routes_and_health_accessible_without_login(anon_client):
    health = anon_client.get("/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert "groq" not in str(body).lower()
    assert "password" not in str(body).lower()

    submit = anon_client.get("/submit")
    assert submit.status_code == 200

    post = anon_client.post(
        "/tickets",
        data={
            "customer_name": "Public User",
            "customer_email": "public@example.com",
            "subject": "Invoice needed",
            "message": "Please send my billing invoice.",
        },
        follow_redirects=False,
    )
    assert post.status_code == 303


def test_unauthenticated_agent_and_admin_routes_denied(anon_client):
    # HTML requests redirect to /login
    for path in ("/agent/queue", "/agent/reports", "/agent/tickets/1", "/admin/routing-rules"):
        resp = anon_client.get(path, follow_redirects=False)
        assert resp.status_code == 303
        assert resp.headers["location"].startswith("/login")

    # JSON requests return 401
    api_resp = anon_client.get("/agent/reports", headers={"Accept": "application/json"})
    assert api_resp.status_code == 401

    admin_api = anon_client.post(
        "/admin/routing-rules",
        json={"name": "X", "category": "billing", "target_queue": "Billing", "priority": 10},
    )
    assert admin_api.status_code == 401


def test_agent_role_allowed_workspace_but_denied_admin_routes(agent_client):
    assert agent_client.get("/agent/queue").status_code == 200
    assert agent_client.get("/agent/reports").status_code == 200

    # Agent denied admin UI & API routes with 403
    assert agent_client.get("/admin/routing-rules").status_code == 403
    assert (
        agent_client.post(
            "/admin/routing-rules",
            json={
                "name": "Unauthorized Rule",
                "category": "billing",
                "target_queue": "Other",
                "priority": 100,
            },
        ).status_code
        == 403
    )


def test_admin_role_allowed_admin_routes(client):
    resp = client.get("/admin/routing-rules")
    assert resp.status_code == 200
    assert "Editable Routing Rules" in resp.text


def test_invalid_login_does_not_enumerate_usernames_and_logout_invalidates_session(anon_client):
    bad_user = anon_client.post(
        "/login",
        data={"username": "no_such_user", "password": "wrong"},
    )
    bad_pass = anon_client.post(
        "/login",
        data={"username": "admin", "password": "wrong"},
    )
    assert bad_user.status_code == 401
    assert bad_pass.status_code == 401
    assert "Invalid username or password." in bad_user.text
    assert "Invalid username or password." in bad_pass.text

    # Valid login -> agent queue works
    settings = get_settings()
    ok = anon_client.post(
        "/login",
        data={
            "username": settings.demo_agent_username,
            "password": settings.demo_agent_password,
        },
        follow_redirects=False,
    )
    assert ok.status_code == 303
    assert anon_client.get("/agent/queue").status_code == 200

    # Logout removes session -> subsequent access redirects to login
    out = anon_client.post("/logout", follow_redirects=False)
    assert out.status_code == 303
    after = anon_client.get("/agent/queue", follow_redirects=False)
    assert after.status_code == 303
    assert after.headers["location"].startswith("/login")


def test_inactive_user_cannot_login(anon_client, db_session, tmp_path):
    # Create inactive user in the same DB used by anon_client via a direct override query
    from app.database import get_db

    db_gen = anon_client.app.dependency_overrides[get_db]()
    db = next(db_gen)
    try:
        db.add(
            User(
                username="disabled_agent",
                password_hash=hash_password("DisabledPass!2026"),
                role="agent",
                is_active=False,
            )
        )
        db.commit()
    finally:
        try:
            next(db_gen)
        except StopIteration:
            pass

    resp = anon_client.post(
        "/login",
        data={"username": "disabled_agent", "password": "DisabledPass!2026"},
    )
    assert resp.status_code == 403
    assert "inactive" in resp.text.lower()


def test_public_ticket_rate_limiting_and_agent_isolation(client):
    limit = get_settings().public_ticket_rate_limit
    for idx in range(limit):
        r = client.post(
            "/tickets",
            data={
                "customer_name": f"User {idx}",
                "customer_email": f"user{idx}@example.com",
                "subject": f"Ticket {idx}",
                "message": "My payment failed.",
            },
            follow_redirects=False,
        )
        assert r.status_code == 303

    # 6th submission from same IP -> HTTP 429
    blocked = client.post(
        "/tickets",
        data={
            "customer_name": "Blocked User",
            "customer_email": "blocked@example.com",
            "subject": "One too many",
            "message": "My payment failed again.",
        },
        follow_redirects=False,
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
    assert "too many ticket submissions" in blocked.text.lower()

    # Internal agent actions must NOT be blocked by public rate limiter
    note_resp = client.post(
        "/agent/tickets/1/notes",
        data={"content": "Agent still works normally during public rate limit."},
        follow_redirects=False,
    )
    assert note_resp.status_code == 303


def test_rate_limiter_fails_open_on_internal_error(monkeypatch):
    limiter = SlidingWindowRateLimiter()
    monkeypatch.setattr(limiter, "_events", None)
    allowed, retry_after = limiter.check_and_record("127.0.0.1")
    assert allowed is True
    assert retry_after == 0


def test_xss_script_payload_is_escaped_in_thread_and_notes(client):
    xss_payload = "<script>alert('xss')</script>"
    post = client.post(
        "/tickets",
        data={
            "customer_name": "XSS Tester",
            "customer_email": "xss@example.com",
            "subject": f"Test {xss_payload}",
            "message": f"Body with {xss_payload}",
        },
        follow_redirects=False,
    )
    assert post.status_code == 303

    client.post(
        "/agent/tickets/1/notes",
        data={"content": f"Note with {xss_payload}"},
        follow_redirects=False,
    )

    queue_html = client.get("/agent/queue").text
    detail_html = client.get("/agent/tickets/1").text
    assert "<script>alert('xss')</script>" not in queue_html
    assert "<script>alert('xss')</script>" not in detail_html
    assert "&lt;script&gt;alert(&#39;xss&#39;)&lt;/script&gt;" in detail_html


def test_groq_secret_never_exposed_in_health_reports_or_html(client, monkeypatch):
    dummy_secret = "gsk_dummy_secret_never_expose_999"
    monkeypatch.setenv("GROQ_API_KEY", dummy_secret)

    for path in ("/health", "/submit", "/agent/queue", "/agent/reports"):
        resp = client.get(path)
        assert dummy_secret not in resp.text

    settings = Settings(_env_file=None, groq_api_key=dummy_secret)
    assert dummy_secret not in repr(settings)
