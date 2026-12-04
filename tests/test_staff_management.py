from types import SimpleNamespace
from fastapi.testclient import TestClient
from sqlalchemy import select

from app.config import get_settings
from app.database import get_db
from app.models.ticket import Ticket
from app.models.user import User
from app.routers.agent import get_reply_draft_service
from app.services.groq_client import GroqService
from app.services.reply_draft_service import ReplyDraftService


def _extract_db(client: TestClient):
    db_gen = client.app.dependency_overrides[get_db]()
    return next(db_gen), db_gen


def _close_db(db_gen):
    try:
        next(db_gen)
    except StopIteration:
        pass


def _make_fake_draft_service() -> ReplyDraftService:
    class _FakeCompletions:
        def create(self, **kwargs):
            return SimpleNamespace(
                model="openai/gpt-oss-20b",
                choices=[
                    SimpleNamespace(
                        message=SimpleNamespace(
                            content="Hello! We reviewed your billing request and issued an update."
                        )
                    )
                ],
                usage=SimpleNamespace(prompt_tokens=30, completion_tokens=15),
            )

    fake_groq = GroqService(
        api_key="gsk_dummy_test_key_0001",
        model="openai/gpt-oss-20b",
        client=SimpleNamespace(chat=SimpleNamespace(completions=_FakeCompletions())),
    )
    return ReplyDraftService(groq_service=fake_groq)


def test_no_public_staff_signup_endpoints(anon_client):
    for method, path in (
        ("get", "/signup"),
        ("post", "/signup"),
        ("get", "/create-admin"),
        ("post", "/create-admin"),
    ):
        resp = getattr(anon_client, method)(path)
        assert resp.status_code == 404


def test_login_page_content_and_role_navigation(anon_client, agent_client, client):
    # Public customer navigation
    submit_page = anon_client.get("/submit")
    assert submit_page.status_code == 200
    assert "Submit Ticket" in submit_page.text
    assert "Staff Login" in submit_page.text
    assert "Staff Management" not in submit_page.text
    assert "Routing Rules" not in submit_page.text
    assert "/agent/queue" not in submit_page.text

    login_page = anon_client.get("/login")
    assert login_page.status_code == 200
    assert "Staff Login" in login_page.text
    assert "Sign in to access the agent workspace, reports, or administration pages." in login_page.text
    assert "Need support as a customer?" not in login_page.text
    assert "Public staff signup is disabled" not in login_page.text

    # Agent navigation
    agent_page = agent_client.get("/agent/queue")
    assert agent_page.status_code == 200
    assert ">Queues</a>" in agent_page.text
    assert ">Reports</a>" in agent_page.text
    assert "Logout" in agent_page.text
    assert "Staff Management" not in agent_page.text
    assert "Routing Rules" not in agent_page.text

    # Admin navigation
    admin_page = client.get("/admin/staff")
    assert admin_page.status_code == 200
    assert ">Queues</a>" in admin_page.text
    assert ">Reports</a>" in admin_page.text
    assert ">Routing Rules</a>" in admin_page.text
    assert ">Staff Management</a>" in admin_page.text
    assert "Logout" in admin_page.text


def test_unauthenticated_and_agent_denied_staff_management(anon_client, agent_client):
    # Unauthenticated HTML redirects to /login
    get_anon = anon_client.get("/admin/staff", follow_redirects=False)
    assert get_anon.status_code == 303
    assert get_anon.headers["location"].startswith("/login")

    # Unauthenticated JSON receives 401
    api_anon = anon_client.get("/admin/staff", headers={"Accept": "application/json"})
    assert api_anon.status_code == 401
    post_anon = anon_client.post(
        "/admin/staff",
        json={"username": "x.agent", "display_name": "X Agent", "password": "TempPass2026"},
    )
    assert post_anon.status_code == 401

    # Authenticated Agent receives 403 on all Staff Management actions
    assert agent_client.get("/admin/staff").status_code == 403
    assert (
        agent_client.post(
            "/admin/staff",
            data={"username": "x.agent", "display_name": "X Agent", "password": "TempPass2026"},
        ).status_code
        == 403
    )
    assert (
        agent_client.post(
            "/admin/staff",
            json={"username": "x.agent", "display_name": "X Agent", "password": "TempPass2026"},
        ).status_code
        == 403
    )
    assert agent_client.post("/admin/staff/2/toggle").status_code == 403
    assert (
        agent_client.post(
            "/admin/staff/2/reset-password",
            data={"password": "NewPass2026"},
        ).status_code
        == 403
    )


