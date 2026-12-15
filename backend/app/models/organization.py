import uuid
from typing import Any, Dict, Optional

from sqlalchemy import Boolean, ForeignKey, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID, JSONType
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin


def default_security_policy() -> Dict[str, Any]:
    return {
        "max_failed_attempts": 5,
        "lockout_minutes": 15,
        "password_expiry_days": 90,
        "password_history_count": 5,
        "session_ttl_minutes": 480,
        "mfa_required_roles": ["super_admin", "organization_admin", "payroll_admin"],
        "allowed_auth_methods": ["password_email", "password_employee_id", "phone_otp"],
    }


def default_sso_config() -> Dict[str, Any]:
    return {
        "oidc": {"enabled": False, "provider_name": "", "issuer_url": "", "client_id": ""},
        "saml": {"enabled": False, "provider_name": "", "idp_entity_id": "", "sso_url": ""},
    }


class Organization(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Top-level tenant organization supporting multi-company MNC hierarchies."""

    __tablename__ = "organizations"

    code: Mapped[str] = mapped_column(String(40), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    legal_name: Mapped[str] = mapped_column(String(220), nullable=False)
    industry: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country_code: Mapped[str] = mapped_column(String(8), default="US", nullable=False)
    default_currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    default_timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    default_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    logo_url: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    security_policy: Mapped[Dict[str, Any]] = mapped_column(
        JSONType(), default=default_security_policy, nullable=False
    )
    sso_config: Mapped[Dict[str, Any]] = mapped_column(
        JSONType(), default=default_sso_config, nullable=False
    )

    legal_entities = relationship("LegalEntity", back_populates="organization", cascade="all, delete-orphan")
    business_units = relationship("BusinessUnit", back_populates="organization", cascade="all, delete-orphan")
    locations = relationship("Location", back_populates="organization", cascade="all, delete-orphan")
    departments = relationship("Department", back_populates="organization", cascade="all, delete-orphan")


class LegalEntity(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Subsidiaries and distinct legal entities under an organization."""

    __tablename__ = "legal_entities"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_legal_entities_org_code"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    parent_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("legal_entities.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    registration_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    tax_id: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    country_code: Mapped[str] = mapped_column(String(8), default="US", nullable=False)
    currency_code: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)
    fiscal_year_start_month: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    address: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization = relationship("Organization", back_populates="legal_entities")


class BusinessUnit(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Operational business units or divisions within an organization or legal entity."""

    __tablename__ = "business_units"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_business_units_org_code"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    legal_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("legal_entities.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cost_center_code: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization = relationship("Organization", back_populates="business_units")


class Location(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Branches, offices, and geofence-ready work locations."""

    __tablename__ = "locations"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_locations_org_code"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    legal_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("legal_entities.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    location_type: Mapped[str] = mapped_column(String(40), default="office", nullable=False)
    country_code: Mapped[str] = mapped_column(String(8), default="US", nullable=False)
    state_province: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    city: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    postal_code: Mapped[Optional[str]] = mapped_column(String(30), nullable=True)
    address_line1: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    address_line2: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Numeric(10, 7), nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Numeric(10, 7), nullable=True)
    geofence_radius_meters: Mapped[int] = mapped_column(Integer, default=200, nullable=False)
    branch_admin_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True, name="fk_locations_branch_admin"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization = relationship("Organization", back_populates="locations")


class Department(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Hierarchical departments with parent links, cost center, and location binding."""

    __tablename__ = "departments"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_departments_org_code"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    legal_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("legal_entities.id", ondelete="SET NULL"), nullable=True
    )
    business_unit_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("business_units.id", ondelete="SET NULL"), nullable=True
    )
    location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("locations.id", ondelete="SET NULL"), nullable=True
    )
    parent_department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(180), nullable=False)
    cost_center: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    head_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(),
        ForeignKey("users.id", ondelete="SET NULL", use_alter=True, name="fk_departments_head_user"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    organization = relationship("Organization", back_populates="departments")
