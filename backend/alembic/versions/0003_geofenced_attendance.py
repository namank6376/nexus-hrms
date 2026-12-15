"""geofenced attendance records

Revision ID: 0003_geofenced_attendance
Revises: 0002_phase2
Create Date: 2026-12-15 16:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import app.db.types


revision: str = "0003_geofenced_attendance"
down_revision: Union[str, None] = "0002_phase2"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "attendance_records",
        sa.Column("organization_id", app.db.types.GUID(), nullable=False),
        sa.Column("employee_id", app.db.types.GUID(), nullable=False),
        sa.Column("location_id", app.db.types.GUID(), nullable=False),
        sa.Column("work_date", sa.Date(), nullable=False),
        sa.Column("check_in_at", app.db.types.UTCDateTime(), nullable=False),
        sa.Column("check_in_distance_meters", sa.Float(), nullable=False),
        sa.Column("check_in_accuracy_meters", sa.Float(), nullable=False),
        sa.Column("check_out_at", app.db.types.UTCDateTime(), nullable=True),
        sa.Column("check_out_distance_meters", sa.Float(), nullable=True),
        sa.Column("check_out_accuracy_meters", sa.Float(), nullable=True),
        sa.Column("id", app.db.types.GUID(), nullable=False),
        sa.Column(
            "created_at",
            app.db.types.UTCDateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            app.db.types.UTCDateTime(),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["location_id"], ["locations.id"], ondelete="RESTRICT"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("employee_id", "work_date", name="uq_attendance_employee_work_date"),
    )
    op.create_index("ix_attendance_records_employee_id", "attendance_records", ["employee_id"])
    op.create_index("ix_attendance_records_location_id", "attendance_records", ["location_id"])
    op.create_index("ix_attendance_records_organization_id", "attendance_records", ["organization_id"])
    op.create_index("ix_attendance_records_work_date", "attendance_records", ["work_date"])


def downgrade() -> None:
    op.drop_index("ix_attendance_records_work_date", table_name="attendance_records")
    op.drop_index("ix_attendance_records_organization_id", table_name="attendance_records")
    op.drop_index("ix_attendance_records_location_id", table_name="attendance_records")
    op.drop_index("ix_attendance_records_employee_id", table_name="attendance_records")
    op.drop_table("attendance_records")
