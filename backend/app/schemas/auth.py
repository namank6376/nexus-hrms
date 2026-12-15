import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import EnterpriseEmail


class LoginRequest(BaseModel):
    identifier: str = Field(..., min_length=2, description="Email address or Employee ID")
    password: str = Field(..., min_length=1)
    auth_mode: str = Field(default="auto", pattern="^(auto|email|employee_id)$")
    organization_code: Optional[str] = None
    device_id: Optional[str] = None
    device_name: Optional[str] = None


class OTPRequestPayload(BaseModel):
    phone_number: str = Field(..., min_length=6, max_length=32)
    purpose: str = Field(default="login", pattern="^(login|mfa_recovery)$")


class OTPVerifyRequest(BaseModel):
    phone_number: str = Field(..., min_length=6, max_length=32)
    otp_code: str = Field(..., min_length=4, max_length=10)
    device_id: Optional[str] = None
    device_name: Optional[str] = None


class MFAChallengeVerifyRequest(BaseModel):
    mfa_challenge_token: str
    code: str = Field(..., min_length=6, max_length=16, description="6-digit TOTP or backup code")
    device_id: Optional[str] = None
    device_name: Optional[str] = None


class RefreshTokenRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: Optional[str] = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=10)


class PasswordResetRequestPayload(BaseModel):
    email: EnterpriseEmail


class PasswordResetConfirmPayload(BaseModel):
    token: str = Field(..., min_length=16)
    new_password: str = Field(..., min_length=10)


class MFASetupResponse(BaseModel):
    secret: str
    provisioning_uri: str
    issuer: str = "NEXUS HRMS"


class MFAEnableRequest(BaseModel):
    totp_code: str = Field(..., min_length=6, max_length=8)


class MFAEnableResponse(BaseModel):
    enabled: bool
    backup_codes: List[str]


class MFADisableRequest(BaseModel):
    password: str
    totp_code: str = Field(..., min_length=6, max_length=16)


class SSOCallbackRequest(BaseModel):
    organization_code: str
    external_email: EnterpriseEmail
    assertion_token: str


class OrganizationBrief(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    legal_name: str
    default_currency: str
    default_timezone: str
    status: str

    model_config = ConfigDict(from_attributes=True)


class ModuleNavItem(BaseModel):
    code: str
    label: str
    route: str
    icon: str
    order: int
    phase: int
    implemented_now: bool
    scope: str


class AuthContextResponse(BaseModel):
    user_id: uuid.UUID
    email: str
    employee_code: Optional[str]
    first_name: str
    last_name: str
    display_name: str
    phone_number: Optional[str]
    is_super_admin: bool
    mfa_enabled: bool
    must_change_password: bool
    password_expires_at: Optional[datetime]
    employment_status_summary: str
    active_organization: OrganizationBrief
    accessible_organizations: List[OrganizationBrief]
    default_location_id: Optional[uuid.UUID]
    default_location_name: Optional[str]
    default_department_id: Optional[uuid.UUID]
    default_department_name: Optional[str]
    roles: List[str]
    role_names: List[str]
    permissions: Dict[str, str]
    allowed_modules: List[ModuleNavItem]
    allowed_widgets: List[str]
    session_id: Optional[uuid.UUID]


class AuthResponse(BaseModel):
    status: str  # "authenticated" | "mfa_required"
    access_token: Optional[str] = None
    refresh_token: Optional[str] = None
    token_type: str = "bearer"
    expires_in: Optional[int] = None
    mfa_challenge_token: Optional[str] = None
    suspicious_login: bool = False
    risk_factors: List[str] = Field(default_factory=list)
    context: Optional[AuthContextResponse] = None


class UserSessionOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    device_name: str
    browser: str
    os: str
    ip_address: Optional[str]
    is_suspicious: bool
    last_active_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime]
    revocation_reason: Optional[str]
    created_at: datetime
    is_current: bool = False

    model_config = ConfigDict(from_attributes=True)


class LoginEventOut(BaseModel):
    id: uuid.UUID
    user_id: Optional[uuid.UUID]
    organization_id: Optional[uuid.UUID]
    identifier_attempted: str
    auth_method: str
    outcome: str
    failure_reason: Optional[str]
    ip_address: Optional[str]
    device_summary: Optional[str]
    risk_score: int
    is_suspicious: bool
    risk_factors: List[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
