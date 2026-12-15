import secrets
import uuid
from datetime import timedelta
from typing import Any, Dict, List, Optional, Tuple

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.core.cache import cache_backend
from app.core.config import settings
from app.core.exceptions import ForbiddenError, UnauthorizedError, ValidationAppError
from app.core.security import (
    create_jwt_token,
    decode_jwt_token,
    decrypt_secret,
    encrypt_secret,
    generate_backup_codes,
    generate_secure_otp,
    hash_password,
    hash_token,
    utc_now,
    validate_password_strength,
    verify_hashed_token,
    verify_password,
)
from app.core.totp import build_provisioning_uri, generate_totp_secret, verify_totp_code
from app.integrations.notifications import (
    dispatch_otp_notification,
    dispatch_password_reset_email,
    dispatch_security_alert,
)
from app.models.auth import (
    LoginEvent,
    OTPChallenge,
    PasswordHistory,
    PasswordResetToken,
    User,
    UserOrganizationMembership,
    UserSession,
)
from app.models.organization import Department, Location, Organization
from app.permissions.engine import resolve_authorization_context
from app.schemas.auth import AuthContextResponse, AuthResponse, OrganizationBrief
from app.services.audit_service import record_audit_log
from app.services.session_service import parse_user_agent


def _org_policy(org: Optional[Organization]) -> Dict[str, Any]:
    policy = org.security_policy if org and org.security_policy else {}
    return {
        "max_failed_attempts": int(policy.get("max_failed_attempts", settings.DEFAULT_MAX_FAILED_ATTEMPTS)),
        "lockout_minutes": int(policy.get("lockout_minutes", settings.DEFAULT_LOCKOUT_MINUTES)),
        "password_expiry_days": int(policy.get("password_expiry_days", settings.DEFAULT_PASSWORD_EXPIRY_DAYS)),
        "password_history_count": int(policy.get("password_history_count", settings.DEFAULT_PASSWORD_HISTORY_COUNT)),
        "session_ttl_minutes": int(policy.get("session_ttl_minutes", settings.DEFAULT_SESSION_TTL_MINUTES)),
    }


def _evaluate_login_risk(
    db: Session,
    *,
    user: User,
    ip_address: Optional[str],
    user_agent: Optional[str],
) -> Tuple[int, bool, List[str]]:
    """Detect suspicious login anomalies against recent successful logins."""
    previous = db.scalars(
        select(LoginEvent)
        .where(LoginEvent.user_id == user.id, LoginEvent.outcome == "success")
        .order_by(desc(LoginEvent.created_at))
        .limit(10)
    ).all()

    if not previous:
        return (0, False, [])

    risk_score = 0
    factors: List[str] = []
    known_ips = {ev.ip_address for ev in previous if ev.ip_address}
    known_uas = {ev.user_agent for ev in previous if ev.user_agent}

    if ip_address and known_ips and ip_address not in known_ips:
        risk_score += 45
        factors.append("new_ip_address")
    if user_agent and known_uas and user_agent not in known_uas:
        risk_score += 30
        factors.append("new_device_user_agent")

    is_suspicious = risk_score >= 60
    return (risk_score, is_suspicious, factors)


def _record_login_event(
    db: Session,
    *,
    user: Optional[User],
    organization_id: Optional[uuid.UUID],
    identifier: str,
    auth_method: str,
    outcome: str,
    failure_reason: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    risk_score: int = 0,
    is_suspicious: bool = False,
    risk_factors: Optional[List[str]] = None,
) -> LoginEvent:
    device_name, _, _ = parse_user_agent(user_agent)
    ev = LoginEvent(
        user_id=user.id if user else None,
        organization_id=organization_id,
        identifier_attempted=identifier,
        auth_method=auth_method,
        outcome=outcome,
        failure_reason=failure_reason,
        ip_address=ip_address,
        user_agent=user_agent,
        device_summary=device_name,
        risk_score=risk_score,
        is_suspicious=is_suspicious,
        risk_factors=risk_factors or [],
    )
    db.add(ev)
    return ev


