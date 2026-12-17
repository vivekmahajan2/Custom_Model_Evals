from dataclasses import dataclass
from typing import Optional


DEFAULT_WEIGHTS: dict[str, float] = {
    "execution_accuracy": 0.50,
    "execution_success": 0.15,
    "syntax_validity": 0.10,
    "schema_linking_f1": 0.15,
    "exact_match_ast": 0.10,
}


@dataclass
class ScoreBreakdown:
    overall_score: float
    weights_used: dict[str, float]


def compute_overall_score(
    *,
    execution_accuracy: bool,
    execution_success: bool,
    syntax_valid: bool,
    schema_linking_f1: float,
    exact_match_ast: bool,
    weights: Optional[dict[str, float]] = None,
) -> ScoreBreakdown:
    """Compute weighted overall score in [0.0, 1.0] using configurable weights."""
    w = weights if weights is not None else DEFAULT_WEIGHTS
    metrics = {
        "execution_accuracy": 1.0 if execution_accuracy else 0.0,
        "execution_success": 1.0 if execution_success else 0.0,
        "syntax_validity": 1.0 if syntax_valid else 0.0,
        "schema_linking_f1": max(0.0, min(1.0, float(schema_linking_f1))),
        "exact_match_ast": 1.0 if exact_match_ast else 0.0,
    }

    total_weight = sum(max(0.0, float(w.get(k, 0.0))) for k in metrics)
    if total_weight <= 0.0:
        return ScoreBreakdown(overall_score=0.0, weights_used=dict(w))

    weighted_sum = sum(max(0.0, float(w.get(k, 0.0))) * metrics[k] for k in metrics)
    return ScoreBreakdown(
        overall_score=round(weighted_sum / total_weight, 4),
        weights_used=dict(w),
    )
