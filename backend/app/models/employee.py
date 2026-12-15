import uuid
from datetime import date, datetime
from typing import Any, Dict, List, Optional

from sqlalchemy import Boolean, Date, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID, JSONType, UTCDateTime
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDPrimaryKeyMixin, utc_now


class Designation(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Job designations, grades, and compensation bands scoped to an organization."""

    __tablename__ = "designations"
    __table_args__ = (
        UniqueConstraint("organization_id", "code", name="uq_designations_org_code"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    code: Mapped[str] = mapped_column(String(40), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    grade_level: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    band: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Employee(Base, UUIDPrimaryKeyMixin, TimestampMixin, SoftDeleteMixin):
    """Master employee record linking IAM identity, org structure, and lifecycle status."""

    __tablename__ = "employees"
    __table_args__ = (
        UniqueConstraint("organization_id", "employee_id_number", name="uq_employees_org_emp_num"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), unique=True, nullable=True, index=True
    )
    employee_id_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)

    legal_entity_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("legal_entities.id", ondelete="SET NULL"), nullable=True, index=True
    )
    business_unit_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("business_units.id", ondelete="SET NULL"), nullable=True, index=True
    )
    location_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("locations.id", ondelete="SET NULL"), nullable=True, index=True
    )
    department_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("departments.id", ondelete="SET NULL"), nullable=True, index=True
    )
    designation_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("designations.id", ondelete="SET NULL"), nullable=True, index=True
    )

    employment_type: Mapped[str] = mapped_column(String(32), default="full_time", nullable=False, index=True)
    employment_status: Mapped[str] = mapped_column(String(32), default="active", nullable=False, index=True)
    work_mode: Mapped[str] = mapped_column(String(24), default="onsite", nullable=False)

    joining_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    probation_period_days: Mapped[int] = mapped_column(Integer, default=90, nullable=False)
    probation_end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    confirmation_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    exit_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    notice_period_days: Mapped[int] = mapped_column(Integer, default=30, nullable=False)

    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    user = relationship("User", foreign_keys=[user_id])
    legal_entity = relationship("LegalEntity")
    business_unit = relationship("BusinessUnit")
    location = relationship("Location")
    department = relationship("Department")
    designation = relationship("Designation")
    profile = relationship(
        "EmployeeProfile", back_populates="employee", uselist=False, cascade="all, delete-orphan"
    )
    lifecycle_records = relationship(
        "EmploymentRecord", back_populates="employee", cascade="all, delete-orphan"
    )
    documents = relationship(
        "EmployeeDocument", back_populates="employee", cascade="all, delete-orphan"
    )


class EmployeeProfile(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Normalized 27-section employee profile with encrypted sensitive financial/statutory fields."""

    __tablename__ = "employee_profiles"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("employees.id", ondelete="CASCADE"), unique=True, nullable=False, index=True
    )

    # 1. Personal Information
    first_name: Mapped[str] = mapped_column(String(100), nullable=False)
    middle_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    last_name: Mapped[str] = mapped_column(String(100), nullable=False)
    preferred_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    gender: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    date_of_birth: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    marital_status: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    nationality: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    blood_group: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    diversity_disclosed: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    # 3. Contact Information
    work_email: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    personal_email: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    phone_primary: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    phone_secondary: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    current_address: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    permanent_address: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)

    # 4. Emergency Contacts
    emergency_contacts: Mapped[List[Dict[str, Any]]] = mapped_column(
        JSONType(), default=list, nullable=False
    )

    # 5. Job Details
    job_title: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    job_grade: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    cost_center: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    work_phone: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)

    # 13-16. Sensitive Compensation, Bank, Tax, Statutory (Encrypted at rest, RBAC-redacted on read)
    salary_structure_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    bank_details_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    tax_info_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    statutory_info_encrypted: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    # 18-26. Education, Experience, Skills, Performance, Disciplinary, Assets
    education_details: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)
    experience_history: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)
    skills_certifications: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)
    performance_history: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)
    attendance_summary: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    leave_summary: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    payroll_summary: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)
    disciplinary_records: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)
    assets_assigned: Mapped[List[Dict[str, Any]]] = mapped_column(JSONType(), default=list, nullable=False)

    employee = relationship("Employee", back_populates="profile")


class EmploymentRecord(Base, UUIDPrimaryKeyMixin):
    """Immutable employee lifecycle audit trail (Section 27: hire, transfer, promotion, exit)."""

    __tablename__ = "employment_records"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    effective_date: Mapped[date] = mapped_column(Date, nullable=False)
    previous_values: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    new_values: Mapped[Dict[str, Any]] = mapped_column(JSONType(), default=dict, nullable=False)
    reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    actor_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False, index=True)

    employee = relationship("Employee", back_populates="lifecycle_records")


class ReportingRelationship(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Organizational reporting line supporting primary and dotted-line managers."""

    __tablename__ = "reporting_relationships"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    manager_employee_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    relationship_type: Mapped[str] = mapped_column(String(32), default="primary", nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, default=date.today, nullable=False)
    effective_to: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False, index=True)


class EmployeeDocument(Base, UUIDPrimaryKeyMixin):
    """Uploaded employee documents and certificates with SHA-256 checksums."""

    __tablename__ = "employee_documents"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    document_category: Mapped[str] = mapped_column(String(64), default="certificate", nullable=False)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    storage_path: Mapped[str] = mapped_column(String(500), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    issued_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expires_on: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    uploaded_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime(), default=utc_now, nullable=False)

    employee = relationship("Employee", back_populates="documents")