def test_admin_create_agent_validation_role_enforcement_and_secret_safety(client):
    # Invalid inputs rejected with 422
    bad_pw = client.post(
        "/admin/staff",
        data={"username": "valid.agent", "display_name": "Valid Agent", "password": "weak"},
    )
    assert bad_pw.status_code == 422

    bad_name = client.post(
        "/admin/staff",
        data={"username": "valid.agent", "display_name": " ", "password": "StrongPass2026"},
    )
    assert bad_name.status_code == 422

    bad_user = client.post(
        "/admin/staff",
        data={"username": "x", "display_name": "Valid Agent", "password": "StrongPass2026"},
    )
    assert bad_user.status_code == 422

    # Duplicate username (case-insensitive) rejected
    dup_user = client.post(
        "/admin/staff",
        data={"username": "ADMIN", "display_name": "Fake Admin", "password": "StrongPass2026"},
    )
    assert dup_user.status_code == 422
    assert "already exists" in dup_user.text

    # Parameter tampering attempting role='admin' is rejected with 403
    escalate = client.post(
        "/admin/staff",
        json={
            "username": "rogue.admin",
            "display_name": "Rogue Admin",
            "password": "StrongPass2026",
            "role": "admin",
        },
    )
    assert escalate.status_code == 403

    # Valid Agent creation via JSON API
    temp_pw = "AgentSecret2026!"
    created_resp = client.post(
        "/admin/staff",
        json={
            "username": "neha.das",
            "display_name": "Neha Das",
            "password": temp_pw,
        },
    )
    assert created_resp.status_code == 201
    created_json = created_resp.json()
    assert created_json["username"] == "neha.das"
    assert created_json["display_name"] == "Neha Das"
    assert created_json["role"] == "agent"
    assert created_json["is_active"] is True
    assert "password_hash" not in created_json
    assert temp_pw not in created_resp.text

    # Verify DB stores hash only, and /admin/staff HTML/JSON never leak hashes or plaintext passwords
    db, db_gen = _extract_db(client)
    try:
        neha = db.scalar(select(User).where(User.username == "neha.das"))
        assert neha is not None
        assert neha.password_hash.startswith("pbkdf2_sha256$")
        assert neha.password_hash != temp_pw
        stored_hash = neha.password_hash
    finally:
        _close_db(db_gen)

    html_list = client.get("/admin/staff")
    assert html_list.status_code == 200
    assert "neha.das" in html_list.text
    assert "Neha Das" in html_list.text
    assert stored_hash not in html_list.text
    assert temp_pw not in html_list.text

    api_list = client.get("/admin/staff", headers={"Accept": "application/json"})
    assert api_list.status_code == 200
    for row in api_list.json():
        assert "password_hash" not in row
        assert "password" not in row


