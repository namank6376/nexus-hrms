import uuid

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.task_performance import (
    PerformanceEmployeeOut,
    PerformanceKPICreate,
    PerformanceKPIOut,
    TaskAssigneeOut,
    TaskCreate,
    TaskItemOut,
    TaskUpdate,
)
from app.services import task_performance_service as service

router = APIRouter(tags=["Tasks and Performance"])


@router.get("/tasks/assignees", response_model=list[TaskAssigneeOut])
def list_task_assignees(
    auth_ctx: AuthorizationContext = Depends(require_permission("tasks.items:create")),
    db: Session = Depends(get_db),
):
    return service.list_task_assignees(db, auth_ctx)


@router.get("/tasks", response_model=list[TaskItemOut])
def list_tasks(
    employee_id: uuid.UUID | None = Query(default=None),
    auth_ctx: AuthorizationContext = Depends(require_permission("tasks.items:view")),
    db: Session = Depends(get_db),
):
    return service.list_tasks(db, auth_ctx, employee_id)


@router.post("/tasks", response_model=TaskItemOut, status_code=201)
def create_task(
    payload: TaskCreate,
    auth_ctx: AuthorizationContext = Depends(require_permission("tasks.items:create")),
    db: Session = Depends(get_db),
):
    return service.create_task(db, auth_ctx, payload)


@router.patch("/tasks/{task_id}", response_model=TaskItemOut)
def update_task(
    task_id: uuid.UUID,
    payload: TaskUpdate,
    auth_ctx: AuthorizationContext = Depends(require_permission("tasks.items:edit")),
    db: Session = Depends(get_db),
):
    return service.update_task(db, auth_ctx, task_id, payload)


@router.get("/performance", response_model=list[PerformanceEmployeeOut])
def get_performance(
    employee_id: uuid.UUID | None = Query(default=None),
    auth_ctx: AuthorizationContext = Depends(
        require_permission("performance.reviews:view")
    ),
    db: Session = Depends(get_db),
):
    return service.get_performance(db, auth_ctx, employee_id)


@router.post("/performance/kpis", response_model=PerformanceKPIOut, status_code=201)
def create_kpi(
    payload: PerformanceKPICreate,
    auth_ctx: AuthorizationContext = Depends(
        require_permission("performance.reviews:manage")
    ),
    db: Session = Depends(get_db),
):
    return service.create_kpi(db, auth_ctx, payload)
