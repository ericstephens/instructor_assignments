"""Admin approval of account requests: list pending, verify (+ link), reject."""
import pytest

from src.api.auth import hash_password
from src.db.models import Instructor, RoleEnum, User


@pytest.fixture
def pending(db_session):
    inst = Instructor(name="Pending", email="Pending.Person@example.com", role=RoleEnum.PRIMARY)
    db_session.add(inst)
    db_session.flush()
    user = User(email="pending.person@example.com", hashed_password=hash_password("password123"))
    db_session.add(user)
    db_session.flush()
    return user, inst


def test_new_user_defaults_unverified(pending):
    assert pending[0].is_verified is False


def test_admin_lists_pending(real_client, make_headers, pending):
    r = real_client.get("/auth/users", params={"pending": True}, headers=make_headers("admin"))
    assert r.status_code == 200
    assert [u["email"] for u in r.json()] == ["pending.person@example.com"]


def test_admin_verifies_and_links(real_client, make_headers, pending):
    user, inst = pending
    r = real_client.post(f"/auth/users/{user.id}/verify", headers=make_headers("admin"))
    assert r.status_code == 200, r.text
    assert r.json()["is_verified"] is True
    assert r.json()["instructor_id"] == inst.id
    login = real_client.post("/auth/token", data={"username": user.email, "password": "password123"})
    assert login.status_code == 200


def test_verify_skips_link_if_instructor_taken(real_client, make_headers, pending):
    user, inst = pending
    make_headers("instructor", instructor_id=inst.id)  # someone already owns it
    r = real_client.post(f"/auth/users/{user.id}/verify", headers=make_headers("admin"))
    assert r.status_code == 200
    assert r.json()["instructor_id"] is None


def test_admin_rejects_pending_only(real_client, make_headers, pending, db_session):
    admin = make_headers("admin")
    user, _ = pending
    assert real_client.delete(f"/auth/users/{user.id}", headers=admin).status_code == 204
    assert db_session.get(User, user.id) is None
    verified = db_session.query(User).filter(User.email.like("admin%")).first()
    assert real_client.delete(f"/auth/users/{verified.id}", headers=admin).status_code == 409
    assert real_client.delete("/auth/users/999999", headers=admin).status_code == 404


@pytest.mark.parametrize("method,url", [
    ("get", "/auth/users"), ("post", "/auth/users/{id}/verify"), ("delete", "/auth/users/{id}"),
])
def test_non_admins_blocked(real_client, make_headers, pending, method, url):
    url = url.format(id=pending[0].id)
    assert getattr(real_client, method)(url).status_code == 401
    assert getattr(real_client, method)(url, headers=make_headers("instructor")).status_code == 403
