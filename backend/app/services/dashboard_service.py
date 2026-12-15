import csv
import io
import uuid
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from openpyxl import Workbook
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ForbiddenError, ValidationAppError
from app.models.attendance import AttendanceRecord
from app.models.employee import Employee
from app.models.organization import Organization
from app.permissions.engine import AuthorizationContext
from app.permissions.workforce_scope import (
    can_view_workforce_employee,
    visible_workforce_employee_ids,
)
from app.schemas.dashboard import (
    DistributionItem,
    ExecutiveDashboardOut,
    UpcomingEventItem,
    WorkforceKPIs,
)
from app.services.audit_service import record_audit_log


def _next_occurrence_days(ref_date: date, target_date: date) -> Optional[int]:
    try:
        candidate = target_date.replace(year=ref_date.year)
    except ValueError:
        candidate = date(ref_date.year, 2, 28)
    if candidate < ref_date:
        try:
            candidate = target_date.replace(year=ref_date.year + 1)
        except ValueError:
            candidate = date(ref_date.year + 1, 2, 28)
    delta = (candidate - ref_date).days
    return delta if 0 <= delta <= 30 else None


def _scoped_employees(
    db: Session,
    auth_ctx: AuthorizationContext,
    *,
    legal_entity_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    department_id: Optional[uuid.UUID] = None,
    employment_type: Optional[str] = None,
) -> List[Employee]:
    org_id = auth_ctx.organization_id
    scope = auth_ctx.best_scope("employees.profile:view")
    if not scope:
        return []

    filters = [Employee.organization_id == org_id, Employee.is_deleted.is_(False)]
    visible_ids = visible_workforce_employee_ids(auth_ctx)
    if visible_ids is not None:
        if not visible_ids:
            return []
        filters.append(Employee.id.in_(visible_ids))
    if scope == "location":
        if not auth_ctx.user.default_location_id:
            return []
        filters.append(Employee.location_id == auth_ctx.user.default_location_id)
    elif scope == "department":
        if not auth_ctx.user.default_department_id:
            return []
        filters.append(Employee.department_id == auth_ctx.user.default_department_id)
    elif scope == "direct_reports":
        allowed = set(auth_ctx.direct_report_employee_ids)
        if auth_ctx.actor_employee_id:
            allowed.add(auth_ctx.actor_employee_id)
        if not allowed:
            return []
        filters.append(Employee.id.in_(allowed))
    elif scope == "self":
        if not auth_ctx.actor_employee_id:
            return []
        filters.append(Employee.id == auth_ctx.actor_employee_id)

    if legal_entity_id:
        filters.append(Employee.legal_entity_id == legal_entity_id)
    if location_id:
        filters.append(Employee.location_id == location_id)
    if department_id:
        filters.append(Employee.department_id == department_id)
    if employment_type:
        filters.append(Employee.employment_type == employment_type)

    employees = list(
        db.scalars(
            select(Employee)
            .options(
                selectinload(Employee.profile),
                selectinload(Employee.department),
                selectinload(Employee.location),
            )
            .where(*filters)
        ).all()
    )
    return [
        employee
        for employee in employees
        if can_view_workforce_employee(
            auth_ctx,
            employee.id,
            target_location_id=employee.location_id,
            target_department_id=employee.department_id,
            target_user_id=employee.user_id,
        )
    ]


