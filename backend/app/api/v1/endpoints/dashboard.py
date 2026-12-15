import uuid
from datetime import date
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request, Response
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import require_any_permission, require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.dashboard import ExecutiveDashboardOut
from app.services import dashboard_service as dash_svc

router = APIRouter(prefix="/dashboard", tags=["Executive Dashboard"])


@router.get("/executive", response_model=ExecutiveDashboardOut)
def get_executive_dashboard(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    legal_entity_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    department_id: Optional[uuid.UUID] = None,
    employment_type: Optional[str] = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("overview.dashboard:view")),
    db: Session = Depends(get_db),
):
    return dash_svc.build_executive_dashboard(
        db,
        auth_ctx=auth_ctx,
        date_from=date_from,
        date_to=date_to,
        legal_entity_id=legal_entity_id,
        location_id=location_id,
        department_id=department_id,
        employment_type=employment_type,
    )


@router.get("/export")
def export_executive_dashboard(
    request: Request,
    fmt: str = Query(default="csv", pattern="^(csv|xlsx|pdf)$"),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    legal_entity_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    department_id: Optional[uuid.UUID] = None,
    employment_type: Optional[str] = None,
    auth_ctx: AuthorizationContext = Depends(
        require_any_permission("overview.analytics:export", "reports.analytics:export")
    ),
    db: Session = Depends(get_db),
):
    content, media_type, filename = dash_svc.export_dashboard_report(
        db,
        auth_ctx=auth_ctx,
        fmt=fmt,
        date_from=date_from,
        date_to=date_to,
        legal_entity_id=legal_entity_id,
        location_id=location_id,
        department_id=department_id,
        employment_type=employment_type,
        request_id=getattr(request.state, "request_id", None),
    )
    return Response(
        content=content,
        media_type=media_type,
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
