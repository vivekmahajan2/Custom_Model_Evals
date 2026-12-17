from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


@dataclass
class HallucinationResult:
    has_hallucination: bool
    hallucinated_tables: list[str] = field(default_factory=list)
    hallucinated_columns: list[str] = field(default_factory=list)


def evaluate_hallucinations(
    generated_sql: str,
    schema_catalog: dict[str, set[str]],
    dialect: str = "sqlite",
) -> HallucinationResult:
    """Detect nonexistent tables or columns referenced in generated SQL against the live schema catalog."""
    if not generated_sql or not generated_sql.strip() or not schema_catalog:
        return HallucinationResult(has_hallucination=False)

    try:
        tree = sqlglot.parse_one(generated_sql, read=dialect)
    except (ParseError, Exception):
        return HallucinationResult(has_hallucination=False)

    if tree is None:
        return HallucinationResult(has_hallucination=False)

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE) if cte.alias_or_name}
    select_aliases = {alias.alias.lower() for alias in tree.find_all(exp.Alias) if alias.alias}

    # Map table aliases -> real table names
    alias_to_table: dict[str, str] = {}
    referenced_tables: set[str] = set()
    hallucinated_tables: list[str] = []

    for table in tree.find_all(exp.Table):
        t_name = table.name.lower()
        if not t_name or t_name in cte_names:
            continue
        referenced_tables.add(t_name)
        if table.alias:
            alias_to_table[table.alias.lower()] = t_name
        if t_name not in schema_catalog and t_name not in hallucinated_tables:
            hallucinated_tables.append(t_name)

    all_valid_columns = set().union(*schema_catalog.values()) if schema_catalog else set()
    hallucinated_columns: list[str] = []

    for col in tree.find_all(exp.Column):
        c_name = col.name.lower()
        if not c_name or c_name == "*" or c_name in select_aliases:
            continue

        qualifier = col.table.lower() if col.table else ""
        if qualifier:
            if qualifier in cte_names:
                continue
            target_table = alias_to_table.get(qualifier, qualifier)
            if target_table in schema_catalog:
                if c_name not in schema_catalog[target_table]:
                    ref = f"{target_table}.{c_name}"
                    if ref not in hallucinated_columns:
                        hallucinated_columns.append(ref)
            else:
                # Table itself is already hallucinated or unknown
                if c_name not in all_valid_columns:
                    ref = f"{qualifier}.{c_name}"
                    if ref not in hallucinated_columns:
                        hallucinated_columns.append(ref)
        else:
            # Unqualified column: valid if it exists in any referenced table (or any table if none resolved)
            candidate_cols = (
                set().union(*(schema_catalog[t] for t in referenced_tables if t in schema_catalog))
                if any(t in schema_catalog for t in referenced_tables)
                else all_valid_columns
            )
            if c_name not in candidate_cols and c_name not in hallucinated_columns:
                hallucinated_columns.append(c_name)

    has_hallucination = bool(hallucinated_tables or hallucinated_columns)
    return HallucinationResult(
        has_hallucination=has_hallucination,
        hallucinated_tables=sorted(hallucinated_tables),
        hallucinated_columns=sorted(hallucinated_columns),
    )
