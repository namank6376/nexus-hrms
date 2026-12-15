import hashlib
import io
import json
import re
import secrets
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from openpyxl import Workbook, load_workbook
from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.config import settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationAppError
from app.core.security import decrypt_secret, encrypt_secret, hash_password, utc_now
from app.core.ws_hub import ws_hub
from app.models.auth import PasswordHistory, User, UserOrganizationMembership
from app.models.employee import (
    Designation,
    Employee,
    EmployeeDocument,
    EmployeeProfile,
    EmploymentRecord,
    ReportingRelationship,
)
from app.models.organization import BusinessUnit, Department, LegalEntity, Location, Organization
from app.models.rbac import Role, UserRole
from app.permissions.engine import AuthorizationContext
from app.permissions.workforce_scope import (
    can_view_workforce_employee,
    has_full_workforce_access,
    visible_workforce_employee_ids,
)
from app.schemas.employee import (
    BulkEmployeeActionRequest,
    DesignationCreate,
    EmployeeChangeManagerRequest,
    EmployeeCreate,
    EmployeeDetailOut,
    EmployeeDocumentOut,
    EmployeeOffboardRequest,
    EmployeePromoteRequest,
    EmployeeStatusChangeRequest,
    EmployeeSummaryOut,
    EmployeeTransferRequest,
    EmployeeUpdate,
    EmployeeVerifyRequest,
    EmploymentRecordOut,
    ExcelImportResult,
    ExcelImportRowError,
)
from app.services.audit_service import record_audit_log

ALLOWED_DOC_EXTENSIONS = {".pdf", ".png", ".jpg", ".jpeg", ".doc", ".docx", ".txt", ".csv", ".xlsx"}


def _encrypt_json(data: Optional[Dict[str, Any]]) -> Optional[str]:
    if not data:
        return None
    return encrypt_secret(json.dumps(data))


def _decrypt_json(ciphertext: Optional[str]) -> Optional[Dict[str, Any]]:
    if not ciphertext:
        return None
    try:
        return json.loads(decrypt_secret(ciphertext))
    except Exception:
        return None


def _org_prefix(org_code: str) -> str:
    cleaned = re.sub(r"[^A-Z0-9]", "", org_code.upper())
    return cleaned[:3] if len(cleaned) >= 2 else "EMP"


def generate_next_employee_id(db: Session, organization_id: uuid.UUID) -> str:
    """Generate a unique sequential employee ID scoped cleanly per organization."""
    org = db.scalar(select(Organization).where(Organization.id == organization_id))
    prefix = "NX" if (org and org.code.startswith("NEXUS")) else _org_prefix(org.code if org else "NX")

    existing_emp_codes = db.scalars(
        select(Employee.employee_id_number).where(Employee.organization_id == organization_id)
    ).all()
    existing_user_codes = db.scalars(
        select(User.employee_code).where(
            User.primary_organization_id == organization_id, User.employee_code.is_not(None)
        )
    ).all()

    max_num = 0
    for code in list(existing_emp_codes) + list(existing_user_codes):
        if not code:
            continue
        match = re.search(r"(\d+)$", code)
        if match:
            max_num = max(max_num, int(match.group(1)))

    candidate = f"{prefix}-{max_num + 1:04d}"
    while db.scalar(
        select(Employee.id).where(
            Employee.organization_id == organization_id,
            Employee.employee_id_number == candidate,
        )
    ):
        max_num += 1
        candidate = f"{prefix}-{max_num + 1:04d}"
    return candidate


def _assert_employee_target_in_org(
    db: Session,
    *,
    organization_id: uuid.UUID,
    legal_entity_id: Optional[uuid.UUID] = None,
    business_unit_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    department_id: Optional[uuid.UUID] = None,
    designation_id: Optional[uuid.UUID] = None,
) -> None:
    checks = [
        (LegalEntity, legal_entity_id, "Legal Entity"),
        (BusinessUnit, business_unit_id, "Business Unit"),
        (Location, location_id, "Location"),
        (Department, department_id, "Department"),
        (Designation, designation_id, "Designation"),
    ]
    for model, target_id, label in checks:
        if target_id is not None:
            exists = db.scalar(
                select(model.id).where(
                    model.id == target_id,
                    model.organization_id == organization_id,
                    model.is_deleted.is_(False),
                )
            )
            if not exists:
                raise ValidationAppError(f"{label} not found in this organization.")


def _validate_reporting_cycle(
    db: Session,
    *,
    organization_id: uuid.UUID,
    employee_id: uuid.UUID,
    manager_employee_id: Optional[uuid.UUID],
) -> None:
    if not manager_employee_id:
        return
    if manager_employee_id == employee_id:
        raise ValidationAppError("An employee cannot report to themselves.")

    mgr = db.scalar(
        select(Employee).where(
            Employee.id == manager_employee_id,
            Employee.organization_id == organization_id,
            Employee.is_deleted.is_(False),
        )
    )
    if not mgr:
        raise ValidationAppError("Selected reporting manager does not exist in this organization.")

    visited = {employee_id}
    cursor: Optional[uuid.UUID] = manager_employee_id
    while cursor is not None:
        if cursor in visited:
            raise ValidationAppError("Circular reporting hierarchy detected.")
        visited.add(cursor)
        parent_rel = db.scalar(
            select(ReportingRelationship).where(
                ReportingRelationship.organization_id == organization_id,
                ReportingRelationship.employee_id == cursor,
                ReportingRelationship.relationship_type == "primary",
                ReportingRelationship.is_active.is_(True),
            )
        )
        cursor = parent_rel.manager_employee_id if parent_rel else None


def _set_primary_manager(
    db: Session,
    *,
    organization_id: uuid.UUID,
    employee_id: uuid.UUID,
    manager_employee_id: Optional[uuid.UUID],
    effective_date: date,
) -> Optional[uuid.UUID]:
    _validate_reporting_cycle(
        db,
        organization_id=organization_id,
        employee_id=employee_id,
        manager_employee_id=manager_employee_id,
    )
    current = db.scalar(
        select(ReportingRelationship).where(
            ReportingRelationship.organization_id == organization_id,
            ReportingRelationship.employee_id == employee_id,
            ReportingRelationship.relationship_type == "primary",
            ReportingRelationship.is_active.is_(True),
        )
    )
    prev_mgr_id = current.manager_employee_id if current else None
    if current:
        current.is_active = False
        current.effective_to = effective_date

    if manager_employee_id:
        db.add(
            ReportingRelationship(
                organization_id=organization_id,
                employee_id=employee_id,
                manager_employee_id=manager_employee_id,
                relationship_type="primary",
                effective_from=effective_date,
                is_active=True,
            )
        )
    return prev_mgr_id