def build_executive_dashboard(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    legal_entity_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    department_id: Optional[uuid.UUID] = None,
    employment_type: Optional[str] = None,
) -> ExecutiveDashboardOut:
    org = db.scalar(select(Organization).where(Organization.id == auth_ctx.organization_id))
    today = date.today()
    window_start = date_from or (today - timedelta(days=30))
    window_end = date_to or today

    widgets = auth_ctx.allowed_widgets()
    can_view_workforce = auth_ctx.has_permission(
        "employees.profile:view", target_org_id=auth_ctx.organization_id
    )

    out = ExecutiveDashboardOut(
        organization_id=str(auth_ctx.organization_id),
        organization_name=org.name if org else "",
        authorized_widgets=widgets,
        filters_applied={
            "date_from": window_start.isoformat(),
            "date_to": window_end.isoformat(),
            "legal_entity_id": str(legal_entity_id) if legal_entity_id else None,
            "location_id": str(location_id) if location_id else None,
            "department_id": str(department_id) if department_id else None,
            "employment_type": employment_type,
        },
        operational_modules_status={
            "attendance": "Phase 3",
            "overtime": "Phase 4",
            "leave": "Phase 4",
            "payroll": "Phase 5",
            "recruitment": "Phase 6",
            "expenses": "Phase 7",
        },
    )

    if not can_view_workforce:
        return out

    employees = _scoped_employees(
        db,
        auth_ctx,
        legal_entity_id=legal_entity_id,
        location_id=location_id,
        department_id=department_id,
        employment_type=employment_type,
    )

    inactive_statuses = {"suspended", "resigned", "terminated", "retired"}
    active_emps = [e for e in employees if e.employment_status not in inactive_statuses]
    inactive_emps = [e for e in employees if e.employment_status in inactive_statuses]
    new_joiners = [e for e in employees if window_start <= e.joining_date <= window_end]
    probation_emps = [e for e in employees if e.employment_status == "probation"]
    notice_emps = [e for e in employees if e.employment_status == "notice_period"]
    remote_emps = [e for e in active_emps if e.work_mode == "remote"]
    verified_emps = [e for e in employees if e.is_verified]
    exits_in_window = [
        e for e in employees if e.exit_date is not None and window_start <= e.exit_date <= window_end
    ]
    denom = max(1, len(employees))
    attrition_pct = round((len(exits_in_window) / denom) * 100.0, 2)

    attendance_employees = [
        e
        for e in active_emps
        if e.work_mode != "remote"
        and e.location is not None
        and e.location.is_active
        and not e.location.is_deleted
        and e.location.latitude is not None
        and e.location.longitude is not None
    ]
    local_work_dates: Dict[uuid.UUID, date] = {}
    for employee in attendance_employees:
        try:
            local_work_dates[employee.id] = datetime.now(
                ZoneInfo(employee.location.timezone)
            ).date()
        except ZoneInfoNotFoundError as exc:
            raise ValidationAppError(
                f"Invalid time zone configured for location '{employee.location.name}'.",
                code="LOCATION_TIMEZONE_INVALID",
            ) from exc

    attendance_records = []
    if local_work_dates:
        attendance_records = list(
            db.scalars(
                select(AttendanceRecord).where(
                    AttendanceRecord.organization_id == auth_ctx.organization_id,
                    AttendanceRecord.employee_id.in_(local_work_dates),
                    AttendanceRecord.work_date.in_(set(local_work_dates.values())),
                    AttendanceRecord.check_in_at.is_not(None),
                )
            ).all()
        )
    present_employee_ids = {
        record.employee_id
        for record in attendance_records
        if local_work_dates.get(record.employee_id) == record.work_date
    }

    out.kpis = WorkforceKPIs(
        total_workforce=len(employees),
        active_employees=len(active_emps),
        inactive_employees=len(inactive_emps),
        new_joiners=len(new_joiners),
        probation_employees=len(probation_emps),
        notice_period_employees=len(notice_emps),
        employees_working_remotely=len(remote_emps),
        verified_employees=len(verified_emps),
        attrition_rate_percent=attrition_pct,
        employees_present_today=len(present_employee_ids),
        employees_not_checked_in_today=len(attendance_employees) - len(present_employee_ids),
    )

    # Distributions
    dept_counts: Dict[str, tuple[str, int]] = {}
    loc_counts: Dict[str, tuple[str, int]] = {}
    type_counts: Dict[str, int] = {}
    gender_counts: Dict[str, int] = {}
    month_counts: Dict[str, int] = {}

    birthdays: List[UpcomingEventItem] = []
    anniversaries: List[UpcomingEventItem] = []

    for e in employees:
        dept_label = e.department.name if e.department else "Unassigned"
        dept_key = str(e.department_id) if e.department_id else ""
        dept_counts[dept_label] = (dept_key, dept_counts.get(dept_label, (dept_key, 0))[1] + 1)

        loc_label = e.location.name if e.location else "Unassigned"
        loc_key = str(e.location_id) if e.location_id else ""
        loc_counts[loc_label] = (loc_key, loc_counts.get(loc_label, (loc_key, 0))[1] + 1)

        t_label = e.employment_type.replace("_", " ").title()
        type_counts[t_label] = type_counts.get(t_label, 0) + 1

        month_key = e.joining_date.strftime("%Y-%m")
        month_counts[month_key] = month_counts.get(month_key, 0) + 1

        if e.profile:
            if e.profile.diversity_disclosed and e.profile.gender:
                g = e.profile.gender
                gender_counts[g] = gender_counts.get(g, 0) + 1

            full_name = f"{e.profile.first_name} {e.profile.last_name}"
            if e.profile.date_of_birth and e.employment_status not in inactive_statuses:
                days = _next_occurrence_days(today, e.profile.date_of_birth)
                if days is not None:
                    birthdays.append(
                        UpcomingEventItem(
                            employee_id=str(e.id),
                            employee_id_number=e.employee_id_number,
                            full_name=full_name,
                            department_name=e.department.name if e.department else None,
                            location_name=e.location.name if e.location else None,
                            event_date=today + timedelta(days=days),
                            days_until=days,
                        )
                    )

            if e.employment_status not in inactive_statuses and e.joining_date < today:
                days = _next_occurrence_days(today, e.joining_date)
                if days is not None:
                    years = (today + timedelta(days=days)).year - e.joining_date.year
                    if years >= 1:
                        anniversaries.append(
                            UpcomingEventItem(
                                employee_id=str(e.id),
                                employee_id_number=e.employee_id_number,
                                full_name=full_name,
                                department_name=e.department.name if e.department else None,
                                location_name=e.location.name if e.location else None,
                                event_date=today + timedelta(days=days),
                                days_until=days,
                                years_completed=years,
                            )
                        )

    out.department_distribution = sorted(
        [DistributionItem(label=k, key=v[0] or None, count=v[1]) for k, v in dept_counts.items()],
        key=lambda x: x.count,
        reverse=True,
    )
    out.location_distribution = sorted(
        [DistributionItem(label=k, key=v[0] or None, count=v[1]) for k, v in loc_counts.items()],
        key=lambda x: x.count,
        reverse=True,
    )
    out.employment_type_distribution = sorted(
        [DistributionItem(label=k, count=v) for k, v in type_counts.items()],
        key=lambda x: x.count,
        reverse=True,
    )
    # Compute cumulative monthly active headcount for last 6 months from real joining/exit dates
    trend_points: List[DistributionItem] = []
    cur_year, cur_month = today.year, today.month
    for offset in range(5, -1, -1):
        m = cur_month - offset
        y = cur_year
        while m <= 0:
            m += 12
            y -= 1
        # Last day of month (y, m)
        if m == 12:
            month_end = date(y, 12, 31)
        else:
            month_end = date(y, m + 1, 1) - timedelta(days=1)
        eval_cutoff = min(month_end, today)
        headcount_at_point = sum(
            1
            for e in employees
            if e.joining_date <= eval_cutoff and (e.exit_date is None or e.exit_date > eval_cutoff)
        )
        trend_points.append(
            DistributionItem(
                label=date(y, m, 1).strftime("%b %Y"),
                key=f"{y}-{m:02d}",
                count=headcount_at_point,
            )
        )
    out.hiring_trend = trend_points

    # Diversity privacy policy: only display for org/department broad viewers and suppress small-sample groups if < 3 employees total
    scope = auth_ctx.best_scope("employees.profile:view")
    if scope in {"all", "organization"} and len(employees) >= 3:
        out.diversity_analytics = [
            DistributionItem(label=k, count=v) for k, v in sorted(gender_counts.items())
        ]
    else:
        out.diversity_suppressed_reason = "Restricted by workforce diversity privacy threshold."

    out.upcoming_birthdays = sorted(birthdays, key=lambda b: b.days_until)[:10]
    out.upcoming_anniversaries = sorted(anniversaries, key=lambda a: a.days_until)[:10]
    return out


