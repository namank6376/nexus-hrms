from fastapi import APIRouter

from app.api.v1.endpoints import (
    audit_logs,
    attendance,
    auth,
    dashboard,
    employees,
    health,
    organizations,
    rbac,
    sessions,
    task_performance,
    users,
)

api_router = APIRouter()
api_router.include_router(health.router)
api_router.include_router(auth.router)
api_router.include_router(sessions.router)
api_router.include_router(organizations.router)
api_router.include_router(employees.router)
api_router.include_router(dashboard.router)
api_router.include_router(rbac.router)
api_router.include_router(users.router)
api_router.include_router(audit_logs.router)
api_router.include_router(attendance.router)
api_router.include_router(task_performance.router)
