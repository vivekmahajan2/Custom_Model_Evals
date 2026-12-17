from dataclasses import dataclass
from typing import Optional

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


FORBIDDEN_EXPRESSIONS = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Pragma,
    exp.Grant,
    exp.Revoke,
    exp.Commit,
    exp.Rollback,
    exp.Transaction,
)

FORBIDDEN_KEYWORDS = {
    "INSERT",
    "UPDATE",
    "DELETE",
    "DROP",
    "ALTER",
    "CREATE",
    "ATTACH",
    "DETACH",
    "PRAGMA",
    "VACUUM",
    "COPY",
    "GRANT",
    "REVOKE",
    "REPLACE",
    "TRUNCATE",
}


@dataclass
class GuardResult:
    is_safe: bool
    reason: Optional[str] = None
    normalized_sql: Optional[str] = None


def validate_read_only_sql(sql: str, dialect: str = "sqlite") -> GuardResult:
    """Parse SQL with SQLGlot and ensure it is a single read-only SELECT/WITH statement."""
    if not sql or not sql.strip():
        return GuardResult(is_safe=False, reason="Empty SQL query")

    try:
        statements = sqlglot.parse(sql, read=dialect)
    except ParseError as exc:
        return GuardResult(is_safe=False, reason=f"SQL syntax error: {exc}")

    non_empty = [stmt for stmt in statements if stmt is not None]
    if len(non_empty) == 0:
        return GuardResult(is_safe=False, reason="Empty SQL statement")
    if len(non_empty) > 1:
        return GuardResult(is_safe=False, reason="Multiple SQL statements are not permitted")

    stmt = non_empty[0]

    # Top-level must be SELECT (which also covers WITH ... SELECT in sqlglot) or UNION/INTERSECT/EXCEPT
    if not isinstance(stmt, (exp.Select, exp.Union, exp.Intersect, exp.Except)):
        return GuardResult(
            is_safe=False,
            reason=f"Only SELECT / WITH queries are permitted (got {type(stmt).__name__})",
        )

    for node in stmt.walk():
        if isinstance(node, FORBIDDEN_EXPRESSIONS):
            return GuardResult(
                is_safe=False,
                reason=f"Forbidden SQL operation detected: {type(node).__name__}",
            )

    # Secondary keyword check for dialect-specific commands that may parse as generic nodes
    upper_tokens = {tok.text.upper() for tok in sqlglot.tokenize(sql, read=dialect)}
    blocked = upper_tokens.intersection(FORBIDDEN_KEYWORDS)
    if blocked:
        return GuardResult(
            is_safe=False,
            reason=f"Forbidden SQL keyword detected: {', '.join(sorted(blocked))}",
        )

    return GuardResult(is_safe=True, normalized_sql=stmt.sql(dialect=dialect))
