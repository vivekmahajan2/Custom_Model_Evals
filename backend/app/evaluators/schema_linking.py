from dataclasses import dataclass, field

import sqlglot
from sqlglot import exp
from sqlglot.errors import ParseError


@dataclass
class SchemaLinkingResult:
    precision: float
    recall: float
    f1: float
    generated_refs: set[str] = field(default_factory=set)
    reference_refs: set[str] = field(default_factory=set)


def extract_schema_references(sql: str, dialect: str = "sqlite") -> set[str]:
    """Extract normalized table and column identifiers from SQL, excluding CTE names and SELECT aliases."""
    if not sql or not sql.strip():
        return set()
    try:
        tree = sqlglot.parse_one(sql, read=dialect)
    except (ParseError, Exception):
        return set()

    if tree is None:
        return set()

    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE) if cte.alias_or_name}
    select_aliases = {
        alias.alias.lower()
        for alias in tree.find_all(exp.Alias)
        if alias.alias
    }

    refs: set[str] = set()
    for table in tree.find_all(exp.Table):
        t_name = table.name.lower()
        if t_name and t_name not in cte_names:
            refs.add(f"table:{t_name}")

    for col in tree.find_all(exp.Column):
        c_name = col.name.lower()
        if c_name and c_name != "*" and c_name not in select_aliases:
            refs.add(f"col:{c_name}")

    return refs


def evaluate_schema_linking(generated_sql: str, reference_sql: str, dialect: str = "sqlite") -> SchemaLinkingResult:
    """Compute Precision, Recall, and F1 of schema references between generated and reference SQL."""
    gen_refs = extract_schema_references(generated_sql, dialect=dialect)
    ref_refs = extract_schema_references(reference_sql, dialect=dialect)

    if not gen_refs and not ref_refs:
        return SchemaLinkingResult(precision=1.0, recall=1.0, f1=1.0, generated_refs=gen_refs, reference_refs=ref_refs)
    if not gen_refs or not ref_refs:
        return SchemaLinkingResult(precision=0.0, recall=0.0, f1=0.0, generated_refs=gen_refs, reference_refs=ref_refs)

    overlap = len(gen_refs.intersection(ref_refs))
    precision = overlap / len(gen_refs)
    recall = overlap / len(ref_refs)
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    return SchemaLinkingResult(
        precision=round(precision, 4),
        recall=round(recall, 4),
        f1=round(f1, 4),
        generated_refs=gen_refs,
        reference_refs=ref_refs,
    )
