"""api key lookup and trace query indexes

Revision ID: 0002_api_key_and_trace_indexes
Revises: 0001_initial_schema
Create Date: 2026-05-06 02:20:00.000000
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_api_key_and_trace_indexes"
down_revision: str | Sequence[str] | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEV_TEAM_ID = "00000000-0000-4000-8000-000000000001"
DEV_PROJECT_ID = "00000000-0000-4000-8000-000000000002"
DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"
DEV_API_KEY_HASH = "d43e72a2087e647fbf8908bcea0e6c993cc3c64762f2dc046f089c139d939013"
DEV_API_KEY_SCOPES = json.dumps({"traces:read": True, "traces:write": True, "evals:read": True})


def _teams_table() -> sa.TableClause:
    return sa.table(
        "teams",
        sa.column("id", postgresql.UUID(as_uuid=False)),
        sa.column("name", sa.String()),
    )


def _projects_table() -> sa.TableClause:
    return sa.table(
        "projects",
        sa.column("id", postgresql.UUID(as_uuid=False)),
        sa.column("team_id", postgresql.UUID(as_uuid=False)),
        sa.column("name", sa.String()),
        sa.column("slug", sa.String()),
    )


def _api_keys_table() -> sa.TableClause:
    return sa.table(
        "api_keys",
        sa.column("id", postgresql.UUID(as_uuid=False)),
        sa.column("project_id", postgresql.UUID(as_uuid=False)),
        sa.column("name", sa.String()),
        sa.column("key_hash", sa.String()),
        sa.column("key_prefix", sa.String()),
        sa.column("scopes", postgresql.JSONB()),
    )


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
    teams = _teams_table()
    projects = _projects_table()
    api_keys = _api_keys_table()
    op.execute(
        postgresql.insert(teams)
        .values(id=op.inline_literal(DEV_TEAM_ID), name=op.inline_literal("Development Team"))
        .on_conflict_do_nothing(index_elements=[teams.c.id])
    )
    op.execute(
        postgresql.insert(projects)
        .values(
            id=op.inline_literal(DEV_PROJECT_ID),
            team_id=op.inline_literal(DEV_TEAM_ID),
            name=op.inline_literal("Development Project"),
            slug=op.inline_literal("dev"),
        )
        .on_conflict_do_nothing(index_elements=[projects.c.id])
    )
    op.execute(
        postgresql.insert(api_keys)
        .values(
            id=op.inline_literal(DEV_API_KEY_ID),
            project_id=op.inline_literal(DEV_PROJECT_ID),
            name=op.inline_literal("Development key"),
            key_hash=op.inline_literal(DEV_API_KEY_HASH),
            key_prefix=op.inline_literal("dev_project"),
            scopes=sa.cast(op.inline_literal(DEV_API_KEY_SCOPES), postgresql.JSONB()),
        )
        .on_conflict_do_nothing(index_elements=[api_keys.c.id])
    )


def downgrade() -> None:
    api_keys = _api_keys_table()
    projects = _projects_table()
    teams = _teams_table()
    op.execute(api_keys.delete().where(api_keys.c.id == op.inline_literal(DEV_API_KEY_ID)))
    op.execute(projects.delete().where(projects.c.id == op.inline_literal(DEV_PROJECT_ID)))
    op.execute(teams.delete().where(teams.c.id == op.inline_literal(DEV_TEAM_ID)))
    op.drop_index("ix_traces_project_session_started", table_name="traces")
    op.drop_index("ix_traces_project_status_started", table_name="traces")
    op.drop_index("ix_traces_project_started", table_name="traces")
    op.drop_index("ix_api_keys_key_prefix", table_name="api_keys")
    op.drop_index("ix_api_keys_key_hash", table_name="api_keys")
    op.drop_column("api_keys", "last_used_at")
    op.drop_column("api_keys", "key_prefix")
