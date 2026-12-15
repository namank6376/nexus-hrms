"""attendance calendar and employee requests

Revision ID: 0004_attendance_center_requests
Revises: 0003_geofenced_attendance
Create Date: 2026-12-15 16:35:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import app.db.types


revision: str = "0004_attendance_center_requests"
down_revision: Union[str, None] = "0003_geofenced_attendance"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("attendance_records") as batch_op:
        batch_op.alter_column(
            "check_in_distance_meters",
            existing_type=sa.Float(),
            nullable=True,
        )
        batch_op.alter_column(
            "check_in_accuracy_meters",
            existing_type=sa.Float(),
            nullable=True,
        )
        batch_op.add_column(
            sa.Column(
                "check_in_source",
                sa.String(length=24),
                server_default="geofence",
                nullable=False,
            )
        )
        batch_op.add_column(sa.Column("check_out_source", sa.String(length=24), nullable=True))

    op.create_table(
        "attendance_center_requests",
        sa.Column("organization_id", app.db.types.GUID(), nullable=False),
        sa.Column("employee_id", app.db.types.GUID(), nullable=False),
        sa.Column("request_type", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("leave_type", sa.String(length=32), nullable=True),
        sa.Column("start_date", sa.Date(), nullable=True),
        sa.Column("end_date", sa.Date(), nullable=True),
        sa.Column("work_date", sa.Date(), nullable=True),
        sa.Column("requested_check_in_at", app.db.types.UTCDateTime(), nullable=True),
        sa.Column("requested_check_out_at", app.db.types.UTCDateTime(), nullable=True),
        sa.Column("expense_date", sa.Date(), nullable=True),
        sa.Column("expense_category", sa.String(length=48), nullable=True),
        sa.Column("description", sa.String(length=240), nullable=True),
        sa.Column("amount", sa.Numeric(12, 2), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=True),
        sa.Column("reviewed_by_user_id", app.db.types.GUID(), nullable=True),
        sa.Column("reviewed_at", app.db.types.UTCDateTime(), nullable=True),
        sa.Column("review_note", sa.String(length=500), nullable=True),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_attendance_center_requests_employee_id",
        "attendance_center_requests",
        ["employee_id"],
    )
    op.create_index(
        "ix_attendance_center_requests_organization_id",
        "attendance_center_requests",
        ["organization_id"],
    )
    op.create_index(
        "ix_attendance_center_requests_request_type",
        "attendance_center_requests",
        ["request_type"],
    )
    op.create_index(
        "ix_attendance_center_requests_status",
        "attendance_center_requests",
        ["status"],
    )


def downgrade() -> None:
    op.drop_index("ix_attendance_center_requests_status", table_name="attendance_center_requests")
    op.drop_index("ix_attendance_center_requests_request_type", table_name="attendance_center_requests")
    op.drop_index(
        "ix_attendance_center_requests_organization_id",
        table_name="attendance_center_requests",
    )
    op.drop_index(
        "ix_attendance_center_requests_employee_id",
        table_name="attendance_center_requests",
    )
    op.drop_table("attendance_center_requests")
    with op.batch_alter_table("attendance_records") as batch_op:
        batch_op.drop_column("check_out_source")
        batch_op.drop_column("check_in_source")
        batch_op.alter_column(
            "check_in_accuracy_meters",
            existing_type=sa.Float(),
            nullable=False,
        )
        batch_op.alter_column(
            "check_in_distance_meters",
            existing_type=sa.Float(),
            nullable=False,
        )