def _load_employee_or_404(
    db: Session,
    org_id: uuid.UUID,
    employee_id: uuid.UUID,
    *,
    auth_ctx: AuthorizationContext,
) -> Employee:
    emp = db.scalar(
        select(Employee)
        .execution_options(populate_existing=True)
        .options(
            selectinload(Employee.profile),
            selectinload(Employee.legal_entity),
            selectinload(Employee.business_unit),
            selectinload(Employee.location),
            selectinload(Employee.department),
            selectinload(Employee.designation),
            selectinload(Employee.lifecycle_records),
            selectinload(Employee.documents),
        )
        .where(
            Employee.id == employee_id,
            Employee.organization_id == org_id,
            Employee.is_deleted.is_(False),
        )
    )
    if not emp or not emp.profile:
        raise NotFoundError("Employee not found in this organization.")
    if not can_view_workforce_employee(
        auth_ctx,
        emp.id,
        target_location_id=emp.location_id,
        target_department_id=emp.department_id,
        target_user_id=emp.user_id,
    ):
        raise ForbiddenError("You do not have permission to access this employee.")
    return emp


def _active_manager_map(db: Session, org_id: uuid.UUID) -> Dict[uuid.UUID, Tuple[uuid.UUID, str]]:
    rels = db.scalars(
        select(ReportingRelationship).where(
            ReportingRelationship.organization_id == org_id,
            ReportingRelationship.relationship_type == "primary",
            ReportingRelationship.is_active.is_(True),
        )
    ).all()
    if not rels:
        return {}
    mgr_ids = {r.manager_employee_id for r in rels}
    mgr_profiles = db.execute(
        select(Employee.id, EmployeeProfile.first_name, EmployeeProfile.last_name)
        .join(EmployeeProfile, EmployeeProfile.employee_id == Employee.id)
        .where(Employee.id.in_(mgr_ids))
    ).all()
    names = {row[0]: f"{row[1]} {row[2]}" for row in mgr_profiles}
    return {
        r.employee_id: (r.manager_employee_id, names.get(r.manager_employee_id, ""))
        for r in rels
    }


def _serialize_summary(emp: Employee, mgr_map: Dict[uuid.UUID, Tuple[uuid.UUID, str]]) -> EmployeeSummaryOut:
    p = emp.profile
    mgr = mgr_map.get(emp.id)
    return EmployeeSummaryOut(
        id=emp.id,
        organization_id=emp.organization_id,
        user_id=emp.user_id,
        employee_id_number=emp.employee_id_number,
        full_name=f"{p.first_name} {p.last_name}" if p else emp.employee_id_number,
        work_email=p.work_email if p else "",
        phone_primary=p.phone_primary if p else None,
        legal_entity_id=emp.legal_entity_id,
        legal_entity_name=emp.legal_entity.name if emp.legal_entity else None,
        business_unit_id=emp.business_unit_id,
        business_unit_name=emp.business_unit.name if emp.business_unit else None,
        location_id=emp.location_id,
        location_name=emp.location.name if emp.location else None,
        department_id=emp.department_id,
        department_name=emp.department.name if emp.department else None,
        designation_id=emp.designation_id,
        designation_name=emp.designation.name if emp.designation else None,
        manager_employee_id=mgr[0] if mgr else None,
        manager_name=mgr[1] if mgr else None,
        employment_type=emp.employment_type,
        employment_status=emp.employment_status,
        work_mode=emp.work_mode,
        joining_date=emp.joining_date,
        is_verified=emp.is_verified,
    )


def _can_view_disciplinary(auth_ctx: AuthorizationContext, emp: Employee) -> bool:
    if auth_ctx.actor_employee_id == emp.id or auth_ctx.user.is_super_admin:
        return True
    hr_roles = {"organization_admin", "hr_director", "hr_manager", "hr_executive", "auditor"}
    return bool(set(auth_ctx.role_codes) & hr_roles)


def _serialize_detail(
    db: Session, emp: Employee, auth_ctx: AuthorizationContext
) -> EmployeeDetailOut:
    p = emp.profile
    mgr_map = _active_manager_map(db, emp.organization_id)
    mgr = mgr_map.get(emp.id)
    direct_count = (
        db.scalar(
            select(func.count())
            .select_from(ReportingRelationship)
            .where(
                ReportingRelationship.organization_id == emp.organization_id,
                ReportingRelationship.manager_employee_id == emp.id,
                ReportingRelationship.relationship_type == "primary",
                ReportingRelationship.is_active.is_(True),
            )
        )
        or 0
    )

    comp_allowed = (
        auth_ctx.actor_employee_id == emp.id or has_full_workforce_access(auth_ctx)
    ) and auth_ctx.has_permission(
        "employees.compensation:view",
        target_org_id=emp.organization_id,
        target_location_id=emp.location_id,
        target_department_id=emp.department_id,
        target_user_id=emp.user_id,
        target_employee_id=emp.id,
    )
    disc_allowed = _can_view_disciplinary(auth_ctx, emp)

    lifecycle = sorted(emp.lifecycle_records, key=lambda r: r.created_at, reverse=True)
    docs = sorted(emp.documents, key=lambda d: d.created_at, reverse=True)

    return EmployeeDetailOut(
        id=emp.id,
        organization_id=emp.organization_id,
        user_id=emp.user_id,
        employee_id_number=emp.employee_id_number,
        full_name=f"{p.first_name} {p.last_name}",
        legal_entity_id=emp.legal_entity_id,
        legal_entity_name=emp.legal_entity.name if emp.legal_entity else None,
        business_unit_id=emp.business_unit_id,
        business_unit_name=emp.business_unit.name if emp.business_unit else None,
        location_id=emp.location_id,
        location_name=emp.location.name if emp.location else None,
        department_id=emp.department_id,
        department_name=emp.department.name if emp.department else None,
        designation_id=emp.designation_id,
        designation_name=emp.designation.name if emp.designation else None,
        manager_employee_id=mgr[0] if mgr else None,
        manager_name=mgr[1] if mgr else None,
        direct_reports_count=direct_count,
        employment_type=emp.employment_type,
        employment_status=emp.employment_status,
        work_mode=emp.work_mode,
        joining_date=emp.joining_date,
        probation_period_days=emp.probation_period_days,
        probation_end_date=emp.probation_end_date,
        confirmation_date=emp.confirmation_date,
        exit_date=emp.exit_date,
        notice_period_days=emp.notice_period_days,
        is_verified=emp.is_verified,
        verified_at=emp.verified_at,
        verification_notes=emp.verification_notes,
        first_name=p.first_name,
        middle_name=p.middle_name,
        last_name=p.last_name,
        preferred_name=p.preferred_name,
        gender=p.gender,
        date_of_birth=p.date_of_birth,
        marital_status=p.marital_status,
        nationality=p.nationality,
        blood_group=p.blood_group,
        work_email=p.work_email,
        personal_email=p.personal_email,
        phone_primary=p.phone_primary,
        phone_secondary=p.phone_secondary,
        current_address=p.current_address or {},
        permanent_address=p.permanent_address or {},
        emergency_contacts=p.emergency_contacts or [],
        job_title=p.job_title,
        job_grade=p.job_grade,
        cost_center=p.cost_center,
        work_phone=p.work_phone,
        compensation_authorized=comp_allowed,
        salary_structure=_decrypt_json(p.salary_structure_encrypted) if comp_allowed else None,
        bank_details=_decrypt_json(p.bank_details_encrypted) if comp_allowed else None,
        tax_info=_decrypt_json(p.tax_info_encrypted) if comp_allowed else None,
        statutory_info=_decrypt_json(p.statutory_info_encrypted) if comp_allowed else None,
        documents=[EmployeeDocumentOut.model_validate(d) for d in docs],
        education_details=p.education_details or [],
        experience_history=p.experience_history or [],
        skills_certifications=p.skills_certifications or [],
        performance_history=p.performance_history or [],
        attendance_summary=p.attendance_summary or {},
        leave_summary=p.leave_summary or {},
        payroll_summary=(p.payroll_summary or []) if comp_allowed else [],
        disciplinary_records=(p.disciplinary_records or []) if disc_allowed else None,
        assets_assigned=p.assets_assigned or [],
        lifecycle_history=[EmploymentRecordOut.model_validate(r) for r in lifecycle],
    )


