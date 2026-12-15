import uuid
from typing import List

from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_active_organization_id, get_current_principal, get_current_user
from app.db.session import get_db
from app.models.auth import User
from app.permissions.dependencies import require_permission
from app.permissions.engine import AuthorizationContext
from app.schemas.auth import LoginEventOut, UserSessionOut
from app.schemas.common import MessageResponse
from app.services.session_service import (
    list_user_login_history,
    list_user_sessions,
    revoke_all_user_sessions,
    revoke_session_by_id,
)

router = APIRouter(prefix="/sessions", tags=["Sessions & Devices"])


@router.get("", response_model=List[UserSessionOut])
def get_my_sessions(
    principal=Depends(get_current_principal),
    _auth_ctx: AuthorizationContext = Depends(require_permission("workspace.sessions:manage")),
    db: Session = Depends(get_db),
):
    user, _, current_sid = principal
    rows = list_user_sessions(db, user.id)
    out = []
    for row in rows:
        item = UserSessionOut.model_validate(row)
        item.is_current = current_sid is not None and row.id == current_sid
        out.append(item)
    return out


@router.delete("/{session_id}", response_model=UserSessionOut)
def revoke_my_session(
    session_id: uuid.UUID,
    request: Request,
    _auth_ctx: AuthorizationContext = Depends(require_permission("workspace.sessions:manage")),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = revoke_session_by_id(
        db,
        session_id=session_id,
        actor_user=user,
        target_user_id=user.id,
        reason="Revoked by user from active sessions",
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return UserSessionOut.model_validate(row)


@router.post("/revoke-others", response_model=MessageResponse)
def revoke_other_sessions(
    request: Request,
    principal=Depends(get_current_principal),
    active_org_id: uuid.UUID = Depends(get_active_organization_id),
    _auth_ctx: AuthorizationContext = Depends(require_permission("workspace.sessions:manage")),
    db: Session = Depends(get_db),
):
    user, _, current_sid = principal
    count = revoke_all_user_sessions(
        db,
        target_user_id=user.id,
        actor_user=user,
        organization_id=active_org_id,
        except_session_id=current_sid,
        reason="User signed out other devices",
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message=f"Revoked {count} other active session(s).")


@router.get("/login-history", response_model=List[LoginEventOut])
def my_login_history(
    _auth_ctx: AuthorizationContext = Depends(require_permission("workspace.self:view")),
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = list_user_login_history(db, user.id)
    return [LoginEventOut.model_validate(r) for r in rows]
