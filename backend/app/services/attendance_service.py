import math
from datetime import date, datetime, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.models.attendance import AttendanceRecord
from app.models.employee import Employee
from app.models.organization import Location
from app.permissions.engine import AuthorizationContext
from app.schemas.attendance import AttendancePunchIn, AttendanceTodayOut
from app.services.audit_service import record_audit_log


def _employee_and_location(
    db: Session, auth_ctx: AuthorizationContext
) -> tuple[Employee, Location | None]:
    employee_id = auth_ctx.actor_employee_id
    if employee_id is None:
        raise ForbiddenError("Your account is not linked to an employee record.")
    if not auth_ctx.has_permission(
        "attendance.records:view",
        target_org_id=auth_ctx.organization_id,
        target_employee_id=employee_id,
    ):
        raise ForbiddenError("You cannot view attendance for this employee.")

    employee = db.scalar(
        select(Employee).where(
            Employee.id == employee_id,
            Employee.organization_id == auth_ctx.organization_id,
            Employee.is_deleted.is_(False),
            Employee.employment_status.in_(("active", "probation", "notice_period")),
        )
    )
    if employee is None:
        raise NotFoundError("Active employee record not found.")
    location = None
    if employee.location_id is not None:
        location = db.scalar(
            select(Location).where(
                Location.id == employee.location_id,
                Location.organization_id == auth_ctx.organization_id,
                Location.is_active.is_(True),
                Location.is_deleted.is_(False),
            )
        )
    return employee, location


def _local_work_date(location: Location) -> tuple[datetime, date]:
    try:
        zone = ZoneInfo(location.timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValidationAppError(
            "The assigned location has an invalid time zone.",
            code="LOCATION_TIMEZONE_INVALID",
        ) from exc
    now = datetime.now(timezone.utc)
    return now, now.astimezone(zone).date()


def _distance_meters(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    earth_radius_meters = 6_371_000
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    delta_phi = math.radians(lat2 - lat1)
    delta_lambda = math.radians(lon2 - lon1)
    haversine = (
        math.sin(delta_phi / 2) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2) ** 2
    )
    haversine = min(1.0, max(0.0, haversine))
    return earth_radius_meters * 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))


def _require_geofence(location: Location | None) -> Location:
    if location is None or location.latitude is None or location.longitude is None:
        raise ValidationAppError(
            "Attendance is unavailable until your assigned location has geofence coordinates.",
            code="GEOFENCE_NOT_CONFIGURED",
        )
    return location


def _today_record(
    db: Session, employee: Employee, location: Location
) -> tuple[datetime, date, AttendanceRecord | None]:
    now, work_date = _local_work_date(location)
    record = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.organization_id == employee.organization_id,
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.work_date == work_date,
        )
    )
    return now, work_date, record


def get_my_attendance_today(
    db: Session, *, auth_ctx: AuthorizationContext
) -> AttendanceTodayOut:
    employee, location = _employee_and_location(db, auth_ctx)
    if location is None:
        return AttendanceTodayOut(status="location_unassigned")

    _, work_date = _local_work_date(location)
    record = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.organization_id == employee.organization_id,
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.work_date == work_date,
        )
    )
    configured = location.latitude is not None and location.longitude is not None
    status = (
        "geofence_unconfigured"
        if not configured and record is None
        else "not_checked_in"
        if record is None
        else "checked_out"
        if record.check_out_at is not None
        else "checked_in"
    )
    return AttendanceTodayOut(
        status=status,
        work_date=work_date,
        location_name=location.name,
        geofence_radius_meters=location.geofence_radius_meters if configured else None,
        check_in_at=record.check_in_at if record else None,
        check_in_distance_meters=record.check_in_distance_meters if record else None,
        check_out_at=record.check_out_at if record else None,
        check_out_distance_meters=record.check_out_distance_meters if record else None,
    )


