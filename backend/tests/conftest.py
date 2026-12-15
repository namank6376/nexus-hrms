import os
import tempfile
from typing import Dict

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

# Ensure test environment settings before importing app modules
os.environ["ENV"] = "development"
os.environ["ENABLE_DEMO_MODE"] = "true"
os.environ["RATE_LIMIT_AUTH_PER_MINUTE"] = "500"
os.environ["RATE_LIMIT_API_PER_MINUTE"] = "2000"

from app.core.cache import cache_backend, rate_limiter
from app.db.base import Base
from app.db.seed import DEMO_PASSWORD, seed_development_data
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def db_session():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_url = f"sqlite+pysqlite:///{db_path}"
    engine = create_engine(test_url, connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(engine, "connect")
    def _fk_on(conn, _rec):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    session = TestingSessionLocal()
    seed_development_data(session)

    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        if os.path.exists(db_path):
            os.remove(db_path)


@pytest.fixture()
def client(db_session: Session):
    rate_limiter.reset()
    with cache_backend._lock:
        cache_backend._memory.clear()

    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def login_as(
    client: TestClient,
    identifier: str,
    password: str = DEMO_PASSWORD,
    headers: Dict[str, str] | None = None,
) -> Dict:
    resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": identifier, "password": password},
        headers=headers or {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) Chrome/130.0"},
    )
    assert resp.status_code == 200, resp.text
    return resp.json()


def auth_headers(token: str, org_id: str | None = None) -> Dict[str, str]:
    hdrs = {"Authorization": f"Bearer {token}"}
    if org_id:
        hdrs["X-Organization-ID"] = org_id
    return hdrs
