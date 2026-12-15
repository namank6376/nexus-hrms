import uuid
from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ForbiddenError, NotFoundError
from app.models.employee import Employee
from app.models.task_performance import PerformanceKPI, TaskItem
from app.permissions.engine import AuthorizationContext
from app.permissions.workforce_scope import (
    can_view_workforce_employee,
    visible_workforce_employee_ids,
)
from app.schemas.task_performance import (
    PerformanceEmployeeOut,
    PerformanceKPICreate,
    TaskCreate,
    TaskItemOut,
    TaskUpdate,
)


TASK_VIEW = "tasks.items:view"
TASK_CREATE = "tasks.items:create"
TASK_EDIT = "tasks.items:edit"
PERFORMANCE_VIEW = "performance.reviews:view"
PERFORMANCE_MANAGE = "performance.reviews:manage"


def _employee_name(employee: Employee) -> str:
    if employee.profile:
        return f"{employee.profile.first_name} {employee.profile.last_name}"
    return employee.employee_id_number


def _task_out(
    task: TaskItem, actor_employee_id: Optional[uuid.UUID] = None
) -> TaskItemOut:
    return TaskItemOut(
        id=str(task.id),
        assigned_employee_id=str(task.assigned_employee_id),
        is_self=task.assigned_employee_id == actor_employee_id,
        employee_name=_employee_name(task.assignee),
        title=task.title,
        description=task.description,
        status=task.status,
        priority=task.priority,
        due_date=task.due_date,
        completed_at=task.completed_at,
        created_at=task.created_at,
    )


def list_tasks(
    db: Session,
    auth_ctx: AuthorizationContext,
    employee_id: Optional[uuid.UUID] = None,
) -> list[TaskItemOut]:
    visible_ids = visible_workforce_employee_ids(auth_ctx, permission_code=TASK_VIEW)
    if employee_id is not None:
        if not can_view_workforce_employee(auth_ctx, employee_id, permission_code=TASK_VIEW):
            raise ForbiddenError(message="You cannot view tasks for this employee.")
        visible_ids = {employee_id}

    query = select(TaskItem).where(TaskItem.organization_id == auth_ctx.organization_id)
    if visible_ids is not None:
        if not visible_ids:
            return []
        query = query.where(TaskItem.assigned_employee_id.in_(visible_ids))
    tasks = db.scalars(
        query.options(
            selectinload(TaskItem.assignee).selectinload(Employee.profile)
        ).order_by(TaskItem.due_date.is_(None), TaskItem.due_date, TaskItem.created_at.desc())
    ).all()
    return [_task_out(task, auth_ctx.actor_employee_id) for task in tasks]


def list_task_assignees(
    db: Session, auth_ctx: AuthorizationContext
) -> list[dict[str, str]]:
    visible_ids = visible_workforce_employee_ids(auth_ctx, permission_code=TASK_CREATE)
    if visible_ids is None:
        query = select(Employee).where(
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
            Employee.employment_status == "active",
        )
    elif not visible_ids:
        return []
    else:
        query = select(Employee).where(
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
            Employee.employment_status == "active",
            Employee.id.in_(visible_ids),
        )
    employees = db.scalars(query.options(selectinload(Employee.profile))).all()
    return [
        {
            "id": str(employee.id),
            "full_name": _employee_name(employee),
            "is_self": employee.id == auth_ctx.actor_employee_id,
        }
        for employee in employees
    ]


