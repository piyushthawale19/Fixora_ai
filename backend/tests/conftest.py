import os
from pathlib import Path
import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

# Ensure test runs use an isolated SQLite DB unless overridden by TEST_DATABASE_URL
BACKEND_DIR = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))

os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("ALLOW_MEMORY_MONGO_FALLBACK", "true")
os.environ.setdefault("LLM_PROVIDER", "mock")
os.environ.setdefault("LANGSMITH_TRACING", "false")
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-key-at-least-32-characters-long")

from app.core.rate_limit import auth_rate_limiter  # noqa: E402
from app.db.models import Base  # noqa: E402
from app.db.mongo import mongo_store  # noqa: E402
from app.db.postgres import get_db  # noqa: E402
from app.main import app  # noqa: E402
from app.services.seed import reset_and_seed  # noqa: E402


@pytest.fixture()
def db_session():
    test_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(test_engine, "connect")
    def _fk(dbapi_conn, _rec):
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    mongo_store._mode = "memory_fallback"
    mongo_store.reset_all()

    db = TestingSessionLocal()
    reset_and_seed(db, include_mongo=True)
    try:
        yield db
    finally:
        db.close()
        test_engine.dispose()


@pytest.fixture()
def client(db_session):
    auth_rate_limiter.reset()

    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()

