"""add eval write scope to development key

Revision ID: 0003_dev_eval_write_scope
Revises: 0002_api_key_and_trace_indexes
Create Date: 2026-05-06 02:45:00.000000
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0003_dev_eval_write_scope"
down_revision: str | Sequence[str] | None = "0002_api_key_and_trace_indexes"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"
EVAL_WRITE_SCOPE = json.dumps({"evals:write": True})


def _api_keys_table() -> sa.TableClause:
    return sa.table(
        "api_keys",
        sa.column("id", postgresql.UUID(as_uuid=False)),
        sa.column("scopes", postgresql.JSONB()),
    )


def upgrade() -> None:
    api_keys = _api_keys_table()
    op.execute(
        api_keys.update()
        .where(api_keys.c.id == op.inline_literal(DEV_API_KEY_ID))
        .values(
            scopes=api_keys.c.scopes.op("||")(
                sa.cast(op.inline_literal(EVAL_WRITE_SCOPE), postgresql.JSONB())
            )
        )
    )


def downgrade() -> None:
    api_keys = _api_keys_table()
    op.execute(
        api_keys.update()
        .where(api_keys.c.id == op.inline_literal(DEV_API_KEY_ID))
        .values(scopes=api_keys.c.scopes.op("-")(op.inline_literal("evals:write")))
    )
