from collections.abc import Generator
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for ORM models."""


def _normalize_database_url(url: str) -> str:
    """Use psycopg v3 driver cleanly when a plain PostgreSQL URL is supplied."""
    cleaned = url.strip()
    if cleaned.startswith("postgres://"):
        return "postgresql+psycopg://" + cleaned[len("postgres://") :]
    if cleaned.startswith("postgresql://"):
        return "postgresql+psycopg://" + cleaned[len("postgresql://") :]
    return cleaned


def _build_engine():
    settings = get_settings()
    db_url = _normalize_database_url(settings.database_url)
    is_sqlite = db_url.startswith("sqlite")
    connect_args = {"check_same_thread": False} if is_sqlite else {}
    eng = create_engine(
        db_url,
        connect_args=connect_args,
        pool_pre_ping=not is_sqlite,
    )
    if is_sqlite:
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

_EXTRA_TICKET_COLUMNS: tuple[tuple[str, str], ...] = (
    ("category_confidence", "FLOAT"),
    ("urgency_confidence", "FLOAT"),
    ("predicted_category", "VARCHAR(32)"),
    ("predicted_urgency", "VARCHAR(16)"),
    ("predicted_queue", "VARCHAR(32)"),
    ("assigned_agent", "VARCHAR(64)"),
    ("sla_due_at", "DATETIME"),
    ("first_response_at", "DATETIME"),
)


def _ensure_ticket_day2_columns(target_engine=engine) -> None:
    """Safely add nullable Day 2/3 columns to an existing tickets table."""
    inspector = inspect(target_engine)
    if "tickets" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("tickets")}
    missing = [
        (name, sql_type)
        for name, sql_type in _EXTRA_TICKET_COLUMNS
        if name not in existing
    ]
    if not missing:
        return
    is_sqlite = target_engine.dialect.name == "sqlite"
    with target_engine.begin() as conn:
        for name, sql_type in missing:
            resolved_type = (
                "TIMESTAMP WITH TIME ZONE"
                if (sql_type == "DATETIME" and not is_sqlite)
                else sql_type
            )
            conn.execute(text(f"ALTER TABLE tickets ADD COLUMN {name} {resolved_type}"))


def _backfill_sla_due_at(target_engine=engine) -> None:
    """Populate sla_due_at on legacy tickets created before Day 3."""
    from datetime import timezone
    from sqlalchemy import select
    from sqlalchemy.orm import Session
    from app.models.ticket import Ticket
    from app.services.sla import calculate_sla_due_at

    with Session(target_engine) as db:
        legacy = list(db.scalars(select(Ticket).where(Ticket.sla_due_at.is_(None))))
        if not legacy:
            return
        for ticket in legacy:
            ticket.sla_due_at = calculate_sla_due_at(
                ticket.created_at.replace(tzinfo=timezone.utc)
                if ticket.created_at.tzinfo is None
                else ticket.created_at,
                ticket.urgency,
            )
        db.commit()


def _ensure_user_columns(target_engine=engine) -> None:
    """Safely add missing columns to an existing users table."""
    inspector = inspect(target_engine)
    if "users" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("users")}
    is_sqlite = target_engine.dialect.name == "sqlite"
    default_false = "0" if is_sqlite else "FALSE"
    with target_engine.begin() as conn:
        if "display_name" not in existing:
            conn.execute(text("ALTER TABLE users ADD COLUMN display_name VARCHAR(100)"))
        if "must_change_password" not in existing:
            conn.execute(
                text(
                    f"ALTER TABLE users ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT {default_false}"
                )
            )


def init_db() -> None:
    """Create all database tables and upgrade existing schemas in place."""
    import app.models.message  # noqa: F401
    import app.models.routing_rule  # noqa: F401
    import app.models.ticket  # noqa: F401
    import app.models.ticket_activity  # noqa: F401
    import app.models.ticket_correction  # noqa: F401
    import app.models.user  # noqa: F401
    import app.models.user_session  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_ticket_day2_columns(engine)
    _ensure_user_columns(engine)
    _backfill_sla_due_at(engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
