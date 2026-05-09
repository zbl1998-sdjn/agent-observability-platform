"""api key lookup and trace query indexes

Revision ID: 0002_api_key_and_trace_indexes
Revises: 0001_initial_schema
Create Date: 2026-05-06 02:20:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002_api_key_and_trace_indexes"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEV_TEAM_ID = "00000000-0000-4000-8000-000000000001"
DEV_PROJECT_ID = "00000000-0000-4000-8000-000000000002"
DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"
DEV_API_KEY_HASH = "d43e72a2087e647fbf8908bcea0e6c993cc3c64762f2dc046f089c139d939013"


def upgrade() -> None:
    op.add_column("api_keys", sa.Column("key_prefix", sa.String(length=32), nullable=True))
    op.add_column("api_keys", sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_api_keys_key_hash", "api_keys", ["key_hash"], unique=True)
    op.create_index("ix_api_keys_key_prefix", "api_keys", ["key_prefix"], unique=False)
    op.create_index("ix_traces_project_started", "traces", ["project_id", "started_at", "id"])
    op.create_index(
        "ix_traces_project_status_started",
        "traces",
        ["project_id", "status", "started_at"],
    )
    op.create_index(
        "ix_traces_project_session_started",
        "traces",
        ["project_id", "session_id", "started_at"],
    )
    op.execute(
        f"""
        INSERT INTO teams (id, name)
        VALUES ('{DEV_TEAM_ID}'::uuid, 'Development Team')
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        f"""
        INSERT INTO projects (id, team_id, name, slug)
        VALUES ('{DEV_PROJECT_ID}'::uuid, '{DEV_TEAM_ID}'::uuid, 'Development Project', 'dev')
        ON CONFLICT (id) DO NOTHING
        """
    )
    op.execute(
        f"""
        INSERT INTO api_keys (id, project_id, name, key_hash, key_prefix, scopes)
        VALUES (
            '{DEV_API_KEY_ID}'::uuid,
            '{DEV_PROJECT_ID}'::uuid,
            'Development key',
            '{DEV_API_KEY_HASH}',
            'dev_project',
            '{{"traces:read": true, "traces:write": true, "evals:read": true}}'::jsonb
        )
        ON CONFLICT (id) DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(f"DELETE FROM api_keys WHERE id = '{DEV_API_KEY_ID}'::uuid")
    op.execute(f"DELETE FROM projects WHERE id = '{DEV_PROJECT_ID}'::uuid")
    op.execute(f"DELETE FROM teams WHERE id = '{DEV_TEAM_ID}'::uuid")
    op.drop_index("ix_traces_project_session_started", table_name="traces")
    op.drop_index("ix_traces_project_status_started", table_name="traces")
    op.drop_index("ix_traces_project_started", table_name="traces")
    op.drop_index("ix_api_keys_key_prefix", table_name="api_keys")
    op.drop_index("ix_api_keys_key_hash", table_name="api_keys")
    op.drop_column("api_keys", "last_used_at")
    op.drop_column("api_keys", "key_prefix")