def export_dashboard_report(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    fmt: str,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    legal_entity_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    department_id: Optional[uuid.UUID] = None,
    employment_type: Optional[str] = None,
    request_id: Optional[str] = None,
) -> tuple[bytes, str, str]:
    if not (
        auth_ctx.has_permission("overview.analytics:export", target_org_id=auth_ctx.organization_id)
        or auth_ctx.has_permission("reports.analytics:export", target_org_id=auth_ctx.organization_id)
    ):
        raise ForbiddenError("Missing permission to export dashboard analytics.")

    dash = build_executive_dashboard(
        db,
        auth_ctx=auth_ctx,
        date_from=date_from,
        date_to=date_to,
        legal_entity_id=legal_entity_id,
        location_id=location_id,
        department_id=department_id,
        employment_type=employment_type,
    )

    k = dash.kpis or WorkforceKPIs(
        total_workforce=0,
        active_employees=0,
        inactive_employees=0,
        new_joiners=0,
        probation_employees=0,
        notice_period_employees=0,
        employees_working_remotely=0,
        attrition_rate_percent=0.0,
    )

    rows = [
        ("Organization", dash.organization_name),
        ("Total Workforce", k.total_workforce),
        ("Active Employees", k.active_employees),
        ("Inactive Employees", k.inactive_employees),
        ("New Joiners", k.new_joiners),
        ("On Probation", k.probation_employees),
        ("Notice Period", k.notice_period_employees),
        ("Remote Designated", k.employees_working_remotely),
        ("Attrition Rate (%)", k.attrition_rate_percent),
    ]

    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="DASHBOARD_EXPORTED",
        module="overview",
        resource_type="executive_dashboard",
        action="export",
        after_state={"format": fmt},
    )
    db.commit()

    fmt_l = fmt.lower()
    if fmt_l == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(["Metric", "Value"])
        for label, val in rows:
            writer.writerow([label, val])
        writer.writerow([])
        writer.writerow(["Department", "Headcount"])
        for d in dash.department_distribution:
            writer.writerow([d.label, d.count])
        return (buf.getvalue().encode("utf-8"), "text/csv", "nexus_executive_dashboard.csv")

    if fmt_l == "xlsx":
        wb = Workbook()
        ws = wb.active
        ws.title = "Executive KPIs"
        ws.append(["Metric", "Value"])
        for label, val in rows:
            ws.append([label, val])
        ws_dept = wb.create_sheet("By Department")
        ws_dept.append(["Department", "Headcount"])
        for d in dash.department_distribution:
            ws_dept.append([d.label, d.count])
        ws_loc = wb.create_sheet("By Location")
        ws_loc.append(["Location", "Headcount"])
        for l in dash.location_distribution:
            ws_loc.append([l.label, l.count])
        out_buf = io.BytesIO()
        wb.save(out_buf)
        return (
            out_buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "nexus_executive_dashboard.xlsx",
        )

    if fmt_l == "pdf":
        pdf_buf = io.BytesIO()
        doc = SimpleDocTemplate(pdf_buf, pagesize=letter)
        styles = getSampleStyleSheet()
        elements = [
            Paragraph(f"NEXUS HRMS — Executive Workforce Summary ({dash.organization_name})", styles["Title"]),
            Spacer(1, 12),
            Table([["Metric", "Value"]] + [[a, str(b)] for a, b in rows], colWidths=[240, 220]),
            Spacer(1, 16),
            Paragraph("Department Distribution", styles["Heading2"]),
            Table(
                [["Department", "Headcount"]] + [[d.label, str(d.count)] for d in dash.department_distribution],
                colWidths=[240, 220],
            ),
        ]
        for item in elements:
            if isinstance(item, Table):
                item.setStyle(
                    TableStyle(
                        [
                            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F1B33")),
                            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                            ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                            ("PADDING", (0, 0), (-1, -1), 6),
                        ]
                    )
                )
        doc.build(elements)
        return (pdf_buf.getvalue(), "application/pdf", "nexus_executive_dashboard.pdf")

    raise ForbiddenError("Unsupported export format.")
