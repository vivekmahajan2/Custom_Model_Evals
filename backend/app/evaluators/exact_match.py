import re
from dataclasses import dataclass

import sqlglot
from sqlglot.errors import ParseError


@dataclass
class ExactMatchResult:
    exact_match_string: bool
    exact_match_ast: bool


def _normalize_sql_string(sql: str) -> str:
    collapsed = re.sub(r"\s+", " ", sql.strip()).rstrip(";").strip()
    return collapsed.lower()


def _canonicalize_ast(sql: str, dialect: str = "sqlite") -> str | None:
    try:
        tree = sqlglot.parse_one(sql, read=dialect)
        if tree is None:
            return None
        return tree.sql(dialect=dialect, normalize=True, pretty=False).lower()
    except ParseError:
        return None
    except Exception:
        return None


def evaluate_exact_match(generated_sql: str, reference_sql: str, dialect: str = "sqlite") -> ExactMatchResult:
    """Compute both string-level exact match and SQLGlot AST structural match."""
    if not generated_sql or not reference_sql:
        return ExactMatchResult(exact_match_string=False, exact_match_ast=False)

    str_match = _normalize_sql_string(generated_sql) == _normalize_sql_string(reference_sql)

    gen_ast = _canonicalize_ast(generated_sql, dialect=dialect)
    ref_ast = _canonicalize_ast(reference_sql, dialect=dialect)
    ast_match = gen_ast is not None and ref_ast is not None and gen_ast == ref_ast

    return ExactMatchResult(exact_match_string=str_match, exact_match_ast=ast_match)
