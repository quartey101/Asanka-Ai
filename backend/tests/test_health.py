"""
Tests for /health. Run from backend/:  pytest
"""

from unittest.mock import MagicMock

from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.core.database import get_db
from app.main import app


def test_health_reports_up_when_database_answers():
    """Uses the real database: Postgres must be running for this test."""
    client = TestClient(app)
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "database": "up"}


def test_health_reports_503_when_database_fails():
    """Swap the DB session for one that raises, to simulate Postgres being down."""
    broken_session = MagicMock()
    broken_session.execute.side_effect = OperationalError(
        "SELECT 1", {}, Exception("connection refused")
    )

    def override_get_db():
        yield broken_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        client = TestClient(app)
        resp = client.get("/health")
    finally:
        app.dependency_overrides.clear()  # never leak the override into other tests

    assert resp.status_code == 503
    assert resp.json() == {"status": "degraded", "database": "down"}


def test_probes_and_request_ids():
    client = TestClient(app)
    a, b = client.get("/live"), client.get("/ready")
    assert a.json() == {"status": "alive"} and b.status_code == 200
    assert a.headers["x-request-id"] != b.headers["x-request-id"]
    assert client.post("/live", content=b"x" * 17000).status_code == 413


def test_settings():
    from app.core.config import Settings

    s = Settings(database_url="postgres://user:private@localhost/db")
    assert "private" not in repr(s)
    assert s.database_url.startswith("postgresql+psycopg2:")


def test_bootstrap(monkeypatch, tmp_path):
    import os
    import pathlib
    import tempfile

    from app.start import main

    monkeypatch.setattr(tempfile, "tempdir", str(tmp_path))
    monkeypatch.setenv("GOOGLE_ADC_JSON", '{"type":"fixture"}')
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "")
    monkeypatch.setattr(os, "execvp", lambda *a: None)
    main()
    p = pathlib.Path(os.environ["GOOGLE_APPLICATION_CREDENTIALS"])
    assert p.read_text() == '{"type":"fixture"}' and (p.stat().st_mode & 0o077) == 0