def test_admin_toggle_and_reset_agent_password_and_protect_admin(client):
    # Create an agent
    resp = client.post(
        "/admin/staff",
        json={
            "username": "arjun.roy",
            "display_name": "Arjun Roy",
            "password": "FirstTemp2026",
        },
    )
    assert resp.status_code == 201
    agent_id = resp.json()["id"]

    # Admin account cannot be disabled or password-reset here
    db, db_gen = _extract_db(client)
    try:
        admin_user = db.scalar(select(User).where(User.username == "admin"))
        assert admin_user is not None
        admin_id = admin_user.id
    finally:
        _close_db(db_gen)

    assert client.post(f"/admin/staff/{admin_id}/toggle").status_code == 403
    assert (
        client.post(
            f"/admin/staff/{admin_id}/reset-password",
            data={"password": "AnotherPass2026"},
        ).status_code
        == 403
    )

    # Log in as the new agent in a separate client sharing the same app/DB
    with TestClient(client.app) as second_client:
        login_ok = second_client.post(
            "/login",
            data={"username": "arjun.roy", "password": "FirstTemp2026"},
            follow_redirects=False,
        )
        assert login_ok.status_code == 303
        assert second_client.get("/agent/queue").status_code == 200

        # Admin disables Arjun -> active session is immediately revoked
        toggled = client.post(f"/admin/staff/{agent_id}/toggle", follow_redirects=False)
        assert toggled.status_code == 303
        kicked = second_client.get("/agent/queue", follow_redirects=False)
        assert kicked.status_code == 303
        assert kicked.headers["location"].startswith("/login")

        # Disabled agent cannot log in
        denied_login = second_client.post(
            "/login",
            data={"username": "arjun.roy", "password": "FirstTemp2026"},
        )
        assert denied_login.status_code == 403
        assert "inactive" in denied_login.text.lower()

        # Re-enable Arjun -> can log in again
        re_enabled = client.post(f"/admin/staff/{agent_id}/toggle", follow_redirects=False)
        assert re_enabled.status_code == 303
        login_again = second_client.post(
            "/login",
            data={"username": "arjun.roy", "password": "FirstTemp2026"},
            follow_redirects=False,
        )
        assert login_again.status_code == 303
        assert second_client.get("/agent/queue").status_code == 200

        # Reset Arjun's password -> invalidates current session & requires new password
        reset_resp = client.post(
            f"/admin/staff/{agent_id}/reset-password",
            data={"password": "SecondTemp2026"},
            follow_redirects=False,
        )
        assert reset_resp.status_code == 303
        assert second_client.get("/agent/queue", follow_redirects=False).status_code == 303

        old_pw_login = second_client.post(
            "/login",
            data={"username": "arjun.roy", "password": "FirstTemp2026"},
        )
        assert old_pw_login.status_code == 401

        new_pw_login = second_client.post(
            "/login",
            data={"username": "arjun.roy", "password": "SecondTemp2026"},
            follow_redirects=False,
        )
        assert new_pw_login.status_code == 303
        assert second_client.get("/agent/queue").status_code == 200


def test_complete_end_to_end_customer_admin_new_agent_flow(anon_client):
    settings = get_settings()
    anon_client.app.dependency_overrides[get_reply_draft_service] = _make_fake_draft_service

    # 1. Customer submits a ticket without logging in
    assert anon_client.get("/submit").status_code == 200
    create_resp = anon_client.post(
        "/tickets",
        data={
            "customer_name": "Meera Sen",
            "customer_email": "meera@example.com",
            "subject": "Double billing charge on invoice",
            "message": "My card was charged twice for this billing invoice, please refund.",
        },
        follow_redirects=False,
    )
    assert create_resp.status_code == 303
    conf_location = create_resp.headers["location"]
    assert conf_location.startswith("/tickets/confirmation/TKT-")
    assert anon_client.get(conf_location).status_code == 200
    ticket_number = conf_location.rsplit("/", 1)[-1]

    db, db_gen = _extract_db(anon_client)
    try:
        ticket = db.scalar(select(Ticket).where(Ticket.ticket_number == ticket_number))
        assert ticket is not None
        ticket_id = ticket.id
    finally:
        _close_db(db_gen)

    # 2. Admin logs in, opens /admin/staff, creates a new Agent, logs out
    assert anon_client.post(
        "/login",
        data={
            "username": settings.demo_admin_username,
            "password": settings.demo_admin_password,
        },
        follow_redirects=False,
    ).status_code == 303

    assert anon_client.get("/admin/staff").status_code == 200
    assert anon_client.post(
        "/admin/staff",
        data={
            "username": "riya.sen",
            "display_name": "Riya Sen",
            "password": "AgentPass2026!",
        },
        follow_redirects=False,
    ).status_code == 303
    assert anon_client.post("/logout", follow_redirects=False).status_code == 303

    # 3. New Agent logs in, works ticket cleanly, and is denied /admin/* routes
    assert anon_client.post(
        "/login",
        data={"username": "riya.sen", "password": "AgentPass2026!"},
        follow_redirects=False,
    ).status_code == 303

    assert anon_client.get("/agent/queue").status_code == 200
    detail = anon_client.get(f"/agent/tickets/{ticket_id}")
    assert detail.status_code == 200
    assert "riya.sen" in detail.text

    assert anon_client.post(
        f"/agent/tickets/{ticket_id}/notes",
        data={"content": "Verified duplicate charge with billing team."},
        follow_redirects=False,
    ).status_code == 303

    assert anon_client.post(
        f"/agent/tickets/{ticket_id}/draft-reply",
        follow_redirects=False,
    ).status_code == 303

    assert anon_client.post(
        f"/agent/tickets/{ticket_id}/reply",
        data={"content": "Refund initiated for the duplicate billing invoice."},
        follow_redirects=False,
    ).status_code == 303

    assert anon_client.post(
        f"/agent/tickets/{ticket_id}/correction",
        data={
            "category": "billing",
            "urgency": "high",
            "queue": "Billing",
            "reason": "Escalated urgent duplicate charge",
        },
        follow_redirects=False,
    ).status_code == 303

    assert anon_client.get("/admin/staff").status_code == 403
    assert anon_client.post(
        "/admin/staff",
        data={"username": "blocked.agent", "display_name": "Blocked", "password": "AgentPass2026!"},
    ).status_code == 403
    assert anon_client.get("/admin/routing-rules").status_code == 403
    assert anon_client.post("/logout", follow_redirects=False).status_code == 303

    # 4. Admin logs back in and verifies all admin + reporting pages
    assert anon_client.post(
        "/login",
        data={
            "username": settings.demo_admin_username,
            "password": settings.demo_admin_password,
        },
        follow_redirects=False,
    ).status_code == 303
    assert anon_client.get("/admin/staff").status_code == 200
    assert anon_client.get("/admin/routing-rules").status_code == 200
    assert anon_client.get("/agent/reports").status_code == 200


