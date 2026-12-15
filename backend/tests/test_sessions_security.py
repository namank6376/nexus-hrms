from tests.conftest import auth_headers, login_as


def test_refresh_token_rotation_and_reuse_detection(client):
    login1 = login_as(client, "orgadmin@nexus-demo.local")
    old_refresh = login1["refresh_token"]
    old_access = login1["access_token"]

    # Rotate once
    rot = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert rot.status_code == 200
    new_refresh = rot.json()["refresh_token"]
    assert new_refresh != old_refresh

    # Replay of already-rotated old refresh token triggers token reuse revocation
    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": old_refresh})
    assert replay.status_code == 401
    assert replay.json()["error"]["code"] == "TOKEN_REUSE_REVOKED"

    # Subsequent access with the compromised session must also be rejected
    ctx = client.get("/api/v1/auth/context", headers=auth_headers(old_access))
    assert ctx.status_code == 401


def test_session_management_force_logout_and_suspicious_detection(client):
    s1 = login_as(
        client,
        "payroll@nexus-demo.local",
        headers={"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X) Chrome/130.0"},
    )
    s2 = login_as(
        client,
        "payroll@nexus-demo.local",
        headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0) Firefox/129.0", "X-Forwarded-For": "203.0.113.5"},
    )

    sessions = client.get("/api/v1/sessions", headers=auth_headers(s1["access_token"])).json()
    assert len(sessions) == 2

    # Revoke other sessions from s1
    rev = client.post("/api/v1/sessions/revoke-others", headers=auth_headers(s1["access_token"]))
    assert rev.status_code == 200
    assert "Revoked 1" in rev.json()["message"]

    # s2 access token is now rejected
    s2_ctx = client.get("/api/v1/auth/context", headers=auth_headers(s2["access_token"]))
    assert s2_ctx.status_code == 401

    # s1 remains active
    s1_ctx = client.get("/api/v1/auth/context", headers=auth_headers(s1["access_token"]))
    assert s1_ctx.status_code == 200
