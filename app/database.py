from collections.abc import Generator
from sqlalchemy import create_engine, event, inspect, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Shared SQLAlchemy declarative base for ORM models."""


def _build_engine():
    settings = get_settings()
    connect_args = (
        {"check_same_thread": False}
        if settings.database_url.startswith("sqlite")
        else {}
    )
    eng = create_engine(settings.database_url, connect_args=connect_args)
    if settings.database_url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    return eng


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False)

_DAY2_TICKET_COLUMNS: tuple[tuple[str, str], ...] = (
    ("category_confidence", "FLOAT"),
    ("urgency_confidence", "FLOAT"),
    ("predicted_category", "VARCHAR(32)"),
    ("predicted_urgency", "VARCHAR(16)"),
    ("predicted_queue", "VARCHAR(32)"),
)


def _ensure_ticket_day2_columns(target_engine=engine) -> None:
    """Safely add nullable Day 2 columns to an existing Day 1 tickets table."""
    inspector = inspect(target_engine)
    if "tickets" not in inspector.get_table_names():
        return
    existing = {col["name"] for col in inspector.get_columns("tickets")}
    missing = [
        (name, sql_type)
        for name, sql_type in _DAY2_TICKET_COLUMNS
        if name not in existing
    ]
    if not missing:
        return
    with target_engine.begin() as conn:
        for name, sql_type in missing:
            conn.execute(text(f"ALTER TABLE tickets ADD COLUMN {name} {sql_type}"))


def init_db() -> None:
    """Create all database tables and upgrade existing Day 1 schemas in place."""
    import app.models.routing_rule  # noqa: F401
    import app.models.ticket  # noqa: F401
    import app.models.ticket_correction  # noqa: F401

    Base.metadata.create_all(bind=engine)
    _ensure_ticket_day2_columns(engine)


def get_db() -> Generator[Session, None, None]:
    """Yield a database session per request and close it afterwards."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
