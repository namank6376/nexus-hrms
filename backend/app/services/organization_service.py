import uuid
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple, Type, TypeVar

from sqlalchemy import asc, desc, func, or_, select
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError, ValidationAppError
from app.core.security import utc_now
from app.models.auth import LoginEvent, User, UserOrganizationMembership, UserSession
from app.models.organization import (
    BusinessUnit,
    Department,
    LegalEntity,
    Location,
    Organization,
    default_security_policy,
    default_sso_config,
)
from app.models.rbac import Role
from app.schemas.organization import (
    BusinessUnitCreate,
    BusinessUnitUpdate,
    DepartmentCreate,
    DepartmentUpdate,
    LegalEntityCreate,
    LegalEntityUpdate,
    LocationCreate,
    LocationUpdate,
    OrganizationCreate,
    OrganizationSummaryOut,
    OrganizationUpdate,
)
from app.services.audit_service import record_audit_log

ModelT = TypeVar("ModelT", LegalEntity, BusinessUnit, Location, Department)


def _paginate_org_scoped(
    db: Session,
    model: Type[ModelT],
    *,
    organization_id: uuid.UUID,
    page: int = 1,
    page_size: int = 20,
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    is_active: Optional[bool] = None,
) -> Tuple[List[ModelT], int]:
    filters = [model.organization_id == organization_id, model.is_deleted.is_(False)]
    if is_active is not None:
        filters.append(model.is_active.is_(is_active))
    if search:
        term = f"%{search.strip()}%"
        filters.append(or_(model.name.ilike(term), model.code.ilike(term)))

    total = db.scalar(select(func.count()).select_from(model).where(*filters)) or 0
    sort_col = getattr(model, sort_by, model.created_at)
    order_expr = asc(sort_col) if sort_dir.lower() == "asc" else desc(sort_col)

    rows = list(
        db.scalars(
            select(model)
            .where(*filters)
            .order_by(order_expr)
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return (rows, total)


def _get_org_scoped_or_404(
    db: Session, model: Type[ModelT], *, organization_id: uuid.UUID, entity_id: uuid.UUID, label: str
) -> ModelT:
    obj = db.scalar(
        select(model).where(
            model.id == entity_id,
            model.organization_id == organization_id,
            model.is_deleted.is_(False),
        )
    )
    if not obj:
        raise NotFoundError(f"{label} not found in this organization.")
    return obj


def _assert_unique_code(
    db: Session,
    model: Type[ModelT],
    *,
    organization_id: uuid.UUID,
    code: str,
    label: str,
) -> None:
    existing = db.scalar(
        select(model).where(
            model.organization_id == organization_id,
            model.code == code.upper(),
            model.is_deleted.is_(False),
        )
    )
    if existing:
        raise ConflictError(f"{label} with code '{code.upper()}' already exists.")


def _soft_delete_org_entity(
    db: Session,
    model: Type[ModelT],
    *,
    organization_id: uuid.UUID,
    entity_id: uuid.UUID,
    label: str,
    resource_type: str,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    obj = _get_org_scoped_or_404(db, model, organization_id=organization_id, entity_id=entity_id, label=label)
    obj.is_deleted = True
    obj.deleted_at = utc_now()
    obj.is_active = False
    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type=f"{resource_type.upper()}_DELETED",
        module="organization",
        resource_type=resource_type,
        resource_id=str(entity_id),
        action="delete",
        ip_address=ip_address,
        before_state={"code": obj.code, "name": obj.name},
    )
    db.commit()


def list_organizations_for_user(
    db: Session, *, user: User, page: int = 1, page_size: int = 20, search: Optional[str] = None
) -> Tuple[List[Organization], int]:
    filters = [Organization.is_deleted.is_(False)]
    if not user.is_super_admin:
        filters.append(
            Organization.id.in_(
                select(UserOrganizationMembership.organization_id).where(
                    UserOrganizationMembership.user_id == user.id,
                    UserOrganizationMembership.status == "active",
                )
            )
        )
    if search:
        term = f"%{search.strip()}%"
        filters.append(or_(Organization.name.ilike(term), Organization.code.ilike(term)))

    total = db.scalar(select(func.count()).select_from(Organization).where(*filters)) or 0
    rows = list(
        db.scalars(
            select(Organization)
            .where(*filters)
            .order_by(asc(Organization.name))
            .offset((page - 1) * page_size)
            .limit(page_size)
        ).all()
    )
    return (rows, total)


def create_organization(
    db: Session,
    *,
    payload: OrganizationCreate,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Organization:
    code = payload.code.upper()
    if db.scalar(select(Organization).where(Organization.code == code)):
        raise ConflictError(f"Organization with code '{code}' already exists.")

    org = Organization(
        code=code,
        name=payload.name.strip(),
        legal_name=payload.legal_name.strip(),
        industry=payload.industry,
        country_code=payload.country_code.upper(),
        default_currency=payload.default_currency.upper(),
        default_timezone=payload.default_timezone,
        default_language=payload.default_language,
        security_policy=default_security_policy(),
        sso_config=default_sso_config(),
    )
    db.add(org)
    db.flush()

    # Grant creator membership
    db.add(
        UserOrganizationMembership(
            user_id=actor.id,
            organization_id=org.id,
            is_default=False,
            status="active",
        )
    )
    record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="ORGANIZATION_CREATED",
        module="organization",
        resource_type="organization",
        resource_id=str(org.id),
        action="create",
        ip_address=ip_address,
        after_state={"code": org.code, "name": org.name},
    )
    db.commit()
    db.refresh(org)
    return org


def get_organization(db: Session, org_id: uuid.UUID) -> Organization:
    org = db.scalar(select(Organization).where(Organization.id == org_id, Organization.is_deleted.is_(False)))
    if not org:
        raise NotFoundError("Organization not found.")
    return org


def update_organization(
    db: Session,
    *,
    org_id: uuid.UUID,
    payload: OrganizationUpdate,
    actor: User,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Organization:
    org = get_organization(db, org_id)
    before = {
        "name": org.name,
        "status": org.status,
        "security_policy": org.security_policy,
    }
    updates = payload.model_dump(exclude_unset=True)
    if "security_policy" in updates and updates["security_policy"] is not None:
        merged = dict(org.security_policy or {})
        merged.update(updates.pop("security_policy"))
        org.security_policy = merged
    if "sso_config" in updates and updates["sso_config"] is not None:
        merged_sso = dict(org.sso_config or {})
        merged_sso.update(updates.pop("sso_config"))
        org.sso_config = merged_sso
    for field_name, val in updates.items():
        setattr(org, field_name, val)

    record_audit_log(
        db,
        organization_id=org.id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="ORGANIZATION_UPDATED",
        module="organization",
        resource_type="organization",
        resource_id=str(org.id),
        action="edit",
        ip_address=ip_address,
        before_state=before,
        after_state={"name": org.name, "status": org.status, "security_policy": org.security_policy},
    )
    db.commit()
    db.refresh(org)
    return org


# Legal Entities
def list_legal_entities(db: Session, org_id: uuid.UUID, **kwargs) -> Tuple[List[LegalEntity], int]:
    return _paginate_org_scoped(db, LegalEntity, organization_id=org_id, **kwargs)


def create_legal_entity(
    db: Session, *, org_id: uuid.UUID, payload: LegalEntityCreate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> LegalEntity:
    _assert_unique_code(db, LegalEntity, organization_id=org_id, code=payload.code, label="Legal Entity")
    entity = LegalEntity(
        organization_id=org_id,
        parent_entity_id=payload.parent_entity_id,
        code=payload.code.upper(),
        name=payload.name.strip(),
        registration_number=payload.registration_number,
        tax_id=payload.tax_id,
        country_code=payload.country_code.upper(),
        currency_code=payload.currency_code.upper(),
        fiscal_year_start_month=payload.fiscal_year_start_month,
        address=payload.address,
    )
    db.add(entity)
    db.flush()
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="LEGAL_ENTITY_CREATED",
        module="organization",
        resource_type="legal_entity",
        resource_id=str(entity.id),
        action="create",
        ip_address=ip_address,
        after_state={"code": entity.code, "name": entity.name, "country": entity.country_code},
    )
    db.commit()
    db.refresh(entity)
    return entity


def update_legal_entity(
    db: Session, *, org_id: uuid.UUID, entity_id: uuid.UUID, payload: LegalEntityUpdate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> LegalEntity:
    obj = _get_org_scoped_or_404(db, LegalEntity, organization_id=org_id, entity_id=entity_id, label="Legal Entity")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="LEGAL_ENTITY_UPDATED",
        module="organization",
        resource_type="legal_entity",
        resource_id=str(obj.id),
        action="edit",
        ip_address=ip_address,
        after_state={"name": obj.name, "is_active": obj.is_active},
    )
    db.commit()
    db.refresh(obj)
    return obj


def delete_legal_entity(db: Session, *, org_id: uuid.UUID, entity_id: uuid.UUID, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None) -> None:
    _soft_delete_org_entity(
        db, LegalEntity, organization_id=org_id, entity_id=entity_id, label="Legal Entity", resource_type="legal_entity", actor=actor, request_id=request_id, ip_address=ip_address
    )


# Business Units
def list_business_units(db: Session, org_id: uuid.UUID, **kwargs) -> Tuple[List[BusinessUnit], int]:
    return _paginate_org_scoped(db, BusinessUnit, organization_id=org_id, **kwargs)


def create_business_unit(
    db: Session, *, org_id: uuid.UUID, payload: BusinessUnitCreate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> BusinessUnit:
    _assert_unique_code(db, BusinessUnit, organization_id=org_id, code=payload.code, label="Business Unit")
    bu = BusinessUnit(
        organization_id=org_id,
        legal_entity_id=payload.legal_entity_id,
        code=payload.code.upper(),
        name=payload.name.strip(),
        description=payload.description,
        cost_center_code=payload.cost_center_code,
    )
    db.add(bu)
    db.flush()
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="BUSINESS_UNIT_CREATED",
        module="organization",
        resource_type="business_unit",
        resource_id=str(bu.id),
        action="create",
        ip_address=ip_address,
        after_state={"code": bu.code, "name": bu.name},
    )
    db.commit()
    db.refresh(bu)
    return bu


def update_business_unit(
    db: Session, *, org_id: uuid.UUID, bu_id: uuid.UUID, payload: BusinessUnitUpdate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> BusinessUnit:
    obj = _get_org_scoped_or_404(db, BusinessUnit, organization_id=org_id, entity_id=bu_id, label="Business Unit")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="BUSINESS_UNIT_UPDATED",
        module="organization",
        resource_type="business_unit",
        resource_id=str(obj.id),
        action="edit",
        ip_address=ip_address,
        after_state={"name": obj.name, "is_active": obj.is_active},
    )
    db.commit()
    db.refresh(obj)
    return obj


def delete_business_unit(db: Session, *, org_id: uuid.UUID, bu_id: uuid.UUID, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None) -> None:
    _soft_delete_org_entity(
        db, BusinessUnit, organization_id=org_id, entity_id=bu_id, label="Business Unit", resource_type="business_unit", actor=actor, request_id=request_id, ip_address=ip_address
    )


# Locations
def list_locations(db: Session, org_id: uuid.UUID, **kwargs) -> Tuple[List[Location], int]:
    return _paginate_org_scoped(db, Location, organization_id=org_id, **kwargs)


def create_location(
    db: Session, *, org_id: uuid.UUID, payload: LocationCreate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> Location:
    _assert_unique_code(db, Location, organization_id=org_id, code=payload.code, label="Location")
    loc = Location(
        organization_id=org_id,
        legal_entity_id=payload.legal_entity_id,
        code=payload.code.upper(),
        name=payload.name.strip(),
        location_type=payload.location_type,
        country_code=payload.country_code.upper(),
        state_province=payload.state_province,
        city=payload.city,
        postal_code=payload.postal_code,
        address_line1=payload.address_line1,
        address_line2=payload.address_line2,
        timezone=payload.timezone,
        latitude=payload.latitude,
        longitude=payload.longitude,
        geofence_radius_meters=payload.geofence_radius_meters,
    )
    db.add(loc)
    db.flush()
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="LOCATION_CREATED",
        module="organization",
        resource_type="location",
        resource_id=str(loc.id),
        action="create",
        ip_address=ip_address,
        after_state={"code": loc.code, "name": loc.name, "timezone": loc.timezone},
    )
    db.commit()
    db.refresh(loc)
    return loc


def update_location(
    db: Session, *, org_id: uuid.UUID, loc_id: uuid.UUID, payload: LocationUpdate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> Location:
    obj = _get_org_scoped_or_404(db, Location, organization_id=org_id, entity_id=loc_id, label="Location")
    for k, v in payload.model_dump(exclude_unset=True).items():
        setattr(obj, k, v)
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="LOCATION_UPDATED",
        module="organization",
        resource_type="location",
        resource_id=str(obj.id),
        action="edit",
        ip_address=ip_address,
        after_state={"name": obj.name, "is_active": obj.is_active},
    )
    db.commit()
    db.refresh(obj)
    return obj


def delete_location(db: Session, *, org_id: uuid.UUID, loc_id: uuid.UUID, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None) -> None:
    _soft_delete_org_entity(
        db, Location, organization_id=org_id, entity_id=loc_id, label="Location", resource_type="location", actor=actor, request_id=request_id, ip_address=ip_address
    )


# Departments
def list_departments(db: Session, org_id: uuid.UUID, **kwargs) -> Tuple[List[Department], int]:
    return _paginate_org_scoped(db, Department, organization_id=org_id, **kwargs)


def _check_department_cycle(
    db: Session, *, org_id: uuid.UUID, dept_id: Optional[uuid.UUID], parent_id: Optional[uuid.UUID]
) -> None:
    if not parent_id:
        return
    if dept_id and parent_id == dept_id:
        raise ValidationAppError("Department cannot be its own parent.")
    visited = {dept_id} if dept_id else set()
    cursor_id: Optional[uuid.UUID] = parent_id
    while cursor_id is not None:
        if cursor_id in visited:
            raise ValidationAppError("Circular department hierarchy detected.")
        visited.add(cursor_id)
        parent = db.scalar(
            select(Department).where(
                Department.id == cursor_id,
                Department.organization_id == org_id,
                Department.is_deleted.is_(False),
            )
        )
        if not parent:
            raise ValidationAppError("Parent department not found in this organization.")
        cursor_id = parent.parent_department_id


def create_department(
    db: Session, *, org_id: uuid.UUID, payload: DepartmentCreate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> Department:
    _assert_unique_code(db, Department, organization_id=org_id, code=payload.code, label="Department")
    _check_department_cycle(db, org_id=org_id, dept_id=None, parent_id=payload.parent_department_id)
    dept = Department(
        organization_id=org_id,
        legal_entity_id=payload.legal_entity_id,
        business_unit_id=payload.business_unit_id,
        location_id=payload.location_id,
        parent_department_id=payload.parent_department_id,
        code=payload.code.upper(),
        name=payload.name.strip(),
        cost_center=payload.cost_center,
        head_user_id=payload.head_user_id,
    )
    db.add(dept)
    db.flush()
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="DEPARTMENT_CREATED",
        module="organization",
        resource_type="department",
        resource_id=str(dept.id),
        action="create",
        ip_address=ip_address,
        after_state={"code": dept.code, "name": dept.name},
    )
    db.commit()
    db.refresh(dept)
    return dept


def update_department(
    db: Session, *, org_id: uuid.UUID, dept_id: uuid.UUID, payload: DepartmentUpdate, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None
) -> Department:
    obj = _get_org_scoped_or_404(db, Department, organization_id=org_id, entity_id=dept_id, label="Department")
    updates = payload.model_dump(exclude_unset=True)
    if "parent_department_id" in updates:
        _check_department_cycle(
            db, org_id=org_id, dept_id=dept_id, parent_id=updates["parent_department_id"]
        )
    for k, v in updates.items():
        setattr(obj, k, v)
    record_audit_log(
        db,
        organization_id=org_id,
        actor_user_id=actor.id,
        actor_email=actor.email,
        request_id=request_id,
        event_type="DEPARTMENT_UPDATED",
        module="organization",
        resource_type="department",
        resource_id=str(obj.id),
        action="edit",
        ip_address=ip_address,
        after_state={"name": obj.name, "is_active": obj.is_active},
    )
    db.commit()
    db.refresh(obj)
    return obj


def delete_department(db: Session, *, org_id: uuid.UUID, dept_id: uuid.UUID, actor: User, request_id: Optional[str] = None, ip_address: Optional[str] = None) -> None:
    _soft_delete_org_entity(
        db, Department, organization_id=org_id, entity_id=dept_id, label="Department", resource_type="department", actor=actor, request_id=request_id, ip_address=ip_address
    )


def get_organization_summary(db: Session, org_id: uuid.UUID) -> OrganizationSummaryOut:
    org = get_organization(db, org_id)
    now = utc_now()
    since_24h = now - timedelta(hours=24)

    return OrganizationSummaryOut(
        organization_id=org.id,
        organization_name=org.name,
        legal_entities_count=db.scalar(
            select(func.count()).select_from(LegalEntity).where(
                LegalEntity.organization_id == org_id, LegalEntity.is_deleted.is_(False)
            )
        ) or 0,
        business_units_count=db.scalar(
            select(func.count()).select_from(BusinessUnit).where(
                BusinessUnit.organization_id == org_id, BusinessUnit.is_deleted.is_(False)
            )
        ) or 0,
        locations_count=db.scalar(
            select(func.count()).select_from(Location).where(
                Location.organization_id == org_id, Location.is_deleted.is_(False)
            )
        ) or 0,
        departments_count=db.scalar(
            select(func.count()).select_from(Department).where(
                Department.organization_id == org_id, Department.is_deleted.is_(False)
            )
        ) or 0,
        users_count=db.scalar(
            select(func.count()).select_from(UserOrganizationMembership).where(
                UserOrganizationMembership.organization_id == org_id,
                UserOrganizationMembership.status == "active",
            )
        ) or 0,
        active_sessions_count=db.scalar(
            select(func.count()).select_from(UserSession).where(
                UserSession.organization_id == org_id,
                UserSession.revoked_at.is_(None),
                UserSession.expires_at > now,
            )
        ) or 0,
        suspicious_logins_24h=db.scalar(
            select(func.count()).select_from(LoginEvent).where(
                LoginEvent.organization_id == org_id,
                LoginEvent.is_suspicious.is_(True),
                LoginEvent.created_at >= since_24h,
            )
        ) or 0,
        roles_count=db.scalar(
            select(func.count()).select_from(Role).where(
                Role.is_deleted.is_(False),
                or_(Role.organization_id.is_(None), Role.organization_id == org_id),
            )
        ) or 0,
    )
