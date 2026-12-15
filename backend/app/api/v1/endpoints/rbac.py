import uuid
from typing import List

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.permissions.dependencies import require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.common import MessageResponse
from app.schemas.rbac import (
    PermissionOut,
    RoleCreate,
    RoleOut,
    RoleUpdate,
    UserPermissionOverrideRequest,
)
from app.services import rbac_service as rbac_svc

router = APIRouter(prefix="/rbac", tags=["RBAC & Permissions"])


@router.get("/permissions", response_model=List[PermissionOut])
def list_permissions(
    _auth_ctx: AuthorizationContext = Depends(require_permission("settings.rbac:view")),
    db: Session = Depends(get_db),
):
    return [PermissionOut.model_validate(p) for p in rbac_svc.list_permissions(db)]


@router.get("/roles", response_model=List[RoleOut])
def list_roles(
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.rbac:view")),
    db: Session = Depends(get_db),
):
    return rbac_svc.list_roles(db, organization_id=auth_ctx.organization_id)


@router.post("/roles", response_model=RoleOut, status_code=201)
def create_role(
    payload: RoleCreate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.rbac:create")),
    db: Session = Depends(get_db),
):
    return rbac_svc.create_role(
        db,
        organization_id=auth_ctx.organization_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.patch("/roles/{role_id}", response_model=RoleOut)
def update_role(
    role_id: uuid.UUID,
    payload: RoleUpdate,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.rbac:edit")),
    db: Session = Depends(get_db),
):
    return rbac_svc.update_role(
        db,
        organization_id=auth_ctx.organization_id,
        role_id=role_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.delete("/roles/{role_id}", response_model=MessageResponse)
def delete_role(
    role_id: uuid.UUID,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.rbac:delete")),
    db: Session = Depends(get_db),
):
    rbac_svc.delete_role(
        db,
        organization_id=auth_ctx.organization_id,
        role_id=role_id,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Custom role archived.")


@router.post("/users/{user_id}/overrides", response_model=MessageResponse)
def set_user_override(
    user_id: uuid.UUID,
    payload: UserPermissionOverrideRequest,
    request: Request,
    auth_ctx: AuthorizationContext = Depends(require_permission("settings.rbac:assign")),
    db: Session = Depends(get_db),
):
    rbac_svc.set_user_permission_override(
        db,
        organization_id=auth_ctx.organization_id,
        target_user_id=user_id,
        payload=payload,
        actor=auth_ctx.user,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="User permission override saved.")
