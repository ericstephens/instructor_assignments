"""
Auth endpoint tests — register, login, /me, RBAC enforcement.
Uses real PostgreSQL (instructor_test_db) with no auth dependency overrides
so we can test the actual JWT flow.
"""
from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.db.config import Base, get_db
from src.api.main import app

TEST_DATABASE_URL = os.getenv(
    "TEST_DATABASE_URL",
    "postgresql+psycopg2://postgres:postgres@localhost:5432/instructor_test_db",
)


@pytest.fixture(scope="module")
def auth_engine():
    engine = create_engine(TEST_DATABASE_URL)
    Base.metadata.create_all(bind=engine)
    yield engine
    engine.dispose()


@pytest.fixture(scope="function")
def auth_session(auth_engine):
    connection = auth_engine.connect()
    transaction = connection.begin()
    Session = sessionmaker(autocommit=False, autoflush=False, bind=connection)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        transaction.rollback()
        connection.close()


@pytest.fixture(scope="function")
def raw_client(auth_session):
    """TestClient with real auth (no dependency overrides)."""
    def override_get_db():
        try:
            yield auth_session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _register(client, email, password="password123", role="instructor"):
    return client.post("/auth/register", json={"email": email, "password": password, "role": role})


def _make_admin(session, email, password="password123"):
    """Admins cannot self-register; create one the way the CLI does."""
    from src.api.create_admin import create_admin
    return create_admin(session, email, password)


def _token(client, email, password="password123"):
    return client.post("/auth/token", data={"username": email, "password": password})


def _auth_headers(client, email, password="password123"):
    r = _token(client, email, password)
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------------------------------------------------------------------------
# Register (instructors only, pending admin approval)
# ---------------------------------------------------------------------------

def _instructor(session, email):
    from src.db.models import Instructor, RoleEnum
    inst = Instructor(name=email.split("@")[0], email=email, role=RoleEnum.PRIMARY)
    session.add(inst)
    session.flush()
    return inst


def _user(session, email):
    from src.db.models import User
    return session.query(User).filter(User.email == email).first()


def _approved(raw_client, session, email, password="password123"):
    """Register an instructor and approve the account, as an admin would."""
    _instructor(session, email)
    assert _register(raw_client, email, password).status_code == 202
    user = _user(session, email)
    user.is_verified = True
    session.flush()
    return user


def test_register_creates_pending_instructor(raw_client, auth_session):
    _instructor(auth_session, "inst1@example.com")
    r = _register(raw_client, "inst1@example.com")
    assert r.status_code == 202
    user = _user(auth_session, "inst1@example.com")
    assert user.role.value == "instructor"
    assert user.is_verified is False


def test_register_unknown_email_same_answer_no_user(raw_client, auth_session):
    _instructor(auth_session, "known@example.com")
    known = _register(raw_client, "known@example.com")
    unknown = _register(raw_client, "stranger@example.com")
    assert unknown.status_code == known.status_code == 202
    assert unknown.json() == known.json()
    assert _user(auth_session, "stranger@example.com") is None


def test_register_matches_instructor_email_case_insensitively(raw_client, auth_session):
    _instructor(auth_session, "Case.Match@example.com")
    assert _register(raw_client, "case.match@EXAMPLE.com").status_code == 202
    assert _user(auth_session, "Case.Match@example.com") is not None


def test_register_duplicate_is_silent_and_keeps_original(raw_client, auth_session):
    _instructor(auth_session, "dup@example.com")
    _register(raw_client, "dup@example.com", password="original-pw")
    r = _register(raw_client, "dup@example.com", password="attacker-pw")
    assert r.status_code == 202
    from src.api.auth import verify_password
    assert verify_password("original-pw", _user(auth_session, "dup@example.com").hashed_password)


def test_register_ignores_role_admin(raw_client, auth_session):
    _instructor(auth_session, "admin1@example.com")
    _register(raw_client, "admin1@example.com", role="admin")
    assert _user(auth_session, "admin1@example.com").role.value == "instructor"


def test_register_rejects_short_password(raw_client, auth_session):
    _instructor(auth_session, "short@example.com")
    assert _register(raw_client, "short@example.com", password="short").status_code == 422


