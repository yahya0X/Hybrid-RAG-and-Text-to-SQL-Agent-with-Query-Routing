from dataclasses import dataclass

import sqlparse
from sqlparse import tokens as T

BLOCKED = {
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE", "TRUNCATE",
    "ATTACH", "DETACH", "PRAGMA", "VACUUM", "REINDEX", "GRANT", "REVOKE",
}
MAX_SUBQUERY_DEPTH = 3


@dataclass
class GuardResult:
    ok: bool
    reason: str = ""


def _subquery_depth(tokens) -> int:
    """How many SELECTs are nested inside parentheses, at the deepest point."""
    depth = deepest = 0
    opened: list[bool] = []
    for i, token in enumerate(tokens):
        if token.value == "(":
            is_subquery = i + 1 < len(tokens) and tokens[i + 1].normalized == "SELECT"
            opened.append(is_subquery)
            depth += is_subquery
            deepest = max(deepest, depth)
        elif token.value == ")" and opened:
            depth -= opened.pop()
    return deepest


def check_sql(sql: str, max_depth: int = MAX_SUBQUERY_DEPTH) -> GuardResult:
    statements = [s for s in sqlparse.parse(sql) if str(s).strip()]
    if len(statements) != 1:
        return GuardResult(False, "Exactly one statement is allowed.")
    statement = statements[0]

    kind = statement.get_type()
    if kind != "SELECT":
        return GuardResult(False, f"Only SELECT queries are allowed (got {kind}).")

    tokens = [t for t in statement.flatten() if not t.is_whitespace]
    for token in tokens:
        if token.ttype in T.Keyword and token.normalized in BLOCKED:
            return GuardResult(False, f"{token.normalized} is not allowed.")

    if _subquery_depth(tokens) > max_depth:
        return GuardResult(False, f"Subqueries nested deeper than {max_depth} levels are not allowed.")
    return GuardResult(True)
