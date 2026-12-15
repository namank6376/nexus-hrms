import uuid
from typing import List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.cache import cache_backend
from app.core.exceptions import NotFoundError
from app.core.security import utc_now
from app.models.auth import LoginEvent, User, UserSession
from app.services.audit_service import record_audit_log


def parse_user_agent(user_agent: Optional[str]) -> Tuple[str, str, str]:
    """Extract (device_name, browser, os) cleanly from User-Agent without brittle deps."""
    ua = (user_agent or "").strip()
    if not ua:
        return ("API / Unknown Client", "Unknown", "Unknown")

    os_name = "Unknown"
    if "Mac OS X" in ua or "Macintosh" in ua:
        os_name = "macOS"
    elif "Windows" in ua:
        os_name = "Windows"
    elif "Android" in ua:
        os_name = "Android"
    elif "iPhone" in ua or "iPad" in ua:
        os_name = "iOS"
    elif "Linux" in ua:
        os_name = "Linux"

    browser = "Unknown"
    if "Edg/" in ua:
        browser = "Microsoft Edge"
    elif "Chrome/" in ua and "Chromium" not in ua:
        browser = "Chrome"
    elif "Firefox/" in ua:
        browser = "Firefox"
    elif "Safari/" in ua and "Chrome/" not in ua:
        browser = "Safari"
    elif "httpx" in ua.lower() or "curl" in ua.lower() or "python" in ua.lower():
        browser = "API Client"

    device_name = f"{browser} on {os_name}" if browser != "Unknown" or os_name != "Unknown" else ua[:60]
    return (device_name, browser, os_name)


def list_user_sessions(db: Session, user_id: uuid.UUID) -> List[UserSession]:
    return list(
        db.scalars(
            select(UserSession)
            .where(UserSession.user_id == user_id)
            .order_by(desc(UserSession.last_active_at))
        ).all()
    )


def revoke_session_by_id(
    db: Session,
    *,
    session_id: uuid.UUID,
    actor_user: User,
    target_user_id: Optional[uuid.UUID] = None,
    reason: str = "Revoked by user",
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> UserSession:
    stmt = select(UserSession).where(UserSession.id == session_id)
    if target_user_id is not None:
        stmt = stmt.where(UserSession.user_id == target_user_id)
    session_row = db.scalar(stmt)
    if not session_row:
        raise NotFoundError("Session not found.")

    if session_row.revoked_at is None:
        session_row.revoked_at = utc_now()
        session_row.revocation_reason = reason
        cache_backend.set(f"revoked_sid:{session_row.id}", "1", ttl_seconds=60 * 60 * 24)
        record_audit_log(
            db,
            organization_id=session_row.organization_id,
            actor_user_id=actor_user.id,
            actor_email=actor_user.email,
            request_id=request_id,
            event_type="SESSION_REVOKED",
            module="workspace",
            resource_type="user_session",
            resource_id=str(session_row.id),
            action="revoke",
            ip_address=ip_address,
            after_state={"reason": reason, "target_user_id": str(session_row.user_id)},
        )
        db.commit()
        db.refresh(session_row)
    return session_row


def revoke_all_user_sessions(
    db: Session,
    *,
    target_user_id: uuid.UUID,
    actor_user: User,
    organization_id: uuid.UUID,
    except_session_id: Optional[uuid.UUID] = None,
    reason: str = "Force logout",
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> int:
    sessions = db.scalars(
        select(UserSession).where(
            UserSession.user_id == target_user_id,
            UserSession.revoked_at.is_(None),
        )
    ).all()
    now = utc_now()
    count = 0
    for sess in sessions:
        if except_session_id and sess.id == except_session_id:
            continue
        sess.revoked_at = now
        sess.revocation_reason = reason
        cache_backend.set(f"revoked_sid:{sess.id}", "1", ttl_seconds=60 * 60 * 24)
        count += 1

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=actor_user.id,
        actor_email=actor_user.email,
        request_id=request_id,
        event_type="SESSIONS_FORCE_LOGOUT",
        module="settings",
        resource_type="user",
        resource_id=str(target_user_id),
        action="manage",
        ip_address=ip_address,
        after_state={"revoked_count": count, "reason": reason, "except_session_id": str(except_session_id) if except_session_id else None},
    )
    db.commit()
    return count


def list_user_login_history(db: Session, user_id: uuid.UUID, limit: int = 50) -> List[LoginEvent]:
    return list(
        db.scalars(
            select(LoginEvent)
            .where(LoginEvent.user_id == user_id)
            .order_by(desc(LoginEvent.created_at))
            .limit(limit)
        ).all()
    )
