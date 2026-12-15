from tests.conftest import auth_headers, login_as


def test_executive_dashboard_authorization_filters_and_exports(client):
    hr = login_as(client, "hrmanager@nexus-demo.local")
    hr_hdrs = auth_headers(hr["access_token"])
    org_id = hr["context"]["active_organization"]["id"]

    # HR Manager receives full workforce analytics + upcoming birthdays/anniversaries
    dash = client.get("/api/v1/dashboard/executive", headers=hr_hdrs)
    assert dash.status_code == 200, dash.text
    payload = dash.json()
    assert payload["kpis"]["total_workforce"] == 8
    assert payload["kpis"]["employees_working_remotely"] >= 1
    assert len(payload["department_distribution"]) >= 2
    assert len(payload["location_distribution"]) >= 2
    assert len(payload["upcoming_birthdays"]) >= 1
    assert len(payload["upcoming_anniversaries"]) >= 1
    assert len(payload["diversity_analytics"]) >= 2

    # Filtered by remote / location
    locs = client.get(f"/api/v1/organizations/{org_id}/locations", headers=hr_hdrs).json()["items"]
    loc_nyc = next(l for l in locs if l["code"] == "LOC-NYC-HQ")
    filtered = client.get(f"/api/v1/dashboard/executive?location_id={loc_nyc['id']}", headers=hr_hdrs).json()
    assert filtered["kpis"]["total_workforce"] < 8

    # Exports: CSV, XLSX, PDF
    for fmt in ("csv", "xlsx", "pdf"):
        exp = client.get(f"/api/v1/dashboard/export?fmt={fmt}", headers=hr_hdrs)
        assert exp.status_code == 200
        assert len(exp.content) > 50

    # Employee sees only self metrics and diversity analytics are suppressed; export is 403
    emp = login_as(client, "employee@nexus-demo.local")
    emp_hdrs = auth_headers(emp["access_token"])
    emp_dash = client.get("/api/v1/dashboard/executive", headers=emp_hdrs).json()
    assert emp_dash["kpis"]["total_workforce"] == 1
    assert emp_dash["diversity_analytics"] == []
    assert emp_dash["diversity_suppressed_reason"] is not None

    emp_export = client.get("/api/v1/dashboard/export?fmt=csv", headers=emp_hdrs)
    assert emp_export.status_code == 403


def test_organization_hierarchy_endpoint(client):
    admin = login_as(client, "orgadmin@nexus-demo.local")
    org_id = admin["context"]["active_organization"]["id"]
    hier = client.get(
        f"/api/v1/organizations/{org_id}/hierarchy",
        headers=auth_headers(admin["access_token"]),
    )
    assert hier.status_code == 200
    data = hier.json()
    assert len(data["department_tree"]) >= 3
    assert len(data["reporting_tree"]) == 1
    assert data["reporting_tree"][0]["employee_id_number"] == "NX-0002"
    assert data["reporting_tree"][0]["manager_employee_id"] is None
    assert data["reporting_tree"][0]["children"] == []
