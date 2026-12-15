from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import utc_now
from app.core.totp import current_totp_code
from app.db.seed import DEMO_PASSWORD
from app.models.auth import User
from tests.conftest import auth_headers, login_as


def test_login_email_and_employee_id(client):
    # Login via Email
    data_email = login_as(client, "employee@nexus-demo.local")
    assert data_email["status"] == "authenticated"
    assert data_email["access_token"]
    assert data_email["context"]["employee_code"] == "NX-0401"
    assert data_email["context"]["roles"] == ["employee"]

    # Login via Employee ID
    data_emp = login_as(client, "NX-0401")
    assert data_emp["status"] == "authenticated"
    assert data_emp["context"]["email"] == "employee@nexus-demo.local"


def test_phone_otp_login_flow(client):
    req_resp = client.post(
        "/api/v1/auth/otp/request",
        json={"phone_number": "+919845000401", "purpose": "login"},
    )
    assert req_resp.status_code == 200
    otp_code = req_resp.json()["dev_otp_preview"]

    # Invalid OTP fails
    bad = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone_number": "+919845000401", "otp_code": "000000"},
    )
    assert bad.status_code == 401

    # Valid OTP succeeds
    ok = client.post(
        "/api/v1/auth/otp/verify",
        json={"phone_number": "+919845000401", "otp_code": otp_code},
    )
    assert ok.status_code == 200
    assert ok.json()["status"] == "authenticated"
    assert ok.json()["context"]["email"] == "employee@nexus-demo.local"


def test_account_lockout_and_admin_unlock(client):
    for _ in range(5):
        r = client.post(
            "/api/v1/auth/login",
            json={"identifier": "employee@nexus-demo.local", "password": "WrongPassword!99"},
        )
        assert r.status_code == 401

    # Even valid password is blocked while locked
    locked_resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": "employee@nexus-demo.local", "password": DEMO_PASSWORD},
    )
    assert locked_resp.status_code == 401
    assert locked_resp.json()["error"]["code"] == "ACCOUNT_LOCKED"

    # Org admin unlocks the employee account
    admin_data = login_as(client, "orgadmin@nexus-demo.local")
    users = client.get(
        "/api/v1/users?search=employee@nexus-demo.local",
        headers=auth_headers(admin_data["access_token"]),
    ).json()["items"]
    emp_id = users[0]["id"]

    unlock_resp = client.post(
        f"/api/v1/users/{emp_id}/unlock",
        headers=auth_headers(admin_data["access_token"]),
    )
    assert unlock_resp.status_code == 200

    # Login works again
    ok = login_as(client, "employee@nexus-demo.local")
    assert ok["status"] == "authenticated"


def test_totp_mfa_lifecycle_and_backup_codes(client):
    login_data = login_as(client, "hrmanager@nexus-demo.local")
    token = login_data["access_token"]

    setup_resp = client.post("/api/v1/auth/mfa/setup", headers=auth_headers(token))
    assert setup_resp.status_code == 200
    secret = setup_resp.json()["secret"]
    assert "otpauth://totp/" in setup_resp.json()["provisioning_uri"]

    totp_code = current_totp_code(secret)
    enable_resp = client.post(
        "/api/v1/auth/mfa/enable",
        json={"totp_code": totp_code},
        headers=auth_headers(token),
    )
    assert enable_resp.status_code == 200
    backup_codes = enable_resp.json()["backup_codes"]
    assert len(backup_codes) == 8

    # Next login requires MFA challenge
    chal_resp = client.post(
        "/api/v1/auth/login",
        json={"identifier": "hrmanager@nexus-demo.local", "password": DEMO_PASSWORD},
    )
    assert chal_resp.status_code == 200
    assert chal_resp.json()["status"] == "mfa_required"
    mfa_token = chal_resp.json()["mfa_challenge_token"]

    # Complete with TOTP
    verify_resp = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": mfa_token, "code": current_totp_code(secret)},
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["status"] == "authenticated"

    # Login again and consume a single-use backup code
    chal2 = client.post(
        "/api/v1/auth/login",
        json={"identifier": "hrmanager@nexus-demo.local", "password": DEMO_PASSWORD},
    ).json()
    backup_verify = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": chal2["mfa_challenge_token"], "code": backup_codes[0]},
    )
    assert backup_verify.status_code == 200

    # Reusing same backup code fails
    chal3 = client.post(
        "/api/v1/auth/login",
        json={"identifier": "hrmanager@nexus-demo.local", "password": DEMO_PASSWORD},
    ).json()
    reused = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_challenge_token": chal3["mfa_challenge_token"], "code": backup_codes[0]},
    )
    assert reused.status_code == 401


def test_password_history_and_reset_workflow(client, db_session: Session):
    data = login_as(client, "employee@nexus-demo.local")
    token = data["access_token"]

    # Reusing current password rejected
    reuse_cur = client.post(
        "/api/v1/auth/password/change",
        json={"current_password": DEMO_PASSWORD, "new_password": DEMO_PASSWORD},
        headers=auth_headers(token),
    )
    assert reuse_cur.status_code == 422

    # Change to a strong new password
    new_pw = "StrongerPass#2026!"
    ok = client.post(
        "/api/v1/auth/password/change",
        json={"current_password": DEMO_PASSWORD, "new_password": new_pw},
        headers=auth_headers(token),
    )
    assert ok.status_code == 200

    # Cannot switch back to old password (history check)
    revert = client.post(
        "/api/v1/auth/password/change",
        json={"current_password": new_pw, "new_password": DEMO_PASSWORD},
        headers=auth_headers(token),
    )
    assert revert.status_code == 422

    # Password expiration check
    user = db_session.scalar(select(User).where(User.email == "employee@nexus-demo.local"))
    user.password_expires_at = utc_now() - timedelta(days=1)
    db_session.commit()

    expired = client.post(
        "/api/v1/auth/login",
        json={"identifier": "employee@nexus-demo.local", "password": new_pw},
    )
    assert expired.status_code == 401
    assert expired.json()["error"]["code"] == "PASSWORD_EXPIRED"

    # Password reset flow
    reset_req = client.post(
        "/api/v1/auth/password/reset-request",
        json={"email": "employee@nexus-demo.local"},
    )
    assert reset_req.status_code == 200
    reset_token = reset_req.json()["dev_reset_token_preview"]

    final_pw = "FreshResetPass$2027!"
    confirm = client.post(
        "/api/v1/auth/password/reset-confirm",
        json={"token": reset_token, "new_password": final_pw},
    )
    assert confirm.status_code == 200
    assert login_as(client, "employee@nexus-demo.local", password=final_pw)["status"] == "authenticated"
