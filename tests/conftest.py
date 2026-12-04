from collections.abc import Generator
from pathlib import Path
from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import get_settings
from app.database import Base, get_db
from app.main import create_app
from app.services.auth_service import ensure_sample_users
from app.services.rate_limiter import public_ticket_rate_limiter


def _create_isolated_client(tmp_path: Path, db_name: str):
    db_file = tmp_path / db_name
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    with TestingSessionLocal() as db:
        ensure_sample_users(db)

    app = create_app()

    def _override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = _override_get_db
    return app, engine, TestingSessionLocal


@pytest.fixture
def db_session(tmp_path: Path) -> Generator[Session, None, None]:
    """Provide an isolated SQLite session for each test."""
    db_file = tmp_path / "test_helpdesk.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


@pytest.fixture
def anon_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide an unauthenticated TestClient wired to an isolated temporary SQLite DB."""
    public_ticket_rate_limiter.reset()
    app, engine, _ = _create_isolated_client(tmp_path, "test_anon.db")

    with TestClient(app) as test_client:
        yield test_client

    public_ticket_rate_limiter.reset()
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def agent_client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide a TestClient logged in as the sample Agent user."""
    public_ticket_rate_limiter.reset()
    app, engine, _ = _create_isolated_client(tmp_path, "test_agent.db")
    settings = get_settings()

    with TestClient(app) as test_client:
        login_resp = test_client.post(
            "/login",
            data={
                "username": settings.demo_agent_username,
                "password": settings.demo_agent_password,
            },
            follow_redirects=False,
        )
        assert login_resp.status_code == 303
        yield test_client

    public_ticket_rate_limiter.reset()
    app.dependency_overrides.clear()
    engine.dispose()


@pytest.fixture
def client(tmp_path: Path) -> Generator[TestClient, None, None]:
    """Provide an authenticated Admin TestClient wired to an isolated temporary SQLite DB."""
    public_ticket_rate_limiter.reset()
    app, engine, _ = _create_isolated_client(tmp_path, "test_web.db")
    settings = get_settings()

    with TestClient(app) as test_client:
        login_resp = test_client.post(
            "/login",
            data={
                "username": settings.demo_admin_username,
                "password": settings.demo_admin_password,
            },
            follow_redirects=False,
        )
        assert login_resp.status_code == 303
        yield test_client

    public_ticket_rate_limiter.reset()
    app.dependency_overrides.clear()
    engine.dispose()
