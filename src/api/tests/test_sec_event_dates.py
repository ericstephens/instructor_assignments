"""B3: event-date create/update need admin and respect max_students."""
import pytest

from src.db.models import Event, EventDate

DAY = {"date": "2027-02-01T00:00:00", "start_time": "2027-02-01T08:00:00", "end_time": "2027-02-01T16:00:00"}


@pytest.fixture
def event_date(db_session):
    ev = Event(title="Sec Event", duration=1, min_primary_instructors=1,
               min_secondary_instructors=0, max_students=10, location="Room S")
    db_session.add(ev)
    db_session.flush()
    ed = EventDate(event_id=ev.id, **{k: v for k, v in DAY.items()})
    db_session.add(ed)
    db_session.flush()
    return ed


def test_anonymous_cannot_create_or_update(real_client, event_date):
    assert real_client.post("/event-dates", json={"event_id": event_date.event_id, **DAY}).status_code == 401
    assert real_client.put(f"/event-dates/{event_date.id}", json={"registered_students": 5}).status_code == 401


def test_instructor_cannot_create_or_update(real_client, make_headers, event_date):
    h = make_headers("instructor")
    assert real_client.post("/event-dates", json={"event_id": event_date.event_id, **DAY},
                            headers=h).status_code == 403
    assert real_client.put(f"/event-dates/{event_date.id}", json={"lead_instructor_id": None},
                           headers=h).status_code == 403


def test_admin_can_create_and_update(real_client, make_headers, event_date):
    h = make_headers("admin")
    assert real_client.post("/event-dates", json={"event_id": event_date.event_id, **DAY},
                            headers=h).status_code == 201
    r = real_client.put(f"/event-dates/{event_date.id}", json={"registered_students": 10}, headers=h)
    assert r.status_code == 200 and r.json()["registered_students"] == 10


@pytest.mark.parametrize("count,status", [(11, 409), (-1, 422)])
def test_update_enforces_student_bounds(real_client, make_headers, event_date, count, status):
    r = real_client.put(f"/event-dates/{event_date.id}", json={"registered_students": count},
                        headers=make_headers("admin"))
    assert r.status_code == status


def test_create_enforces_student_bounds(real_client, make_headers, event_date):
    r = real_client.post("/event-dates", json={"event_id": event_date.event_id, "registered_students": 99, **DAY},
                         headers=make_headers("admin"))
    assert r.status_code == 409
