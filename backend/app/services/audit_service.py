import uuid
from typing import Any, Dict, Optional

from sqlalchemy.orm import Session

from app.models.audit import AuditLog


def record_audit_log(
    db: Session,
    *,
    event_type: str,
    module: str,
    resource_type: str,
    action: str,
    outcome: str = "success",
    organization_id: Optional[uuid.UUID] = None,
    actor_user_id: Optional[uuid.UUID] = None,
    actor_email: Optional[str] = None,
    resource_id: Optional[str] = None,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    before_state: Optional[Dict[str, Any]] = None,
    after_state: Optional[Dict[str, Any]] = None,
    extra_metadata: Optional[Dict[str, Any]] = None,
) -> AuditLog:
    """Persist an immutable audit log entry within the active DB transaction."""
    entry = AuditLog(
        organization_id=organization_id,
        actor_user_id=actor_user_id,
        actor_email=actor_email,
        request_id=request_id,
        event_type=event_type,
        module=module,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        action=action,
        outcome=outcome,
        ip_address=ip_address,
        user_agent=user_agent,
        before_state=before_state,
        after_state=after_state,
        extra_metadata=extra_metadata or {},
    )
    db.add(entry)
    return entry
