"""add eval write scope to development key

Revision ID: 0003_dev_eval_write_scope
Revises: 0002_api_key_and_trace_indexes
Create Date: 2026-05-06 02:45:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0003_dev_eval_write_scope"
down_revision: str | Sequence[str] | None = "0002_api_key_and_trace_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"


def upgrade() -> None:
    op.execute(
        f"""
        UPDATE api_keys
        SET scopes = scopes || '{{"evals:write": true}}'::jsonb
        WHERE id = '{DEV_API_KEY_ID}'::uuid
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        UPDATE api_keys
        SET scopes = scopes - 'evals:write'
        WHERE id = '{DEV_API_KEY_ID}'::uuid
        """
    )
