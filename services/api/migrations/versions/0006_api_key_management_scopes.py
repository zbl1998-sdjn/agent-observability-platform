"""api key management scopes

Revision ID: 0006_api_key_management_scopes
Revises: 0005_eval_judge_artifacts
Create Date: 2026-05-06 04:10:00.000000
"""

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0006_api_key_management_scopes"
down_revision: str | Sequence[str] | None = "0005_eval_judge_artifacts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

DEV_API_KEY_ID = "00000000-0000-4000-8000-000000000003"
API_KEY_MANAGEMENT_SCOPES = json.dumps({"api_keys:read": True, "api_keys:write": True})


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
                sa.cast(op.inline_literal(API_KEY_MANAGEMENT_SCOPES), postgresql.JSONB())
            )
        )
    )


def downgrade() -> None:
    api_keys = _api_keys_table()
    op.execute(
        api_keys.update()
        .where(api_keys.c.id == op.inline_literal(DEV_API_KEY_ID))
        .values(
            scopes=api_keys.c.scopes.op("-")(op.inline_literal("api_keys:read")).op("-")(
                op.inline_literal("api_keys:write")
            )
        )
    )
