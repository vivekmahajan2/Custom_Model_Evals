"""SQLGlot AST-based read-only guardrail for benchmark SQL execution."""
from dataclasses import dataclass
from typing import Optional

import sqlglot
from sqlglot import exp

ALLOWED_ROOT_TYPES = (exp.Select, exp.Union, exp.Intersect, exp.Except, exp.Subquery)

FORBIDDEN_NODES = (
    exp.Insert,
    exp.Update,
    exp.Delete,
    exp.Drop,
    exp.Alter,
    exp.Create,
    exp.Command,
    exp.Commit,
    exp.Rollback,
    exp.Transaction,
    exp.Merge,
)


@dataclass
class GuardrailResult:
    allowed: bool
    reason: Optional[str] = None
    normalized_sql: Optional[str] = None


def validate_read_only_sql(sql: str, dialect: str = "sqlite") -> GuardrailResult:
    """Parse SQL with SQLGlot and ensure it is a single read-only SELECT/WITH query."""
    if not sql or not sql.strip():
        return GuardrailResult(allowed=False, reason="Empty SQL query")

    try:
        statements = sqlglot.parse(sql, read=dialect)
    except Exception as exc:
        return GuardrailResult(allowed=False, reason=f"SQL syntax error: {exc}")

    statements = [s for s in statements if s is not None]
    if len(statements) == 0:
        return GuardrailResult(allowed=False, reason="Empty SQL query")
    if len(statements) > 1:
        return GuardrailResult(allowed=False, reason="Multiple SQL statements are not permitted")

    stmt = statements[0]
    if not isinstance(stmt, ALLOWED_ROOT_TYPES):
        return GuardrailResult(
            allowed=False,
            reason=f"Statement type '{type(stmt).__name__}' is not permitted; only SELECT queries are allowed",
        )

    for node in stmt.walk():
        if isinstance(node, FORBIDDEN_NODES):
            return GuardrailResult(
                allowed=False,
                reason=f"Forbidden SQL operation '{type(node).__name__}' detected",
            )

    return GuardrailResult(allowed=True, normalized_sql=stmt.sql(dialect=dialect))
