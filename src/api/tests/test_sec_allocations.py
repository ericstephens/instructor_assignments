"""B5: allocation create/delete need admin or the instructor's own login."""
import pytest

from src.db.models import Allocation, Event, EventDate, Instructor, RoleEnum, ShiftDuration


@pytest.fixture
def world(db_session):
    ev = Event(title="Alloc Sec", duration=1, min_primary_instructors=1,
               min_secondary_instructors=0, max_students=10, location="Room A")
    db_session.add(ev)
    db_session.flush()
    ed = EventDate(event_id=ev.id, date="2027-03-01", start_time="2027-03-01T08:00:00",
                   end_time="2027-03-01T16:00:00")
    me = Instructor(name="Me", email="me.alloc@example.com", role=RoleEnum.PRIMARY)
    other = Instructor(name="Other", email="other.alloc@example.com", role=RoleEnum.PRIMARY)
    db_session.add_all([ed, me, other])
    db_session.flush()
    return {"ed": ed, "me": me, "other": other}


def _body(world, who):
    return {"event_date_id": world["ed"].id, "instructor_id": world[who].id,
            "role": "primary", "shift_duration": 8}


def _alloc(db, world, who):
    a = Allocation(event_date_id=world["ed"].id, instructor_id=world[who].id,
                   role=RoleEnum.PRIMARY, shift_duration=ShiftDuration.FULL_DAY)
    db.add(a)
    db.flush()
    return a


def test_anonymous_rejected(real_client, world, db_session):
    a = _alloc(db_session, world, "me")
    assert real_client.get("/allocations").status_code == 401
    assert real_client.post("/allocations", json=_body(world, "me")).status_code == 401
    assert real_client.delete(f"/allocations/{a.id}").status_code == 401


def test_instructor_can_list(real_client, make_headers, world):
    assert real_client.get("/allocations", headers=make_headers("instructor")).status_code == 200


def test_instructor_allocates_self(real_client, make_headers, world):
    h = make_headers("instructor", instructor_id=world["me"].id)
    assert real_client.post("/allocations", json=_body(world, "me"), headers=h).status_code == 201


def test_instructor_cannot_allocate_other(real_client, make_headers, world):
    h = make_headers("instructor", instructor_id=world["me"].id)
    assert real_client.post("/allocations", json=_body(world, "other"), headers=h).status_code == 403


def test_unlinked_instructor_cannot_allocate(real_client, make_headers, world):
    h = make_headers("instructor")
    assert real_client.post("/allocations", json=_body(world, "me"), headers=h).status_code == 403


def test_instructor_deletes_only_own(real_client, make_headers, world, db_session):
    mine = _alloc(db_session, world, "me")
    theirs = _alloc(db_session, world, "other")
    h = make_headers("instructor", instructor_id=world["me"].id)
    assert real_client.delete(f"/allocations/{theirs.id}", headers=h).status_code == 403
    assert real_client.delete(f"/allocations/{mine.id}", headers=h).status_code == 204


def test_admin_manages_anyone(real_client, make_headers, world, db_session):
    h = make_headers("admin")
    r = real_client.post("/allocations", json=_body(world, "other"), headers=h)
    assert r.status_code == 201
    assert real_client.delete(f"/allocations/{r.json()['id']}", headers=h).status_code == 204
