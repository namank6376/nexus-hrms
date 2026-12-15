import calendar
import uuid
from datetime import date, datetime, timezone
from typing import Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.models.attendance import AttendanceCenterRequest, AttendanceRecord
from app.models.employee import Employee
from app.models.organization import Location
from app.permissions.engine import AuthorizationContext
from app.permissions.workforce_scope import visible_workforce_employee_ids
from app.schemas.attendance import (
    AttendanceCalendarEvent,
    AttendanceCalendarOut,
    AttendanceCenterRequestOut,
    AttendanceRequestDecision,
    LeaveRequestCreate,
    ReimbursementRequestCreate,
    RegularizationRequestCreate,
)
from app.services.audit_service import record_audit_log


_APPROVAL_PERMISSION = {
    "leave": "leave.requests:approve",
    "regularization": "attendance.records:approve",
    "reimbursement": "expenses.claims:approve",
}
_CREATE_PERMISSION = {
    "leave": "leave.requests:create",
    "regularization": "attendance.records:create",
    "reimbursement": "expenses.claims:create",
}


def _visible_employee_ids(
    db: Session,
    auth_ctx: AuthorizationContext,
    *,
    permission_code: str = "attendance.records:view",
) -> set[uuid.UUID]:
    ids = visible_workforce_employee_ids(auth_ctx, permission_code=permission_code)
    if ids is not None:
        if not ids:
            return set()
        return ids

    candidates = db.scalars(
        select(Employee.id).where(
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
        )
    ).all()
    return {
        employee_id
        for employee_id in candidates
        if auth_ctx.has_permission(
            permission_code,
            target_org_id=auth_ctx.organization_id,
            target_employee_id=employee_id,
        )
    }


def _employee_name(employee: Employee) -> str:
    if employee.profile:
        return f"{employee.profile.first_name} {employee.profile.last_name}"
    return employee.user.display_name if employee.user else employee.employee_id_number


