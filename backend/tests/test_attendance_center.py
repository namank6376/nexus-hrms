from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import select

from app.models.attendance import AttendanceRecord
from app.models.auth import User
from app.models.employee import Employee
from app.permissions.engine import resolve_authorization_context
from tests.conftest import auth_headers, login_as


def test_employee_visibility_and_salary_are_limited_by_workforce_role(client, db_session):
    employee_login = login_as(client, "employee@nexus-demo.local")
    employee_headers = auth_headers(employee_login["access_token"])
    employee_list = client.get(
        "/api/v1/employees?page_size=100", headers=employee_headers
    )
    assert employee_list.status_code == 200, employee_list.text
    assert employee_list.json()["total"] == 1

    payroll_login = login_as(client, "payroll@nexus-demo.local")
    payroll_headers = auth_headers(payroll_login["access_token"])
    payroll_list = client.get("/api/v1/employees?page_size=100", headers=payroll_headers)
    assert payroll_list.status_code == 200, payroll_list.text
    assert payroll_list.json()["total"] == 1

    hr_login = login_as(client, "hrmanager@nexus-demo.local")
    hr_list = client.get(
        "/api/v1/employees?page_size=100",
        headers=auth_headers(hr_login["access_token"]),
    )
    assert hr_list.status_code == 200, hr_list.text
    assert hr_list.json()["total"] == 8

    other_employee = db_session.scalar(
        select(Employee).where(Employee.employee_id_number == "NX-0402")
    )
    response = client.get(
        f"/api/v1/employees/{other_employee.id}",
        headers=employee_headers,
    )
    assert response.status_code == 403

    payroll_user = db_session.scalar(
        select(User).where(User.email == "payroll@nexus-demo.local")
    )
    payroll_context = resolve_authorization_context(
        db_session, payroll_user, payroll_user.primary_organization_id
    )
    own = client.get(
        f"/api/v1/employees/{payroll_context.actor_employee_id}",
        headers=payroll_headers,
    )
    assert own.status_code == 200, own.text
    assert own.json()["compensation_authorized"] is True
    assert payroll_context.actor_employee_id != other_employee.id
    payroll_peer = client.get(
        f"/api/v1/employees/{other_employee.id}",
        headers=payroll_headers,
    )
    assert payroll_peer.status_code == 403


def test_attendance_calendar_is_scoped_to_self_reports_or_hr(client, db_session):
    employee_login = login_as(client, "employee@nexus-demo.local")
    manager_login = login_as(client, "manager@nexus-demo.local")
    hr_login = login_as(client, "hrmanager@nexus-demo.local")
    employee = db_session.scalar(
        select(Employee).where(Employee.employee_id_number == "NX-0401")
    )
    unrelated = db_session.scalar(
        select(Employee).where(Employee.employee_id_number == "NX-0403")
    )
    now = datetime.now(timezone.utc)
    zone = ZoneInfo(employee.location.timezone)
    work_date = datetime.now(zone).date()
    for target in (employee, unrelated):
        db_session.add(
            AttendanceRecord(
                organization_id=target.organization_id,
                employee_id=target.id,
                location_id=target.location_id,
                work_date=work_date,
                check_in_at=now,
                check_in_distance_meters=3.0,
                check_in_accuracy_meters=5.0,
            )
        )
    db_session.commit()
    query = f"?year={work_date.year}&month={work_date.month}"

    self_result = client.get(
        f"/api/v1/attendance/calendar{query}",
        headers=auth_headers(employee_login["access_token"]),
    )
    assert self_result.status_code == 200, self_result.text
    assert {event["employee_id"] for event in self_result.json()["events"]} == {
        str(employee.id)
    }

    manager_result = client.get(
        f"/api/v1/attendance/calendar{query}",
        headers=auth_headers(manager_login["access_token"]),
    )
    assert manager_result.status_code == 200, manager_result.text
    manager_user = db_session.scalar(
        select(User).where(User.email == "manager@nexus-demo.local")
    )
    manager_context = resolve_authorization_context(
        db_session, manager_user, manager_user.primary_organization_id
    )
    manager_ids = {
        str(manager_context.actor_employee_id),
        *(str(employee_id) for employee_id in manager_context.direct_report_employee_ids),
    }
    manager_event_ids = {
        event["employee_id"] for event in manager_result.json()["events"]
    }
    assert manager_event_ids <= manager_ids
    assert str(unrelated.id) not in manager_event_ids

    hr_result = client.get(
        f"/api/v1/attendance/calendar{query}",
        headers=auth_headers(hr_login["access_token"]),
    )
    assert hr_result.status_code == 200, hr_result.text
    assert {event["employee_id"] for event in hr_result.json()["events"]} == {
        str(employee.id),
        str(unrelated.id),
    }


