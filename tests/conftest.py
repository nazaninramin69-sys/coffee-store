import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

from app import models as _models  # noqa: F401
from app.db.base import Base
from app.db.session import get_db
from app.main import app


@pytest.fixture()
def db_engine():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(engine, "connect")
    def enable_foreign_keys(dbapi_connection, _connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(engine)
    try:
        yield engine
    finally:
        Base.metadata.drop_all(engine)
        engine.dispose()


@pytest.fixture()
def db_session(db_engine):
    testing_session_local = sessionmaker(
        bind=db_engine,
        class_=Session,
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )
    with testing_session_local() as session:
        yield session


@pytest.fixture()
def client(db_session):
    previous_override = app.dependency_overrides.get(get_db)

    def override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_db, None)
        else:
            app.dependency_overrides[get_db] = previous_override


@pytest.fixture(autouse=True)
def configure_test_admin_key():
    from app.core.config import Settings, get_settings

    previous_override = app.dependency_overrides.get(get_settings)
    app.dependency_overrides[get_settings] = lambda: Settings(
        jwt_secret_key="test-secret-key-for-coffee-store-auth-123456"
    )
    try:
        yield
    finally:
        if previous_override is None:
            app.dependency_overrides.pop(get_settings, None)
        else:
            app.dependency_overrides[get_settings] = previous_override


@pytest.fixture(autouse=True)
def seed_test_admin(db_session):
    from app.models import User
    from app.security.tokens import hash_password

    if db_session.get(User, 1) is None:
        db_session.add(User(
            id=1, full_name="Test Administrator", email="test-admin@example.com",
            hashed_password=hash_password("test-admin-password-123"),
            is_active=True, is_admin=True,
        ))
        db_session.commit()
