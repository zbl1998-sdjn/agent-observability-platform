import re
from pathlib import Path

import pytest

MIGRATIONS_DIR = Path(__file__).resolve().parents[1] / "migrations" / "versions"
FSTRING_SQL_EXECUTE_RE = re.compile(r"op\.execute\(\s*f[\"']", re.DOTALL)
pytestmark = pytest.mark.no_db


def test_migrations_do_not_execute_fstring_sql() -> None:
    offenders = [
        migration.relative_to(MIGRATIONS_DIR.parent.parent).as_posix()
        for migration in sorted(MIGRATIONS_DIR.glob("*.py"))
        if FSTRING_SQL_EXECUTE_RE.search(migration.read_text(encoding="utf-8"))
    ]

    assert offenders == []
