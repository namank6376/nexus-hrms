import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.models.auth import User
from app.permissions.dependencies import require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.organization import (
    BusinessUnitCreate,
    BusinessUnitOut,
    BusinessUnitUpdate,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    LegalEntityCreate,
    LegalEntityOut,
    LegalEntityUpdate,
    LocationCreate,
    LocationOut,
    LocationUpdate,
    OrganizationCreate,
    OrganizationOut,
    OrganizationSummaryOut,
    OrganizationUpdate,
)
from app.services import organization_service as org_svc

router = APIRouter(prefix="/organizations", tags=["Organizations & Locations"])


def _assert_org_target(auth_ctx: AuthorizationContext, target_org_id: uuid.UUID, perm_code: str) -> None:
    """Enforce strict tenant isolation on /organizations/{org_id}/... routes."""
    if auth_ctx.organization_id != target_org_id and not auth_ctx.user.is_super_admin:
        raise ForbiddenError(
            "Cross-organization access denied. Switch organization context via X-Organization-ID.",
            code="TENANT_ISOLATION_VIOLATION",
        )
    if not auth_ctx.has_permission(perm_code, target_org_id=target_org_id):
        raise ForbiddenError(f"Missing required permission: {perm_code}")


@router.get("", response_model=PaginatedResponse[OrganizationOut])
def list_organizations(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    _auth_ctx: AuthorizationContext = Depends(require_permission("organization.orgs:view")),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows, total = org_svc.list_organizations_for_user(
        db, user=user, page=page, page_size=page_size, search=search
    )
    return PaginatedResponse.build(
        [OrganizationOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size
    )


@router.post("", response_model=OrganizationOut, status_code=201)
def create_organization(
    payload: OrganizationCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.orgs:create")),
    db: Session = Depends(get_db),
):
    org = org_svc.create_organization(
        db,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return OrganizationOut.model_validate(org)


@router.get("/{org_id}", response_model=OrganizationOut)
def get_organization(
    org_id: uuid.UUID,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:view")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:view")
    return OrganizationOut.model_validate(org_svc.get_organization(db, org_id))


@router.patch("/{org_id}", response_model=OrganizationOut)
def update_organization(
    org_id: uuid.UUID,
    payload: OrganizationUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.orgs:edit")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.orgs:edit")
    org = org_svc.update_organization(
        db,
        org_id=org_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return OrganizationOut.model_validate(org)


@router.get("/{org_id}/summary", response_model=OrganizationSummaryOut)
def get_organization_summary(
    org_id: uuid.UUID,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:view")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:view")
    summary = org_svc.get_organization_summary(db, org_id)
    # Redact security/session counts if caller lacks user/audit permissions
    if not auth_ctx.has_permission("settings.users:view", target_org_id=org_id):
        summary.active_sessions_count = 0
    if not auth_ctx.has_permission("settings.audit:view", target_org_id=org_id):
        summary.suspicious_logins_24h = 0
    return summary


# Legal Entities
@router.get("/{org_id}/legal-entities", response_model=PaginatedResponse[LegalEntityOut])
def list_legal_entities(
    org_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    is_active: Optional[bool] = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:view")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:view")
    rows, total = org_svc.list_legal_entities(
        db, org_id, page=page, page_size=page_size, search=search, sort_by=sort_by, sort_dir=sort_dir, is_active=is_active
    )
    return PaginatedResponse.build(
        [LegalEntityOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size
    )


@router.post("/{org_id}/legal-entities", response_model=LegalEntityOut, status_code=201)
def create_legal_entity(
    org_id: uuid.UUID,
    payload: LegalEntityCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:create")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:create")
    row = org_svc.create_legal_entity(
        db,
        org_id=org_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return LegalEntityOut.model_validate(row)


@router.patch("/{org_id}/legal-entities/{entity_id}", response_model=LegalEntityOut)
def update_legal_entity(
    org_id: uuid.UUID,
    entity_id: uuid.UUID,
    payload: LegalEntityUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:edit")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:edit")
    row = org_svc.update_legal_entity(
        db,
        org_id=org_id,
        entity_id=entity_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return LegalEntityOut.model_validate(row)


@router.delete("/{org_id}/legal-entities/{entity_id}", response_model=MessageResponse)
def delete_legal_entity(
    org_id: uuid.UUID,
    entity_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:delete")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:delete")
    org_svc.delete_legal_entity(
        db,
        org_id=org_id,
        entity_id=entity_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Legal entity archived.")


# Business Units
@router.get("/{org_id}/business-units", response_model=PaginatedResponse[BusinessUnitOut])
def list_business_units(
    org_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    is_active: Optional[bool] = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:view")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:view")
    rows, total = org_svc.list_business_units(
        db, org_id, page=page, page_size=page_size, search=search, sort_by=sort_by, sort_dir=sort_dir, is_active=is_active
    )
    return PaginatedResponse.build(
        [BusinessUnitOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size
    )


@router.post("/{org_id}/business-units", response_model=BusinessUnitOut, status_code=201)
def create_business_unit(
    org_id: uuid.UUID,
    payload: BusinessUnitCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:create")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:create")
    row = org_svc.create_business_unit(
        db,
        org_id=org_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return BusinessUnitOut.model_validate(row)


@router.patch("/{org_id}/business-units/{bu_id}", response_model=BusinessUnitOut)
def update_business_unit(
    org_id: uuid.UUID,
    bu_id: uuid.UUID,
    payload: BusinessUnitUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:edit")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:edit")
    row = org_svc.update_business_unit(
        db,
        org_id=org_id,
        bu_id=bu_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return BusinessUnitOut.model_validate(row)


@router.delete("/{org_id}/business-units/{bu_id}", response_model=MessageResponse)
def delete_business_unit(
    org_id: uuid.UUID,
    bu_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:delete")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:delete")
    org_svc.delete_business_unit(
        db,
        org_id=org_id,
        bu_id=bu_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Business unit archived.")


# Locations
@router.get("/{org_id}/locations", response_model=PaginatedResponse[LocationOut])
def list_locations(
    org_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    is_active: Optional[bool] = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:view")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:view")
    rows, total = org_svc.list_locations(
        db, org_id, page=page, page_size=page_size, search=search, sort_by=sort_by, sort_dir=sort_dir, is_active=is_active
    )
    return PaginatedResponse.build(
        [LocationOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size
    )


@router.post("/{org_id}/locations", response_model=LocationOut, status_code=201)
def create_location(
    org_id: uuid.UUID,
    payload: LocationCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:create")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:create")
    row = org_svc.create_location(
        db,
        org_id=org_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return LocationOut.model_validate(row)


@router.patch("/{org_id}/locations/{loc_id}", response_model=LocationOut)
def update_location(
    org_id: uuid.UUID,
    loc_id: uuid.UUID,
    payload: LocationUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:edit")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:edit")
    row = org_svc.update_location(
        db,
        org_id=org_id,
        loc_id=loc_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return LocationOut.model_validate(row)


@router.delete("/{org_id}/locations/{loc_id}", response_model=MessageResponse)
def delete_location(
    org_id: uuid.UUID,
    loc_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:delete")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:delete")
    org_svc.delete_location(
        db,
        org_id=org_id,
        loc_id=loc_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Location archived.")


# Departments
@router.get("/{org_id}/departments", response_model=PaginatedResponse[DepartmentOut])
def list_departments(
    org_id: uuid.UUID,
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    sort_by: str = "created_at",
    sort_dir: str = "desc",
    is_active: Optional[bool] = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:view")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:view")
    rows, total = org_svc.list_departments(
        db, org_id, page=page, page_size=page_size, search=search, sort_by=sort_by, sort_dir=sort_dir, is_active=is_active
    )
    return PaginatedResponse.build(
        [DepartmentOut.model_validate(r) for r in rows], total=total, page=page, page_size=page_size
    )


@router.post("/{org_id}/departments", response_model=DepartmentOut, status_code=201)
def create_department(
    org_id: uuid.UUID,
    payload: DepartmentCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:create")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:create")
    row = org_svc.create_department(
        db,
        org_id=org_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return DepartmentOut.model_validate(row)


@router.patch("/{org_id}/departments/{dept_id}", response_model=DepartmentOut)
def update_department(
    org_id: uuid.UUID,
    dept_id: uuid.UUID,
    payload: DepartmentUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:edit")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:edit")
    row = org_svc.update_department(
        db,
        org_id=org_id,
        dept_id=dept_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return DepartmentOut.model_validate(row)


@router.delete("/{org_id}/departments/{dept_id}", response_model=MessageResponse)
def delete_department(
    org_id: uuid.UUID,
    dept_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:delete")),
    db: Session = Depends(get_db),
):
    _assert_org_target(auth_ctx, org_id, "organization.structure:delete")
    org_svc.delete_department(
        db,
        org_id=org_id,
        dept_id=dept_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Department archived.")


@router.get("/{org_id}/hierarchy")
def get_organization_hierarchy(
    org_id: uuid.UUID,
    auth_ctx: AuthorizationContext = Depends(require_permission("organization.structure:view")),
    db: Session = Depends(get_db),
):
    from app.services import employee_service as emp_svc

    _assert_org_target(auth_ctx, org_id, "organization.structure:view")
    return emp_svc.get_organization_hierarchy(db, auth_ctx=auth_ctx, org_id=org_id)
