import json
import logging
import re
from secrets import token_urlsafe

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.db.session import get_db
from app.main import create_app
from app.health.router import EXPECTED_SCHEMA_REVISION


def production_settings(**updates):
    values = dict(app_env="production", debug=False, jwt_secret_key=token_urlsafe(48),
                  otp_secret_key=token_urlsafe(48), database_url="postgresql+psycopg://coffee_app:strong-qa-password-only@db.example.internal/coffee_store",
                  sms_provider="disabled", payment_provider="disabled", auth_rate_limit_enabled=True,
                  allowed_hosts=["coffee.example.com"], cors_origins=["https://ui.example.com"])
    values.update(updates)
    return Settings(_env_file=None, **values)


@pytest.mark.parametrize("updates", [
    {"debug": True}, {"jwt_secret_key": "replace-with-placeholder-key-123456789"},
    {"otp_secret_key": None}, {"sms_provider": "console"}, {"payment_provider": "mock"},
    {"auth_rate_limit_enabled": False}, {"allowed_hosts": ["*"]},
    {"cors_origins": ["http://ui.example.com"]}, {"database_url": "sqlite://"},
    {"database_url": "postgresql+psycopg://postgres:strong-qa-password-only@db/coffee_store"},
])
def test_unsafe_production_rejected(updates):
    config = production_settings(**updates)
    with pytest.raises(RuntimeError, match="Unsafe production configuration") as exc:
        config.validate_deployment()
    assert config.database_url not in str(exc.value)
    if config.jwt_secret_key:
        assert config.jwt_secret_key not in str(exc.value)


def test_secrets_must_be_independent():
    secret = token_urlsafe(48)
    with pytest.raises(RuntimeError, match="secrets must differ"):
        production_settings(jwt_secret_key=secret, otp_secret_key=secret).validate_deployment()


def test_invalid_jwt_algorithm_and_pool_bounds():
    with pytest.raises(ValidationError):
        Settings(jwt_algorithm="none")
    with pytest.raises(ValidationError):
        Settings(db_pool_size=0)


def test_production_docs_hosts_and_security_headers():
    app = create_app(production_settings())
    with TestClient(app, base_url="https://coffee.example.com") as client:
        for path in ("/docs", "/redoc", "/openapi.json"):
            assert client.get(path).status_code == 404
        response = client.get("/health/live")
        assert response.status_code == 200
        assert response.headers["X-Content-Type-Options"] == "nosniff"
        assert response.headers["X-Frame-Options"] == "DENY"
        assert response.headers["Cache-Control"] == "no-store"
        assert response.headers["Referrer-Policy"] == "no-referrer"
        assert response.headers["Strict-Transport-Security"] == "max-age=31536000"
        assert re.fullmatch(r"[a-f0-9]{32}", response.headers["X-Request-ID"])
        assert client.get("/health/live", headers={"Host": "evil.example.com"}).status_code == 400


def test_cors_is_allowlist_only():
    with TestClient(create_app(production_settings()), base_url="https://coffee.example.com") as client:
        headers = {"Access-Control-Request-Method": "GET", "Access-Control-Request-Headers": "Authorization"}
        allowed = client.options("/health/live", headers={**headers, "Origin": "https://ui.example.com"})
        assert allowed.status_code == 200
        assert allowed.headers["Access-Control-Allow-Origin"] == "https://ui.example.com"
        denied = client.options("/health/live", headers={**headers, "Origin": "https://evil.example.com"})
        assert denied.status_code == 400
        assert "Access-Control-Allow-Origin" not in denied.headers


def test_validation_does_not_echo_secrets(client):
    secret = "private-otp-12345"
    response = client.post("/api/v1/auth/phone/otp/verify", json={"phone": "09123456789", "code": secret})
    assert response.status_code == 422
    assert secret not in response.text
    assert all("input" not in item and "ctx" not in item for item in response.json()["detail"])
    response = client.post("/api/v1/auth/register", json={"full_name": "Test", "email": "safe@example.com", "password": "my-secret"})
    assert response.status_code == 422
    assert "my-secret" not in response.text


def test_request_error_and_log_do_not_leak_details(caplog):
    app = create_app(production_settings())

    @app.get("/demo/{identifier}")
    def boom(identifier: str):
        raise RuntimeError("private error details")

    with caplog.at_level(logging.INFO, logger="coffee_store.http"):
        with TestClient(app, base_url="https://coffee.example.com") as client:
            response = client.get("/demo/private-path?secret=private-query", headers={"X-Request-ID": "untrusted"})
    assert response.status_code == 500
    assert response.json()["detail"] == "Internal server error"
    assert response.json()["request_id"] == response.headers["X-Request-ID"] != "untrusted"
    record = next(r for r in caplog.records if r.name == "coffee_store.http" and getattr(r, "route", None) == "/demo/{identifier}")
    data = json.loads(JsonFormatter().format(record))
    assert data["status_code"] == 500 and data["error_type"] == "RuntimeError"
    assert data["request_id"] == response.headers["X-Request-ID"]
    assert all(value not in str(data) + response.text for value in ("private error details", "private-path", "private-query"))


def test_readiness_checks_schema_revision(db_session):
    app = create_app(production_settings())
    app.dependency_overrides[get_db] = lambda: db_session
    with TestClient(app, base_url="https://coffee.example.com") as client:
        assert client.get("/health/ready").status_code == 503
        db_session.rollback()
        db_session.execute(text("CREATE TABLE alembic_version (version_num VARCHAR(32))"))
        db_session.execute(text("INSERT INTO alembic_version VALUES ('old')"))
        db_session.commit()
        assert client.get("/health/ready").status_code == 503
        db_session.execute(text("UPDATE alembic_version SET version_num=:revision"), {"revision": EXPECTED_SCHEMA_REVISION})
        db_session.commit()
        assert client.get("/health/ready").status_code == 200
        db_session.execute(text("DROP TABLE alembic_version"))
        db_session.commit()


def test_database_outage_does_not_break_liveness():
    app = create_app(production_settings())
    class Unavailable:
        def execute(self, *_):
            raise OperationalError("SELECT", {}, RuntimeError("private db detail"))
    app.dependency_overrides[get_db] = lambda: Unavailable()
    with TestClient(app, base_url="https://coffee.example.com") as client:
        assert client.get("/health/live").status_code == 200
        response = client.get("/health/ready")
        assert response.status_code == 503
        assert "private db detail" not in response.text


def test_pool_options_for_postgresql(monkeypatch):
    from app.db import session
    captured = {}
    def fake_engine(url, **kwargs):
        captured.update(kwargs)
        return object()
    monkeypatch.setattr(session, "create_engine", fake_engine)
    session.create_database_engine(production_settings(db_pool_size=4, db_max_overflow=2))
    assert captured["pool_size"] == 4 and captured["max_overflow"] == 2
    assert captured["pool_pre_ping"] and captured["hide_parameters"]
    assert captured["connect_args"]["connect_timeout"] == 5
