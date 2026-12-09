from app.models import User


def register(client, email="reader@example.com", password="correct-horse-battery-123"):
    return client.post("/api/v1/auth/register", json={
        "full_name": "Coffee Reader", "email": email, "password": password,
    })


def test_register_hashes_password_and_never_returns_hash(client, db_session):
    response = register(client)
    assert response.status_code == 201, response.text
    body = response.json()
    assert body["email"] == "reader@example.com"
    assert "hashed_password" not in body
    user = db_session.query(User).filter_by(email="reader@example.com").one()
    assert user.hashed_password != "correct-horse-battery-123"
    assert user.is_admin is False


def test_duplicate_email_is_rejected_case_insensitively(client):
    assert register(client).status_code == 201
    response = register(client, email="READER@example.com")
    assert response.status_code == 409


def test_registration_rejects_short_password(client):
    response = client.post("/api/v1/auth/register", json={
        "full_name": "Coffee Reader", "email": "short@example.com", "password": "short",
    })
    assert response.status_code == 422


def test_login_returns_access_and_refresh_tokens(client):
    register(client)
    response = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com", "password": "correct-horse-battery-123",
    })
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["refresh_token"]
    assert body["user"]["is_admin"] is False


def test_login_uses_generic_error_for_wrong_credentials(client):
    register(client)
    response = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com", "password": "wrong-password",
    })
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid email or password"


def test_refresh_rotates_token_and_old_token_cannot_be_reused(client):
    register(client)
    login = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com", "password": "correct-horse-battery-123",
    }).json()
    refreshed = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert refreshed.status_code == 200, refreshed.text
    new_refresh = refreshed.json()["refresh_token"]
    assert new_refresh != login["refresh_token"]
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert replay.status_code == 401


def test_logout_revokes_refresh_token(client):
    register(client)
    login = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com", "password": "correct-horse-battery-123",
    }).json()
    response = client.post("/api/v1/auth/logout", json={"refresh_token": login["refresh_token"]})
    assert response.status_code == 200
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": login["refresh_token"]})
    assert replay.status_code == 401


def test_me_requires_valid_access_token(client):
    register(client)
    login = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com", "password": "correct-horse-battery-123",
    }).json()
    response = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {login['access_token']}"})
    assert response.status_code == 200
    assert response.json()["email"] == "reader@example.com"
    assert client.get("/api/v1/auth/me").status_code == 401


def test_customer_cannot_access_admin_api(client):
    register(client)
    login = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com", "password": "correct-horse-battery-123",
    }).json()
    response = client.get("/api/v1/admin/products", headers={"Authorization": f"Bearer {login['access_token']}"})
    assert response.status_code == 403


def test_admin_jwt_can_access_admin_api(client):
    from app.security.tokens import create_access_token
    from app.core.config import Settings

    token = create_access_token(1, settings=Settings(jwt_secret_key="test-secret-key-for-coffee-store-auth-123456"))
    response = client.get("/api/v1/admin/products", headers={"Authorization": f"Bearer {token}"})
    assert response.status_code == 200


def test_inactive_user_cannot_login(client, db_session):
    from app.security.tokens import hash_password
    user = User(
        full_name="Inactive User", email="inactive@example.com",
        hashed_password=hash_password("correct-horse-battery-123"),
        is_active=False, is_admin=False,
    )
    db_session.add(user)
    db_session.commit()
    response = client.post("/api/v1/auth/login", json={
        "email": "inactive@example.com", "password": "correct-horse-battery-123",
    })
    assert response.status_code == 403


def test_refresh_token_is_not_stored_in_plaintext(client, db_session):
    from app.models import RefreshToken
    register(client)
    login = client.post("/api/v1/auth/login", json={
        "email": "reader@example.com", "password": "correct-horse-battery-123",
    }).json()
    stored = db_session.query(RefreshToken).one()
    assert stored.token_hash != login["refresh_token"]
    assert len(stored.token_hash) == 64
