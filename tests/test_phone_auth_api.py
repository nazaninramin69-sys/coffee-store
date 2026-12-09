import re

from app.models import PhoneOTP, RefreshToken, User
from app.security.tokens import hash_refresh_token


def register_phone(client, phone="09123456789", password="correct-horse-battery-123"):
    return client.post("/api/v1/auth/register", json={
        "full_name": "Phone Customer",
        "phone": phone,
        "password": password,
    })


def capture_sms(monkeypatch):
    messages = []

    def fake_send_sms(settings, phone, message):
        messages.append((phone, message))

    monkeypatch.setattr("app.services.auth.send_sms", fake_send_sms)
    return messages


def extract_code(messages):
    assert messages
    match = re.search(r"code is (\d{6})", messages[-1][1])
    assert match, messages[-1][1]
    return match.group(1)


def request_otp(client, phone="09123456789", purpose="verify_phone"):
    return client.post("/api/v1/auth/phone/otp/request", json={
        "phone": phone,
        "purpose": purpose,
    })


def verify_otp(client, code, phone="09123456789", purpose="verify_phone"):
    return client.post("/api/v1/auth/phone/otp/verify", json={
        "phone": phone,
        "code": code,
        "purpose": purpose,
        **({"password": "correct-horse-battery-123"} if purpose == "verify_phone" else {}),
    })


def test_phone_normalization_accepts_persian_digits():
    from app.security.phone import normalize_iranian_phone

    assert normalize_iranian_phone("۰۹۱۲۳۴۵۶۷۸۹") == "+989123456789"
    assert normalize_iranian_phone("00989123456789") == "+989123456789"
    assert normalize_iranian_phone("+98 912 345 6789") == "+989123456789"


def test_phone_registration_requires_one_identity_and_normalizes(client):
    response = client.post("/api/v1/auth/register", json={
        "full_name": "Phone Customer",
        "phone": "۰۹۱۲۳۴۵۶۷۸۹",
        "password": "correct-horse-battery-123",
    })
    assert response.status_code == 201, response.text
    assert response.json()["phone"] == "+989123456789"
    assert response.json()["email"] is None
    assert response.json()["phone_verified_at"] is None

    invalid = client.post("/api/v1/auth/register", json={
        "full_name": "No Identity",
        "password": "correct-horse-battery-123",
    })
    assert invalid.status_code == 422


def test_duplicate_phone_is_rejected(client):
    assert register_phone(client).status_code == 201
    duplicate = register_phone(client, phone="+989123456789")
    assert duplicate.status_code == 409


def test_phone_password_login_requires_verified_phone(client):
    assert register_phone(client).status_code == 201
    response = client.post("/api/v1/auth/login", json={
        "phone": "09123456789",
        "password": "correct-horse-battery-123",
    })
    assert response.status_code == 403


def test_phone_verification_and_password_login(client, monkeypatch, db_session):
    messages = capture_sms(monkeypatch)
    assert register_phone(client).status_code == 201

    requested = request_otp(client)
    assert requested.status_code == 200
    code = extract_code(messages)
    assert code not in requested.text
    verified = verify_otp(client, code)
    assert verified.status_code == 200, verified.text
    assert verified.json()["message"] == "Phone number verified"

    user = db_session.query(User).filter_by(phone="+989123456789").one()
    assert user.phone_verified_at is not None

    login = client.post("/api/v1/auth/login", json={
        "phone": "09123456789",
        "password": "correct-horse-battery-123",
    })
    assert login.status_code == 200, login.text
    assert login.json()["user"]["phone"] == "+989123456789"


def test_verified_phone_otp_login_issues_tokens(client, monkeypatch):
    messages = capture_sms(monkeypatch)
    assert register_phone(client).status_code == 201

    assert request_otp(client).status_code == 200
    assert verify_otp(client, extract_code(messages)).status_code == 200
    assert request_otp(client, purpose="login").status_code == 200
    code = extract_code(messages)

    response = verify_otp(client, code, purpose="login")
    assert response.status_code == 200, response.text
    assert response.json()["access_token"]
    assert response.json()["refresh_token"]
    assert response.json()["user"]["phone_verified_at"] is not None
    assert "hashed_password" not in response.json()["user"]


def test_otp_is_single_use_and_wrong_attempts_are_counted(client, monkeypatch, db_session):
    messages = capture_sms(monkeypatch)
    assert register_phone(client).status_code == 201
    assert request_otp(client).status_code == 200
    code = extract_code(messages)

    wrong = verify_otp(client, "000000" if code != "000000" else "000001")
    assert wrong.status_code == 401
    otp = db_session.query(PhoneOTP).one()
    assert otp.attempts == 1

    assert verify_otp(client, code).status_code == 200
    assert verify_otp(client, code).status_code == 401


def test_password_reset_revokes_existing_refresh_sessions(client, monkeypatch, db_session):
    messages = capture_sms(monkeypatch)
    password = "correct-horse-battery-123"
    assert register_phone(client, password=password).status_code == 201
    assert request_otp(client).status_code == 200
    assert verify_otp(client, extract_code(messages)).status_code == 200

    login = client.post("/api/v1/auth/login", json={
        "phone": "09123456789",
        "password": password,
    })
    assert login.status_code == 200
    old_refresh = login.json()["refresh_token"]

    reset_request = client.post(
        "/api/v1/auth/password-reset/request",
        json={"phone": "09123456789"},
    )
    assert reset_request.status_code == 200
    code = extract_code(messages)

    reset = client.post(
        "/api/v1/auth/password-reset/confirm",
        json={
            "phone": "09123456789",
            "code": code,
            "new_password": "new-correct-horse-battery-456",
        },
    )
    assert reset.status_code == 200, reset.text

    old_password = client.post("/api/v1/auth/login", json={
        "phone": "09123456789",
        "password": password,
    })
    assert old_password.status_code == 401

    new_password = client.post("/api/v1/auth/login", json={
        "phone": "09123456789",
        "password": "new-correct-horse-battery-456",
    })
    assert new_password.status_code == 200

    old_session = db_session.query(RefreshToken).filter_by(
        token_hash=hash_refresh_token(old_refresh)
    ).one()
    assert old_session.revoked_at is not None


def test_phone_password_login_does_not_accept_email_field(client):
    response = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com",
        "phone": "09123456789",
        "password": "correct-horse-battery-123",
    })
    assert response.status_code == 422


def test_invalid_phone_format_is_rejected(client):
    response = register_phone(client, phone="12345")
    assert response.status_code == 422


def test_otp_request_is_generic_for_unknown_phone(client, monkeypatch):
    messages = capture_sms(monkeypatch)
    response = request_otp(client, phone="09129999999")
    assert response.status_code == 200
    assert messages == []
