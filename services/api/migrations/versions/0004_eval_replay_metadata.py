"""eval replay metadata

Revision ID: 0004_eval_replay_metadata
Revises: 0003_dev_eval_write_scope
Create Date: 2026-05-06 03:50:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0004_eval_replay_metadata"
down_revision: str | Sequence[str] | None = "0003_dev_eval_write_scope"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "eval_runs",
        sa.Column(
            "run_metadata",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.add_column(
        "eval_results",
        sa.Column(
            "output",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.alter_column("eval_runs", "run_metadata", server_default=None)
    op.alter_column("eval_results", "output", server_default=None)


def downgrade() -> None:
    op.drop_column("eval_results", "output")
    op.drop_column("eval_runs", "run_metadata")