def _employee_zone(employee: Employee) -> Optional[ZoneInfo]:
    if employee.location is None:
        return None
    try:
        return ZoneInfo(employee.location.timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValidationAppError(
            "The assigned location has an invalid time zone.",
            code="LOCATION_TIMEZONE_INVALID",
        ) from exc


def _employee_today(employee: Employee) -> date:
    zone = _employee_zone(employee)
    return datetime.now(timezone.utc).astimezone(zone).date() if zone else date.today()


def _request_out(
    row: AttendanceCenterRequest,
    employee: Employee,
    auth_ctx: AuthorizationContext,
) -> AttendanceCenterRequestOut:
    is_reporting_manager = (
        row.status == "pending"
        and employee.id in auth_ctx.direct_report_employee_ids
        and employee.id != auth_ctx.actor_employee_id
    )
    approve_permission = _APPROVAL_PERMISSION[row.request_type]
    reject_permission = (
        approve_permission
        if row.request_type == "reimbursement"
        else approve_permission.rsplit(":", 1)[0] + ":reject"
    )
    return AttendanceCenterRequestOut(
        id=str(row.id),
        employee_id=str(employee.id),
        employee_name=_employee_name(employee),
        request_type=row.request_type,
        status=row.status,
        reason=row.reason,
        leave_type=row.leave_type,
        start_date=row.start_date,
        end_date=row.end_date,
        work_date=row.work_date,
        requested_check_in_at=row.requested_check_in_at,
        requested_check_out_at=row.requested_check_out_at,
        expense_date=row.expense_date,
        expense_category=row.expense_category,
        description=row.description,
        amount=row.amount,
        currency=row.currency,
        reviewed_at=row.reviewed_at,
        review_note=row.review_note,
        created_at=row.created_at,
        can_approve=is_reporting_manager
        and auth_ctx.has_permission(
            approve_permission,
            target_org_id=auth_ctx.organization_id,
            target_employee_id=employee.id,
        ),
        can_reject=is_reporting_manager
        and auth_ctx.has_permission(
            reject_permission,
            target_org_id=auth_ctx.organization_id,
            target_employee_id=employee.id,
        ),
    )


def get_calendar(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    year: int,
    month: int,
    employee_id: Optional[uuid.UUID] = None,
) -> AttendanceCalendarOut:
    visible_ids = _visible_employee_ids(db, auth_ctx)
    if employee_id is not None:
        if employee_id not in visible_ids:
            raise ForbiddenError("You cannot view attendance for this employee.")
        visible_ids = {employee_id}

    first_day = date(year, month, 1)
    last_day = date(year, month, calendar.monthrange(year, month)[1])

    records = db.scalars(
        select(AttendanceRecord)
        .join(Employee, Employee.id == AttendanceRecord.employee_id)
        .options(selectinload(AttendanceRecord.employee).selectinload(Employee.profile))
        .where(
            AttendanceRecord.organization_id == auth_ctx.organization_id,
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
            AttendanceRecord.employee_id.in_(visible_ids),
            AttendanceRecord.work_date.between(first_day, last_day),
        )
        .order_by(AttendanceRecord.work_date, AttendanceRecord.employee_id)
    ).all()
    events = [
        AttendanceCalendarEvent(
            date=record.work_date,
            category="present",
            employee_id=str(record.employee_id),
            employee_name=_employee_name(record.employee),
            details=(
                f"Check-in {record.check_in_at.isoformat()}"
                + (" · checked out" if record.check_out_at else "")
            ),
            status=record.check_in_source,
        )
        for record in records
    ]

    approved_leaves = []
    leave_ids = _visible_employee_ids(
        db, auth_ctx, permission_code="leave.requests:view"
    )
    if leave_ids:
        approved_leaves = db.execute(
            select(AttendanceCenterRequest, Employee)
            .join(Employee, Employee.id == AttendanceCenterRequest.employee_id)
            .options(selectinload(Employee.profile))
            .where(
                AttendanceCenterRequest.organization_id == auth_ctx.organization_id,
                AttendanceCenterRequest.employee_id.in_(visible_ids.intersection(leave_ids)),
                AttendanceCenterRequest.request_type == "leave",
                AttendanceCenterRequest.status == "approved",
                AttendanceCenterRequest.start_date <= last_day,
                AttendanceCenterRequest.end_date >= first_day,
                Employee.is_deleted.is_(False),
            )
        ).all()
    for leave, employee in approved_leaves:
        day = max(first_day, leave.start_date)
        end_day = min(last_day, leave.end_date)
        while day <= end_day:
            events.append(
                AttendanceCalendarEvent(
                    date=day,
                    category="leave",
                    employee_id=str(employee.id),
                    employee_name=_employee_name(employee),
                    details=f"{leave.leave_type or 'Leave'} leave",
                    status=leave.status,
                )
            )
            day = date.fromordinal(day.toordinal() + 1)

    events.sort(key=lambda event: (event.date, event.employee_name, event.category))
    return AttendanceCalendarOut(
        year=year,
        month=month,
        events=events,
        available_categories=["present", "leave"],
        unavailable_categories=["absent", "late", "holiday"],
    )


def list_requests(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    status: Optional[str] = None,
) -> list[AttendanceCenterRequestOut]:
    request_permissions = {
        "leave": "leave.requests:view",
        "regularization": "attendance.records:view",
        "reimbursement": "expenses.claims:view",
    }
    results: list[AttendanceCenterRequestOut] = []
    for request_type, permission_code in request_permissions.items():
        if not auth_ctx.has_permission(
            permission_code,
            target_org_id=auth_ctx.organization_id,
        ):
            continue
        visible_ids = _visible_employee_ids(
            db, auth_ctx, permission_code=permission_code
        )
        if not visible_ids:
            continue
        query = (
            select(AttendanceCenterRequest, Employee)
            .join(Employee, Employee.id == AttendanceCenterRequest.employee_id)
            .options(selectinload(Employee.profile))
            .where(
                AttendanceCenterRequest.organization_id == auth_ctx.organization_id,
                AttendanceCenterRequest.employee_id.in_(visible_ids),
                AttendanceCenterRequest.request_type == request_type,
                Employee.is_deleted.is_(False),
            )
        )
        if status:
            query = query.where(AttendanceCenterRequest.status == status)
        rows = db.execute(
            query.order_by(AttendanceCenterRequest.created_at.desc()).limit(250)
        ).all()
        results.extend(
            _request_out(request, employee, auth_ctx) for request, employee in rows
        )
    return sorted(results, key=lambda request: request.created_at, reverse=True)[:250]


def _assert_request_permission(
    auth_ctx: AuthorizationContext, request_type: str, employee_id: uuid.UUID
) -> None:
    permission = _CREATE_PERMISSION[request_type]
    if not auth_ctx.has_permission(
        permission,
        target_org_id=auth_ctx.organization_id,
        target_employee_id=employee_id,
    ):
        raise ForbiddenError("You cannot submit this request.")


def _create_request(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    request_type: str,
    values: dict,
    request_id: Optional[str],
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> AttendanceCenterRequestOut:
    employee_id = auth_ctx.actor_employee_id
    if employee_id is None:
        raise ForbiddenError("Your account is not linked to an employee record.")
    _assert_request_permission(auth_ctx, request_type, employee_id)

    employee = db.scalar(
        select(Employee)
        .options(
            selectinload(Employee.profile),
            selectinload(Employee.user),
            selectinload(Employee.location),
        )
        .where(
            Employee.id == employee_id,
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
        )
    )
    if employee is None:
        raise NotFoundError("Employee record not found.")

    row = AttendanceCenterRequest(
        organization_id=employee.organization_id,
        employee_id=employee.id,
        request_type=request_type,
        status="pending",
        **values,
    )
    db.add(row)
    db.flush()
    record_audit_log(
        db,
        organization_id=employee.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        event_type=f"{request_type.upper()}_REQUEST_SUBMITTED",
        module="attendance" if request_type != "reimbursement" else "expenses",
        resource_type="attendance_center_request",
        resource_id=str(row.id),
        action="submit",
        after_state={"request_type": request_type, "status": row.status},
    )
    db.commit()
    db.refresh(row)
    return _request_out(row, employee, auth_ctx)


def create_leave_request(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    payload: LeaveRequestCreate,
    request_id: Optional[str],
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> AttendanceCenterRequestOut:
    if auth_ctx.actor_employee_id is None:
        raise ForbiddenError("Your account is not linked to an employee record.")
    employee = db.scalar(
        select(Employee)
        .options(selectinload(Employee.location))
        .where(
            Employee.id == auth_ctx.actor_employee_id,
            Employee.organization_id == auth_ctx.organization_id,
        )
    )
    if employee is not None and payload.start_date < _employee_today(employee):
        raise ValidationAppError("Leave requests cannot start in the past.")
    overlap = db.scalar(
        select(AttendanceCenterRequest.id).where(
            AttendanceCenterRequest.organization_id == auth_ctx.organization_id,
            AttendanceCenterRequest.employee_id == auth_ctx.actor_employee_id,
            AttendanceCenterRequest.request_type == "leave",
            AttendanceCenterRequest.status.in_(("pending", "approved")),
            AttendanceCenterRequest.start_date <= payload.end_date,
            AttendanceCenterRequest.end_date >= payload.start_date,
        )
    )
    if overlap:
        raise ConflictError("This date range overlaps an existing leave request.")
    return _create_request(
        db,
        auth_ctx=auth_ctx,
        request_type="leave",
        values=payload.model_dump(),
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )


def create_regularization_request(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    payload: RegularizationRequestCreate,
    request_id: Optional[str],
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> AttendanceCenterRequestOut:
    employee_id = auth_ctx.actor_employee_id
    if employee_id is None:
        raise ForbiddenError("Your account is not linked to an employee record.")
    employee = db.scalar(
        select(Employee)
        .options(selectinload(Employee.location))
        .where(
            Employee.id == employee_id,
            Employee.organization_id == auth_ctx.organization_id,
        )
    )
    if employee is None:
        raise NotFoundError("Employee record not found.")
    if payload.work_date > _employee_today(employee):
        raise ValidationAppError("Regularization cannot be requested for a future date.")
    zone = _employee_zone(employee)
    if zone is not None:
        for punch in (payload.requested_check_in_at, payload.requested_check_out_at):
            if punch is not None and punch.astimezone(zone).date() != payload.work_date:
                raise ValidationAppError(
                    "Corrected punch times must fall on the requested work date."
                )

    existing = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.organization_id == auth_ctx.organization_id,
            AttendanceRecord.employee_id == employee_id,
            AttendanceRecord.work_date == payload.work_date,
        )
    )
    if existing is None and payload.requested_check_in_at is None:
        raise ConflictError("A corrected check-in time is required when no attendance record exists.")
    duplicate = db.scalar(
        select(AttendanceCenterRequest.id).where(
            AttendanceCenterRequest.organization_id == auth_ctx.organization_id,
            AttendanceCenterRequest.employee_id == employee_id,
            AttendanceCenterRequest.request_type == "regularization",
            AttendanceCenterRequest.work_date == payload.work_date,
            AttendanceCenterRequest.status == "pending",
        )
    )
    if duplicate:
        raise ConflictError("A regularization request is already pending for this date.")
    return _create_request(
        db,
        auth_ctx=auth_ctx,
        request_type="regularization",
        values=payload.model_dump(),
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )


def create_reimbursement_request(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    payload: ReimbursementRequestCreate,
    request_id: Optional[str],
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> AttendanceCenterRequestOut:
    if auth_ctx.actor_employee_id is None:
        raise ForbiddenError("Your account is not linked to an employee record.")
    employee = db.scalar(
        select(Employee)
        .options(selectinload(Employee.location))
        .where(
            Employee.id == auth_ctx.actor_employee_id,
            Employee.organization_id == auth_ctx.organization_id,
        )
    )
    if employee is not None and payload.expense_date > _employee_today(employee):
        raise ValidationAppError("Reimbursement date cannot be in the future.")
    return _create_request(
        db,
        auth_ctx=auth_ctx,
        request_type="reimbursement",
        values=payload.model_dump(),
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
    )


def _apply_regularization(
    db: Session, request: AttendanceCenterRequest, employee: Employee
) -> AttendanceRecord:
    punch_in = request.requested_check_in_at
    punch_out = request.requested_check_out_at
    if punch_in is None and punch_out is None:
        raise ValidationAppError("No corrected punch times were supplied.")

    record = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.organization_id == employee.organization_id,
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.work_date == request.work_date,
        )
    )
    location = employee.location if record is None else None
    if record is None:
        if punch_in is None or location is None:
            raise ConflictError("A corrected check-in and assigned location are required to create attendance.")
        record = AttendanceRecord(
            organization_id=employee.organization_id,
            employee_id=employee.id,
            location_id=location.id,
            work_date=request.work_date,
            check_in_at=punch_in,
            check_in_distance_meters=None,
            check_in_accuracy_meters=None,
            check_in_source="regularization",
        )
        db.add(record)
    else:
        location = db.scalar(
            select(Location).where(
                Location.id == record.location_id,
                Location.organization_id == employee.organization_id,
            )
        )
    if location is not None:
        try:
            zone = ZoneInfo(location.timezone)
        except ZoneInfoNotFoundError as exc:
            raise ValidationAppError(
                "The assigned location has an invalid time zone.",
                code="LOCATION_TIMEZONE_INVALID",
            ) from exc
        local_today = datetime.now(timezone.utc).astimezone(zone).date()
        for punch in (punch_in, punch_out):
            if punch is not None:
                if punch.astimezone(zone).date() != request.work_date:
                    raise ValidationAppError(
                        "Corrected punch times must fall on the requested work date."
                    )
                if punch.astimezone(zone).date() > local_today:
                    raise ValidationAppError("Regularized punch times cannot be in the future.")

    if punch_in is not None:
        if record.check_out_at is not None and record.check_out_at <= punch_in:
            raise ValidationAppError(
                "The corrected check-in must be earlier than the recorded check-out."
            )
        record.check_in_at = punch_in
        record.check_in_distance_meters = None
        record.check_in_accuracy_meters = None
        record.check_in_source = "regularization"
    if punch_out is not None:
        if punch_out <= record.check_in_at:
            raise ValidationAppError("Check-out must be later than the recorded check-in.")
        record.check_out_at = punch_out
        record.check_out_distance_meters = None
        record.check_out_accuracy_meters = None
        record.check_out_source = "regularization"
    return record


def _attendance_snapshot(record: Optional[AttendanceRecord]) -> Optional[dict]:
    if record is None:
        return None
    return {
        "id": str(record.id) if record.id else None,
        "work_date": record.work_date.isoformat(),
        "check_in_at": record.check_in_at.isoformat(),
        "check_in_distance_meters": record.check_in_distance_meters,
        "check_in_accuracy_meters": record.check_in_accuracy_meters,
        "check_in_source": record.check_in_source,
        "check_out_at": record.check_out_at.isoformat() if record.check_out_at else None,
        "check_out_distance_meters": record.check_out_distance_meters,
        "check_out_accuracy_meters": record.check_out_accuracy_meters,
        "check_out_source": record.check_out_source,
    }


def decide_request(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    request_id: uuid.UUID,
    payload: AttendanceRequestDecision,
    audit_request_id: Optional[str],
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> AttendanceCenterRequestOut:
    row = db.scalar(
        select(AttendanceCenterRequest)
        .options(selectinload(AttendanceCenterRequest.employee).selectinload(Employee.profile))
        .where(
            AttendanceCenterRequest.id == request_id,
            AttendanceCenterRequest.organization_id == auth_ctx.organization_id,
        )
    )
    if row is None:
        raise NotFoundError("Attendance request not found.")
    employee = row.employee
    permission = _APPROVAL_PERMISSION[row.request_type]
    if payload.decision == "rejected" and row.request_type != "reimbursement":
        permission = permission.rsplit(":", 1)[0] + ":reject"
    if (
        employee.id not in auth_ctx.direct_report_employee_ids
        or employee.id == auth_ctx.actor_employee_id
        or not auth_ctx.has_permission(
            permission,
            target_org_id=auth_ctx.organization_id,
            target_employee_id=employee.id,
        )
    ):
        raise ForbiddenError("Only the employee's reporting manager can decide this request.")
    if row.status != "pending":
        raise ConflictError("This request has already been reviewed.")

    attendance_before = None
    attendance_after = None
    if payload.decision == "approved" and row.request_type == "regularization":
        prior_record = db.scalar(
            select(AttendanceRecord).where(
                AttendanceRecord.organization_id == employee.organization_id,
                AttendanceRecord.employee_id == employee.id,
                AttendanceRecord.work_date == row.work_date,
            )
        )
        attendance_before = _attendance_snapshot(prior_record)
        updated_record = _apply_regularization(db, row, employee)
        db.flush()
        attendance_after = _attendance_snapshot(updated_record)
    row.status = payload.decision
    row.reviewed_by_user_id = auth_ctx.user.id
    row.reviewed_at = datetime.now(timezone.utc)
    row.review_note = payload.review_note
    record_audit_log(
        db,
        organization_id=row.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=audit_request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        event_type=f"{row.request_type.upper()}_REQUEST_{payload.decision.upper()}",
        module="attendance" if row.request_type != "reimbursement" else "expenses",
        resource_type="attendance_center_request",
        resource_id=str(row.id),
        action=payload.decision,
        before_state={
            "status": "pending",
            "attendance_record": attendance_before,
        },
        after_state={
            "status": payload.decision,
            "employee_id": str(employee.id),
            "attendance_record": attendance_after,
        },
    )
    db.commit()
    db.refresh(row)
    return _request_out(row, employee, auth_ctx)