def build_auth_context(
    db: Session,
    *,
    user: User,
    organization_id: uuid.UUID,
    session_id: Optional[uuid.UUID] = None,
) -> AuthContextResponse:
    """Build context-aware identity, accessible organizations, permissions, and allowed modules."""
    auth_ctx = resolve_authorization_context(db, user, organization_id)

    active_org = db.scalar(
        select(Organization).where(Organization.id == organization_id, Organization.is_deleted.is_(False))
    )
    if not active_org:
        raise ForbiddenError("Active organization not found.")

    if user.is_super_admin:
        orgs = list(
            db.scalars(
                select(Organization)
                .where(Organization.is_deleted.is_(False))
                .order_by(Organization.name)
            ).all()
        )
    else:
        orgs = list(
            db.scalars(
                select(Organization)
                .join(
                    UserOrganizationMembership,
                    UserOrganizationMembership.organization_id == Organization.id,
                )
                .where(
                    UserOrganizationMembership.user_id == user.id,
                    UserOrganizationMembership.status == "active",
                    Organization.is_deleted.is_(False),
                )
                .order_by(Organization.name)
            ).all()
        )

    loc_name = None
    if user.default_location_id:
        loc = db.scalar(select(Location).where(Location.id == user.default_location_id))
        loc_name = loc.name if loc else None

    dept_name = None
    if user.default_department_id:
        dept = db.scalar(select(Department).where(Department.id == user.default_department_id))
        dept_name = dept.name if dept else None

    return AuthContextResponse(
        user_id=user.id,
        email=user.email,
        employee_code=user.employee_code,
        first_name=user.first_name,
        last_name=user.last_name,
        display_name=user.display_name,
        phone_number=user.phone_number,
        is_super_admin=user.is_super_admin,
        mfa_enabled=user.mfa_enabled,
        must_change_password=user.must_change_password,
        password_expires_at=user.password_expires_at,
        employment_status_summary=user.employment_status_summary,
        active_organization=OrganizationBrief.model_validate(active_org),
        accessible_organizations=[OrganizationBrief.model_validate(o) for o in orgs],
        default_location_id=user.default_location_id,
        default_location_name=loc_name,
        default_department_id=user.default_department_id,
        default_department_name=dept_name,
        roles=auth_ctx.role_codes,
        role_names=auth_ctx.role_names,
        permissions=auth_ctx.effective_permission_map(),
        allowed_modules=auth_ctx.allowed_modules(),
        allowed_widgets=auth_ctx.allowed_widgets(),
        session_id=session_id,
    )


