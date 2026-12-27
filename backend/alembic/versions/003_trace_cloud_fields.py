"""Add trace_mode and cloud_verified columns to langsmith_trace_records.

Revision ID: 003_trace_cloud_fields
Revises: 002_langsmith_trace_records
Create Date: 2026-12-27
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "003_trace_cloud_fields"
down_revision: Union[str, None] = "002_langsmith_trace_records"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "langsmith_trace_records",
        sa.Column("trace_mode", sa.String(length=32), nullable=False, server_default="local_simulation"),
    )
    op.add_column(
        "langsmith_trace_records",
        sa.Column("cloud_verified", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("langsmith_trace_records", "cloud_verified")
    op.drop_column("langsmith_trace_records", "trace_mode")

