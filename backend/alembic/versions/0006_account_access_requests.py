"""add HR-reviewed account access requests

Revision ID: 0006_account_access_requests
Revises: 0005_tasks_and_performance
Create Date: 2026-12-15 00:00:00
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

import app.db.types


revision: str = "0006_account_access_requests"
down_revision: Union[str, None] = "0005_tasks_and_performance"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "account_access_requests",
        sa.Column("organization_id", app.db.types.GUID(), nullable=False),
        sa.Column("email", sa.String(length=255), nullable=False),
        sa.Column("first_name", sa.String(length=100), nullable=False),
        sa.Column("last_name", sa.String(length=100), nullable=False),
        sa.Column("phone_number", sa.String(length=32), nullable=True),
        sa.Column("message", sa.String(length=500), nullable=True),
        sa.Column("status", sa.String(length=24), nullable=False),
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
        sa.ForeignKeyConstraint(["organization_id"], ["organizations.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["reviewed_by_user_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        "ix_account_access_requests_organization_id",
        "account_access_requests",
        ["organization_id"],
    )
    op.create_index("ix_account_access_requests_email", "account_access_requests", ["email"])
    op.create_index("ix_account_access_requests_status", "account_access_requests", ["status"])


def downgrade() -> None:
    op.drop_index("ix_account_access_requests_status", table_name="account_access_requests")
    op.drop_index("ix_account_access_requests_email", table_name="account_access_requests")
    op.drop_index(
        "ix_account_access_requests_organization_id",
        table_name="account_access_requests",
    )
    op.drop_table("account_access_requests")
