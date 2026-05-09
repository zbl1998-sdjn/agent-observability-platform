"""api key management scopes

Revision ID: 0006_api_key_management_scopes
Revises: 0005_eval_judge_artifacts
Create Date: 2026-05-06 04:10:00.000000
"""

from collections.abc import Sequence

from alembic import op

revision: str = "0006_api_key_management_scopes"
down_revision: str | Sequence[str] | None = "0005_eval_judge_artifacts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"


def upgrade() -> None:
    op.execute(
        f"""
        UPDATE api_keys
        SET scopes = scopes || '{{"api_keys:read": true, "api_keys:write": true}}'::jsonb
        WHERE id = '{DEV_API_KEY_ID}'::uuid
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        UPDATE api_keys
        SET scopes = scopes - 'api_keys:read' - 'api_keys:write'
        WHERE id = '{DEV_API_KEY_ID}'::uuid
        """
    )
