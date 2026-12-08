"""B6 (and a sweep for the whole API): every route except the public ones needs a token."""
import pytest

from src.api.main import app

PUBLIC = {("GET", "/health"), ("POST", "/auth/token"), ("POST", "/auth/register")}


def _routes():
    for path, ops in app.openapi()["paths"].items():
        for method in ops:
            yield method.upper(), path


def test_sweep_found_routes():
    assert len(set(_routes())) > 20


@pytest.mark.parametrize("method,path", sorted(set(_routes()) - PUBLIC))
def test_route_rejects_anonymous(real_client, method, path):
    url = path.replace("{", "").replace("}", "")  # e.g. /events/event_id -> 422 if reached unauthenticated
    url = "/".join("1" if seg.endswith("_id") else seg for seg in url.split("/"))
    r = real_client.request(method, url, params={"instructor_id": 1})
    assert r.status_code == 401, f"{method} {path} -> {r.status_code}"


READS = ["/events", "/events/1", "/event-dates", "/event-dates/1", "/event-dates/1/staffing-status",
         "/reports/instructor-history?instructor_id=1", "/reports/class-schedule"]


@pytest.mark.parametrize("url", READS)
def test_logged_in_user_passes_auth(real_client, make_headers, url):
    # 404 is fine (no data); the point is that auth let the request through.
    assert real_client.get(url, headers=make_headers("instructor")).status_code in (200, 404)
