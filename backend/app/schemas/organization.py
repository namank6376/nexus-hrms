import uuid
from datetime import datetime
from typing import Any, Dict, Optional
from pydantic import BaseModel, ConfigDict, Field


class SecurityPolicySchema(BaseModel):
    max_failed_attempts: int = Field(default=5, ge=3, le=20)
    lockout_minutes: int = Field(default=15, ge=1, le=1440)
    password_expiry_days: int = Field(default=90, ge=15, le=365)
    password_history_count: int = Field(default=5, ge=1, le=24)
    session_ttl_minutes: int = Field(default=480, ge=15, le=10080)
    mfa_required_roles: list[str] = Field(default_factory=list)
    allowed_auth_methods: list[str] = Field(
        default_factory=lambda: ["password_email", "password_employee_id", "phone_otp"]
    )


class OrganizationCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40, pattern="^[A-Z0-9_-]+$")
    name: str = Field(..., min_length=2, max_length=180)
    legal_name: str = Field(..., min_length=2, max_length=220)
    industry: Optional[str] = None
    country_code: str = Field(default="US", min_length=2, max_length=8)
    default_currency: str = Field(default="USD", min_length=3, max_length=8)
    default_timezone: str = Field(default="UTC", max_length=64)
    default_language: str = Field(default="en", max_length=16)


class OrganizationUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=180)
    legal_name: Optional[str] = Field(default=None, min_length=2, max_length=220)
    industry: Optional[str] = None
    country_code: Optional[str] = Field(default=None, min_length=2, max_length=8)
    default_currency: Optional[str] = Field(default=None, min_length=3, max_length=8)
    default_timezone: Optional[str] = Field(default=None, max_length=64)
    default_language: Optional[str] = Field(default=None, max_length=16)
    status: Optional[str] = Field(default=None, pattern="^(active|suspended|archived)$")
    security_policy: Optional[SecurityPolicySchema] = None
    sso_config: Optional[Dict[str, Any]] = None


class OrganizationOut(BaseModel):
    id: uuid.UUID
    code: str
    name: str
    legal_name: str
    industry: Optional[str]
    country_code: str
    default_currency: str
    default_timezone: str
    default_language: str
    logo_url: Optional[str]
    status: str
    security_policy: Dict[str, Any]
    sso_config: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LegalEntityCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=180)
    parent_entity_id: Optional[uuid.UUID] = None
    registration_number: Optional[str] = None
    tax_id: Optional[str] = None
    country_code: str = Field(default="US", min_length=2, max_length=8)
    currency_code: str = Field(default="USD", min_length=3, max_length=8)
    fiscal_year_start_month: int = Field(default=1, ge=1, le=12)
    address: Dict[str, Any] = Field(default_factory=dict)


class LegalEntityUpdate(BaseModel):
    name: Optional[str] = None
    parent_entity_id: Optional[uuid.UUID] = None
    registration_number: Optional[str] = None
    tax_id: Optional[str] = None
    country_code: Optional[str] = None
    currency_code: Optional[str] = None
    fiscal_year_start_month: Optional[int] = Field(default=None, ge=1, le=12)
    address: Optional[Dict[str, Any]] = None
    is_active: Optional[bool] = None


class LegalEntityOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    parent_entity_id: Optional[uuid.UUID]
    code: str
    name: str
    registration_number: Optional[str]
    tax_id: Optional[str]
    country_code: str
    currency_code: str
    fiscal_year_start_month: int
    address: Dict[str, Any]
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class BusinessUnitCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=180)
    legal_entity_id: Optional[uuid.UUID] = None
    description: Optional[str] = None
    cost_center_code: Optional[str] = None


class BusinessUnitUpdate(BaseModel):
    name: Optional[str] = None
    legal_entity_id: Optional[uuid.UUID] = None
    description: Optional[str] = None
    cost_center_code: Optional[str] = None
    is_active: Optional[bool] = None


class BusinessUnitOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    legal_entity_id: Optional[uuid.UUID]
    code: str
    name: str
    description: Optional[str]
    cost_center_code: Optional[str]
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class LocationCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=180)
    legal_entity_id: Optional[uuid.UUID] = None
    location_type: str = Field(default="office", pattern="^(hq|branch|office|warehouse|remote_hub)$")
    country_code: str = Field(default="US", min_length=2, max_length=8)
    state_province: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    timezone: str = Field(default="UTC", max_length=64)
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    geofence_radius_meters: int = Field(default=200, ge=25, le=10000)


class LocationUpdate(BaseModel):
    name: Optional[str] = None
    legal_entity_id: Optional[uuid.UUID] = None
    location_type: Optional[str] = Field(default=None, pattern="^(hq|branch|office|warehouse|remote_hub)$")
    country_code: Optional[str] = None
    state_province: Optional[str] = None
    city: Optional[str] = None
    postal_code: Optional[str] = None
    address_line1: Optional[str] = None
    address_line2: Optional[str] = None
    timezone: Optional[str] = None
    latitude: Optional[float] = Field(default=None, ge=-90.0, le=90.0)
    longitude: Optional[float] = Field(default=None, ge=-180.0, le=180.0)
    geofence_radius_meters: Optional[int] = Field(default=None, ge=25, le=10000)
    is_active: Optional[bool] = None


class LocationOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    legal_entity_id: Optional[uuid.UUID]
    code: str
    name: str
    location_type: str
    country_code: str
    state_province: Optional[str]
    city: Optional[str]
    postal_code: Optional[str]
    address_line1: Optional[str]
    timezone: str
    latitude: Optional[float]
    longitude: Optional[float]
    geofence_radius_meters: int
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class DepartmentCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=40)
    name: str = Field(..., min_length=2, max_length=180)
    legal_entity_id: Optional[uuid.UUID] = None
    business_unit_id: Optional[uuid.UUID] = None
    location_id: Optional[uuid.UUID] = None
    parent_department_id: Optional[uuid.UUID] = None
    cost_center: Optional[str] = None
    head_user_id: Optional[uuid.UUID] = None


class DepartmentUpdate(BaseModel):
    name: Optional[str] = None
    legal_entity_id: Optional[uuid.UUID] = None
    business_unit_id: Optional[uuid.UUID] = None
    location_id: Optional[uuid.UUID] = None
    parent_department_id: Optional[uuid.UUID] = None
    cost_center: Optional[str] = None
    head_user_id: Optional[uuid.UUID] = None
    is_active: Optional[bool] = None


class DepartmentOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    legal_entity_id: Optional[uuid.UUID]
    business_unit_id: Optional[uuid.UUID]
    location_id: Optional[uuid.UUID]
    parent_department_id: Optional[uuid.UUID]
    code: str
    name: str
    cost_center: Optional[str]
    head_user_id: Optional[uuid.UUID]
    is_active: bool
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class OrganizationSummaryOut(BaseModel):
    organization_id: uuid.UUID
    organization_name: str
    legal_entities_count: int
    business_units_count: int
    locations_count: int
    departments_count: int
    users_count: int
    active_sessions_count: int
    suspicious_logins_24h: int
    roles_count: int
