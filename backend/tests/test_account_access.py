from fastapi.testclient import TestClient
import pytest

from app.core.config import settings
from app.db.bootstrap_hr import bootstrap_hr_account
from app.db.seed import seed_development_data
from app.models.organization import Organization
from tests.conftest import auth_headers, login_as


def _submit_request(client: TestClient, email: str = "new.employee@example.com") -> dict:
    response = client.post(
        "/api/v1/auth/account-requests",
        json={
            "organization_code": "NEXUS_GLOBAL",
            "email": email,
            "first_name": "Jamie",
            "last_name": "Employee",
            "phone_number": "+12125550123",
            "message": "I need access to my employee workspace.",
        },
    )
    assert response.status_code == 202, response.text
    return response.json()


def test_hr_can_provision_an_account_access_request(client: TestClient):
    _submit_request(client)
    hr = login_as(client, "hrmanager@nexus-demo.local")
    headers = auth_headers(hr["access_token"])

    requests_response = client.get("/api/v1/users/account-requests", headers=headers)
    assert requests_response.status_code == 200, requests_response.text
    request = requests_response.json()[0]
    assert request["email"] == "new.employee@example.com"
    assert request["status"] == "pending"

    provision_response = client.post(
        f"/api/v1/users/account-requests/{request['id']}/provision",
        headers=headers,
        json={"initial_password": "Workforce@2030", "employee_code": "NX-0501"},
    )
    assert provision_response.status_code == 201, provision_response.text
    provisioned_user = provision_response.json()
    assert provisioned_user["must_change_password"] is True
    assert provisioned_user["employee_code"] == "NX-0501"
    assert provisioned_user["roles"][0]["role_code"] == "employee"

    login_response = client.post(
        "/api/v1/auth/login",
        json={"identifier": "new.employee@example.com", "password": "Workforce@2030"},
    )
    assert login_response.status_code == 200, login_response.text
    assert login_response.json()["context"]["must_change_password"] is True

    remaining = client.get("/api/v1/users/account-requests", headers=headers)
    assert remaining.status_code == 200
    assert remaining.json() == []


def test_account_requests_reject_duplicate_pending_and_are_permission_gated(
    client: TestClient,
):
    _submit_request(client)
    duplicate = client.post(
        "/api/v1/auth/account-requests",
        json={
            "organization_code": "NEXUS_GLOBAL",
            "email": "new.employee@example.com",
            "first_name": "Jamie",
            "last_name": "Employee",
        },
    )
    assert duplicate.status_code == 409

    employee = login_as(client, "employee@nexus-demo.local")
    forbidden = client.get(
        "/api/v1/users/account-requests",
        headers=auth_headers(employee["access_token"]),
    )
    assert forbidden.status_code == 403


def test_hr_can_reject_an_account_access_request(client: TestClient):
    _submit_request(client)
    hr = login_as(client, "hrmanager@nexus-demo.local")
    headers = auth_headers(hr["access_token"])
    account_request = client.get("/api/v1/users/account-requests", headers=headers).json()[0]

    response = client.post(
        f"/api/v1/users/account-requests/{account_request['id']}/reject",
        headers=headers,
        json={"review_note": "Please contact HR to verify your employee record."},
    )
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "rejected"


def test_production_seed_deactivates_demo_accounts(client: TestClient, db_session, monkeypatch):
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "ENABLE_DEMO_MODE", False)

    seed_development_data(db_session)

    response = client.post(
        "/api/v1/auth/login",
        json={"identifier": "employee@nexus-demo.local", "password": "Nexus@2026!Enterprise"},
    )
    assert response.status_code == 401


def test_first_hr_bootstrap_is_limited_to_one_active_hr_manager(
    client: TestClient, db_session, monkeypatch
):
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "ENABLE_DEMO_MODE", False)
    seed_development_data(db_session)

    user = bootstrap_hr_account(
        db_session,
        organization_code="NEXUS_GLOBAL",
        email="first.hr@example.com",
        password="Workforce@2030",
    )
    assert user.must_change_password is True
    assert user.status == "active"

    login_response = client.post(
        "/api/v1/auth/login",
        json={"identifier": user.email, "password": "Workforce@2030"},
    )
    assert login_response.status_code == 200
    assert login_response.json()["context"]["must_change_password"] is True

    with pytest.raises(ValueError, match="active HR manager already exists"):
        bootstrap_hr_account(
            db_session,
            organization_code="NEXUS_GLOBAL",
            email="second.hr@example.com",
            password="Workforce@2030",
        )


def test_first_hr_bootstrap_creates_initial_organization(db_session, monkeypatch):
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "ENABLE_DEMO_MODE", False)
    seed_development_data(db_session)

    user = bootstrap_hr_account(
        db_session,
        organization_code="NX-0101",
        email="first.hr@example.com",
        password="Workforce@2030",
        organization_name="Nexusfly",
    )

    organization = db_session.get(Organization, user.primary_organization_id)
    assert organization is not None
    assert organization.code == "NX-0101"
    assert organization.name == "Nexusfly"
    assert organization.legal_name == "Nexusfly"


def test_first_hr_bootstrap_requires_name_to_create_initial_organization(
    db_session, monkeypatch
):
    monkeypatch.setattr(settings, "ENV", "production")
    monkeypatch.setattr(settings, "ENABLE_DEMO_MODE", False)
    seed_development_data(db_session)

    with pytest.raises(ValueError, match="BOOTSTRAP_HR_ORGANIZATION_NAME"):
        bootstrap_hr_account(
            db_session,
            organization_code="NX-0101",
            email="first.hr@example.com",
            password="Workforce@2030",
        )
