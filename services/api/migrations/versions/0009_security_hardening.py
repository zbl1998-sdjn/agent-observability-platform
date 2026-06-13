"""security hardening

Revision ID: 0009_security_hardening
Revises: 0008_trace_performance_indexes
Create Date: 2026-05-06 05:35:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0009_security_hardening"
down_revision: str | Sequence[str] | None = "0008_trace_performance_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"
DEV_API_KEY_HMAC = "cd0326d3889293072c0902c335924f60241aa032ae2e4cc049815cb01d5cef62"
DEV_API_KEY_SHA256 = "d43e72a2087e647fbf8908bcea0e6c993cc3c64762f2dc046f089c139d939013"


def _api_keys_table() -> sa.TableClause:
    return sa.table(
        "api_keys",
        sa.column("id", postgresql.UUID(as_uuid=False)),
        sa.column("key_hash", sa.String()),
    )


def upgrade() -> None:
    api_keys = _api_keys_table()
    op.execute(
        api_keys.update()
        .where(api_keys.c.id == op.inline_literal(DEV_API_KEY_ID))
        .values(key_hash=op.inline_literal(DEV_API_KEY_HMAC))
    )
    op.create_table(
        "idempotency_records",
        sa.Column("id", postgresql.UUID(as_uuid=False), primary_key=True),
        sa.Column(
            "project_id",
            postgresql.UUID(as_uuid=False),
            sa.ForeignKey("projects.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("idempotency_key", sa.String(length=160), nullable=False),
        sa.Column("endpoint", sa.String(length=160), nullable=False),
        sa.Column("request_hash", sa.String(length=128), nullable=False),
        sa.Column("response_body", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index(
        "ix_idempotency_project_endpoint_key",
        "idempotency_records",
        ["project_id", "endpoint", "idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_idempotency_project_endpoint_key", table_name="idempotency_records")
    op.drop_table("idempotency_records")
    api_keys = _api_keys_table()
    op.execute(
        api_keys.update()
        .where(api_keys.c.id == op.inline_literal(DEV_API_KEY_ID))
        .values(key_hash=op.inline_literal(DEV_API_KEY_SHA256))
    )
