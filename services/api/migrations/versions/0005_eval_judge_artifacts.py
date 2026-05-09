"""eval judge artifacts

Revision ID: 0005_eval_judge_artifacts
Revises: 0004_eval_replay_metadata
Create Date: 2026-05-06 04:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005_eval_judge_artifacts"
down_revision: str | Sequence[str] | None = "0004_eval_replay_metadata"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "eval_results",
        sa.Column("judge_prompt", sa.Text(), nullable=False, server_default=""),
    )
    op.add_column(
        "eval_results",
        sa.Column(
            "judge_response",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
    )
    op.alter_column("eval_results", "judge_prompt", server_default=None)
    op.alter_column("eval_results", "judge_response", server_default=None)


def downgrade() -> None:
    op.drop_column("eval_results", "judge_response")
    op.drop_column("eval_results", "judge_prompt")
