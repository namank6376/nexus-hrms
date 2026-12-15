import uuid
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.common import EnterpriseEmail


class AccountAccessRequestCreate(BaseModel):
    organization_code: str = Field(min_length=2, max_length=64)
    email: EnterpriseEmail
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    phone_number: Optional[str] = Field(default=None, max_length=32)
    message: Optional[str] = Field(default=None, max_length=500)

    @field_validator("organization_code", "first_name", "last_name")
    @classmethod
    def trim_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("This field cannot be blank.")
        return cleaned

    @field_validator("phone_number", "message")
    @classmethod
    def normalize_optional_text(cls, value: Optional[str]) -> Optional[str]:
        cleaned = value.strip() if value else None
        return cleaned or None


class AccountAccessRequestOut(BaseModel):
    id: uuid.UUID
    organization_id: uuid.UUID
    email: str
    first_name: str
    last_name: str
    phone_number: Optional[str]
    message: Optional[str]
    status: str
    reviewed_by_user_id: Optional[uuid.UUID]
    reviewed_at: Optional[datetime]
    review_note: Optional[str]
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)


class AccountAccessProvision(BaseModel):
    initial_password: str = Field(min_length=10)
    employee_code: Optional[str] = Field(default=None, max_length=64)


class AccountAccessReject(BaseModel):
    review_note: Optional[str] = Field(default=None, max_length=500)
