"""
Test fixtures using real PostgreSQL (instructor_test_db).
"""
from __future__ import annotations

import os

# Must be set before the app (and src.api.auth) is imported.
os.environ.setdefault("JWT_SECRET_KEY", "test-secret-" + "x" * 52)

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.db.config import Base, get_db
from src.db.models import User, UserRole
from src.api.main import app
from src.api.auth import create_access_token, get_current_user, hash_password, require_admin

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/instructor_test_db",
)

# Fake admin user returned by auth overrides — no DB row needed.
_FAKE_ADMIN = User(id=9999, email="test-admin@example.com", role=UserRole.ADMIN, is_active=True, is_verified=True)


@pytest.fixture(scope="session")
def db_engine():
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    yield engine
    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture(scope="function")
def db_session(db_engine):
    connection = db_engine.connect()
    transaction = connection.begin()
    TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=connection)
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    def override_get_current_user():
        return _FAKE_ADMIN

    def override_require_admin():
        return _FAKE_ADMIN

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[require_admin] = override_require_admin
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def real_client(db_session):
    """TestClient with real auth — only get_db is overridden."""
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


@pytest.fixture(scope="function")
def make_headers(db_session):
    """Factory: create a real User row and return Bearer headers for it."""
    counter = {"n": 0}

    def _make(role="instructor", instructor_id=None, email=None):
        counter["n"] += 1
        user = User(
            email=email or f"{role}{counter['n']}@authtest.example.com",
            hashed_password=hash_password("password123"),
            role=UserRole(role),
            is_active=True,
            is_verified=True,
        )
        if instructor_id is not None:
            user.instructor_id = instructor_id
        db_session.add(user)
        db_session.flush()
        token = create_access_token({"sub": user.email, "role": user.role.value})
        return {"Authorization": f"Bearer {token}"}

    return _make
