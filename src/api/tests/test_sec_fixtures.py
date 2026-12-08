"""Smoke tests for the real-auth fixtures used by the security tests."""


def test_anonymous_request_is_rejected(real_client):
    assert real_client.get("/auth/me").status_code == 401


def test_make_headers_authenticates(real_client, make_headers):
    r = real_client.get("/auth/me", headers=make_headers("admin"))
    assert r.status_code == 200
    assert r.json()["role"] == "admin"