def create_task(
    db: Session,
    auth_ctx: AuthorizationContext,
    payload: TaskCreate,
) -> TaskItemOut:
    employee_id = payload.assigned_employee_id or auth_ctx.actor_employee_id
    if employee_id is None or not can_view_workforce_employee(
        auth_ctx, employee_id, permission_code=TASK_CREATE
    ):
        raise ForbiddenError(message="You can only create tasks for yourself or authorized direct reports.")
    employee = db.scalar(
        select(Employee)
        .options(selectinload(Employee.profile))
        .where(
            Employee.id == employee_id,
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
            Employee.employment_status == "active",
        )
    )
    if employee is None:
        raise NotFoundError(message="The task assignee was not found.")

    task = TaskItem(
        organization_id=auth_ctx.organization_id,
        assigned_employee_id=employee_id,
        created_by_user_id=auth_ctx.user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        priority=payload.priority,
        due_date=payload.due_date,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    task.assignee = employee
    return _task_out(task, auth_ctx.actor_employee_id)


def update_task(
    db: Session,
    auth_ctx: AuthorizationContext,
    task_id: uuid.UUID,
    payload: TaskUpdate,
) -> TaskItemOut:
    task = db.scalar(
        select(TaskItem)
        .options(selectinload(TaskItem.assignee).selectinload(Employee.profile))
        .where(TaskItem.id == task_id, TaskItem.organization_id == auth_ctx.organization_id)
    )
    if task is None:
        raise NotFoundError(message="Task not found.")
    if not can_view_workforce_employee(
        auth_ctx, task.assigned_employee_id, permission_code=TASK_EDIT
    ):
        raise ForbiddenError(message="You cannot update this task.")

    updates = payload.model_dump(exclude_unset=True)
    for field, value in updates.items():
        if field == "title" and value is not None:
            value = value.strip()
        if field == "description" and value is not None:
            value = value.strip()
        setattr(task, field, value)
    if "status" in updates:
        task.completed_at = (
            datetime.now(timezone.utc) if task.status == "completed" else None
        )
    db.commit()
    db.refresh(task)
    return _task_out(task, auth_ctx.actor_employee_id)


def get_performance(
    db: Session,
    auth_ctx: AuthorizationContext,
    employee_id: Optional[uuid.UUID] = None,
) -> list[PerformanceEmployeeOut]:
    visible_ids = visible_workforce_employee_ids(
        auth_ctx, permission_code=PERFORMANCE_VIEW
    )
    if employee_id is not None:
        if not can_view_workforce_employee(
            auth_ctx, employee_id, permission_code=PERFORMANCE_VIEW
        ):
            raise ForbiddenError(message="You cannot view performance for this employee.")
        visible_ids = {employee_id}

    query = select(Employee).where(
        Employee.organization_id == auth_ctx.organization_id,
        Employee.is_deleted.is_(False),
    )
    if visible_ids is not None:
        if not visible_ids:
            return []
        query = query.where(Employee.id.in_(visible_ids))
    employees = db.scalars(
        query.options(selectinload(Employee.profile)).order_by(Employee.employee_id_number)
    ).all()
    ids = {employee.id for employee in employees}
    if not ids:
        return []

    tasks = db.scalars(
        select(TaskItem).where(
            TaskItem.organization_id == auth_ctx.organization_id,
            TaskItem.assigned_employee_id.in_(ids),
        )
    ).all()
    kpis = db.scalars(
        select(PerformanceKPI)
        .where(
            PerformanceKPI.organization_id == auth_ctx.organization_id,
            PerformanceKPI.employee_id.in_(ids),
        )
        .order_by(PerformanceKPI.period_start.desc(), PerformanceKPI.created_at.desc())
    ).all()

    tasks_by_employee: dict[uuid.UUID, list[TaskItem]] = {}
    for task in tasks:
        tasks_by_employee.setdefault(task.assigned_employee_id, []).append(task)
    kpis_by_employee: dict[uuid.UUID, list[PerformanceKPI]] = {}
    for kpi in kpis:
        kpis_by_employee.setdefault(kpi.employee_id, []).append(kpi)

    today = date.today()
    result = []
    for employee in employees:
        employee_tasks = tasks_by_employee.get(employee.id, [])
        completed = sum(task.status == "completed" for task in employee_tasks)
        overdue = sum(
            task.status != "completed" and task.due_date is not None and task.due_date < today
            for task in employee_tasks
        )
        total = len(employee_tasks)
        result.append(
            PerformanceEmployeeOut(
                employee_id=str(employee.id),
                employee_name=_employee_name(employee),
                is_self=employee.id == auth_ctx.actor_employee_id,
                task_total=total,
                task_completed=completed,
                task_overdue=overdue,
                task_completion_percent=round(completed / total * 100, 1) if total else 0,
                kpis=[
                    {
                        "id": str(kpi.id),
                        "title": kpi.title,
                        "period_start": kpi.period_start,
                        "period_end": kpi.period_end,
                        "rating": kpi.rating,
                        "target": kpi.target,
                        "actual": kpi.actual,
                        "notes": kpi.notes,
                        "created_at": kpi.created_at,
                    }
                    for kpi in kpis_by_employee.get(employee.id, [])
                ],
            )
        )
    return result


def create_kpi(
    db: Session,
    auth_ctx: AuthorizationContext,
    payload: PerformanceKPICreate,
) -> dict[str, object]:
    employee_id = payload.employee_id
    if not can_view_workforce_employee(
        auth_ctx, employee_id, permission_code=PERFORMANCE_MANAGE
    ):
        raise ForbiddenError(message="You can only manage KPIs for authorized direct reports.")
    employee = db.scalar(
        select(Employee)
        .options(selectinload(Employee.profile))
        .where(
            Employee.id == employee_id,
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
        )
    )
    if employee is None:
        raise NotFoundError(message="The KPI employee was not found.")
    kpi = PerformanceKPI(
        organization_id=auth_ctx.organization_id,
        employee_id=employee_id,
        created_by_user_id=auth_ctx.user.id,
        title=payload.title.strip(),
        period_start=payload.period_start,
        period_end=payload.period_end,
        rating=payload.rating,
        target=payload.target.strip() if payload.target else None,
        actual=payload.actual.strip() if payload.actual else None,
        notes=payload.notes.strip() if payload.notes else None,
    )
    db.add(kpi)
    db.commit()
    db.refresh(kpi)
    return {
        "id": str(kpi.id),
        "title": kpi.title,
        "period_start": kpi.period_start,
        "period_end": kpi.period_end,
        "rating": kpi.rating,
        "target": kpi.target,
        "actual": kpi.actual,
        "notes": kpi.notes,
        "created_at": kpi.created_at,
    }
