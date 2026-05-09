"""trace performance indexes

Revision ID: 0008_trace_performance_indexes
Revises: 0007_audit_logs
Create Date: 2026-05-06 05:05:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0008_trace_performance_indexes"
down_revision: str | Sequence[str] | None = "0007_audit_logs"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_index("ix_tool_calls_tool_name", "tool_calls", ["tool_name"])
    op.create_index(
        "ix_spans_model_text",
        "spans",
        [sa.text("(attributes ->> 'model')")],
        postgresql_using="btree",
    )


def downgrade() -> None:
    op.drop_index("ix_spans_model_text", table_name="spans")
    op.drop_index("ix_tool_calls_tool_name", table_name="tool_calls")
