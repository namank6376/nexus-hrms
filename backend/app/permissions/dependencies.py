from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.api.deps import get_auth_context
from app.core.exceptions import ForbiddenError
from app.db.session import get_db
from app.permissions.engine import AuthorizationContext
from app.services.audit_service import record_audit_log


def require_permission(permission_code: str, *, audit_on_deny: bool = True):
    """FastAPI dependency enforcing RBAC + ABAC permission checks on every route."""

    def _checker(
        request: Request,
        auth_ctx: AuthorizationContext = Depends(get_auth_context),
        db: Session = Depends(get_db),
    ) -> AuthorizationContext:
        if not auth_ctx.has_permission(permission_code, target_org_id=auth_ctx.organization_id):
            if audit_on_deny:
                record_audit_log(
                    db,
                    organization_id=auth_ctx.organization_id,
                    actor_user_id=auth_ctx.user.id,
                    actor_email=auth_ctx.user.email,
                    request_id=getattr(request.state, "request_id", None),
                    event_type="ACCESS_DENIED",
                    module=permission_code.split(".")[0],
                    resource_type="endpoint",
                    resource_id=request.url.path,
                    action="access",
                    outcome="denied",
                    ip_address=getattr(request.state, "client_ip", None),
                    user_agent=request.headers.get("user-agent"),
                    extra_metadata={"required_permission": permission_code, "method": request.method},
                )
                db.commit()
            raise ForbiddenError(
                message=f"Missing required permission: {permission_code}",
                code="PERMISSION_DENIED",
                details={"required_permission": permission_code},
            )
        return auth_ctx

    return _checker


def require_any_permission(*permission_codes: str):
    """Require at least one of the listed permission codes."""

    def _checker(
        request: Request,
        auth_ctx: AuthorizationContext = Depends(get_auth_context),
        db: Session = Depends(get_db),
    ) -> AuthorizationContext:
        for code in permission_codes:
            if auth_ctx.has_permission(code, target_org_id=auth_ctx.organization_id):
                return auth_ctx

        record_audit_log(
            db,
            organization_id=auth_ctx.organization_id,
            actor_user_id=auth_ctx.user.id,
            actor_email=auth_ctx.user.email,
            request_id=getattr(request.state, "request_id", None),
            event_type="ACCESS_DENIED",
            module="security",
            resource_type="endpoint",
            resource_id=request.url.path,
            action="access",
            outcome="denied",
            ip_address=getattr(request.state, "client_ip", None),
            extra_metadata={"required_any": list(permission_codes)},
        )
        db.commit()
        raise ForbiddenError(
            message=f"Missing one of required permissions: {', '.join(permission_codes)}",
            code="PERMISSION_DENIED",
            details={"required_any": list(permission_codes)},
        )

    return _checker
