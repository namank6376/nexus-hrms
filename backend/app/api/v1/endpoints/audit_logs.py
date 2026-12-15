from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.models.audit import AuditLog
from app.models.auth import LoginEvent
from app.permissions.dependencies import require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.audit import AuditLogOut
from app.schemas.auth import LoginEventOut
from app.schemas.common import PaginatedResponse

router = APIRouter(prefix="/audit-logs", tags=["Audit & Compliance"])


@router.get("", response_model=PaginatedResponse[AuditLogOut])
def list_audit_logs(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    module: Optional[str] = None,
    outcome: Optional[str] = None,
    search: Optional[str] = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.audit:view")),
    db: Session = Depends(get_db),
):
    filters = [
        or_(
            AuditLog.organization_id == auth_ctx.organization_id,
            AuditLog.organization_id.is_(None),
        )
    ]
    if module:
        filters.append(AuditLog.module == module)
    if outcome:
        filters.append(AuditLog.outcome == outcome)
    if search:
        term = f"%{search.strip()}%"
        filters.append(
            or_(
                AuditLog.event_type.ilike(term),
                AuditLog.actor_email.ilike(term),
                AuditLog.resource_type.ilike(term),
            )
        )

    total = db.scalar(select(func.count()).select_from(AuditLog).where(*filters)) or 0
    rows = db.scalars(
        select(AuditLog)
        .where(*filters)
        .order_by(desc(AuditLog.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse.build(
        [AuditLogOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size
    )


@router.get("/login-events", response_model=PaginatedResponse[LoginEventOut])
def list_org_login_events(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=100),
    suspicious_only: bool = False,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.audit:view")),
    db: Session = Depends(get_db),
):
    filters = [LoginEvent.organization_id == auth_ctx.organization_id]
    if suspicious_only:
        filters.append(LoginEvent.is_suspicious.is_(True))

    total = db.scalar(select(func.count()).select_from(LoginEvent).where(*filters)) or 0
    rows = db.scalars(
        select(LoginEvent)
        .where(*filters)
        .order_by(desc(LoginEvent.created_at))
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return PaginatedResponse.build(
        [LoginEventOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size
    )
