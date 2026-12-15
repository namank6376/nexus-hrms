from typing import List
from fastapi import APIRouter, Depends, Request
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_active_organization_id, get_current_principal, get_current_user
from app.core.config import settings
from app.core.exceptions import NotFoundError, UnauthorizedError
from app.db.session import get_db
from app.db.seed import DEMO_PASSWORD
from app.models.auth import User
from app.models.organization import Organization
from app.schemas.auth import (
    AuthContextResponse,
    AuthResponse,
    ChangePasswordRequest,
    LoginRequest,
    LogoutRequest,
    MFAChallengeVerifyRequest,
    MFADisableRequest,
    MFAEnableRequest,
    MFAEnableResponse,
    MFASetupResponse,
    OTPRequestPayload,
    OTPVerifyRequest,
    PasswordResetConfirmPayload,
    PasswordResetRequestPayload,
    RefreshTokenRequest,
    SSOCallbackRequest,
)
from app.schemas.common import MessageResponse
from app.services.auth_service import (
    authenticate_with_password,
    build_auth_context,
    change_authenticated_password,
    confirm_password_reset,
    disable_totp_for_user,
    enable_totp_for_user,
    refresh_auth_session,
    request_password_reset,
    request_phone_otp,
    setup_totp_for_user,
    verify_mfa_challenge,
    verify_phone_otp,
)
from app.services.session_service import revoke_session_by_id

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    return authenticate_with_password(
        db,
        identifier=payload.identifier,
        password=payload.password,
        auth_mode=payload.auth_mode,
        organization_code=payload.organization_code,
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
        device_id=payload.device_id,
        device_name=payload.device_name,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/otp/request")
def otp_request(payload: OTPRequestPayload, request: Request, db: Session = Depends(get_db)):
    return request_phone_otp(
        db,
        phone_number=payload.phone_number,
        purpose=payload.purpose,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.post("/otp/verify", response_model=AuthResponse)
def otp_verify(payload: OTPVerifyRequest, request: Request, db: Session = Depends(get_db)):
    return verify_phone_otp(
        db,
        phone_number=payload.phone_number,
        otp_code=payload.otp_code,
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
        device_id=payload.device_id,
        device_name=payload.device_name,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/mfa/verify", response_model=AuthResponse)
def mfa_verify(payload: MFAChallengeVerifyRequest, request: Request, db: Session = Depends(get_db)):
    return verify_mfa_challenge(
        db,
        mfa_challenge_token=payload.mfa_challenge_token,
        code=payload.code,
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
        device_id=payload.device_id,
        device_name=payload.device_name,
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/refresh", response_model=AuthResponse)
def refresh_token(payload: RefreshTokenRequest, request: Request, db: Session = Depends(get_db)):
    return refresh_auth_session(
        db,
        refresh_token=payload.refresh_token,
        ip_address=getattr(request.state, "client_ip", None),
        user_agent=request.headers.get("user-agent"),
        request_id=getattr(request.state, "request_id", None),
    )


@router.post("/logout", response_model=MessageResponse)
def logout(
    request: Request,
    _payload: LogoutRequest | None = None,
    principal=Depends(get_current_principal),
    db: Session = Depends(get_db),
):
    user, _, session_id = principal
    if session_id:
        revoke_session_by_id(
            db,
            session_id=session_id,
            actor_user=user,
            target_user_id=user.id,
            reason="User logged out",
            request_id=getattr(request.state, "request_id", None),
            ip_address=getattr(request.state, "client_ip", None),
        )
    return MessageResponse(message="Logged out successfully.")


@router.get("/context", response_model=AuthContextResponse)
def auth_context(
    principal=Depends(get_current_principal),
    active_org_id=Depends(get_active_organization_id),
    db: Session = Depends(get_db),
):
    user, _, session_id = principal
    return build_auth_context(db, user=user, organization_id=active_org_id, session_id=session_id)


@router.post("/password/change", response_model=MessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    change_authenticated_password(
        db,
        user=user,
        current_password=payload.current_password,
        new_password=payload.new_password,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Password updated successfully.")


@router.post("/password/reset-request")
def password_reset_request(
    payload: PasswordResetRequestPayload,
    request: Request,
    db: Session = Depends(get_db),
):
    return request_password_reset(
        db,
        email=payload.email,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )


@router.post("/password/reset-confirm", response_model=MessageResponse)
def password_reset_confirm(
    payload: PasswordResetConfirmPayload,
    request: Request,
    db: Session = Depends(get_db),
):
    confirm_password_reset(
        db,
        token=payload.token,
        new_password=payload.new_password,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Password has been reset successfully.")


@router.post("/mfa/setup", response_model=MFASetupResponse)
def mfa_setup(user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    secret, uri = setup_totp_for_user(db, user)
    return MFASetupResponse(secret=secret, provisioning_uri=uri)


@router.post("/mfa/enable", response_model=MFAEnableResponse)
def mfa_enable(
    payload: MFAEnableRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    codes = enable_totp_for_user(
        db,
        user=user,
        totp_code=payload.totp_code,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MFAEnableResponse(enabled=True, backup_codes=codes)


@router.post("/mfa/disable", response_model=MessageResponse)
def mfa_disable(
    payload: MFADisableRequest,
    request: Request,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    disable_totp_for_user(
        db,
        user=user,
        password=payload.password,
        totp_code=payload.totp_code,
        request_id=getattr(request.state, "request_id", None),
        ip_address=getattr(request.state, "client_ip", None),
    )
    return MessageResponse(message="Two-factor authentication disabled.")


@router.get("/sso/providers")
def list_sso_providers(organization_code: str = "NEXUS_GLOBAL", db: Session = Depends(get_db)):
    org = db.scalar(
        select(Organization).where(
            Organization.code == organization_code.upper(),
            Organization.is_deleted.is_(False),
        )
    )
    if not org:
        raise NotFoundError("Organization not found.")
    sso = org.sso_config or {}
    return {
        "organization_code": org.code,
        "organization_name": org.name,
        "oidc": {
            "enabled": bool(sso.get("oidc", {}).get("enabled", False)),
            "provider_name": sso.get("oidc", {}).get("provider_name") or "Enterprise OIDC",
        },
        "saml": {
            "enabled": bool(sso.get("saml", {}).get("enabled", False)),
            "provider_name": sso.get("saml", {}).get("provider_name") or "Enterprise SAML 2.0",
        },
    }


@router.post("/sso/{provider}/callback")
def sso_callback(provider: str, payload: SSOCallbackRequest, db: Session = Depends(get_db)):
    org = db.scalar(
        select(Organization).where(
            Organization.code == payload.organization_code.upper(),
            Organization.is_deleted.is_(False),
        )
    )
    if not org:
        raise NotFoundError("Organization not found.")
    sso_entry = (org.sso_config or {}).get(provider.lower(), {})
    if not sso_entry.get("enabled"):
        raise UnauthorizedError(
            f"{provider.upper()} SSO is not enabled for organization {org.code}. Configure IdP metadata in Organization Settings.",
            code="SSO_NOT_CONFIGURED",
        )
    raise UnauthorizedError("External IdP signature verification requires production IdP certificate configuration.", code="SSO_IDP_REQUIRED")


@router.get("/dev-accounts")
def dev_accounts(db: Session = Depends(get_db)):
    """Development-only demo persona listing (disabled outside development demo mode)."""
    if not settings.is_demo_enabled:
        raise NotFoundError("Endpoint unavailable.")
    users = db.scalars(
        select(User).where(User.email.like("%@nexus-demo.local"), User.is_deleted.is_(False))
    ).all()
    return {
        "demo_mode": True,
        "warning": "Development seed accounts only. Never enabled in production.",
        "default_password": DEMO_PASSWORD,
        "accounts": [
            {
                "display_name": u.display_name,
                "email": u.email,
                "employee_code": u.employee_code,
                "phone_number": u.phone_number,
                "is_super_admin": u.is_super_admin,
            }
            for u in users
        ],
    }
