import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import Date, Float, ForeignKey, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base
from app.db.types import GUID, UTCDateTime
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin


class AttendanceRecord(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """One attendance record per employee and local work date."""

    __tablename__ = "attendance_records"
    __table_args__ = (
        UniqueConstraint("employee_id", "work_date", name="uq_attendance_employee_work_date"),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    location_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("locations.id", ondelete="RESTRICT"), nullable=False, index=True
    )
    work_date: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    check_in_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    check_in_distance_meters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    check_in_accuracy_meters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    check_in_source: Mapped[str] = mapped_column(String(24), default="geofence", nullable=False)
    check_out_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    check_out_distance_meters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    check_out_accuracy_meters: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    check_out_source: Mapped[Optional[str]] = mapped_column(String(24), nullable=True)

    employee = relationship("Employee")


class AttendanceCenterRequest(Base, UUIDPrimaryKeyMixin, TimestampMixin):
    """Employee leave, attendance regularization, and reimbursement submissions."""

    __tablename__ = "attendance_center_requests"

    organization_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("organizations.id", ondelete="CASCADE"), nullable=False, index=True
    )
    employee_id: Mapped[uuid.UUID] = mapped_column(
        GUID(), ForeignKey("employees.id", ondelete="CASCADE"), nullable=False, index=True
    )
    request_type: Mapped[str] = mapped_column(String(24), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(24), default="pending", nullable=False, index=True)
    reason: Mapped[str] = mapped_column(Text, nullable=False)

    leave_type: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    start_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    end_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)

    work_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    requested_check_in_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    requested_check_out_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)

    expense_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    expense_category: Mapped[Optional[str]] = mapped_column(String(48), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(String(240), nullable=True)
    amount: Mapped[Optional[Decimal]] = mapped_column(Numeric(12, 2), nullable=True)
    currency: Mapped[Optional[str]] = mapped_column(String(8), nullable=True)

    reviewed_by_user_id: Mapped[Optional[uuid.UUID]] = mapped_column(
        GUID(), ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(UTCDateTime(), nullable=True)
    review_note: Mapped[Optional[str]] = mapped_column(String(500), nullable=True)

    employee = relationship("Employee")