def list_designations(db: Session, org_id: uuid.UUID) -> List[Designation]:
    return list(
        db.scalars(
            select(Designation)
            .where(Designation.organization_id == org_id, Designation.is_deleted.is_(False))
            .order_by(asc(Designation.name))
        ).all()
    )


def create_designation(
    db: Session, *, org_id: uuid.UUID, payload: DesignationCreate, actor: User, request_id: Optional[str] = None
) -> Designation:
    code = payload.code.upper()
    existing = db.scalar(
        select(Designation).where(
            Designation.organization_id == org_id,
            Designation.code == code,
            Designation.is_deleted.is_(False),
        )
    )
    if existing:
        raise ConflictError(f"Designation '{code}' already exists.")

    des = Designation(
        organization_id=org_id,
        code=code,
        name=payload.name.strip(),
        grade_level=payload.grade_level,
        band=payload.band,
        description=payload.description,
    )
    db.add(des)
    db.flush()
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="DESIGNATION_CREATED",
        module="employees",
        resource_type="designation",
        resource_id=str(des.id),
        action="create",
        after_state={"code": des.code, "name": des.name},
    )
    db.commit()
    db.refresh(des)
    return des


def list_employees(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    department_id: Optional[uuid.UUID] = None,
    location_id: Optional[uuid.UUID] = None,
    employment_status: Optional[str] = None,
    employment_type: Optional[str] = None,
    sort_by: str = "joining_date",
    sort_dir: str = "desc",
) -> Tuple[List[EmployeeSummaryOut], int]:
    org_id = auth_ctx.organization_id
    scope = auth_ctx.best_scope("employees.profile:view")
    if not scope:
        raise ForbiddenError("Missing permission: employees.profile:view")

    filters = [Employee.organization_id == org_id, Employee.is_deleted.is_(False)]
    visible_ids = visible_workforce_employee_ids(auth_ctx)
    if visible_ids is not None:
        if not visible_ids:
            return ([], 0)
        filters.append(Employee.id.in_(visible_ids))
    else:
        candidate_ids = db.scalars(
            select(Employee.id).where(
                Employee.organization_id == org_id,
                Employee.is_deleted.is_(False),
            )
        ).all()
        authorized_ids = [
            employee_id
            for employee_id in candidate_ids
            if auth_ctx.has_permission(
                "employees.profile:view",
                target_org_id=org_id,
                target_employee_id=employee_id,
            )
        ]
        if not authorized_ids:
            return ([], 0)
        filters.append(Employee.id.in_(authorized_ids))
    if scope == "location":
        if auth_ctx.user.default_location_id:
            filters.append(Employee.location_id == auth_ctx.user.default_location_id)
        else:
            return ([], 0)
    elif scope == "department":
        if auth_ctx.user.default_department_id:
            filters.append(Employee.department_id == auth_ctx.user.default_department_id)
        else:
            return ([], 0)
    elif scope == "direct_reports":
        allowed_ids = set(auth_ctx.direct_report_employee_ids)
        if auth_ctx.actor_employee_id:
            allowed_ids.add(auth_ctx.actor_employee_id)
        if not allowed_ids:
            return ([], 0)
        filters.append(Employee.id.in_(allowed_ids))
    elif scope == "self":
        if not auth_ctx.actor_employee_id:
            return ([], 0)
        filters.append(Employee.id == auth_ctx.actor_employee_id)

    if department_id:
        filters.append(Employee.department_id == department_id)
    if location_id:
        filters.append(Employee.location_id == location_id)
    if employment_status:
        filters.append(Employee.employment_status == employment_status)
    if employment_type:
        filters.append(Employee.employment_type == employment_type)

    stmt = (
        select(Employee)
        .join(EmployeeProfile, EmployeeProfile.employee_id == Employee.id)
        .options(
            selectinload(Employee.profile),
            selectinload(Employee.legal_entity),
            selectinload(Employee.business_unit),
            selectinload(Employee.location),
            selectinload(Employee.department),
            selectinload(Employee.designation),
        )
        .where(*filters)
    )
    count_stmt = (
        select(func.count())
        .select_from(Employee)
        .join(EmployeeProfile, EmployeeProfile.employee_id == Employee.id)
        .where(*filters)
    )

    if search:
        term = f"%{search.strip()}%"
        search_cond = or_(
            Employee.employee_id_number.ilike(term),
            EmployeeProfile.first_name.ilike(term),
            EmployeeProfile.last_name.ilike(term),
            EmployeeProfile.work_email.ilike(term),
            EmployeeProfile.job_title.ilike(term),
        )
        stmt = stmt.where(search_cond)
        count_stmt = count_stmt.where(search_cond)

    total = db.scalar(count_stmt) or 0
    sort_col = getattr(Employee, sort_by, Employee.joining_date)
    order_expr = asc(sort_col) if sort_dir.lower() == "asc" else desc(sort_col)

    rows = db.scalars(
        stmt.order_by(order_expr).offset((page - 1) * page_size).limit(page_size)
    ).all()
    mgr_map = _active_manager_map(db, org_id)
    return ([_serialize_summary(e, mgr_map) for e in rows], total)


