import uuid
from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field


class PermissionOut(BaseModel):
    id: uuid.UUID
    code: str
    module: str
    resource: str
    action: str
    description: str
    is_sensitive: bool

    model_config = ConfigDict(from_attributes=True)


class RolePermissionGrant(BaseModel):
    permission_code: str
    effect: str = Field(default="allow", pattern="^(allow|deny)$")
    scope_type: str = Field(
        default="organization",
        pattern="^(all|organization|legal_entity|location|department|direct_reports|self)$",
    )


class RolePermissionOut(BaseModel):
    permission_code: str
    module: str
    action: str
    effect: str
    scope_type: str


class RoleCreate(BaseModel):
    code: str = Field(..., min_length=2, max_length=64, pattern="^[a-z0-9_]+$")
    name: str = Field(..., min_length=2, max_length=120)
    description: Optional[str] = None
    parent_role_id: Optional[uuid.UUID] = None
    clone_from_role_id: Optional[uuid.UUID] = None
    is_template: bool = False
    priority: int = Field(default=100, ge=1, le=999)
    permissions: List[RolePermissionGrant] = Field(default_factory=list)


class RoleUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = None
    parent_role_id: Optional[uuid.UUID] = None
    priority: Optional[int] = Field(default=None, ge=1, le=999)
    is_active: Optional[bool] = None
    permissions: Optional[List[RolePermissionGrant]] = None


class RoleOut(BaseModel):
    id: uuid.UUID
    organization_id: Optional[uuid.UUID]
    parent_role_id: Optional[uuid.UUID]
    code: str
    name: str
    description: Optional[str]
    is_system: bool
    is_template: bool
    priority: int
    is_active: bool
    permissions: List[RolePermissionOut] = Field(default_factory=list)
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class UserPermissionOverrideRequest(BaseModel):
    permission_code: str
    effect: str = Field(default="deny", pattern="^(allow|deny)$")
    scope_type: str = Field(
        default="organization",
        pattern="^(all|organization|legal_entity|location|department|direct_reports|self)$",
    )
    scope_id: Optional[uuid.UUID] = None
    reason: Optional[str] = None
