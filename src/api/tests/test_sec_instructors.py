"""B2: /instructors requires login for reads and admin for writes."""
import pytest

from src.db.models import Instructor, RoleEnum

AVAIL = {"start_time": "2027-01-10T08:00:00", "end_time": "2027-01-10T12:00:00"}


@pytest.fixture
def inst(db_session):
    i = Instructor(name="Sec Test", email="sec.inst@example.com", role=RoleEnum.PRIMARY)
    db_session.add(i)
    db_session.flush()
    return i


def _calls(iid):
    return [
        ("get", "/instructors", None),
        ("get", f"/instructors/{iid}", None),
        ("get", f"/instructors/{iid}/availability", None),
        ("post", "/instructors", {"name": "N", "email": "n@example.com", "role": "primary"}),
        ("put", f"/instructors/{iid}", {"email": "attacker@evil.com"}),
        ("post", f"/instructors/{iid}/availability", AVAIL),
    ]


def test_anonymous_gets_401_everywhere(real_client, inst):
    for method, url, body in _calls(inst.id):
        r = getattr(real_client, method)(url, json=body) if body else getattr(real_client, method)(url)
        assert r.status_code == 401, (method, url, r.status_code)


def test_instructor_can_read(real_client, make_headers, inst):
    h = make_headers("instructor")
    for method, url, body in _calls(inst.id)[:3]:
        assert real_client.get(url, headers=h).status_code == 200, url


def test_instructor_cannot_create_or_update(real_client, make_headers, inst):
    h = make_headers("instructor", instructor_id=inst.id)
    assert real_client.post("/instructors", json={"name": "N", "email": "n@example.com", "role": "primary"},
                            headers=h).status_code == 403
    assert real_client.put(f"/instructors/{inst.id}", json={"email": "attacker@evil.com"},
                           headers=h).status_code == 403


def test_admin_can_create_and_update(real_client, make_headers, inst):
    h = make_headers("admin")
    assert real_client.post("/instructors", json={"name": "N", "email": "n@example.com", "role": "primary"},
                            headers=h).status_code == 201
    r = real_client.put(f"/instructors/{inst.id}", json={"name": "Renamed"}, headers=h)
    assert r.status_code == 200 and r.json()["name"] == "Renamed"


def test_availability_self_only(real_client, make_headers, db_session, inst):
    other = Instructor(name="Other", email="other.inst@example.com", role=RoleEnum.SECONDARY)
    db_session.add(other)
    db_session.flush()
    own = make_headers("instructor", instructor_id=inst.id)
    unlinked = make_headers("instructor")
    assert real_client.post(f"/instructors/{inst.id}/availability", json=AVAIL, headers=own).status_code == 201
    assert real_client.post(f"/instructors/{other.id}/availability", json=AVAIL, headers=own).status_code == 403
    assert real_client.post(f"/instructors/{inst.id}/availability", json=AVAIL, headers=unlinked).status_code == 403
    assert real_client.post(f"/instructors/{other.id}/availability", json=AVAIL,
                            headers=make_headers("admin")).status_code == 201
