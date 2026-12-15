from tests.conftest import auth_headers, login_as


def test_audit_trail_records_security_and_admin_actions(client):
    emp = login_as(client, "employee@nexus-demo.local")
    # Trigger denied endpoint to verify audit log capture
    denied = client.get("/api/v1/audit-logs", headers=auth_headers(emp["access_token"]))
    assert denied.status_code == 403

    admin = login_as(client, "orgadmin@nexus-demo.local")
    hdrs = auth_headers(admin["access_token"])

    logs_resp = client.get("/api/v1/audit-logs?page_size=50", headers=hdrs)
    assert logs_resp.status_code == 200
    events = {item["event_type"] for item in logs_resp.json()["items"]}
    assert "AUTH_LOGIN_SUCCESS" in events
    assert "ACCESS_DENIED" in events

    login_events = client.get("/api/v1/audit-logs/login-events", headers=hdrs)
    assert login_events.status_code == 200
    assert login_events.json()["total"] >= 2
