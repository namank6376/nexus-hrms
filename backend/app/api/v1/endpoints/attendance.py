import uuid

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import require_any_permission, require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.attendance import (
    AttendanceCalendarOut,
    AttendanceCenterRequestOut,
    AttendancePunchIn,
    AttendanceRequestDecision,
    AttendanceTodayOut,
    LeaveRequestCreate,
    ReimbursementRequestCreate,
    RegularizationRequestCreate,
)
from app.services import attendance_center_service, attendance_service

router = APIRouter(prefix="/attendance", tags=["Attendance"])


@router.get("/me/today", response_model=AttendanceTodayOut)
def get_my_attendance_today(
    auth_ctx: AuthorizationContext = Depends(require_permission("attendance.records:view")),
    db: Session = Depends(get_db),
):
    return attendance_service.get_my_attendance_today(db, auth_ctx=auth_ctx)


@router.post("/me/check-in", response_model=AttendanceTodayOut)
def check_in(
    payload: AttendancePunchIn,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("attendance.records:create")),
    db: Session = Depends(get_db),
):
    return attendance_service.punch_in(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/me/check-out", response_model=AttendanceTodayOut)
def check_out(
    payload: AttendancePunchIn,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("attendance.records:create")),
    db: Session = Depends(get_db),
):
    return attendance_service.punch_out(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
    )


@router.get("/calendar", response_model=AttendanceCalendarOut)
def get_attendance_calendar(
    year: int = Query(ge=2000, le=2100),
    month: int = Query(ge=1, le=12),
    employee_id: uuid.UUID | None = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("attendance.records:view")),
    db: Session = Depends(get_db),
):
    return attendance_center_service.get_calendar(
        db,
        auth_ctx=auth_ctx,
        year=year,
        month=month,
        employee_id=employee_id,
    )


@router.get("/requests", response_model=list[AttendanceCenterRequestOut])
def list_attendance_requests(
    status: str | None = Query(default=None, pattern="^(pending|approved|rejected)$"),
    auth_ctx: AuthorizationContext = Depends(
        require_any_permission(
            "attendance.records:view",
            "leave.requests:view",
            "expenses.claims:view",
        )
    ),
    db: Session = Depends(get_db),
):
    return attendance_center_service.list_requests(db, auth_ctx=auth_ctx, status=status)


@router.post("/requests/leave", response_model=AttendanceCenterRequestOut, status_code=201)
def create_leave_request(
    payload: LeaveRequestCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("leave.requests:create")),
    db: Session = Depends(get_db),
):
    return attendance_center_service.create_leave_request(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
    )


@router.post(
    "/requests/regularization",
    response_model=AttendanceCenterRequestOut,
    status_code=201,
)
def create_regularization_request(
    payload: RegularizationRequestCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(
        require_permission("attendance.records:create")
    ),
    db: Session = Depends(get_db),
):
    return attendance_center_service.create_regularization_request(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
    )


@router.post(
    "/requests/reimbursement",
    response_model=AttendanceCenterRequestOut,
    status_code=201,
)
def create_reimbursement_request(
    payload: ReimbursementRequestCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(
        require_permission("expenses.claims:create")
    ),
    db: Session = Depends(get_db),
):
    return attendance_center_service.create_reimbursement_request(
        db,
        auth_ctx=auth_ctx,
        payload=payload,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
    )


@router.post("/requests/{request_id}/decision", response_model=AttendanceCenterRequestOut)
def decide_attendance_request(
    request_id: uuid.UUID,
    payload: AttendanceRequestDecision,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(
        require_any_permission(
            "attendance.records:approve",
            "attendance.records:reject",
            "leave.requests:approve",
            "leave.requests:reject",
            "expenses.claims:approve",
        )
    ),
    db: Session = Depends(get_db),
):
    return attendance_center_service.decide_request(
        db,
        auth_ctx=auth_ctx,
        request_id=request_id,
        payload=payload,
        audit_request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
    )
