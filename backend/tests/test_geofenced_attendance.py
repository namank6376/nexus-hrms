from sqlalchemy import select

from app.models.employee import Employee
from app.models.organization import Location
from tests.conftest import auth_headers, login_as


def _employee_headers(client):
    login = login_as(client, "employee@nexus-demo.local")
    return auth_headers(login["access_token"]), login["context"]


def test_employee_can_check_in_and_out_inside_assigned_geofence(client):
    headers, _ = _employee_headers(client)
    position = {
        "latitude": 12.9716,
        "longitude": 77.5946,
        "accuracy_meters": 5,
    }

    check_in = client.post("/api/v1/attendance/me/check-in", json=position, headers=headers)
    assert check_in.status_code == 200, check_in.text
    assert check_in.json()["status"] == "checked_in"
    assert check_in.json()["check_in_distance_meters"] == 0
    dashboard = client.get("/api/v1/dashboard/executive", headers=headers)
    assert dashboard.status_code == 200, dashboard.text
    assert dashboard.json()["kpis"]["employees_present_today"] == 1
    assert dashboard.json()["kpis"]["employees_not_checked_in_today"] == 0

    check_out = client.post("/api/v1/attendance/me/check-out", json=position, headers=headers)
    assert check_out.status_code == 200, check_out.text
    assert check_out.json()["status"] == "checked_out"
    assert check_out.json()["check_out_at"] is not None


def test_geofence_blocks_outside_and_duplicate_check_in(client):
    headers, _ = _employee_headers(client)
    outside = client.post(
        "/api/v1/attendance/me/check-in",
        json={"latitude": 13.0, "longitude": 77.6, "accuracy_meters": 5},
        headers=headers,
    )
    assert outside.status_code == 403
    assert outside.json()["error"]["code"] == "OUTSIDE_GEOFENCE"

    position = {"latitude": 12.9716, "longitude": 77.5946, "accuracy_meters": 5}
    assert client.post("/api/v1/attendance/me/check-in", json=position, headers=headers).status_code == 200
    duplicate = client.post("/api/v1/attendance/me/check-in", json=position, headers=headers)
    assert duplicate.status_code == 409


def test_missing_location_coordinates_block_check_in(client, db_session):
    headers, context = _employee_headers(client)
    employee = db_session.scalar(select(Employee).where(Employee.user_id == context["user_id"]))
    location = db_session.scalar(select(Location).where(Location.id == employee.location_id))
    location.latitude = None
    location.longitude = None
    db_session.commit()

    today = client.get("/api/v1/attendance/me/today", headers=headers)
    assert today.status_code == 200
    assert today.json()["status"] == "geofence_unconfigured"

    response = client.post(
        "/api/v1/attendance/me/check-in",
        json={"latitude": 12.9716, "longitude": 77.5946, "accuracy_meters": 5},
        headers=headers,
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "GEOFENCE_NOT_CONFIGURED"
