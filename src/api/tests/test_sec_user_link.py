"""B4: users.instructor_id link, backfill, and the admin link endpoint."""
import importlib.util
from pathlib import Path

from sqlalchemy import text

from src.db.models import Instructor, RoleEnum, User

_MIGRATION = Path(__file__).resolve().parents[2] / "db/migrations/versions/004_add_user_instructor_id.py"


def _instructor(db, email="link@example.com"):
    inst = Instructor(name="Link Test", email=email, role=RoleEnum.PRIMARY)
    db.add(inst)
    db.flush()
    return inst


def _user(db, email):
    from src.api.auth import hash_password
    u = User(email=email, hashed_password=hash_password("password123"))
    db.add(u)
    db.flush()
    return u


def test_backfill_links_by_case_insensitive_email(db_session):
    inst = _instructor(db_session, "Mixed.Case@example.com")
    user = _user(db_session, "mixed.case@EXAMPLE.com")
    other = _user(db_session, "nomatch@example.com")

    spec = importlib.util.spec_from_file_location("m004", _MIGRATION)
    m004 = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m004)
    db_session.execute(text(m004.BACKFILL_SQL))
    db_session.expire_all()

    assert db_session.get(User, user.id).instructor_id == inst.id
    assert db_session.get(User, other.id).instructor_id is None


def test_deleting_instructor_unlinks_user(db_session):
    inst = _instructor(db_session)
    user = _user(db_session, "unlink@example.com")
    user.instructor_id = inst.id
    db_session.flush()
    db_session.execute(text("DELETE FROM instructors WHERE id = :id"), {"id": inst.id})
    db_session.expire_all()
    assert db_session.get(User, user.id).instructor_id is None


def test_admin_links_user(real_client, make_headers, db_session):
    inst = _instructor(db_session)
    user = _user(db_session, "tolink@example.com")
    r = real_client.patch(f"/auth/users/{user.id}/instructor",
                          json={"instructor_id": inst.id}, headers=make_headers("admin"))
    assert r.status_code == 200, r.text
    assert r.json()["instructor_id"] == inst.id


def test_instructor_cannot_link(real_client, make_headers, db_session):
    inst = _instructor(db_session)
    user = _user(db_session, "selflink@example.com")
    r = real_client.patch(f"/auth/users/{user.id}/instructor",
                          json={"instructor_id": inst.id}, headers=make_headers("instructor"))
    assert r.status_code == 403


def test_anonymous_cannot_link(real_client, db_session):
    user = _user(db_session, "anonlink@example.com")
    r = real_client.patch(f"/auth/users/{user.id}/instructor", json={"instructor_id": None})
    assert r.status_code == 401


def test_link_conflict_and_missing(real_client, make_headers, db_session):
    admin = make_headers("admin")
    inst = _instructor(db_session)
    first = _user(db_session, "first@example.com")
    second = _user(db_session, "second@example.com")
    assert real_client.patch(f"/auth/users/{first.id}/instructor",
                             json={"instructor_id": inst.id}, headers=admin).status_code == 200
    assert real_client.patch(f"/auth/users/{second.id}/instructor",
                             json={"instructor_id": inst.id}, headers=admin).status_code == 409
    assert real_client.patch(f"/auth/users/{second.id}/instructor",
                             json={"instructor_id": 999999}, headers=admin).status_code == 404
    assert real_client.patch("/auth/users/999999/instructor",
                             json={"instructor_id": None}, headers=admin).status_code == 404


def test_register_does_not_link_before_approval(real_client, db_session):
    _instructor(db_session, "victim@example.com")
    r = real_client.post("/auth/register", json={"email": "victim@example.com", "password": "password123"})
    assert r.status_code == 202
    user = db_session.query(User).filter(User.email == "victim@example.com").one()
    assert user.instructor_id is None and user.is_verified is False