def test_change_password_validation_and_rotation_for_agent_and_admin(
    anon_client, agent_client, client
):
    settings = get_settings()

    # Unauthenticated access denied
    assert anon_client.get("/account/password", follow_redirects=False).status_code == 303
    assert (
        anon_client.post(
            "/account/password",
            json={
                "current_password": "x",
                "new_password": "NewPassword2026",
                "confirm_password": "NewPassword2026",
            },
        ).status_code
        == 401
    )

    # Agent sees Change Password page and link
    page = agent_client.get("/account/password")
    assert page.status_code == 200
    assert "Change Password" in page.text

    # Incorrect current password
    wrong_cur = agent_client.post(
        "/account/password",
        data={
            "current_password": "WrongCurrentPassword1",
            "new_password": "NewAgentPass2026!",
            "confirm_password": "NewAgentPass2026!",
        },
    )
    assert wrong_cur.status_code == 422
    assert "Current password is incorrect." in wrong_cur.text

    # Mismatched confirmation
    mismatch = agent_client.post(
        "/account/password",
        data={
            "current_password": settings.demo_agent_password,
            "new_password": "NewAgentPass2026!",
            "confirm_password": "DifferentPass2026!",
        },
    )
    assert mismatch.status_code == 422
    assert "do not match" in mismatch.text.lower()

    # Empty / weak new password rejected
    empty_pw = agent_client.post(
        "/account/password",
        data={
            "current_password": settings.demo_agent_password,
            "new_password": "",
            "confirm_password": "",
        },
    )
    assert empty_pw.status_code == 422

    weak_pw = agent_client.post(
        "/account/password",
        data={
            "current_password": settings.demo_agent_password,
            "new_password": "weak",
            "confirm_password": "weak",
        },
    )
    assert weak_pw.status_code == 422

    # Valid password change for Agent
    new_agent_pw = "UpdatedAgent2026!"
    ok_resp = agent_client.post(
        "/account/password",
        data={
            "current_password": settings.demo_agent_password,
            "new_password": new_agent_pw,
            "confirm_password": new_agent_pw,
        },
        follow_redirects=False,
    )
    assert ok_resp.status_code == 303
    assert ok_resp.headers["location"] == "/account/password?updated=1"
    updated_page = agent_client.get("/account/password?updated=1")
    assert updated_page.status_code == 200
    assert "Your password has been updated" in updated_page.text
    assert new_agent_pw not in updated_page.text
    assert settings.demo_agent_password not in updated_page.text

    # Old password stops working; new password works
    with TestClient(agent_client.app) as fresh_agent_client:
        assert (
            fresh_agent_client.post(
                "/login",
                data={
                    "username": settings.demo_agent_username,
                    "password": settings.demo_agent_password,
                },
            ).status_code
            == 401
        )
        new_login = fresh_agent_client.post(
            "/login",
            data={
                "username": settings.demo_agent_username,
                "password": new_agent_pw,
            },
            follow_redirects=False,
        )
        assert new_login.status_code == 303
        assert new_login.headers["location"] == "/agent/queue"
        assert fresh_agent_client.get("/agent/queue").status_code == 200

    # Admin can also change own password cleanly
    new_admin_pw = "UpdatedAdmin2026!"
    admin_change = client.post(
        "/account/password",
        data={
            "current_password": settings.demo_admin_password,
            "new_password": new_admin_pw,
            "confirm_password": new_admin_pw,
        },
        follow_redirects=False,
    )
    assert admin_change.status_code == 303
    with TestClient(client.app) as fresh_admin_client:
        assert (
            fresh_admin_client.post(
                "/login",
                data={
                    "username": settings.demo_admin_username,
                    "password": settings.demo_admin_password,
                },
            ).status_code
            == 401
        )
        assert (
            fresh_admin_client.post(
                "/login",
                data={
                    "username": settings.demo_admin_username,
                    "password": new_admin_pw,
                },
                follow_redirects=False,
            ).status_code
            == 303
        )
        assert fresh_admin_client.get("/admin/staff").status_code == 200