def test_attendance_requests_are_self_service_and_reporting_manager_approved(client, db_session):
    employee_login = login_as(client, "employee@nexus-demo.local")
    manager_login = login_as(client, "manager@nexus-demo.local")
    employee_headers = auth_headers(employee_login["access_token"])
    manager_headers = auth_headers(manager_login["access_token"])

    employee = db_session.scalar(
        select(Employee).where(Employee.employee_id_number == "NX-0401")
    )
    zone = ZoneInfo(employee.location.timezone)
    local_today = datetime.now(zone).date()
    tomorrow = local_today + timedelta(days=1)
    leave = client.post(
        "/api/v1/attendance/requests/leave",
        json={
            "leave_type": "annual",
            "start_date": tomorrow.isoformat(),
            "end_date": tomorrow.isoformat(),
            "reason": "Family commitment",
        },
        headers=employee_headers,
    )
    assert leave.status_code == 201, leave.text

    work_date = local_today - timedelta(days=1)
    check_in = datetime.combine(work_date, time(9, 0), tzinfo=zone).isoformat()
    regularization = client.post(
        "/api/v1/attendance/requests/regularization",
        json={
            "work_date": work_date.isoformat(),
            "requested_check_in_at": check_in,
            "reason": "Missed the mobile check-in.",
        },
        headers=employee_headers,
    )
    assert regularization.status_code == 201, regularization.text

    reimbursement = client.post(
        "/api/v1/attendance/requests/reimbursement",
        json={
            "expense_date": local_today.isoformat(),
            "expense_category": "travel",
            "description": "Taxi to client site",
            "amount": "24.50",
            "currency": "USD",
            "reason": "Required client visit",
        },
        headers=employee_headers,
    )
    assert reimbursement.status_code == 201, reimbursement.text

    own_requests = client.get("/api/v1/attendance/requests", headers=employee_headers)
    assert own_requests.status_code == 200, own_requests.text
    assert len(own_requests.json()) == 3

    for submitted in (leave, regularization, reimbursement):
        decision = client.post(
            f"/api/v1/attendance/requests/{submitted.json()['id']}/decision",
            json={"decision": "approved"},
            headers=manager_headers,
        )
        assert decision.status_code == 200, decision.text
        assert decision.json()["status"] == "approved"

    record = db_session.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.work_date == work_date,
        )
    )
    assert record is not None
    assert record.check_in_source == "regularization"
    assert record.check_in_distance_meters is None

    calendar = client.get(
        f"/api/v1/attendance/calendar?year={tomorrow.year}&month={tomorrow.month}",
        headers=employee_headers,
    )
    assert calendar.status_code == 200, calendar.text
    assert any(
        event["date"] == tomorrow.isoformat() and event["category"] == "leave"
        for event in calendar.json()["events"]
    )

    forbidden_decision = client.post(
        f"/api/v1/attendance/requests/{leave.json()['id']}/decision",
        json={"decision": "rejected"},
        headers=employee_headers,
    )
    assert forbidden_decision.status_code == 403
