import uuid
from typing import Optional

from fastapi import APIRouter, Depends, Query, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.core.exceptions import ValidationAppError
from app.permissions.dependencies import require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.account_access import (
    AccountAccessProvision,
    AccountAccessReject,
    AccountAccessRequestOut,
)
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.user import (
    AdminPasswordRecoveryResponse,
    AssignUserRolesRequest,
    UserCreate,
    UserOut,
    UserUpdate,
)
from app.services import user_service as user_svc
from app.services import account_access_service as account_access_svc

router = APIRouter(prefix="/users", tags=["Users & Access"])


@router.get("/account-requests", response_model=list[AccountAccessRequestOut])
def list_account_access_requests(
    status: str = Query(default="pending"),
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:view")),
    db: Session = Depends(get_db),
):
    if status not in {"pending", "approved", "rejected"}:
        raise ValidationAppError("Status must be pending, approved, or rejected.")
    return account_access_svc.list_account_access_requests(
        db, organization_id=auth_ctx.organization_id, status=status
    )


@router.post(
    "/account-requests/{request_id}/provision",
    response_model=UserOut,
    status_code=201,
)
def provision_account_access_request(
    request_id: uuid.UUID,
    payload: AccountAccessProvision,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:create")),
    db: Session = Depends(get_db),
):
    return account_access_svc.provision_account_access_request(
        db,
        organization_id=auth_ctx.organization_id,
        request_id=request_id,
        payload=payload,
        actor=auth_ctx.user,
        audit_request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.post(
    "/account-requests/{request_id}/reject",
    response_model=AccountAccessRequestOut,
)
def reject_account_access_request(
    request_id: uuid.UUID,
    payload: AccountAccessReject,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:create")),
    db: Session = Depends(get_db),
):
    return account_access_svc.reject_account_access_request(
        db,
        organization_id=auth_ctx.organization_id,
        request_id=request_id,
        review_note=payload.review_note,
        actor=auth_ctx.user,
        audit_request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.get("", response_model=PaginatedResponse[UserOut])
def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    search: Optional[str] = None,
    status: Optional[str] = None,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:view")),
    db: Session = Depends(get_db),
):
    items, total = user_svc.list_users_in_org(
        db,
        organization_id=auth_ctx.organization_id,
        page=page,
        page_size=page_size,
        search=search,
        status=status,
    )
    return PaginatedResponse.build(items, total=total, page=page, page_size=page_size)


@router.post("", response_model=UserOut, status_code=201)
def create_user(
    payload: UserCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:create")),
    db: Session = Depends(get_db),
):
    return user_svc.create_user(
        db,
        organization_id=auth_ctx.organization_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.patch("/{user_id}", response_model=UserOut)
def update_user(
    user_id: uuid.UUID,
    payload: UserUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:edit")),
    db: Session = Depends(get_db),
):
    return user_svc.update_user(
        db,
        organization_id=auth_ctx.organization_id,
        user_id=user_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.post("/{user_id}/roles", response_model=UserOut)
def assign_roles(
    user_id: uuid.UUID,
    payload: AssignUserRolesRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.rbac:assign")),
    db: Session = Depends(get_db),
):
    return user_svc.assign_user_roles(
        db,
        organization_id=auth_ctx.organization_id,
        user_id=user_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.post("/{user_id}/unlock", response_model=UserOut)
def unlock_user(
    user_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:manage")),
    db: Session = Depends(get_db),
):
    return user_svc.unlock_user_account(
        db,
        organization_id=auth_ctx.organization_id,
        user_id=user_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.post("/{user_id}/force-logout", response_model=MessageResponse)
def force_logout_user(
    user_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:manage")),
    db: Session = Depends(get_db),
):
    count = user_svc.admin_force_logout_user(
        db,
        organization_id=auth_ctx.organization_id,
        user_id=user_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message=f"Force-logged out {count} active session(s).")


@router.post("/{user_id}/admin-reset-password", response_model=AdminPasswordRecoveryResponse)
def admin_reset_password(
    user_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.users:manage")),
    db: Session = Depends(get_db),
):
    return user_svc.admin_issue_password_recovery(
        db,
        organization_id=auth_ctx.organization_id,
        user_id=user_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