def _issue_session_and_tokens(
    db: Session,
    *,
    user: User,
    organization_id: uuid.UUID,
    auth_method: str,
    identifier: str,
    ip_address: Optional[str],
    user_agent: Optional[str],
    device_id: Optional[str],
    device_name_override: Optional[str],
    request_id: Optional[str],
) -> AuthResponse:
    now = utc_now()
    org = db.scalar(select(Organization).where(Organization.id == organization_id))
    policy = _org_policy(org)

    risk_score, is_suspicious, risk_factors = _evaluate_login_risk(
        db, user=user, ip_address=ip_address, user_agent=user_agent
    )
    parsed_device, browser, os_name = parse_user_agent(user_agent)
    device_name = device_name_override or parsed_device

    family_id = str(uuid.uuid4())
    refresh_jti = str(uuid.uuid4())
    session_expires = now + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)

    user_session = UserSession(
        user_id=user.id,
        organization_id=organization_id,
        token_family_id=family_id,
        refresh_token_jti=refresh_jti,
        device_id=device_id,
        device_name=device_name,
        browser=browser,
        os=os_name,
        ip_address=ip_address,
        user_agent=user_agent,
        is_suspicious=is_suspicious,
        last_active_at=now,
        expires_at=session_expires,
    )
    db.add(user_session)
    db.flush()

    user.failed_login_attempts = 0
    user.locked_until = None
    user.last_login_at = now
    user.last_login_ip = ip_address

    _record_login_event(
        db,
        user=user,
        organization_id=organization_id,
        identifier=identifier,
        auth_method=auth_method,
        outcome="success",
        ip_address=ip_address,
        user_agent=user_agent,
        risk_score=risk_score,
        is_suspicious=is_suspicious,
        risk_factors=risk_factors,
    )

    record_audit_log(
        db,
        organization_id=organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        request_id=request_id,
        event_type="AUTH_LOGIN_SUCCESS",
        module="auth",
        resource_type="user_session",
        resource_id=str(user_session.id),
        action="login",
        ip_address=ip_address,
        user_agent=user_agent,
        after_state={"auth_method": auth_method, "is_suspicious": is_suspicious, "risk_factors": risk_factors},
    )

    if is_suspicious:
        dispatch_security_alert(
            email=user.email,
            event_type="SUSPICIOUS_LOGIN",
            ip_address=ip_address,
            summary=f"New login detected from {ip_address} ({device_name})",
        )

    access_token, _, _ = create_jwt_token(
        subject=str(user.id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        organization_id=str(organization_id),
        session_id=str(user_session.id),
    )
    refresh_token, _, _ = create_jwt_token(
        subject=str(user.id),
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        organization_id=str(organization_id),
        session_id=str(user_session.id),
        family_id=family_id,
        jti=refresh_jti,
    )

    db.commit()

    context = build_auth_context(
        db, user=user, organization_id=organization_id, session_id=user_session.id
    )
    return AuthResponse(
        status="authenticated",
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        suspicious_login=is_suspicious,
        risk_factors=risk_factors,
        context=context,
    )


def _resolve_target_org_for_login(
    db: Session, user: User, organization_code: Optional[str]
) -> uuid.UUID:
    if not organization_code:
        return user.primary_organization_id
    org = db.scalar(
        select(Organization).where(
            Organization.code == organization_code.upper(),
            Organization.is_deleted.is_(False),
        )
    )
    if not org:
        raise UnauthorizedError("Invalid organization code.")
    if not user.is_super_admin:
        membership = db.scalar(
            select(UserOrganizationMembership).where(
                UserOrganizationMembership.user_id == user.id,
                UserOrganizationMembership.organization_id == org.id,
                UserOrganizationMembership.status == "active",
            )
        )
        if not membership:
            raise ForbiddenError("Account does not have access to this organization.")
    return org.id


def _validate_user_login_state(db: Session, user: User, policy: Dict[str, Any]) -> None:
    now = utc_now()
    if user.is_deleted or user.status == "inactive":
        raise UnauthorizedError("Account is inactive. Contact your administrator.", code="ACCOUNT_INACTIVE")
    if user.status == "locked" or (user.locked_until and user.locked_until > now):
        raise UnauthorizedError(
            "Account is temporarily locked due to failed login attempts.",
            code="ACCOUNT_LOCKED",
        )
    # Auto-unlock expired temporary lockout
    if user.locked_until and user.locked_until <= now:
        user.locked_until = None
        user.failed_login_attempts = 0


def authenticate_with_password(
    db: Session,
    *,
    identifier: str,
    password: str,
    auth_mode: str = "auto",
    organization_code: Optional[str] = None,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    device_id: Optional[str] = None,
    device_name: Optional[str] = None,
    request_id: Optional[str] = None,
) -> AuthResponse:
    """Authenticate via email+password or employee_id+password with lockout and MFA checks."""
    ident = identifier.strip()
    user: Optional[User] = None
    resolved_method = "password_email"

    if auth_mode == "email" or (auth_mode == "auto" and "@" in ident):
        user = db.scalar(select(User).where(User.email == ident.lower(), User.is_deleted.is_(False)))
        resolved_method = "password_email"
    else:
        user = db.scalar(
            select(User).where(User.employee_code == ident.upper(), User.is_deleted.is_(False))
        )
        resolved_method = "password_employee_id"
        if not user and auth_mode == "auto":
            user = db.scalar(select(User).where(User.email == ident.lower(), User.is_deleted.is_(False)))
            resolved_method = "password_email"

    if not user:
        _record_login_event(
            db,
            user=None,
            organization_id=None,
            identifier=ident,
            auth_method=resolved_method,
            outcome="invalid_credentials",
            failure_reason="User not found",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise UnauthorizedError("Invalid credentials.", code="INVALID_CREDENTIALS")

    org = db.scalar(select(Organization).where(Organization.id == user.primary_organization_id))
    policy = _org_policy(org)

    try:
        _validate_user_login_state(db, user, policy)
    except UnauthorizedError as exc:
        _record_login_event(
            db,
            user=user,
            organization_id=user.primary_organization_id,
            identifier=ident,
            auth_method=resolved_method,
            outcome="locked" if exc.code == "ACCOUNT_LOCKED" else "inactive",
            failure_reason=exc.message,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise

    if not verify_password(password, user.password_hash):
        user.failed_login_attempts += 1
        max_attempts = policy["max_failed_attempts"]
        outcome = "invalid_credentials"
        reason = "Incorrect password"
        if user.failed_login_attempts >= max_attempts:
            user.locked_until = utc_now() + timedelta(minutes=policy["lockout_minutes"])
            outcome = "locked"
            reason = f"Locked after {max_attempts} failed attempts"
            record_audit_log(
                db,
                organization_id=user.primary_organization_id,
                actor_user_id=user.id,
                actor_email=user.email,
                request_id=request_id,
                event_type="ACCOUNT_LOCKED",
                module="auth",
                resource_type="user",
                resource_id=str(user.id),
                action="lock",
                outcome="denied",
                ip_address=ip_address,
                after_state={"failed_attempts": user.failed_login_attempts, "locked_until": user.locked_until.isoformat()},
            )

        _record_login_event(
            db,
            user=user,
            organization_id=user.primary_organization_id,
            identifier=ident,
            auth_method=resolved_method,
            outcome=outcome,
            failure_reason=reason,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        if outcome == "locked":
            raise UnauthorizedError(
                f"Account locked for {policy['lockout_minutes']} minutes due to repeated failed attempts.",
                code="ACCOUNT_LOCKED",
            )
        raise UnauthorizedError("Invalid credentials.", code="INVALID_CREDENTIALS")

    if user.password_expires_at and user.password_expires_at <= utc_now():
        _record_login_event(
            db,
            user=user,
            organization_id=user.primary_organization_id,
            identifier=ident,
            auth_method=resolved_method,
            outcome="expired_password",
            failure_reason="Password expired",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise UnauthorizedError(
            "Password has expired. Please reset your password or contact an administrator.",
            code="PASSWORD_EXPIRED",
        )

    target_org_id = _resolve_target_org_for_login(db, user, organization_code)

    if user.mfa_enabled:
        mfa_token, _, _ = create_jwt_token(
            subject=str(user.id),
            token_type="mfa_challenge",
            expires_delta=timedelta(minutes=settings.MFA_CHALLENGE_EXPIRE_MINUTES),
            organization_id=str(target_org_id),
            extra_claims={"auth_method": resolved_method, "ident": ident},
        )
        _record_login_event(
            db,
            user=user,
            organization_id=target_org_id,
            identifier=ident,
            auth_method=resolved_method,
            outcome="mfa_required",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        return AuthResponse(status="mfa_required", mfa_challenge_token=mfa_token)

    return _issue_session_and_tokens(
        db,
        user=user,
        organization_id=target_org_id,
        auth_method=resolved_method,
        identifier=ident,
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
        device_name_override=device_name,
        request_id=request_id,
    )


def request_phone_otp(
    db: Session,
    *,
    phone_number: str,
    purpose: str = "login",
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    """Generate and dispatch a time-limited OTP for phone-based login."""
    normalized = phone_number.strip()
    user = db.scalar(select(User).where(User.phone_number == normalized, User.is_deleted.is_(False)))
    otp_code = generate_secure_otp(6)

    if user:
        challenge = OTPChallenge(
            user_id=user.id,
            organization_id=user.primary_organization_id,
            channel="sms",
            destination=normalized,
            purpose=purpose,
            code_hash=hash_token(otp_code),
            expires_at=utc_now() + timedelta(minutes=settings.OTP_EXPIRE_MINUTES),
        )
        db.add(challenge)
        record_audit_log(
            db,
            organization_id=user.primary_organization_id,
            actor_user_id=user.id,
            actor_email=user.email,
            request_id=request_id,
            event_type="OTP_REQUESTED",
            module="auth",
            resource_type="otp_challenge",
            action="create",
            ip_address=ip_address,
            after_state={"channel": "sms", "purpose": purpose},
        )
        db.commit()
        dispatch_otp_notification(channel="sms", destination=normalized, otp_code=otp_code, purpose=purpose)

    resp: Dict[str, Any] = {
        "message": "If an active account matches that phone number, a verification OTP has been dispatched.",
        "expires_in_seconds": settings.OTP_EXPIRE_MINUTES * 60,
    }
    if settings.is_demo_enabled and user:
        resp["dev_otp_preview"] = otp_code
    return resp


def verify_phone_otp(
    db: Session,
    *,
    phone_number: str,
    otp_code: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    device_id: Optional[str] = None,
    device_name: Optional[str] = None,
    request_id: Optional[str] = None,
) -> AuthResponse:
    normalized = phone_number.strip()
    now = utc_now()
    challenge = db.scalar(
        select(OTPChallenge)
        .where(
            OTPChallenge.destination == normalized,
            OTPChallenge.consumed_at.is_(None),
        )
        .order_by(desc(OTPChallenge.created_at))
    )
    if not challenge or challenge.expires_at <= now or challenge.attempts >= challenge.max_attempts:
        raise UnauthorizedError("OTP is invalid or expired.", code="OTP_INVALID")

    challenge.attempts += 1
    if not verify_hashed_token(otp_code.strip(), challenge.code_hash):
        db.commit()
        raise UnauthorizedError("Invalid OTP code.", code="OTP_INVALID")

    user = db.scalar(select(User).where(User.id == challenge.user_id, User.is_deleted.is_(False)))
    if not user:
        raise UnauthorizedError("Account unavailable.", code="ACCOUNT_INACTIVE")

    org = db.scalar(select(Organization).where(Organization.id == user.primary_organization_id))
    _validate_user_login_state(db, user, _org_policy(org))
    challenge.consumed_at = now

    if user.mfa_enabled:
        mfa_token, _, _ = create_jwt_token(
            subject=str(user.id),
            token_type="mfa_challenge",
            expires_delta=timedelta(minutes=settings.MFA_CHALLENGE_EXPIRE_MINUTES),
            organization_id=str(user.primary_organization_id),
            extra_claims={"auth_method": "phone_otp", "ident": normalized},
        )
        db.commit()
        return AuthResponse(status="mfa_required", mfa_challenge_token=mfa_token)

    return _issue_session_and_tokens(
        db,
        user=user,
        organization_id=user.primary_organization_id,
        auth_method="phone_otp",
        identifier=normalized,
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
        device_name_override=device_name,
        request_id=request_id,
    )


def verify_mfa_challenge(
    db: Session,
    *,
    mfa_challenge_token: str,
    code: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    device_id: Optional[str] = None,
    device_name: Optional[str] = None,
    request_id: Optional[str] = None,
) -> AuthResponse:
    try:
        payload = decode_jwt_token(mfa_challenge_token, expected_type="mfa_challenge")
    except ValueError as exc:
        raise UnauthorizedError(str(exc), code="MFA_TOKEN_INVALID") from exc

    user_id = uuid.UUID(payload["sub"])
    org_id = uuid.UUID(payload["org_id"])
    user = db.scalar(select(User).where(User.id == user_id, User.is_deleted.is_(False)))
    if not user or not user.mfa_enabled or not user.mfa_secret_encrypted:
        raise UnauthorizedError("MFA challenge unavailable.", code="MFA_INVALID")

    secret = decrypt_secret(user.mfa_secret_encrypted)
    cleaned = code.strip().upper()
    verified = verify_totp_code(secret, cleaned)

    # Check single-use backup codes if TOTP didn't match
    if not verified and user.mfa_backup_codes_hash:
        hashed = hash_token(cleaned)
        if hashed in user.mfa_backup_codes_hash:
            verified = True
            user.mfa_backup_codes_hash = [h for h in user.mfa_backup_codes_hash if h != hashed]

    if not verified:
        _record_login_event(
            db,
            user=user,
            organization_id=org_id,
            identifier=user.email,
            auth_method="totp",
            outcome="mfa_failed",
            failure_reason="Invalid TOTP or backup code",
            ip_address=ip_address,
            user_agent=user_agent,
        )
        db.commit()
        raise UnauthorizedError("Invalid 2FA verification code.", code="MFA_CODE_INVALID")

    return _issue_session_and_tokens(
        db,
        user=user,
        organization_id=org_id,
        auth_method=payload.get("auth_method", "totp"),
        identifier=payload.get("ident", user.email),
        ip_address=ip_address,
        user_agent=user_agent,
        device_id=device_id,
        device_name_override=device_name,
        request_id=request_id,
    )


def refresh_auth_session(
    db: Session,
    *,
    refresh_token: str,
    ip_address: Optional[str] = None,
    user_agent: Optional[str] = None,
    request_id: Optional[str] = None,
) -> AuthResponse:
    """Rotate refresh token with strict reuse detection (revokes entire token family on replay)."""
    try:
        payload = decode_jwt_token(refresh_token, expected_type="refresh")
    except ValueError as exc:
        raise UnauthorizedError("Invalid or expired refresh token.", code="REFRESH_INVALID") from exc

    user_id = uuid.UUID(payload["sub"])
    session_id = uuid.UUID(payload["sid"])
    token_jti = payload["jti"]
    family_id = payload["fid"]
    org_id = uuid.UUID(payload["org_id"])

    session_row = db.scalar(select(UserSession).where(UserSession.id == session_id, UserSession.user_id == user_id))
    user = db.scalar(select(User).where(User.id == user_id, User.is_deleted.is_(False)))
    if not session_row or not user or user.status != "active":
        raise UnauthorizedError("Session is no longer valid.", code="SESSION_INVALID")

    now = utc_now()
    # Replay / token reuse detection
    if session_row.revoked_at is not None or session_row.refresh_token_jti != token_jti:
        family_sessions = db.scalars(
            select(UserSession).where(
                UserSession.token_family_id == family_id,
                UserSession.revoked_at.is_(None),
            )
        ).all()
        for fs in family_sessions:
            fs.revoked_at = now
            fs.revocation_reason = "Refresh token reuse detected"
            cache_backend.set(f"revoked_sid:{fs.id}", "1", ttl_seconds=60 * 60 * 24)
        record_audit_log(
            db,
            organization_id=org_id,
            actor_user_id=user.id,
            actor_email=user.email,
            request_id=request_id,
            event_type="TOKEN_REUSE_DETECTED",
            module="auth",
            resource_type="user_session",
            resource_id=str(session_id),
            action="revoke",
            outcome="denied",
            ip_address=ip_address,
            user_agent=user_agent,
            after_state={"family_id": family_id},
        )
        db.commit()
        raise UnauthorizedError("Token reuse detected. All sessions in this family were revoked.", code="TOKEN_REUSE_REVOKED")

    if session_row.expires_at <= now:
        raise UnauthorizedError("Refresh session expired.", code="SESSION_EXPIRED")

    new_jti = str(uuid.uuid4())
    session_row.refresh_token_jti = new_jti
    session_row.last_active_at = now
    if ip_address:
        session_row.ip_address = ip_address

    access_token, _, _ = create_jwt_token(
        subject=str(user.id),
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
        organization_id=str(org_id),
        session_id=str(session_row.id),
    )
    new_refresh_token, _, _ = create_jwt_token(
        subject=str(user.id),
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        organization_id=str(org_id),
        session_id=str(session_row.id),
        family_id=family_id,
        jti=new_jti,
    )
    db.commit()

    context = build_auth_context(db, user=user, organization_id=org_id, session_id=session_row.id)
    return AuthResponse(
        status="authenticated",
        access_token=access_token,
        refresh_token=new_refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        context=context,
    )


def setup_totp_for_user(db: Session, user: User) -> Tuple[str, str]:
    secret = generate_totp_secret()
    user.mfa_secret_encrypted = encrypt_secret(secret)
    db.commit()
    uri = build_provisioning_uri(secret, user.email)
    return (secret, uri)


def enable_totp_for_user(
    db: Session,
    *,
    user: User,
    totp_code: str,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> List[str]:
    if not user.mfa_secret_encrypted:
        raise ValidationAppError("Initialize 2FA setup before verifying code.")
    secret = decrypt_secret(user.mfa_secret_encrypted)
    if not verify_totp_code(secret, totp_code):
        raise ValidationAppError("Invalid authenticator code. Please try again.")

    backup_codes = generate_backup_codes(8)
    user.mfa_enabled = True
    user.mfa_backup_codes_hash = [hash_token(code) for code in backup_codes]

    record_audit_log(
        db,
        organization_id=user.primary_organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        request_id=request_id,
        event_type="MFA_ENABLED",
        module="workspace",
        resource_type="user",
        resource_id=str(user.id),
        action="configure",
        ip_address=ip_address,
    )
    db.commit()
    return backup_codes


def disable_totp_for_user(
    db: Session,
    *,
    user: User,
    password: str,
    totp_code: str,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    if not verify_password(password, user.password_hash):
        raise UnauthorizedError("Incorrect password.")
    if user.mfa_secret_encrypted:
        secret = decrypt_secret(user.mfa_secret_encrypted)
        if not verify_totp_code(secret, totp_code):
            raise ValidationAppError("Invalid authenticator code.")

    user.mfa_enabled = False
    user.mfa_secret_encrypted = None
    user.mfa_backup_codes_hash = []
    record_audit_log(
        db,
        organization_id=user.primary_organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        request_id=request_id,
        event_type="MFA_DISABLED",
        module="workspace",
        resource_type="user",
        resource_id=str(user.id),
        action="configure",
        ip_address=ip_address,
    )
    db.commit()


def _enforce_password_history_and_update(db: Session, user: User, new_password: str) -> None:
    err = validate_password_strength(new_password)
    if err:
        raise ValidationAppError(err)

    org = db.scalar(select(Organization).where(Organization.id == user.primary_organization_id))
    policy = _org_policy(org)
    history_limit = policy["password_history_count"]

    recent_hashes = db.scalars(
        select(PasswordHistory)
        .where(PasswordHistory.user_id == user.id)
        .order_by(desc(PasswordHistory.created_at))
        .limit(history_limit)
    ).all()

    if verify_password(new_password, user.password_hash) or any(
        verify_password(new_password, ph.password_hash) for ph in recent_hashes
    ):
        raise ValidationAppError(
            f"New password cannot match any of your last {history_limit} passwords."
        )

    now = utc_now()
    new_hash = hash_password(new_password)
    user.password_hash = new_hash
    user.password_changed_at = now
    user.password_expires_at = now + timedelta(days=policy["password_expiry_days"])
    user.must_change_password = False

    db.add(PasswordHistory(user_id=user.id, password_hash=new_hash))


def change_authenticated_password(
    db: Session,
    *,
    user: User,
    current_password: str,
    new_password: str,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    if not verify_password(current_password, user.password_hash):
        raise UnauthorizedError("Current password is incorrect.")
    _enforce_password_history_and_update(db, user, new_password)
    record_audit_log(
        db,
        organization_id=user.primary_organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        request_id=request_id,
        event_type="PASSWORD_CHANGED",
        module="workspace",
        resource_type="user",
        resource_id=str(user.id),
        action="edit",
        ip_address=ip_address,
    )
    db.commit()


def request_password_reset(
    db: Session,
    *,
    email: str,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> Dict[str, Any]:
    user = db.scalar(select(User).where(User.email == email.strip().lower(), User.is_deleted.is_(False)))
    raw_token = secrets.token_urlsafe(32)

    if user:
        prt = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=utc_now() + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
        db.add(prt)
        record_audit_log(
            db,
            organization_id=user.primary_organization_id,
            actor_user_id=user.id,
            actor_email=user.email,
            request_id=request_id,
            event_type="PASSWORD_RESET_REQUESTED",
            module="auth",
            resource_type="password_reset_token",
            action="create",
            ip_address=ip_address,
        )
        db.commit()
        dispatch_password_reset_email(email=user.email, reset_token=raw_token)

    resp: Dict[str, Any] = {
        "message": "If an account exists for that email, a password reset link has been issued."
    }
    if settings.is_demo_enabled and user:
        resp["dev_reset_token_preview"] = raw_token
    return resp


def confirm_password_reset(
    db: Session,
    *,
    token: str,
    new_password: str,
    request_id: Optional[str] = None,
    ip_address: Optional[str] = None,
) -> None:
    now = utc_now()
    token_hash = hash_token(token.strip())
    prt = db.scalar(
        select(PasswordResetToken).where(
            PasswordResetToken.token_hash == token_hash,
            PasswordResetToken.used_at.is_(None),
        )
    )
    if not prt or prt.expires_at <= now:
        raise ValidationAppError("Password reset token is invalid or expired.")

    user = db.scalar(select(User).where(User.id == prt.user_id, User.is_deleted.is_(False)))
    if not user:
        raise ValidationAppError("Associated account is unavailable.")

    _enforce_password_history_and_update(db, user, new_password)
    user.failed_login_attempts = 0
    user.locked_until = None
    if user.status == "locked":
        user.status = "active"
    prt.used_at = now

    record_audit_log(
        db,
        organization_id=user.primary_organization_id,
        actor_user_id=user.id,
        actor_email=user.email,
        request_id=request_id,
        event_type="PASSWORD_RESET_COMPLETED",
        module="auth",
        resource_type="user",
        resource_id=str(user.id),
        action="edit",
        ip_address=ip_address,
    )
    db.commit()
