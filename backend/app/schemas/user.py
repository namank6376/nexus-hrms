import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field

from app.schemas.common import EnterpriseEmail


class UserRoleAssignmentIn(BaseModel):
    role_id: uuid.UUID
    scope_type: str = Field(
        default="organization",
        pattern="^(all|organization|legal_entity|location|department|direct_reports|self)$",
    )
    scope_id: Optional[uuid.UUID] = None
    valid_from: Optional[datetime] = None
    valid_until: Optional[datetime] = None


class UserRoleOut(BaseModel):
    id: uuid.UUID
    role_id: uuid.UUID
    role_code: str
    role_name: str
    scope_type: str
    scope_id: Optional[uuid.UUID]
    valid_from: Optional[datetime]
    valid_until: Optional[datetime]


class UserCreate(BaseModel):
    email: EnterpriseEmail
    employee_code: Optional[str] = Field(default=None, max_length=64)
    phone_number: Optional[str] = Field(default=None, max_length=32)
    first_name: str = Field(..., min_length=1, max_length=100)
    last_name: str = Field(..., min_length=1, max_length=100)
    password: str = Field(..., min_length=10)
    default_location_id: Optional[uuid.UUID] = None
    default_department_id: Optional[uuid.UUID] = None
    must_change_password: bool = True
    roles: List[UserRoleAssignmentIn] = Field(default_factory=list)


class UserUpdate(BaseModel):
    employee_code: Optional[str] = None
    phone_number: Optional[str] = None
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    status: Optional[str] = Field(default=None, pattern="^(active|inactive|locked|pending_verification)$")
    default_location_id: Optional[uuid.UUID] = None
    default_department_id: Optional[uuid.UUID] = None
    must_change_password: Optional[bool] = None


class UserOut(BaseModel):
    id: uuid.UUID
    primary_organization_id: uuid.UUID
    employee_code: Optional[str]
    email: str
    phone_number: Optional[str]
    first_name: str
    last_name: str
    display_name: str
    status: str
    failed_login_attempts: int
    locked_until: Optional[datetime]
    mfa_enabled: bool
    must_change_password: bool
    default_location_id: Optional[uuid.UUID]
    default_department_id: Optional[uuid.UUID]
    last_login_at: Optional[datetime]
    last_login_ip: Optional[str]
    is_super_admin: bool
    roles: List[UserRoleOut] = Field(default_factory=list)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AssignUserRolesRequest(BaseModel):
    assignments: List[UserRoleAssignmentIn]


class AdminPasswordRecoveryResponse(BaseModel):
    user_id: uuid.UUID
    recovery_token: str
    expires_at: datetime
    message: str
