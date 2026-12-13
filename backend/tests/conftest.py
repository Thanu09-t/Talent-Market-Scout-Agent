"""Pytest fixtures for Talent Market Scout backend tests."""

from pathlib import Path
import sys

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Ensure backend/ is importable
BACKEND_DIR = Path(__file__).resolve().parent.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.config import get_settings
from app.db.database import Base
import app.db.models  # noqa: F401


@pytest.fixture(autouse=True)
def _isolate_unit_test_llm(monkeypatch):
    """Keep automated unit/integration tests deterministic regardless of local .env keys."""
    monkeypatch.setenv("LLM_PROVIDER", "deterministic")
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


@pytest.fixture()
def temp_db_session_factory(tmp_path: Path):
    """Provide an isolated SQLite database engine and SessionLocal factory per test."""
    db_file = tmp_path / "test_scout.db"
    url = f"sqlite:///{db_file.as_posix()}"
    engine = create_engine(url, connect_args={"check_same_thread": False}, future=True)
    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    try:
        yield engine, TestingSessionLocal
    finally:
        engine.dispose()
