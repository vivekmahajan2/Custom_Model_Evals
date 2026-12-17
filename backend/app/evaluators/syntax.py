from dataclasses import dataclass
from typing import Optional

import sqlglot
from sqlglot.errors import ParseError


@dataclass
class SyntaxResult:
    valid: bool
    error_message: Optional[str] = None


def evaluate_syntax(sql: str, dialect: str = "sqlite") -> SyntaxResult:
    """Verify SQL syntactical validity using SQLGlot."""
    if not sql or not sql.strip():
        return SyntaxResult(valid=False, error_message="Empty SQL query")
    try:
        parsed = sqlglot.parse_one(sql, read=dialect)
        if parsed is None:
            return SyntaxResult(valid=False, error_message="Failed to parse SQL")
        return SyntaxResult(valid=True)
    except ParseError as exc:
        return SyntaxResult(valid=False, error_message=str(exc))
    except Exception as exc:
        return SyntaxResult(valid=False, error_message=str(exc))
