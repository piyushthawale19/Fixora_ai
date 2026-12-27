"""Add langsmith_trace_records table.

Revision ID: 002_langsmith_trace_records
Revises: 001_initial_schema
Create Date: 2026-12-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "002_langsmith_trace_records"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "langsmith_trace_records",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("test_execution_id", sa.String(length=80), nullable=False),
        sa.Column("trace_id", sa.String(length=80), nullable=True),
        sa.Column("run_id", sa.String(length=80), nullable=False),
        sa.Column("project_name", sa.String(length=120), nullable=False, server_default="fixora-repair-ops"),
        sa.Column("scenario", sa.String(length=80), nullable=False),
        sa.Column("executed_agents", sa.JSON(), nullable=False),
        sa.Column("execution_status", sa.String(length=32), nullable=False),
        sa.Column("share_url", sa.String(length=512), nullable=True),
        sa.Column("is_public", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_summary", sa.Text(), nullable=True),
        sa.UniqueConstraint("test_execution_id", name="uq_ls_test_execution_id"),
        sa.UniqueConstraint("run_id", name="uq_ls_run_id"),
    )
    op.create_index("ix_ls_trace_records_scenario", "langsmith_trace_records", ["scenario"])
    op.create_index("ix_ls_trace_records_status", "langsmith_trace_records", ["execution_status"])


def downgrade() -> None:
    op.drop_table("langsmith_trace_records")