def get_employee_detail(
    db: Session, *, auth_ctx: AuthorizationContext, employee_id: uuid.UUID
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    allowed = auth_ctx.has_permission(
        "employees.profile:view",
        target_org_id=emp.organization_id,
        target_location_id=emp.location_id,
        target_department_id=emp.department_id,
        target_user_id=emp.user_id,
        target_employee_id=emp.id,
    )
    if not allowed:
        raise ForbiddenError("You do not have permission to view this employee profile.")
    return _serialize_detail(db, emp, auth_ctx)


def _create_employee_internal(
    db: Session,
    *,
    org_id: uuid.UUID,
    payload: EmployeeCreate,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Employee:
    _assert_employee_target_in_org(
        db,
        organization_id=org_id,
        legal_entity_id=payload.legal_entity_id,
        business_unit_id=payload.business_unit_id,
        location_id=payload.location_id,
        department_id=payload.department_id,
        designation_id=payload.designation_id,
    )

    email_norm = payload.work_email.strip().lower()
    if db.scalar(
        select(EmployeeProfile.id).where(
            EmployeeProfile.organization_id == org_id,
            EmployeeProfile.work_email == email_norm,
        )
    ):
        raise ConflictError(f"Employee with work email '{email_norm}' already exists.")

    emp_num = (
        payload.employee_id_number.strip().upper()
        if payload.employee_id_number
        else generate_next_employee_id(db, org_id)
    )
    if db.scalar(
        select(Employee.id).where(
            Employee.organization_id == org_id,
            Employee.employee_id_number == emp_num,
        )
    ):
        raise ConflictError(f"Employee ID '{emp_num}' already exists in this organization.")

    # Link existing User by email or provision login account if requested
    linked_user = db.scalar(select(User).where(User.email == email_norm, User.is_deleted.is_(False)))
    if linked_user is None and payload.create_user_account:
        raw_pw = payload.initial_password or f"NxTemp#{secrets.token_hex(4)}!26"
        pw_hash = hash_password(raw_pw)
        now = utc_now()
        linked_user = User(
            primary_organization_id=org_id,
            employee_code=emp_num,
            email=email_norm,
            phone_number=payload.phone_primary,
            first_name=payload.first_name.strip(),
            last_name=payload.last_name.strip(),
            display_name=f"{payload.first_name.strip()} {payload.last_name.strip()}",
            password_hash=pw_hash,
            password_changed_at=now,
            password_expires_at=now + timedelta(days=90),
            must_change_password=payload.initial_password is None,
            default_location_id=payload.location_id,
            default_department_id=payload.department_id,
            employment_status_summary=payload.employment_status,
        )
        db.add(linked_user)
        db.flush()
        db.add(PasswordHistory(user_id=linked_user.id, password_hash=pw_hash))
        db.add(
            UserOrganizationMembership(
                user_id=linked_user.id,
                organization_id=org_id,
                is_default=True,
                status="active",
            )
        )
        emp_role = db.scalar(select(Role).where(Role.code == "employee", Role.organization_id.is_(None)))
        if emp_role:
            db.add(
                UserRole(
                    user_id=linked_user.id,
                    role_id=emp_role.id,
                    organization_id=org_id,
                    scope_type="self",
                    assigned_by_user_id=actor.id,
                )
            )
    elif linked_user is not None:
        if not linked_user.employee_code:
            linked_user.employee_code = emp_num
        if payload.location_id:
            linked_user.default_location_id = payload.location_id
        if payload.department_id:
            linked_user.default_department_id = payload.department_id

    probation_end = (
        payload.joining_date + timedelta(days=payload.probation_period_days)
        if payload.probation_period_days > 0
        else None
    )

    emp = Employee(
        organization_id=org_id,
        user_id=linked_user.id if linked_user else None,
        employee_id_number=emp_num,
        legal_entity_id=payload.legal_entity_id,
        business_unit_id=payload.business_unit_id,
        location_id=payload.location_id,
        department_id=payload.department_id,
        designation_id=payload.designation_id,
        employment_type=payload.employment_type,
        employment_status=payload.employment_status,
        work_mode=payload.work_mode,
        joining_date=payload.joining_date,
        probation_period_days=payload.probation_period_days,
        probation_end_date=probation_end,
        confirmation_date=payload.confirmation_date,
        notice_period_days=payload.notice_period_days,
    )
    db.add(emp)
    db.flush()

    profile = EmployeeProfile(
        organization_id=org_id,
        employee_id=emp.id,
        first_name=payload.first_name.strip(),
        middle_name=payload.middle_name,
        last_name=payload.last_name.strip(),
        gender=payload.gender,
        date_of_birth=payload.date_of_birth,
        nationality=payload.nationality,
        work_email=email_norm,
        phone_primary=payload.phone_primary,
        job_title=payload.job_title,
        job_grade=payload.job_grade,
        cost_center=payload.cost_center,
        salary_structure_encrypted=_encrypt_json(payload.salary_structure),
        bank_details_encrypted=_encrypt_json(payload.bank_details),
        tax_info_encrypted=_encrypt_json(payload.tax_info),
        statutory_info_encrypted=_encrypt_json(payload.statutory_info),
    )
    db.add(profile)

    if payload.manager_employee_id:
        _set_primary_manager(
            db,
            organization_id=org_id,
            employee_id=emp.id,
            manager_employee_id=payload.manager_employee_id,
            effective_date=payload.joining_date,
        )

    db.add(
        EmploymentRecord(
            organization_id=org_id,
            employee_id=emp.id,
            event_type="hire",
            effective_date=payload.joining_date,
            previous_values={},
            new_values={
                "employee_id_number": emp_num,
                "employment_type": payload.employment_type,
                "employment_status": payload.employment_status,
            },
            reason="Initial onboarding / employee creation",
            actor_user_id=actor.id,
        )
    )

    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="EMPLOYEE_CREATED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="create",
        ip_address=ip_address,
        after_state={"employee_id_number": emp_num, "work_email": email_norm},
    )
    return emp


def create_employee(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    payload: EmployeeCreate,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> EmployeeDetailOut:
    if not has_full_workforce_access(auth_ctx):
        raise ForbiddenError("Only HR and Super Admin can create workforce records.")
    emp = _create_employee_internal(
        db,
        org_id=auth_ctx.organization_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=request_id,
        ip_address=ip_address,
    )
    db.commit()
    ws_hub.broadcast_sync(str(auth_ctx.organization_id), {"type": "dashboard_refresh"})
    return _serialize_detail(
        db,
        _load_employee_or_404(
            db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx
        ),
        auth_ctx,
    )


def update_employee(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    payload: EmployeeUpdate,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    if not auth_ctx.has_permission(
        "employees.profile:edit",
        target_org_id=emp.organization_id,
        target_location_id=emp.location_id,
        target_department_id=emp.department_id,
        target_user_id=emp.user_id,
        target_employee_id=emp.id,
    ):
        raise ForbiddenError("You do not have permission to edit this employee.")

    _assert_employee_target_in_org(
        db,
        organization_id=auth_ctx.organization_id,
        legal_entity_id=payload.legal_entity_id,
        business_unit_id=payload.business_unit_id,
        location_id=payload.location_id,
        department_id=payload.department_id,
        designation_id=payload.designation_id,
    )

    updates = payload.model_dump(exclude_unset=True, exclude={"profile"})
    for k, v in updates.items():
        setattr(emp, k, v)

    if payload.profile:
        p = emp.profile
        p_updates = payload.profile.model_dump(exclude_unset=True)
        sensitive_map = {
            "salary_structure": "salary_structure_encrypted",
            "bank_details": "bank_details_encrypted",
            "tax_info": "tax_info_encrypted",
            "statutory_info": "statutory_info_encrypted",
        }
        has_sensitive = any(k in p_updates for k in sensitive_map)
        if has_sensitive and not auth_ctx.has_permission(
            "employees.compensation:view",
            target_org_id=emp.organization_id,
            target_user_id=emp.user_id,
            target_employee_id=emp.id,
        ):
            raise ForbiddenError("Missing permission to modify compensation/bank/statutory fields.")

        for k, col_name in sensitive_map.items():
            if k in p_updates:
                setattr(p, col_name, _encrypt_json(p_updates.pop(k)))
        for k, v in p_updates.items():
            setattr(p, k, v)

        if emp.user:
            emp.user.first_name = p.first_name
            emp.user.last_name = p.last_name
            emp.user.display_name = f"{p.first_name} {p.last_name}"

    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_UPDATED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="edit",
        ip_address=ip_address,
        after_state={"employee_id_number": emp.employee_id_number},
    )
    db.commit()
    ws_hub.broadcast_sync(str(auth_ctx.organization_id), {"type": "dashboard_refresh"})
    return _serialize_detail(
        db,
        _load_employee_or_404(
            db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx
        ),
        auth_ctx,
    )


def transfer_employee(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    payload: EmployeeTransferRequest,
    request_id: Optional[str] = None,
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    _assert_employee_target_in_org(
        db,
        organization_id=auth_ctx.organization_id,
        legal_entity_id=payload.legal_entity_id,
        business_unit_id=payload.business_unit_id,
        location_id=payload.location_id,
        department_id=payload.department_id,
    )

    prev = {
        "legal_entity_id": str(emp.legal_entity_id) if emp.legal_entity_id else None,
        "business_unit_id": str(emp.business_unit_id) if emp.business_unit_id else None,
        "location_id": str(emp.location_id) if emp.location_id else None,
        "department_id": str(emp.department_id) if emp.department_id else None,
    }
    if payload.legal_entity_id is not None:
        emp.legal_entity_id = payload.legal_entity_id
    if payload.business_unit_id is not None:
        emp.business_unit_id = payload.business_unit_id
    if payload.location_id is not None:
        emp.location_id = payload.location_id
        if emp.user:
            emp.user.default_location_id = payload.location_id
    if payload.department_id is not None:
        emp.department_id = payload.department_id
        if emp.user:
            emp.user.default_department_id = payload.department_id

    after = {
        "legal_entity_id": str(emp.legal_entity_id) if emp.legal_entity_id else None,
        "business_unit_id": str(emp.business_unit_id) if emp.business_unit_id else None,
        "location_id": str(emp.location_id) if emp.location_id else None,
        "department_id": str(emp.department_id) if emp.department_id else None,
    }

    db.add(
        EmploymentRecord(
            organization_id=auth_ctx.organization_id,
            employee_id=emp.id,
            event_type="transfer",
            effective_date=payload.effective_date,
            previous_values=prev,
            new_values=after,
            reason=payload.reason,
            actor_user_id=auth_ctx.user.id,
        )
    )
    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_TRANSFERRED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="edit",
        before_state=prev,
        after_state=after,
    )
    db.commit()
    ws_hub.broadcast_sync(str(auth_ctx.organization_id), {"type": "dashboard_refresh"})
    return _serialize_detail(
        db,
        _load_employee_or_404(
            db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx
        ),
        auth_ctx,
    )


def promote_employee(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    payload: EmployeePromoteRequest,
    request_id: Optional[str] = None,
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    _assert_employee_target_in_org(
        db, organization_id=auth_ctx.organization_id, designation_id=payload.designation_id
    )
    prev = {
        "designation_id": str(emp.designation_id) if emp.designation_id else None,
        "job_title": emp.profile.job_title,
        "job_grade": emp.profile.job_grade,
    }
    if payload.designation_id is not None:
        emp.designation_id = payload.designation_id
    if payload.job_title is not None:
        emp.profile.job_title = payload.job_title
    if payload.job_grade is not None:
        emp.profile.job_grade = payload.job_grade
    if payload.new_salary_structure is not None:
        emp.profile.salary_structure_encrypted = _encrypt_json(payload.new_salary_structure)

    after = {
        "designation_id": str(emp.designation_id) if emp.designation_id else None,
        "job_title": emp.profile.job_title,
        "job_grade": emp.profile.job_grade,
    }
    db.add(
        EmploymentRecord(
            organization_id=auth_ctx.organization_id,
            employee_id=emp.id,
            event_type="promotion",
            effective_date=payload.effective_date,
            previous_values=prev,
            new_values=after,
            reason=payload.reason,
            actor_user_id=auth_ctx.user.id,
        )
    )
    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_PROMOTED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="edit",
        before_state=prev,
        after_state=after,
    )
    db.commit()
    return _serialize_detail(
        db,
        _load_employee_or_404(
            db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx
        ),
        auth_ctx,
    )


def change_employee_manager(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    payload: EmployeeChangeManagerRequest,
    request_id: Optional[str] = None,
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    prev_mgr_id = _set_primary_manager(
        db,
        organization_id=auth_ctx.organization_id,
        employee_id=emp.id,
        manager_employee_id=payload.manager_employee_id,
        effective_date=payload.effective_date,
    )
    db.add(
        EmploymentRecord(
            organization_id=auth_ctx.organization_id,
            employee_id=emp.id,
            event_type="manager_change",
            effective_date=payload.effective_date,
            previous_values={"manager_employee_id": str(prev_mgr_id) if prev_mgr_id else None},
            new_values={
                "manager_employee_id": str(payload.manager_employee_id)
                if payload.manager_employee_id
                else None
            },
            reason=payload.reason,
            actor_user_id=auth_ctx.user.id,
        )
    )
    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_MANAGER_CHANGED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="edit",
        after_state={"manager_employee_id": str(payload.manager_employee_id) if payload.manager_employee_id else None},
    )
    db.commit()
    return _serialize_detail(
        db,
        _load_employee_or_404(
            db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx
        ),
        auth_ctx,
    )


def change_employee_status(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    payload: EmployeeStatusChangeRequest,
    request_id: Optional[str] = None,
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    prev = emp.employment_status
    emp.employment_status = payload.employment_status
    if payload.employment_status == "active" and not emp.confirmation_date:
        emp.confirmation_date = payload.effective_date
    if emp.user:
        emp.user.employment_status_summary = payload.employment_status

    db.add(
        EmploymentRecord(
            organization_id=auth_ctx.organization_id,
            employee_id=emp.id,
            event_type="status_change",
            effective_date=payload.effective_date,
            previous_values={"employment_status": prev},
            new_values={"employment_status": payload.employment_status},
            reason=payload.reason,
            actor_user_id=auth_ctx.user.id,
        )
    )
    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_STATUS_CHANGED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="edit",
        before_state={"employment_status": prev},
        after_state={"employment_status": payload.employment_status},
    )
    db.commit()
    ws_hub.broadcast_sync(str(auth_ctx.organization_id), {"type": "dashboard_refresh"})
    return _serialize_detail(
        db,
        _load_employee_or_404(
            db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx
        ),
        auth_ctx,
    )


def verify_employee_profile(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    payload: EmployeeVerifyRequest,
    request_id: Optional[str] = None,
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    emp.is_verified = payload.is_verified
    emp.verified_by_user_id = auth_ctx.user.id if payload.is_verified else None
    emp.verified_at = utc_now() if payload.is_verified else None
    emp.verification_notes = payload.notes

    db.add(
        EmploymentRecord(
            organization_id=auth_ctx.organization_id,
            employee_id=emp.id,
            event_type="verification",
            effective_date=date.today(),
            previous_values={},
            new_values={"is_verified": payload.is_verified},
            reason=payload.notes or "Profile verification updated",
            actor_user_id=auth_ctx.user.id,
        )
    )
    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_PROFILE_VERIFIED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="edit",
        after_state={"is_verified": payload.is_verified},
    )
    db.commit()
    return _serialize_detail(
        db,
        _load_employee_or_404(
            db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx
        ),
        auth_ctx,
    )


def offboard_employee(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    payload: EmployeeOffboardRequest,
    request_id: Optional[str] = None,
) -> EmployeeDetailOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    prev_status = emp.employment_status
    emp.exit_date = payload.exit_date
    emp.notice_period_days = payload.notice_period_days
    emp.employment_status = payload.exit_type if payload.exit_date <= date.today() else "notice_period"
    if emp.user:
        emp.user.employment_status_summary = emp.employment_status
        if payload.suspend_login_immediately:
            emp.user.status = "inactive"

    db.add(
        EmploymentRecord(
            organization_id=auth_ctx.organization_id,
            employee_id=emp.id,
            event_type="offboarding",
            effective_date=payload.exit_date,
            previous_values={"employment_status": prev_status},
            new_values={
                "employment_status": emp.employment_status,
                "exit_date": payload.exit_date.isoformat(),
                "suspend_login": payload.suspend_login_immediately,
            },
            reason=payload.reason,
            actor_user_id=auth_ctx.user.id,
        )
    )
    record_audit_log(
        db,
        organization_id=auth_ctx.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_OFFBOARDED",
        module="employees",
        resource_type="employee",
        resource_id=str(emp.id),
        action="delete",
        before_state={"employment_status": prev_status},
        after_state={"employment_status": emp.employment_status, "exit_date": payload.exit_date.isoformat()},
    )
    db.commit()
    ws_hub.broadcast_sync(str(auth_ctx.organization_id), {"type": "dashboard_refresh"})
    return _serialize_detail(
        db,
        _load_employee_or_404(db, auth_ctx.organization_id, emp.id, auth_ctx=auth_ctx),
        auth_ctx,
    )


def execute_bulk_employee_action(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    payload: BulkEmployeeActionRequest,
    request_id: Optional[str] = None,
) -> int:
    org_id = auth_ctx.organization_id
    employees = db.scalars(
        select(Employee).where(
            Employee.organization_id == org_id,
            Employee.id.in_(payload.employee_ids),
            Employee.is_deleted.is_(False),
        )
    ).all()
    if len(employees) != len(set(payload.employee_ids)):
        raise ValidationAppError("One or more selected employees were not found in this organization.")
    if any(
        not can_view_workforce_employee(
            auth_ctx,
            employee.id,
            target_location_id=employee.location_id,
            target_department_id=employee.department_id,
            target_user_id=employee.user_id,
        )
        for employee in employees
    ):
        raise ForbiddenError("You cannot perform a bulk action on employees outside your workforce scope.")

    _assert_employee_target_in_org(
        db,
        organization_id=org_id,
        department_id=payload.department_id,
        location_id=payload.location_id,
    )

    for emp in employees:
        prev = {}
        after = {}
        if payload.operation == "transfer_department":
            if not payload.department_id:
                raise ValidationAppError("department_id is required for transfer_department.")
            prev = {"department_id": str(emp.department_id) if emp.department_id else None}
            emp.department_id = payload.department_id
            if emp.user:
                emp.user.default_department_id = payload.department_id
            after = {"department_id": str(payload.department_id)}
        elif payload.operation == "transfer_location":
            if not payload.location_id:
                raise ValidationAppError("location_id is required for transfer_location.")
            prev = {"location_id": str(emp.location_id) if emp.location_id else None}
            emp.location_id = payload.location_id
            if emp.user:
                emp.user.default_location_id = payload.location_id
            after = {"location_id": str(payload.location_id)}
        elif payload.operation == "change_status":
            if not payload.employment_status:
                raise ValidationAppError("employment_status is required for change_status.")
            prev = {"employment_status": emp.employment_status}
            emp.employment_status = payload.employment_status
            if emp.user:
                emp.user.employment_status_summary = payload.employment_status
            after = {"employment_status": payload.employment_status}
        elif payload.operation == "change_manager":
            prev_mgr = _set_primary_manager(
                db,
                organization_id=org_id,
                employee_id=emp.id,
                manager_employee_id=payload.manager_employee_id,
                effective_date=payload.effective_date,
            )
            prev = {"manager_employee_id": str(prev_mgr) if prev_mgr else None}
            after = {"manager_employee_id": str(payload.manager_employee_id) if payload.manager_employee_id else None}

        db.add(
            EmploymentRecord(
                organization_id=org_id,
                employee_id=emp.id,
                event_type="bulk_update",
                effective_date=payload.effective_date,
                previous_values=prev,
                new_values=after,
                reason=payload.reason,
                actor_user_id=auth_ctx.user.id,
            )
        )

    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="BULK_EMPLOYEE_OPERATION",
        module="employees",
        resource_type="employee",
        action="edit",
        after_state={"operation": payload.operation, "count": len(employees)},
    )
    db.commit()
    ws_hub.broadcast_sync(str(org_id), {"type": "dashboard_refresh"})
    return len(employees)


def generate_employee_import_template() -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Employees"
    headers = [
        "work_email",
        "first_name",
        "last_name",
        "phone_primary",
        "department_code",
        "location_code",
        "designation_code",
        "employment_type",
        "work_mode",
        "joining_date",
        "gender",
    ]
    ws.append(headers)
    ws.append(
        [
            "alex.rivera@example.com",
            "Alex",
            "Rivera",
            "+12125550199",
            "DEPT-ENG",
            "LOC-NYC-HQ",
            "DES-SWE2",
            "full_time",
            "hybrid",
            date.today().isoformat(),
            "Non-binary",
        ]
    )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def import_employees_from_excel(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    file_bytes: bytes,
    request_id: Optional[str] = None,
) -> ExcelImportResult:
    if not has_full_workforce_access(auth_ctx):
        raise ForbiddenError("Only HR and Super Admin can import workforce records.")
    try:
        wb = load_workbook(io.BytesIO(file_bytes), data_only=True)
    except Exception as exc:
        raise ValidationAppError("Invalid Excel (.xlsx) file.") from exc

    ws = wb.active
    rows_iter = list(ws.iter_rows(values_only=True))
    if len(rows_iter) < 2:
        raise ValidationAppError("Excel sheet contains no employee rows.")

    headers = [str(h).strip().lower() if h is not None else "" for h in rows_iter[0]]
    org_id = auth_ctx.organization_id

    dept_by_code = {
        d.code.upper(): d.id
        for d in db.scalars(
            select(Department).where(Department.organization_id == org_id, Department.is_deleted.is_(False))
        ).all()
    }
    loc_by_code = {
        l.code.upper(): l.id
        for l in db.scalars(
            select(Location).where(Location.organization_id == org_id, Location.is_deleted.is_(False))
        ).all()
    }
    des_by_code = {
        d.code.upper(): d.id
        for d in db.scalars(
            select(Designation).where(Designation.organization_id == org_id, Designation.is_deleted.is_(False))
        ).all()
    }

    errors: List[ExcelImportRowError] = []
    parsed_payloads: List[EmployeeCreate] = []
    seen_emails = set()

    for idx, raw_row in enumerate(rows_iter[1:], start=2):
        if all(cell is None or str(cell).strip() == "" for cell in raw_row):
            continue
        row_dict = {
            headers[i]: (raw_row[i] if i < len(raw_row) else None)
            for i in range(len(headers))
            if headers[i]
        }
        email = str(row_dict.get("work_email") or "").strip().lower()
        first = str(row_dict.get("first_name") or "").strip()
        last = str(row_dict.get("last_name") or "").strip()
        if not email or not first or not last:
            errors.append(
                ExcelImportRowError(
                    row_number=idx,
                    work_email=email or None,
                    message="work_email, first_name, and last_name are required.",
                )
            )
            continue
        if email in seen_emails:
            errors.append(
                ExcelImportRowError(row_number=idx, work_email=email, message="Duplicate email in upload.")
            )
            continue
        seen_emails.add(email)

        dept_code = str(row_dict.get("department_code") or "").strip().upper()
        loc_code = str(row_dict.get("location_code") or "").strip().upper()
        des_code = str(row_dict.get("designation_code") or "").strip().upper()

        dept_id = dept_by_code.get(dept_code) if dept_code else None
        if dept_code and not dept_id:
            errors.append(
                ExcelImportRowError(row_number=idx, work_email=email, message=f"Unknown department_code '{dept_code}'.")
            )
            continue
        loc_id = loc_by_code.get(loc_code) if loc_code else None
        if loc_code and not loc_id:
            errors.append(
                ExcelImportRowError(row_number=idx, work_email=email, message=f"Unknown location_code '{loc_code}'.")
            )
            continue
        des_id = des_by_code.get(des_code) if des_code else None
        if des_code and not des_id:
            errors.append(
                ExcelImportRowError(row_number=idx, work_email=email, message=f"Unknown designation_code '{des_code}'.")
            )
            continue

        join_raw = row_dict.get("joining_date")
        if isinstance(join_raw, datetime):
            join_dt = join_raw.date()
        elif isinstance(join_raw, date):
            join_dt = join_raw
        elif join_raw:
            try:
                join_dt = date.fromisoformat(str(join_raw).strip()[:10])
            except ValueError:
                errors.append(
                    ExcelImportRowError(row_number=idx, work_email=email, message="Invalid joining_date (use YYYY-MM-DD).")
                )
                continue
        else:
            join_dt = date.today()

        emp_type = str(row_dict.get("employment_type") or "full_time").strip().lower()
        work_mode = str(row_dict.get("work_mode") or "onsite").strip().lower()
        try:
            parsed_payloads.append(
                EmployeeCreate(
                    work_email=email,
                    first_name=first,
                    last_name=last,
                    phone_primary=str(row_dict.get("phone_primary")).strip() if row_dict.get("phone_primary") else None,
                    department_id=dept_id,
                    location_id=loc_id,
                    designation_id=des_id,
                    employment_type=emp_type,
                    work_mode=work_mode,
                    joining_date=join_dt,
                    gender=str(row_dict.get("gender")).strip() if row_dict.get("gender") else None,
                )
            )
        except Exception as exc:
            errors.append(ExcelImportRowError(row_number=idx, work_email=email, message=str(exc)))

    if errors:
        return ExcelImportResult(imported_count=0, created_employee_ids=[], errors=errors)

    created_ids: List[str] = []
    try:
        for idx, p in enumerate(parsed_payloads, start=2):
            emp = _create_employee_internal(
                db, org_id=org_id, payload=p, actor=auth_ctx.user, request_id=request_id
            )
            created_ids.append(str(emp.id))
        db.commit()
    except ConflictError as exc:
        db.rollback()
        return ExcelImportResult(
            imported_count=0,
            created_employee_ids=[],
            errors=[ExcelImportRowError(row_number=0, work_email=None, message=exc.message)],
        )

    ws_hub.broadcast_sync(str(org_id), {"type": "dashboard_refresh"})
    return ExcelImportResult(imported_count=len(created_ids), created_employee_ids=created_ids, errors=[])


def upload_employee_document(
    db: Session,
    *,
    auth_ctx: AuthorizationContext,
    employee_id: uuid.UUID,
    title: str,
    document_category: str,
    file_name: str,
    mime_type: str,
    content: bytes,
    request_id: Optional[str] = None,
) -> EmployeeDocumentOut:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    if len(content) == 0 or len(content) > settings.MAX_UPLOAD_SIZE_BYTES:
        raise ValidationAppError("Document size must be between 1 byte and 10 MB.")

    safe_name = Path(file_name or "document.pdf").name
    ext = Path(safe_name).suffix.lower()
    if ext not in ALLOWED_DOC_EXTENSIONS:
        raise ValidationAppError(f"Unsupported file extension '{ext}'.")

    dest_dir = Path(settings.UPLOAD_DIR) / str(emp.organization_id) / str(emp.id)
    dest_dir.mkdir(parents=True, exist_ok=True)
    stored_name = f"{uuid.uuid4().hex}_{re.sub(r'[^A-Za-z0-9._-]', '_', safe_name)}"
    dest_path = dest_dir / stored_name
    dest_path.write_bytes(content)

    checksum = hashlib.sha256(content).hexdigest()
    doc = EmployeeDocument(
        organization_id=emp.organization_id,
        employee_id=emp.id,
        document_category=document_category.strip(),
        title=title.strip(),
        file_name=safe_name,
        mime_type=mime_type or "application/octet-stream",
        file_size_bytes=len(content),
        storage_path=str(dest_path),
        checksum_sha256=checksum,
        uploaded_by_user_id=auth_ctx.user.id,
    )
    db.add(doc)
    db.flush()
    record_audit_log(
        db,
        organization_id=emp.organization_id,
        actor_user_id=auth_ctx.user.id,
        actor_email=auth_ctx.user.email,
        request_id=request_id,
        event_type="EMPLOYEE_DOCUMENT_UPLOADED",
        module="employees",
        resource_type="employee_document",
        resource_id=str(doc.id),
        action="create",
        after_state={"file_name": safe_name, "category": document_category},
    )
    db.commit()
    db.refresh(doc)
    return EmployeeDocumentOut.model_validate(doc)


def get_employee_document_file(
    db: Session, *, auth_ctx: AuthorizationContext, employee_id: uuid.UUID, document_id: uuid.UUID
) -> Tuple[EmployeeDocument, Path]:
    emp = _load_employee_or_404(
        db, auth_ctx.organization_id, employee_id, auth_ctx=auth_ctx
    )
    allowed = auth_ctx.has_permission(
        "employees.profile:view",
        target_org_id=emp.organization_id,
        target_location_id=emp.location_id,
        target_department_id=emp.department_id,
        target_user_id=emp.user_id,
        target_employee_id=emp.id,
    )
    if not allowed:
        raise ForbiddenError("Missing permission to access this employee document.")

    doc = db.scalar(
        select(EmployeeDocument).where(
            EmployeeDocument.id == document_id,
            EmployeeDocument.employee_id == emp.id,
            EmployeeDocument.organization_id == emp.organization_id,
        )
    )
    if not doc:
        raise NotFoundError("Document not found.")
    path = Path(doc.storage_path).resolve()
    upload_root = Path(settings.UPLOAD_DIR).resolve()
    if not str(path).startswith(str(upload_root)) or not path.exists():
        raise NotFoundError("Document file not available on storage.")
    return (doc, path)


def get_organization_hierarchy(db: Session, *, auth_ctx: AuthorizationContext, org_id: uuid.UUID) -> Dict[str, Any]:
    """Return both Corporate Entity/Department hierarchy and Employee Reporting Tree."""
    entities = db.scalars(
        select(LegalEntity).where(LegalEntity.organization_id == org_id, LegalEntity.is_deleted.is_(False))
    ).all()
    locations = db.scalars(
        select(Location).where(Location.organization_id == org_id, Location.is_deleted.is_(False))
    ).all()
    departments = db.scalars(
        select(Department).where(Department.organization_id == org_id, Department.is_deleted.is_(False))
    ).all()
    employees = db.scalars(
        select(Employee)
        .options(
            selectinload(Employee.profile),
            selectinload(Employee.department),
            selectinload(Employee.designation),
            selectinload(Employee.location),
        )
        .where(Employee.organization_id == org_id, Employee.is_deleted.is_(False))
    ).all()
    employees = [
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
    rels = db.scalars(
        select(ReportingRelationship).where(
            ReportingRelationship.organization_id == org_id,
            ReportingRelationship.relationship_type == "primary",
            ReportingRelationship.is_active.is_(True),
        )
    ).all()

    dept_headcount: Dict[uuid.UUID, int] = {}
    loc_headcount: Dict[uuid.UUID, int] = {}
    for e in employees:
        if e.department_id:
            dept_headcount[e.department_id] = dept_headcount.get(e.department_id, 0) + 1
        if e.location_id:
            loc_headcount[e.location_id] = loc_headcount.get(e.location_id, 0) + 1

    # Build Department Tree
    dept_nodes = {
        str(d.id): {
            "id": str(d.id),
            "code": d.code,
            "name": d.name,
            "parent_department_id": str(d.parent_department_id) if d.parent_department_id else None,
            "legal_entity_id": str(d.legal_entity_id) if d.legal_entity_id else None,
            "location_id": str(d.location_id) if d.location_id else None,
            "headcount": dept_headcount.get(d.id, 0),
            "children": [],
        }
        for d in departments
    }
    dept_roots = []
    for node in dept_nodes.values():
        pid = node["parent_department_id"]
        if pid and pid in dept_nodes:
            dept_nodes[pid]["children"].append(node)
        else:
            dept_roots.append(node)

    # Build Employee Reporting Tree
    visible_employee_ids = {employee.id for employee in employees}
    mgr_by_emp = {
        str(r.employee_id): str(r.manager_employee_id)
        for r in rels
        if r.employee_id in visible_employee_ids
        and r.manager_employee_id in visible_employee_ids
    }
    emp_nodes = {
        str(e.id): {
            "id": str(e.id),
            "employee_id_number": e.employee_id_number,
            "full_name": f"{e.profile.first_name} {e.profile.last_name}" if e.profile else e.employee_id_number,
            "designation": e.designation.name if e.designation else (e.profile.job_title if e.profile else None),
            "department": e.department.name if e.department else None,
            "location": e.location.name if e.location else None,
            "employment_status": e.employment_status,
            "manager_employee_id": mgr_by_emp.get(str(e.id)),
            "children": [],
        }
        for e in employees
    }
    reporting_roots = []
    for node in emp_nodes.values():
        mid = node["manager_employee_id"]
        if mid and mid in emp_nodes:
            emp_nodes[mid]["children"].append(node)
        else:
            reporting_roots.append(node)

    return {
        "organization_id": str(org_id),
        "legal_entities": [
            {
                "id": str(le.id),
                "code": le.code,
                "name": le.name,
                "country_code": le.country_code,
                "currency_code": le.currency_code,
            }
            for le in entities
        ],
        "locations": [
            {
                "id": str(loc.id),
                "code": loc.code,
                "name": loc.name,
                "city": loc.city,
                "country_code": loc.country_code,
                "headcount": loc_headcount.get(loc.id, 0),
            }
            for loc in locations
        ],
        "department_tree": dept_roots,
        "reporting_tree": reporting_roots,
    }
