from types import SimpleNamespace
from unittest.mock import Mock

import pytest
from app.db import engine, session
from app.main import app
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError, TimeoutError
from sqlalchemy.orm import Session


@pytest.mark.parametrize("driver", ["postgres", "postgresql", "postgresql+psycopg"])
def test_database_url_preserves_credentials_and_tls(monkeypatch, driver):
    url = f"{driver}://loan:local%40password@localhost/loan?sslmode=verify-full"
    monkeypatch.setattr("app.db.settings", lambda: SimpleNamespace(database_url=url))
    engine.cache_clear()
    try:
        db_engine = engine()
        assert db_engine.url.drivername == "postgresql+psycopg"
        assert db_engine.url.password == "local@password"
        assert db_engine.url.query["sslmode"] == "verify-full"
        db_engine.dispose()
    finally:
        engine.cache_clear()


@pytest.mark.parametrize(
    "error", [OperationalError(None, None, RuntimeError("internal database detail")), TimeoutError()]
)
def test_health_returns_service_unavailable_when_database_is_unreachable(monkeypatch, error):
    db = Mock(spec=Session)
    db.execute.side_effect = error
    monkeypatch.setitem(app.dependency_overrides, session, lambda: db)
    response = TestClient(app).get("/health")
    assert response.status_code == 503
    assert response.json() == {"detail": "Database temporarily unavailable"}
