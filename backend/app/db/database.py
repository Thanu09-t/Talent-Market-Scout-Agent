"""SQLAlchemy engine, session factory, and SQLite initialization."""

from collections.abc import Generator
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.exc import IntegrityError, ProgrammingError
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings


class Base(DeclarativeBase):
    """Declarative base for ORM models."""


def _make_engine(database_url: str | None = None):
    url = database_url or get_settings().database_url
    if url.startswith("sqlite"):
        eng = create_engine(
            url,
            connect_args={"check_same_thread": False, "timeout": 30},
            future=True,
        )

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

        return eng

    # Serverless PostgreSQL (e.g. Supabase / Neon behind PgBouncer transaction pooler)
    connect_args: dict[str, Any] = {}
    if "+psycopg" in url:
        connect_args["prepare_threshold"] = None

    return create_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        pool_recycle=300,
        pool_size=3,
        max_overflow=2,
        future=True,
    )


engine = _make_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def _widen_postgres_text_columns(target_engine) -> None:
    """Safely upgrade existing bounded VARCHAR columns to unbounded TEXT on PostgreSQL."""
    if target_engine.dialect.name != "postgresql":
        return
    alters = (
        "ALTER TABLE research_sessions ALTER COLUMN role TYPE TEXT, "
        "ALTER COLUMN location TYPE TEXT, "
        "ALTER COLUMN experience_level TYPE TEXT, "
        "ALTER COLUMN employment_type TYPE TEXT, "
        "ALTER COLUMN status_message TYPE TEXT, "
        "ALTER COLUMN llm_mode TYPE TEXT",
        "ALTER TABLE job_postings ALTER COLUMN job_title TYPE TEXT, "
        "ALTER COLUMN company_name TYPE TEXT, "
        "ALTER COLUMN location TYPE TEXT, "
        "ALTER COLUMN employment_type TYPE TEXT, "
        "ALTER COLUMN experience_requirement TYPE TEXT, "
        "ALTER COLUMN salary_range TYPE TEXT, "
        "ALTER COLUMN application_url TYPE TEXT, "
        "ALTER COLUMN source_platform TYPE TEXT, "
        "ALTER COLUMN posting_date TYPE TEXT, "
        "ALTER COLUMN retrieval_date TYPE TEXT, "
        "ALTER COLUMN collection_status TYPE TEXT",
        "ALTER TABLE market_reports ALTER COLUMN title TYPE TEXT",
        "ALTER TABLE execution_events ALTER COLUMN step_label TYPE TEXT, "
        "ALTER COLUMN message TYPE TEXT, "
        "ALTER COLUMN started_at TYPE TEXT, "
        "ALTER COLUMN completed_at TYPE TEXT",
    )
    for stmt in alters:
        try:
            with target_engine.begin() as conn:
                conn.execute(text(stmt))
        except Exception:
            pass


def init_db(target_engine=None) -> None:
    """Create all database tables if they do not exist."""
    import app.db.models  # noqa: F401

    eng = target_engine or engine
    try:
        Base.metadata.create_all(bind=eng, checkfirst=True)
    except (ProgrammingError, IntegrityError) as exc:
        if "already exists" not in str(exc).lower() and "duplicate" not in str(exc).lower():
            raise
    _widen_postgres_text_columns(eng)


def get_db() -> Generator[Session, None, None]:
    """FastAPI dependency yielding a scoped database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