def test_temporary_password_prompt_cleared_after_self_change(client):
    temp_pw = "TempInit2026!"
    created = client.post(
        "/admin/staff",
        json={
            "username": "temp.agent",
            "display_name": "Temp Agent",
            "password": temp_pw,
        },
    )
    assert created.status_code == 201
    assert created.json()["must_change_password"] is True

    staff_html = client.get("/admin/staff").text
    assert "Temp password" in staff_html
    assert temp_pw not in staff_html

    with TestClient(client.app) as temp_client:
        login_resp = temp_client.post(
            "/login",
            data={"username": "temp.agent", "password": temp_pw},
            follow_redirects=False,
        )
        assert login_resp.status_code == 303
        assert login_resp.headers["location"] == "/account/password?prompt=temporary"

        prompt_page = temp_client.get("/account/password?prompt=temporary")
        assert prompt_page.status_code == 200
        assert "temporary password" in prompt_page.text.lower()

        personal_pw = "PersonalAgent2026!"
        changed = temp_client.post(
            "/account/password",
            data={
                "current_password": temp_pw,
                "new_password": personal_pw,
                "confirm_password": personal_pw,
            },
            follow_redirects=False,
        )
        assert changed.status_code == 303
        temp_client.post("/logout", follow_redirects=False)

        # Old temp password no longer accepted; personal password goes straight to workspace
        assert (
            temp_client.post(
                "/login",
                data={"username": "temp.agent", "password": temp_pw},
            ).status_code
            == 401
        )
        normal_login = temp_client.post(
            "/login",
            data={"username": "temp.agent", "password": personal_pw},
            follow_redirects=False,
        )
        assert normal_login.status_code == 303
        assert normal_login.headers["location"] == "/agent/queue"


def test_clean_seed_and_installer_scripts_demo_accounts(tmp_path):
    from pathlib import Path
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import Base
    from app.services.auth_service import authenticate_user, ensure_sample_users

    db_file = tmp_path / "clean_install.db"
    eng = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=eng)
    LocalSession = sessionmaker(bind=eng, autoflush=False, autocommit=False)
    try:
        with LocalSession() as db:
            created = ensure_sample_users(db)
            assert created == 2
            settings = get_settings()
            admin = authenticate_user(
                db, settings.demo_admin_username, settings.demo_admin_password
            )
            agent = authenticate_user(
                db, settings.demo_agent_username, settings.demo_agent_password
            )
            assert admin is not None and admin.role == "admin" and not admin.must_change_password
            assert agent is not None and agent.role == "agent" and not agent.must_change_password
            assert admin.password_hash.startswith("pbkdf2_sha256$")
            assert agent.password_hash.startswith("pbkdf2_sha256$")
    finally:
        eng.dispose()

    root = Path(__file__).resolve().parent.parent
    install_ps1 = (root / "scripts" / "install.ps1").read_text(encoding="utf-8")
    start_ps1 = (root / "scripts" / "start.ps1").read_text(encoding="utf-8")
    assert "DEVELOPMENT/DEMO" in install_ps1
    assert "AdminDemo!2026" in install_ps1
    assert "AgentDemo!2026" in install_ps1
    assert "AdminDemo!2026" not in start_ps1
    assert "AgentDemo!2026" not in start_ps1
