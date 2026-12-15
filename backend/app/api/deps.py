import uuid
from typing import Optional, Tuple

from fastapi import Depends, Header, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.cache import cache_backend
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.core.security import decode_jwt_token, utc_now
from app.db.session import get_db
from app.models.auth import User, UserSession
from app.permissions.engine import AuthorizationContext, resolve_authorization_context

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_principal(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> Tuple[User, uuid.UUID, Optional[uuid.UUID]]:
    """Validate Bearer JWT access token and active UserSession."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise UnauthorizedError("Missing Bearer authentication token.")

    try:
        payload = decode_jwt_token(credentials.credentials, expected_type="access")
    except ValueError as exc:
        raise UnauthorizedError(str(exc), code="TOKEN_INVALID") from exc

    user_id = uuid.UUID(payload["sub"])
    token_org_id = uuid.UUID(payload["org_id"])
    session_id_raw = payload.get("sid")
    session_id = uuid.UUID(session_id_raw) if session_id_raw else None

    if session_id:
        if cache_backend.get(f"revoked_sid:{session_id}"):
            raise UnauthorizedError("Session has been revoked.", code="SESSION_REVOKED")
        sess = db.scalar(select(UserSession).where(UserSession.id == session_id))
        now = utc_now()
        if not sess or sess.revoked_at is not None or sess.expires_at <= now:
            raise UnauthorizedError("Session is expired or revoked.", code="SESSION_REVOKED")

    user = db.scalar(select(User).where(User.id == user_id, User.is_deleted.is_(False)))
    if not user or user.status != "active":
        raise UnauthorizedError("User account is inactive or unavailable.", code="ACCOUNT_INACTIVE")

    request.state.user_id = str(user.id)
    return (user, token_org_id, session_id)


def get_current_user(
    principal: Tuple[User, uuid.UUID, Optional[uuid.UUID]] = Depends(get_current_principal),
) -> User:
    return principal[0]


def get_current_session_id(
    principal: Tuple[User, uuid.UUID, Optional[uuid.UUID]] = Depends(get_current_principal),
) -> Optional[uuid.UUID]:
    return principal[2]


def get_active_organization_id(
    principal: Tuple[User, uuid.UUID, Optional[uuid.UUID]] = Depends(get_current_principal),
    x_organization_id: Optional[str] = Header(default=None, alias="X-Organization-ID"),
) -> uuid.UUID:
    _, token_org_id, _ = principal
    if x_organization_id:
        try:
            return uuid.UUID(x_organization_id.strip())
        except ValueError as exc:
            raise ForbiddenError("Invalid X-Organization-ID header format.") from exc
    return token_org_id


def get_auth_context(
    request: Request,
    principal: Tuple[User, uuid.UUID, Optional[uuid.UUID]] = Depends(get_current_principal),
    active_org_id: uuid.UUID = Depends(get_active_organization_id),
    db: Session = Depends(get_db),
) -> AuthorizationContext:
    user, _, _ = principal
    request.state.organization_id = str(active_org_id)
    return resolve_authorization_context(db, user, active_org_id)