def test_register_as_admin_cannot_use_admin_endpoints(raw_client, auth_session):
    _instructor(auth_session, "wannabe@example.com")
    _register(raw_client, "wannabe@example.com", role="admin")
    _user(auth_session, "wannabe@example.com").is_verified = True
    auth_session.flush()
    headers = _auth_headers(raw_client, "wannabe@example.com")
    payload = {
        "title": "Escalation Attempt",
        "duration": 1,
        "min_primary_instructors": 1,
        "min_secondary_instructors": 0,
        "max_students": 10,
        "location": "Room E",
    }
    r = raw_client.post("/events", json=payload, headers=headers)
    assert r.status_code == 403


def test_create_admin_promotes_existing_user(raw_client, auth_session):
    _instructor(auth_session, "promote@example.com")
    _register(raw_client, "promote@example.com")
    user = _make_admin(auth_session, "promote@example.com", "newpassword1")
    assert user.role.value == "admin"
    assert user.is_verified is True
    headers = _auth_headers(raw_client, "promote@example.com", "newpassword1")
    assert raw_client.get("/auth/me", headers=headers).json()["role"] == "admin"


# ---------------------------------------------------------------------------
# Login / token
# ---------------------------------------------------------------------------

def test_login_returns_token(raw_client, auth_session):
    _approved(raw_client, auth_session, "login1@example.com")
    r = _token(raw_client, "login1@example.com")
    assert r.status_code == 200
    data = r.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"


def test_login_pending_account_403(raw_client, auth_session):
    _instructor(auth_session, "pending@example.com")
    _register(raw_client, "pending@example.com")
    r = _token(raw_client, "pending@example.com")
    assert r.status_code == 403
    assert "approval" in r.json()["detail"]


def test_token_of_unverified_user_rejected(raw_client, auth_session):
    from src.api.auth import create_access_token
    user = _approved(raw_client, auth_session, "revoked@example.com")
    token = create_access_token({"sub": user.email})
    user.is_verified = False
    auth_session.flush()
    r = raw_client.get("/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_login_wrong_password_401(raw_client, auth_session):
    _approved(raw_client, auth_session, "login2@example.com")
    r = _token(raw_client, "login2@example.com", password="wrong")
    assert r.status_code == 401


def test_login_unknown_user_401(raw_client):
    r = _token(raw_client, "nobody@example.com")
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# /auth/me
# ---------------------------------------------------------------------------

def test_me_returns_current_user(raw_client, auth_session):
    _approved(raw_client, auth_session, "me1@example.com")
    headers = _auth_headers(raw_client, "me1@example.com")
    r = raw_client.get("/auth/me", headers=headers)
    assert r.status_code == 200
    assert r.json()["email"] == "me1@example.com"


def test_me_no_token_401(raw_client):
    r = raw_client.get("/auth/me")
    assert r.status_code == 401


def test_me_bad_token_401(raw_client):
    r = raw_client.get("/auth/me", headers={"Authorization": "Bearer bad.token.here"})
    assert r.status_code == 401


# ---------------------------------------------------------------------------
# RBAC enforcement on protected endpoints
# ---------------------------------------------------------------------------

def test_create_event_requires_auth(raw_client):
    payload = {
        "title": "No Auth Event",
        "duration": 1,
        "min_primary_instructors": 1,
        "min_secondary_instructors": 0,
        "max_students": 10,
        "location": "Room X",
    }
    r = raw_client.post("/events", json=payload)
    assert r.status_code == 401


def test_create_event_instructor_forbidden(raw_client, auth_session):
    _approved(raw_client, auth_session, "inst2@example.com")
    headers = _auth_headers(raw_client, "inst2@example.com")
    payload = {
        "title": "Instructor Event",
        "duration": 1,
        "min_primary_instructors": 1,
        "min_secondary_instructors": 0,
        "max_students": 10,
        "location": "Room Y",
    }
    r = raw_client.post("/events", json=payload, headers=headers)
    assert r.status_code == 403


def test_create_event_admin_succeeds(raw_client, auth_session):
    _make_admin(auth_session, "admin2@example.com")
    headers = _auth_headers(raw_client, "admin2@example.com")
    payload = {
        "title": "Admin Event",
        "duration": 1,
        "min_primary_instructors": 1,
        "min_secondary_instructors": 0,
        "max_students": 10,
        "location": "Room Z",
    }
    r = raw_client.post("/events", json=payload, headers=headers)
    assert r.status_code == 201


def test_allocate_requires_auth(raw_client):
    r = raw_client.post("/allocations", json={
        "event_date_id": 1, "instructor_id": 1, "role": "primary", "shift_duration": 4
    })
    assert r.status_code == 401
