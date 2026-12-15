"""Guard for token revocation (docs/technical-design.md section 6).

Any SQL that changes a user's password, role or active flag must also add 1 to token_version in the
same statement. That way the change and the revocation happen together or not at all, and the old
tokens stop working the moment the change is saved.
"""

import importlib
import pkgutil
import re

import pytest
from sqlalchemy.sql.elements import TextClause

import app.repositories as repositories

SECURITY_COLUMNS = ("password_hash", "role", "is_active")
SET_CLAUSE = re.compile(r"\bSET\b(.*?)(?:\bWHERE\b|$)", re.IGNORECASE | re.DOTALL)


def _all_sql() -> dict[str, str]:
    found: dict[str, str] = {}
    for module_info in pkgutil.iter_modules(repositories.__path__):
        module = importlib.import_module(f"app.repositories.{module_info.name}")
        for name, value in vars(module).items():
            if isinstance(value, TextClause):
                found[f"{module_info.name}.{name}"] = str(value)
    return found


def _users_updates() -> dict[str, str]:
    return {
        name: sql
        for name, sql in _all_sql().items()
        if re.search(r"\bUPDATE\s+users\b", sql, re.IGNORECASE)
    }


def _sets_security_column(sql: str) -> bool:
    match = SET_CLAUSE.search(sql)
    assert match, sql
    assigned = re.findall(r"\b(\w+)\s*=", match.group(1))
    return any(column in assigned for column in SECURITY_COLUMNS)


def test_the_guard_can_see_the_existing_users_update():
    assert "sql_users.BUMP_TOKEN_VERSION" in _users_updates()


def test_the_guard_flags_a_statement_that_forgets_the_bump():
    assert _sets_security_column("UPDATE users SET role = :role WHERE id = :id")
    assert _sets_security_column("UPDATE users SET is_active = FALSE WHERE id = :id")
    assert _sets_security_column("UPDATE users SET password_hash = :h WHERE id = :id")
    assert not _sets_security_column("UPDATE users SET full_name = :n WHERE id = :id")


@pytest.mark.parametrize("name", sorted(_users_updates()))
def test_a_users_update_that_changes_password_role_or_active_also_bumps_token_version(name: str):
    sql = _users_updates()[name]
    if _sets_security_column(sql):
        assert re.search(r"token_version\s*=\s*token_version\s*\+\s*1", sql, re.IGNORECASE), (
            f"{name} changes password, role or is_active without bumping token_version"
        )
