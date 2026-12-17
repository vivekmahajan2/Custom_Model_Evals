import math
from collections import Counter
from dataclasses import dataclass
from typing import Any, Optional


@dataclass
class EquivalenceResult:
    is_match: bool
    reason: Optional[str] = None


def _canonicalize_cell(value: Any, null_equals_null: bool, numeric_tolerance: float) -> Any:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ("__NULL__",) if null_equals_null else object()
    if isinstance(value, bool):
        return ("bool", value)
    if isinstance(value, (int, float)):
        # Round to tolerance precision for hashable comparison
        if numeric_tolerance > 0:
            decimals = max(0, -int(math.floor(math.log10(numeric_tolerance))))
            return ("num", round(float(value), decimals))
        return ("num", float(value))
    return ("str", str(value).strip())


def _canonicalize_rows(
    rows: list[list[Any]],
    col_indices: list[int],
    null_equals_null: bool,
    numeric_tolerance: float,
) -> list[tuple[Any, ...]]:
    return [
        tuple(_canonicalize_cell(row[i], null_equals_null, numeric_tolerance) for i in col_indices)
        for row in rows
    ]


def evaluate_result_equivalence(
    gen_columns: list[str],
    gen_rows: list[list[Any]],
    ref_columns: list[str],
    ref_rows: list[list[Any]],
    *,
    column_order_sensitive: bool = False,
    row_order_sensitive: bool = False,
    null_equals_null: bool = True,
    numeric_tolerance: float = 1e-4,
    duplicate_row_sensitive: bool = True,
    flexible_column_count: bool = False,
) -> EquivalenceResult:
    """Compare generated query results against reference query results with configurable rules."""
    if len(gen_rows) != len(ref_rows):
        return EquivalenceResult(
            is_match=False,
            reason=f"Row count mismatch: generated {len(gen_rows)} vs expected {len(ref_rows)}",
        )

    if not ref_rows and not gen_rows:
        return EquivalenceResult(is_match=True)

    gen_col_count = len(gen_columns)
    ref_col_count = len(ref_columns)

    if not flexible_column_count and gen_col_count != ref_col_count:
        return EquivalenceResult(
            is_match=False,
            reason=f"Column count mismatch: generated {gen_col_count} vs expected {ref_col_count}",
        )

    if flexible_column_count and gen_col_count < ref_col_count:
        return EquivalenceResult(
            is_match=False,
            reason=f"Generated fewer columns ({gen_col_count}) than expected ({ref_col_count})",
        )

    # Determine column alignment
    if column_order_sensitive:
        if gen_col_count != ref_col_count:
            return EquivalenceResult(is_match=False, reason="Column count mismatch under column_order_sensitive=True")
        gen_indices = list(range(ref_col_count))
        ref_indices = list(range(ref_col_count))
    else:
        # Match by column name if all reference columns exist in generated columns, else positional
        gen_lower = {c.lower(): idx for idx, c in enumerate(gen_columns)}
        ref_lower = [c.lower() for c in ref_columns]
        if all(c in gen_lower for c in ref_lower):
            gen_indices = [gen_lower[c] for c in ref_lower]
            ref_indices = list(range(ref_col_count))
        else:
            gen_indices = list(range(min(gen_col_count, ref_col_count)))
            ref_indices = list(range(min(gen_col_count, ref_col_count)))

    canon_gen = _canonicalize_rows(gen_rows, gen_indices, null_equals_null, numeric_tolerance)
    canon_ref = _canonicalize_rows(ref_rows, ref_indices, null_equals_null, numeric_tolerance)

    if row_order_sensitive:
        if canon_gen == canon_ref:
            return EquivalenceResult(is_match=True)
        return EquivalenceResult(is_match=False, reason="Row values or order mismatch")

    if duplicate_row_sensitive:
        if Counter(canon_gen) == Counter(canon_ref):
            return EquivalenceResult(is_match=True)
        return EquivalenceResult(is_match=False, reason="Multiset row values mismatch")

    if set(canon_gen) == set(canon_ref):
        return EquivalenceResult(is_match=True)
    return EquivalenceResult(is_match=False, reason="Set row values mismatch")
