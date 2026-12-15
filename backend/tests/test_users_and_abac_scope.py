from app.models.auth import User
from app.permissions.engine import resolve_authorization_context
from tests.conftest import auth_headers, login_as


def test_user_provisioning_scoped_roles_and_admin_recovery(client, db_session):
    admin = login_as(client, "orgadmin@nexus-demo.local")
    org_id = admin["context"]["active_organization"]["id"]
    hdrs = auth_headers(admin["access_token"], org_id=org_id)

    locs = client.get(f"/api/v1/organizations/{org_id}/locations", headers=hdrs).json()["items"]
    loc_nyc = next(l for l in locs if l["code"] == "LOC-NYC-HQ")
    loc_blr = next(l for l in locs if l["code"] == "LOC-BLR-HUB")

    roles = client.get("/api/v1/rbac/roles", headers=hdrs).json()
    branch_admin_role = next(r for r in roles if r["code"] == "branch_admin")

    # Provision user with location-scoped branch_admin role for NYC only
    created = client.post(
        "/api/v1/users",
        json={
            "email": "nyc.branch@nexus-demo.local",
            "employee_code": "NX-0901",
            "first_name": "Claire",
            "last_name": "Bennett",
            "password": "BranchAdmin#2026!",
            "default_location_id": loc_nyc["id"],
            "must_change_password": False,
            "roles": [
                {
                    "role_id": branch_admin_role["id"],
                    "scope_type": "location",
                    "scope_id": loc_nyc["id"],
                }
            ],
        },
        headers=hdrs,
    )
    assert created.status_code == 201, created.text
    user_id = created.json()["id"]

    # Verify ABAC scope engine allows NYC location and denies Bengaluru location
    from sqlalchemy import select
    import uuid

    db_user = db_session.scalar(select(User).where(User.id == uuid.UUID(user_id)))
    auth_ctx = resolve_authorization_context(db_session, db_user, uuid.UUID(org_id))
    assert auth_ctx.has_permission(
        "organization.structure:edit",
        target_org_id=uuid.UUID(org_id),
        target_location_id=uuid.UUID(loc_nyc["id"]),
    )
    assert not auth_ctx.has_permission(
        "organization.structure:edit",
        target_org_id=uuid.UUID(org_id),
        target_location_id=uuid.UUID(loc_blr["id"]),
    )

    # Admin password recovery + user login + admin force logout
    recovery = client.post(f"/api/v1/users/{user_id}/admin-reset-password", headers=hdrs)
    assert recovery.status_code == 200
    rec_token = recovery.json()["recovery_token"]

    reset_confirm = client.post(
        "/api/v1/auth/password/reset-confirm",
        json={"token": rec_token, "new_password": "RecoveredPass#2026!"},
    )
    assert reset_confirm.status_code == 200

    branch_login = login_as(client, "nyc.branch@nexus-demo.local", password="RecoveredPass#2026!")
    force_out = client.post(f"/api/v1/users/{user_id}/force-logout", headers=hdrs)
    assert force_out.status_code == 200

    # Revoked session cannot fetch context
    ctx_after = client.get("/api/v1/auth/context", headers=auth_headers(branch_login["access_token"]))
    assert ctx_after.status_code == 401

    # System role deletion must be blocked
    sys_del = client.delete(f"/api/v1/rbac/roles/{branch_admin_role['id']}", headers=hdrs)
    assert sys_del.status_code == 403