def punch_in(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    payload: AttendancePunchIn,
    request_id: str | None,
    ip_address: str | None,
    user_agent: str | None,
) -> AttendanceTodayOut:
    employee, assigned_location = _employee_and_location(db, auth_ctx)
    if employee.work_mode == "remote":
        raise ForbiddenError("Geofence attendance is only available to onsite or hybrid employees.")
    if not auth_ctx.has_permission(
        "attendance.records:create",
        target_org_id=auth_ctx.organization_id,
        target_employee_id=employee.id,
    ):
        raise ForbiddenError("You cannot record attendance for this employee.")
    location = _require_geofence(assigned_location)
    if location.latitude is None or location.longitude is None:
        raise ValidationAppError("Geofence coordinates are required.", code="GEOFENCE_NOT_CONFIGURED")

    now, work_date = _local_work_date(location)
    distance = _distance_meters(
        payload.latitude,
        payload.longitude,
        float(location.latitude),
        float(location.longitude),
    )
    if distance + payload.accuracy_meters > location.geofence_radius_meters:
        raise ForbiddenError(
            "Your reported location is outside the configured geofence.",
            code="OUTSIDE_GEOFENCE",
            details={
                "distance_meters": round(distance, 1),
                "accuracy_meters": payload.accuracy_meters,
                "geofence_radius_meters": location.geofence_radius_meters,
            },
        )

    existing = db.scalar(
        select(AttendanceRecord).where(
            AttendanceRecord.organization_id == employee.organization_id,
            AttendanceRecord.employee_id == employee.id,
            AttendanceRecord.work_date == work_date,
        )
    )
    if existing is not None:
        raise ConflictError("You have already checked in for this work date.")

    record = AttendanceRecord(
        organization_id=employee.organization_id,
        employee_id=employee.id,
        location_id=location.id,
        work_date=work_date,
        check_in_at=now,
        check_in_distance_meters=round(distance, 1),
        check_in_accuracy_meters=payload.accuracy_meters,
    )
    db.add(record)
    try:
        db.flush()
    except IntegrityError as exc:
        db.rollback()
        raise ConflictError("You have already checked in for this work date.") from exc

    record_audit_log(
        db,
        organization_id=employee.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        event_type="ATTENDANCE_CHECK_IN",
        module="attendance",
        resource_type="attendance_record",
        resource_id=str(record.id),
        action="check_in",
        after_state={
            "work_date": work_date.isoformat(),
            "location_id": str(location.id),
            "distance_meters": round(distance, 1),
            "accuracy_meters": payload.accuracy_meters,
        },
    )
    db.commit()
    return get_my_attendance_today(db, auth_ctx=auth_ctx)


def punch_out(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    payload: AttendancePunchIn,
    request_id: str | None,
    ip_address: str | None,
    user_agent: str | None,
) -> AttendanceTodayOut:
    employee, assigned_location = _employee_and_location(db, auth_ctx)
    if employee.work_mode == "remote":
        raise ForbiddenError("Geofence attendance is only available to onsite or hybrid employees.")
    if not auth_ctx.has_permission(
        "attendance.records:create",
        target_org_id=auth_ctx.organization_id,
        target_employee_id=employee.id,
    ):
        raise ForbiddenError("You cannot record attendance for this employee.")
    location = _require_geofence(assigned_location)
    if location.latitude is None or location.longitude is None:
        raise ValidationAppError("Geofence coordinates are required.", code="GEOFENCE_NOT_CONFIGURED")

    now, work_date, record = _today_record(db, employee, location)
    if record is None:
        raise ConflictError("Check in before checking out.")
    if record.check_out_at is not None:
        raise ConflictError("You have already checked out for this work date.")

    distance = _distance_meters(
        payload.latitude,
        payload.longitude,
        float(location.latitude),
        float(location.longitude),
    )
    if distance + payload.accuracy_meters > location.geofence_radius_meters:
        raise ForbiddenError(
            "Your reported location is outside the configured geofence.",
            code="OUTSIDE_GEOFENCE",
            details={
                "distance_meters": round(distance, 1),
                "accuracy_meters": payload.accuracy_meters,
                "geofence_radius_meters": location.geofence_radius_meters,
            },
        )

    record.check_out_at = now
    record.check_out_distance_meters = round(distance, 1)
    record.check_out_accuracy_meters = payload.accuracy_meters
    record.check_out_source = "geofence"
    record.location_id = location.id
    record_audit_log(
        db,
        organization_id=employee.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        ip_address=ip_address,
        user_agent=user_agent,
        event_type="ATTENDANCE_CHECK_OUT",
        module="attendance",
        resource_type="attendance_record",
        resource_id=str(record.id),
        action="check_out",
        after_state={
            "work_date": work_date.isoformat(),
            "location_id": str(location.id),
            "distance_meters": round(distance, 1),
            "accuracy_meters": payload.accuracy_meters,
        },
    )
    db.commit()
    return get_my_attendance_today(db, auth_ctx=auth_ctx)
