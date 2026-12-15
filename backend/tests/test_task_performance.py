from sqlalchemy import select

from app.models.auth import User
from app.models.employee import Employee
from app.permissions.engine import resolve_authorization_context
from tests.conftest import auth_headers, login_as


def test_employee_task_and_performance_access_is_self_scoped(client, db_session):
    login = login_as(client, "employee@nexus-demo.local")
    headers = auth_headers(login["access_token"])
    user = db_session.scalar(select(User).where(User.email == "employee@nexus-demo.local"))
    context = resolve_authorization_context(
        db_session, user, user.primary_organization_id
    )
    other_employee = db_session.scalar(
        select(Employee).where(
            Employee.organization_id == context.organization_id,
            Employee.id != context.actor_employee_id,
            Employee.is_deleted.is_(False),
        )
    )

    created = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={"title": "Prepare weekly report", "priority": "high"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["assigned_employee_id"] == str(context.actor_employee_id)

    tasks = client.get("/api/v1/tasks", headers=headers)
    assert tasks.status_code == 200, tasks.text
    assert {task["assigned_employee_id"] for task in tasks.json()} == {
        str(context.actor_employee_id)
    }

    performance = client.get("/api/v1/performance", headers=headers)
    assert performance.status_code == 200, performance.text
    assert [row["employee_id"] for row in performance.json()] == [
        str(context.actor_employee_id)
    ]

    completed = client.patch(
        f"/api/v1/tasks/{created.json()['id']}",
        headers=headers,
        json={"status": "completed"},
    )
    assert completed.status_code == 200, completed.text
    assert completed.json()["completed_at"] is not None
    updated_performance = client.get("/api/v1/performance", headers=headers)
    assert updated_performance.json()[0]["task_completed"] == 1
    assert updated_performance.json()[0]["task_completion_percent"] == 100

    for path in ("/api/v1/tasks", "/api/v1/performance"):
        response = client.get(
            f"{path}?employee_id={other_employee.id}",
            headers=headers,
        )
        assert response.status_code == 403, response.text

    denied_kpi = client.post(
        "/api/v1/performance/kpis",
        headers=headers,
        json={
            "employee_id": str(context.actor_employee_id),
            "title": "Quarterly quality",
            "period_start": "2026-10-01",
            "period_end": "2026-12-31",
            "rating": 4,
        },
    )
    assert denied_kpi.status_code == 403, denied_kpi.text


def test_manager_can_assign_tasks_and_manage_kpis_only_for_direct_reports(
    client, db_session
):
    login = login_as(client, "manager@nexus-demo.local")
    headers = auth_headers(login["access_token"])
    user = db_session.scalar(select(User).where(User.email == "manager@nexus-demo.local"))
    context = resolve_authorization_context(
        db_session, user, user.primary_organization_id
    )
    assert context.direct_report_employee_ids
    report_id = next(iter(context.direct_report_employee_ids))
    out_of_scope = db_session.scalar(
        select(Employee).where(
            Employee.organization_id == context.organization_id,
            Employee.is_deleted.is_(False),
            Employee.id != context.actor_employee_id,
            Employee.id.not_in(context.direct_report_employee_ids),
        )
    )
    assert out_of_scope is not None

    assigned = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "title": "Review project milestone",
            "assigned_employee_id": str(report_id),
        },
    )
    assert assigned.status_code == 201, assigned.text
    assert assigned.json()["assigned_employee_id"] == str(report_id)

    denied_task = client.post(
        "/api/v1/tasks",
        headers=headers,
        json={
            "title": "Out of scope task",
            "assigned_employee_id": str(out_of_scope.id),
        },
    )
    assert denied_task.status_code == 403, denied_task.text

    kpi = client.post(
        "/api/v1/performance/kpis",
        headers=headers,
        json={
            "employee_id": str(report_id),
            "title": "Quarterly delivery",
            "period_start": "2026-10-01",
            "period_end": "2026-12-31",
            "rating": 4,
            "target": "Complete release plan",
            "actual": "Released on schedule",
        },
    )
    assert kpi.status_code == 201, kpi.text

    denied_kpi = client.post(
        "/api/v1/performance/kpis",
        headers=headers,
        json={
            "employee_id": str(out_of_scope.id),
            "title": "Out of scope KPI",
            "period_start": "2026-10-01",
            "period_end": "2026-12-31",
            "rating": 4,
        },
    )
    assert denied_kpi.status_code == 403, denied_kpi.text

    report_performance = client.get(
        f"/api/v1/performance?employee_id={report_id}",
        headers=headers,
    )
    assert report_performance.status_code == 200, report_performance.text
    assert report_performance.json()[0]["kpis"][0]["title"] == "Quarterly delivery"
    assert report_performance.json()[0]["task_total"] == 1
