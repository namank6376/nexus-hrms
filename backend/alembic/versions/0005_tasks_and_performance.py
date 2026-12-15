"""add task management and KPI performance records

Revision ID: 0005_tasks_and_performance
Revises: 0004_attendance_center_requests
Create Date: 2026-12-15 17:20:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import app.db.types


revision: str = "0005_tasks_and_performance"
down_revision: Union[str, None] = "0004_attendance_center_requests"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "task_items",
        sa.Column("organization_id", app.db.types.GUID(), nullable=False),
        sa.Column("assigned_employee_id", app.db.types.GUID(), nullable=False),
        sa.Column("created_by_user_id", app.db.types.GUID(), nullable=True),
        sa.Column("title", sa.String(length=180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("due_date", sa.Date(), nullable=True),
        sa.Column("completed_at", app.db.types.UTCDateTime(), nullable=True),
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
        sa.ForeignKeyConstraint(["assigned_employee_id"], ["employees.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_task_items_organization_id", "task_items", ["organization_id"])
    op.create_index("ix_task_items_assigned_employee_id", "task_items", ["assigned_employee_id"])
    op.create_index("ix_task_items_status", "task_items", ["status"])
    op.create_index("ix_task_items_due_date", "task_items", ["due_date"])

    op.create_table(
        "performance_kpis",
        sa.Column("organization_id", app.db.types.GUID(), nullable=False),
        sa.Column("employee_id", app.db.types.GUID(), nullable=False),
        sa.Column("created_by_user_id", app.db.types.GUID(), nullable=True),
        sa.Column("title", sa.String(length=160), nullable=False),
        sa.Column("period_start", sa.Date(), nullable=False),
        sa.Column("period_end", sa.Date(), nullable=False),
        sa.Column("rating", sa.Integer(), nullable=False),
        sa.Column("target", sa.String(length=240), nullable=True),
        sa.Column("actual", sa.String(length=240), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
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
        sa.ForeignKeyConstraint(["created_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["employee_id"], ["employees.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_performance_kpis_organization_id", "performance_kpis", ["organization_id"]
    )
    op.create_index("ix_performance_kpis_employee_id", "performance_kpis", ["employee_id"])
    op.create_index("ix_performance_kpis_period_start", "performance_kpis", ["period_start"])


def downgrade() -> None:
    op.drop_index("ix_performance_kpis_period_start", table_name="performance_kpis")
    op.drop_index("ix_performance_kpis_employee_id", table_name="performance_kpis")
    op.drop_index("ix_performance_kpis_organization_id", table_name="performance_kpis")
    op.drop_table("performance_kpis")
    op.drop_index("ix_task_items_due_date", table_name="task_items")
    op.drop_index("ix_task_items_status", table_name="task_items")
    op.drop_index("ix_task_items_assigned_employee_id", table_name="task_items")
    op.drop_index("ix_task_items_organization_id", table_name="task_items")
    op.drop_table("task_items")
