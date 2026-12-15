from tests.conftest import auth_headers, login_as


def test_default_roles_and_context_hidden_modules(client):
    emp = login_as(client, "employee@nexus-demo.local")
    emp_modules = [m["code"] for m in emp["context"]["allowed_modules"]]
    assert "overview" in emp_modules
    assert "workspace" in emp_modules
    assert "organization" not in emp_modules
    assert "settings" not in emp_modules
    assert "org_summary" not in emp["context"]["allowed_widgets"]

    # Employee rejected on backend API routes even if hitting URL directly
    assert client.get("/api/v1/users", headers=auth_headers(emp["access_token"])).status_code == 403
    assert client.get("/api/v1/rbac/roles", headers=auth_headers(emp["access_token"])).status_code == 403
    assert client.get("/api/v1/audit-logs", headers=auth_headers(emp["access_token"])).status_code == 403
    org_id = emp["context"]["active_organization"]["id"]
    assert (
        client.post(
            f"/api/v1/organizations/{org_id}/locations",
            json={"code": "ROGUE", "name": "Rogue Office"},
            headers=auth_headers(emp["access_token"]),
        ).status_code
        == 403
    )

    # Admin sees all 15 system roles and authorized modules
    admin = login_as(client, "orgadmin@nexus-demo.local")
    admin_modules = [m["code"] for m in admin["context"]["allowed_modules"]]
    assert {"overview", "workspace", "organization", "settings"}.issubset(set(admin_modules))
    roles = client.get("/api/v1/rbac/roles", headers=auth_headers(admin["access_token"])).json()
    assert len(roles) >= 15


def test_role_inheritance_and_explicit_deny_precedence(client):
    admin = login_as(client, "orgadmin@nexus-demo.local")
    admin_hdrs = auth_headers(admin["access_token"])

    # HR Manager inherits HR Executive + Employee grants
    hr = login_as(client, "hrmanager@nexus-demo.local")
    hr_perms = hr["context"]["permissions"]
    assert "employees.profile:create" in hr_perms  # inherited from hr_executive
    assert "workspace.self:view" in hr_perms       # inherited from employee
    assert "payroll.runs:manage" not in hr_perms   # explicitly denied in hr_executive!

    # Create a custom role cloned from hr_manager and test user override explicit DENY
    roles = client.get("/api/v1/rbac/roles", headers=admin_hdrs).json()
    hr_mgr_role = next(r for r in roles if r["code"] == "hr_manager")

    custom = client.post(
        "/api/v1/rbac/roles",
        json={
            "code": "regional_hr_lead",
            "name": "Regional HR Lead",
            "clone_from_role_id": hr_mgr_role["id"],
        },
        headers=admin_hdrs,
    )
    assert custom.status_code == 201

    # Explicitly deny settings.users:view for hrmanager user and verify it overrides role ALLOW
    users = client.get("/api/v1/users?search=hrmanager@nexus-demo.local", headers=admin_hdrs).json()["items"]
    hr_user_id = users[0]["id"]

    ov = client.post(
        f"/api/v1/rbac/users/{hr_user_id}/overrides",
        json={
            "permission_code": "settings.users:view",
            "effect": "deny",
            "scope_type": "organization",
            "reason": "Temporary segregation restriction",
        },
        headers=admin_hdrs,
    )
    assert ov.status_code == 200

    # Now HR Manager's API call to /users must return 403 even though hr_manager role allows it!
    denied_users = client.get("/api/v1/users", headers=auth_headers(hr["access_token"]))
    assert denied_users.status_code == 403
